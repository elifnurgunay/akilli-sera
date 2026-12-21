"""Seranın bellek içi temsili (Digital Twin).

Greenhouse → Zone → (sensör okumaları, Actuator). İkizin işleri:
1. Canlı durumu tutar (sensörlerin son değerleri, cihazların açık/kapalı/arızalı hali).
2. Komutları uygular — önce güvenlik, sonra mod (MANUAL/AUTO) zincirinden geçirir (chain.py).
3. Sonucu doğrular — cihaz açıldıktan bir süre sonra beklenen etki görüldü mü?
4. Manuel gözetim — MANUEL'deki cihaz bölgeyi hedef dışında bırakırsa uyarır, düzelmezse AUTO'ya alır.
5. Güvenli durum — bölge kör kalırsa (sensör verisi yok) vana ve dozaj pompasını kendisi kapatır.
Reddedilen komutlar, görülmeyen etkiler, arızalar ve susan sensörler sera/alert/{zone}'a yazılır.
"""
import logging
import time
import uuid
from dataclasses import dataclass, field

from sera_common import ACTUATOR_KINDS, now_iso, ranges_of, topics

from . import checks
from .chain import CommandContext, default_chain

log = logging.getLogger("digital-twin.model")

Out = list[tuple[str, dict]]   # yayınlanacak (topic, mesaj) listesi


# --- Çalışma modu: State deseni ----------------------------------------------------
# Aktüatörün komutlara nasıl tepki vereceği moduna bağlıdır. if/else yerine her mod
# kendi sınıfında: yeni bir mod (örn. BAKIM) eklemek mevcut kodu değiştirmez.
class Mode:
    name = ""

    def accepts(self, cmd: dict) -> bool:
        raise NotImplementedError


class AutoMode(Mode):
    """Kurallar yönetir; dashboard'dan gelen manuel komut uygulanmaz."""
    name = "AUTO"

    def accepts(self, cmd: dict) -> bool:
        return "ruleId" in cmd["source"]


class ManualMode(Mode):
    """Kullanıcı yönetir; kural motorunun komutları yok sayılır."""
    name = "MANUAL"

    def accepts(self, cmd: dict) -> bool:
        return "user" in cmd["source"]


MODES: dict[str, Mode] = {m.name: m for m in (AutoMode(), ManualMode())}


# --- Cihazın güç durumu: State deseni ----------------------------------------------
# Aynı komut cihazın durumuna göre farklı sonuç verir: kapalıyken ON açar, açıkken ON
# sadece seviyeyi günceller, arızalıyken hiçbir komut işlemez. Geçişleri durum sınıfları
# kendisi döndürür; Actuator hangi durumda olduğunu bilmeden sadece devreder.
class PowerState:
    name = ""
    works = True   # komut işleyebiliyor mu?

    def turn_on(self, act: "Actuator", level: float) -> "PowerState":
        act.level = level
        return ON

    def turn_off(self, act: "Actuator") -> "PowerState":
        act.level, act.off_at = 0.0, None
        return OFF

    def fail(self, act: "Actuator") -> "PowerState":
        act.level, act.off_at = 0.0, None
        return FAULT

    def repair(self, act: "Actuator") -> "PowerState":
        return self   # sağlam cihaz için onarım bir şey değiştirmez


class OffState(PowerState):
    name = "OFF"


class OnState(PowerState):
    name = "ON"


class FaultState(PowerState):
    """Arızalı: komutlar reddedilir, çıkış sıfırdır. Sadece onarım (repair) çıkarır."""
    name = "FAULT"
    works = False

    def turn_on(self, act, level):
        return self

    def turn_off(self, act):
        return self

    def repair(self, act):
        return OFF


OFF, ON, FAULT = OffState(), OnState(), FaultState()


@dataclass
class Actuator:
    actuator_id: str
    zone: str
    power: PowerState = OFF
    level: float = 0.0          # 0-100
    last_command_id: str | None = None
    off_at: float | None = None  # monotonic zaman; durationSec için
    mode: Mode = field(default_factory=lambda: MODES["AUTO"])
    failed_checks: int = 0       # art arda doğrulanamayan komut sayısı
    takeover_at: float | None = None   # MANUEL'de hedef dışı: bu anda AUTO'ya alınacak
    muted_rules: set[str] = field(default_factory=set)   # MANUAL'de bildirilmiş (yok sayılan) kurallar

    @property
    def state(self) -> str:      # "ON" | "OFF" | "FAULT" (mesajlarda kullanılan ad)
        return self.power.name

    @property
    def kind(self) -> str:       # "zone-A-valve-01" -> "valve"
        return self.actuator_id.split("-")[2]

    def set_mode(self, name: str) -> None:
        was_manual = self.mode.name == "MANUAL"
        self.mode = MODES[name]
        self.muted_rules.clear()
        self.takeover_at = None
        if name == "MANUAL":
            self.off_at = None  # kullanıcı devraldı: kuralın başlattığı süre sayacı iptal
        elif was_manual:
            # Kullanıcının açık bıraktığı cihazı kapatacak bir kural olmayabilir (vana saatlerce akardı).
            # Kapalıdan başlanır; cihazı isteyen aktif kural varsa kural motoru durumu görüp yeniden açar.
            self.power = self.power.turn_off(self)

    def accepts(self, cmd: dict) -> bool:
        """Bu komut bu modda bu cihaza ait mi? (Reddedilirse alarm üretilmez, sadece log.)"""
        if self.mode.accepts(cmd):
            return True
        log.info("yok sayıldı: %s %s modunda, komut kaynağı %s", self.actuator_id,
                 self.mode.name, cmd["source"])
        return False

    def apply(self, cmd: dict, now: float) -> bool:
        """Komutu uygular. Cihaz arızalıysa False döner."""
        if not self.power.works:
            return False
        action = cmd["action"]
        if action == "ON":
            self.power = self.power.turn_on(self, 100.0)
        elif action == "OFF":
            self.power = self.power.turn_off(self)
        elif action == "SET":
            level = float(cmd.get("level", 0))
            self.power = self.power.turn_on(self, level) if level > 0 else self.power.turn_off(self)
        self.last_command_id, self.takeover_at = cmd["commandId"], None   # yeni komut: uyarı sayacı baştan
        self.off_at = now + cmd["durationSec"] if cmd.get("durationSec") and self.state == "ON" else None
        return True

    def expire(self, now: float) -> bool:
        """durationSec dolduysa kapatır. Kapattıysa True."""
        if self.off_at is not None and now >= self.off_at:
            self.power = self.power.turn_off(self)
            return True
        return False

    def fail(self) -> None:
        self.power = self.power.fail(self)

    def repair(self) -> None:
        self.power = self.power.repair(self)
        self.failed_checks = 0

    def to_msg(self) -> dict:
        return {
            "schemaVersion": 1, "actuatorId": self.actuator_id, "zone": self.zone,
            "state": self.state, "level": self.level, "mode": self.mode.name,
            "lastCommandId": self.last_command_id, "ts": now_iso(),
        }


@dataclass
class Reading:
    value: float
    seen: float   # monotonic zaman


@dataclass
class Zone:
    name: str
    sensors: dict[str, dict[str, Reading]] = field(default_factory=dict)  # type -> sensorId -> okuma
    actuators: dict[str, Actuator] = field(default_factory=dict)

    def __post_init__(self):
        for kind in ACTUATOR_KINDS:
            aid = topics.actuator_id(self.name, kind, 1)
            self.actuators[aid] = Actuator(aid, self.name)

    def stale_sensors(self, now: float, stale_sec: float) -> list[str]:
        """stale_sec boyunca veri göndermeyen ("susmuş") sensörler."""
        return sorted(sid for by_sensor in self.sensors.values()
                      for sid, r in by_sensor.items() if now - r.seen > stale_sec)

    def forget(self, now: float, forget_sec: float, stale_sec: float) -> None:
        """Çok uzun süredir susan sensörü takipten çıkar (sökülmüş say).
        Bölgede hiç konuşan sensör kalmadıysa kimse unutulmaz: bölge kör kalır, güvenli durumda bekler."""
        if not self.aggregates(now, stale_sec):
            return
        for by_sensor in self.sensors.values():
            for sid in [s for s, r in by_sensor.items() if now - r.seen > forget_sec]:
                del by_sensor[sid]

    def aggregates(self, now: float, stale_sec: float) -> dict:
        """Sadece taze okumalardan zone özeti. Susmuş sensörün eski değeri ortalamayı bozmasın."""
        out = {}
        for type_, by_sensor in self.sensors.items():
            vals = [r.value for r in by_sensor.values() if now - r.seen <= stale_sec]
            if vals:
                out[type_] = {"avg": round(sum(vals) / len(vals), 2), "min": min(vals),
                              "max": max(vals), "count": len(vals)}
        return out

    def health(self, now: float, stale_sec: float) -> str:
        agg = self.aggregates(now, stale_sec)
        stale = self.stale_sensors(now, stale_sec)
        if any(a.state == "FAULT" for a in self.actuators.values()):
            return "CRITICAL"
        if stale and not agg:
            return "CRITICAL"   # hiçbir sensörden taze veri yok: sera kör
        worst = "WARNING" if stale else "OK"
        for type_, a in agg.items():
            lo, hi = ranges_of(self.name)[type_]
            span = hi - lo
            if a["avg"] < lo - span * 0.5 or a["avg"] > hi + span * 0.5:
                return "CRITICAL"
            if a["avg"] < lo or a["avg"] > hi:
                worst = "WARNING"
        return worst

    def to_msg(self, now: float, stale_sec: float) -> dict:
        return {
            "schemaVersion": 1, "zone": self.name, "ts": now_iso(),
            "sensors": self.aggregates(now, stale_sec),
            "actuators": {aid: {"state": a.state, "level": a.level, "mode": a.mode.name}
                          for aid, a in self.actuators.items()},
            "health": self.health(now, stale_sec),
            "staleSensors": self.stale_sensors(now, stale_sec),
        }


@dataclass
class PendingCheck:
    """Açılan bir cihazın etkisi, due anında kontrol edilecek."""
    actuator_id: str
    zone: str
    before: dict[str, float]
    due: float
    command_id: str
    started: float = 0.0


class Greenhouse:
    def __init__(self, zones: list[str], clock=time.monotonic, stale_sec: float = 30.0,
                 verify_sec: float = 60.0, fault_after: int = 0, forget_sec: float = 600.0,
                 manual_grace_sec: float = 20.0) -> None:
        """
        stale_sec:   bu kadar saniye veri göndermeyen sensör "susmuş" sayılır
        verify_sec:  cihaz açıldıktan kaç sn sonra etkisine bakılır (0 = doğrulama kapalı)
        fault_after: art arda bu kadar doğrulama başarısız olursa cihaz FAULT olur (0 = kapalı)
        forget_sec:  bu kadar susan sensör takipten çıkarılır
        manual_grace_sec: MANUEL'deki cihaz bölgeyi hedef dışında bırakırsa uyarıdan bu kadar sn sonra
                     AUTO'ya alınır (kullanıcıya düzeltme süresi; 0 = kapalı)
        """
        self.zones = {z: Zone(z) for z in zones}
        self._clock = clock
        self.stale_sec, self.verify_sec = stale_sec, verify_sec
        self.fault_after, self.forget_sec = fault_after, forget_sec
        self.manual_grace_sec = manual_grace_sec
        self._pending: dict[str, PendingCheck] = {}     # actuatorId -> bekleyen kontrol
        self._stale_reported: dict[str, set[str]] = {z: set() for z in zones}
        self._blind: set[str] = set()                    # şu an kör olan bölgeler
        self._chain = default_chain()

    # --- yardımcılar (zincir halkaları da kullanır) ----------------------------------
    def _actuator(self, zone: str, actuator_id: str) -> Actuator | None:
        z = self.zones.get(zone)
        return z.actuators.get(actuator_id) if z else None

    def aggregates(self, zone: str) -> dict:
        return self.zones[zone].aggregates(self._clock(), self.stale_sec)

    def is_blind(self, zone: str) -> bool:
        """Sensörleri bilinen ama hiçbirinden taze veri gelmeyen bölge."""
        z = self.zones[zone]
        return any(z.sensors.values()) and not self.aggregates(zone)

    def schedule_check(self, act: Actuator, agg: dict, command_id: str, now: float,
                       was_on: bool = False) -> None:
        """Açılan cihazın etkisini verify_sec sonra kontrol etmek üzere not al.

        was_on: cihaz komuttan önce de açıktı. Bekleyen kontrol korunur: darbeli kural her dakika
        yeni ON gönderir, sayaç her seferinde sıfırlansa etki hiç kontrol edilmezdi. Etkisi zaten
        doğrulanmış açık cihaz için de yeni kontrol başlatılmaz (değer artık değişmeyebilir)."""
        if was_on and act.state == "ON" and (act.actuator_id in self._pending or not act.failed_checks):
            return
        self._pending.pop(act.actuator_id, None)
        before = checks.baseline(act.kind, agg)
        if self.verify_sec > 0 and act.state == "ON" and before:
            self._pending[act.actuator_id] = PendingCheck(act.actuator_id, act.zone, before,
                                                          now + self.verify_sec, command_id, now)

    @staticmethod
    def alert(zone: str, rule_id: str, severity: str, message: str, snapshot: dict | None = None):
        msg = {"schemaVersion": 1, "alertId": str(uuid.uuid4()), "zone": zone, "ruleId": rule_id,
               "severity": severity, "message": message, "ts": now_iso()}
        if snapshot:
            msg["snapshot"] = snapshot
        log.warning("alarm %s %s: %s", zone, rule_id, message)
        return topics.alert(zone), msg

    @staticmethod
    def state_msg(act: Actuator):
        return topics.actuator_state(act.zone, act.actuator_id), act.to_msg()

    # --- girdiler ------------------------------------------------------------------
    def on_telemetry(self, t: dict) -> None:
        zone = self.zones.get(t["zone"])
        if zone is None:
            return
        zone.sensors.setdefault(t["type"], {})[t["sensorId"]] = Reading(float(t["value"]), self._clock())

    def on_command(self, cmd: dict) -> Out:
        """Komutu güvenlik/mod zincirinden geçirir (chain.py). Aktüatör durumu ve/veya alarm döner."""
        zone, aid = cmd["zone"], cmd["actuatorId"]
        act = self._actuator(zone, aid)
        if act is None:
            if zone in self.zones:
                return [self.alert(zone, "twin-guard", "WARNING", f"bilinmeyen aktüatör: {aid}")]
            log.warning("bilinmeyen zone: %s", zone)
            return []
        return self._chain.handle(CommandContext(self, act, cmd, self._clock()))

    def on_mode(self, msg: dict) -> Out:
        """sera/mode/... mesajı: aktüatörün AUTO/MANUAL modunu değiştirir."""
        act = self._actuator(msg["zone"], msg["actuatorId"])
        if act is None:
            return []
        act.set_mode(msg["mode"])
        if act.state != "ON":
            self._pending.pop(act.actuator_id, None)
        return [self.state_msg(act)]

    def on_fault(self, msg: dict) -> Out:
        """sera/fault/... mesajı: arıza simülasyonu (fault=true) ya da onarım (fault=false)."""
        act = self._actuator(msg["zone"], msg["actuatorId"])
        if act is None:
            return []
        self._pending.pop(act.actuator_id, None)
        note = f" ({msg['reason']})" if msg.get("reason") else ""
        if msg["fault"]:
            act.fail()
            alert = self.alert(act.zone, "twin-fault", "CRITICAL", f"{act.actuator_id} arızalandı{note}")
        else:
            act.repair()
            alert = self.alert(act.zone, "twin-fault", "INFO", f"{act.actuator_id} onarıldı{note}")
        return [self.state_msg(act), alert]

    # --- periyodik -----------------------------------------------------------------
    def tick(self) -> Out:
        """Süresi dolan cihazları kapatır, etkileri doğrular, susan sensörleri bildirir,
        kör kalan bölgeyi güvenli duruma alır."""
        now = self._clock()
        out: Out = []
        for zone in self.zones.values():
            for act in zone.actuators.values():
                if act.expire(now):
                    out.append(self.state_msg(act))
                    chk = self._pending.get(act.actuator_id)
                    if chk:   # durationSec doldu: etkiye şimdi bak (örn. dozaj 10 sn çalışır, 60 sn beklenmez)
                        chk.due = min(chk.due, now)
        out += self._verify(now)
        out += self._watch_sensors(now)
        out += self._safe_state()
        out += self._watch_manual(now)
        return out

    def _watch_manual(self, now: float) -> Out:
        """MANUEL'deki cihaz bölgeyi hedef dışında bırakıyorsa önce uyarır, süre dolunca AUTO'ya alır."""
        out: Out = []
        if self.manual_grace_sec <= 0:
            return out
        for zone in self.zones.values():
            agg = zone.aggregates(now, self.stale_sec)
            for act in zone.actuators.values():
                if act.mode.name != "MANUAL" or act.state == "FAULT":
                    continue
                problem = checks.manual_problem(act.kind, act.state, act.level, agg, ranges_of(zone.name))
                if problem is None and (act.takeover_at is None or act.state != "ON" or act.level < 50):
                    act.takeover_at = None       # düzeldi (açık unutulan cihazda başka cihazın telafisi yetmez)
                elif act.takeover_at is None:
                    act.takeover_at = now + self.manual_grace_sec
                    out.append(self.alert(zone.name, "twin-manual", "WARNING",
                                          f"{act.actuator_id} MANUEL modda: {problem}. "
                                          f"{self.manual_grace_sec:.0f} sn içinde düzelmezse AUTO'ya geçilecek."))
                elif now >= act.takeover_at:
                    out += self.take_over(act, problem or "uyarıdan sonra da açık bırakıldı")
        return out

    def take_over(self, act: Actuator, problem: str) -> Out:
        """Güvenlik > Manuel: cihazı kurallara geri verir. Mod mesajı da yayınlanır ki broker'da saklı
        kalan MANUAL, ikiz yeniden başlayınca geri gelmesin."""
        act.set_mode("AUTO")
        if act.state != "ON":
            self._pending.pop(act.actuator_id, None)
        mode = {"schemaVersion": 1, "actuatorId": act.actuator_id, "zone": act.zone, "mode": "AUTO",
                "by": "twin-manual", "ts": now_iso()}
        return [(topics.mode(act.zone, act.actuator_id), mode), self.state_msg(act),
                self.alert(act.zone, "twin-manual", "WARNING",
                           f"{act.actuator_id} AUTO'ya alındı: {problem}. Cihazı artık kurallar yönetiyor.")]

    def _safe_state(self) -> Out:
        """Kör bölgede vana ve dozaj pompasını kapat (MANUAL'de bile: güvenlik > manuel)."""
        out: Out = []
        for name, zone in self.zones.items():
            if not self.is_blind(name):
                if name in self._blind:
                    self._blind.discard(name)
                    out.append(self.alert(name, "twin-safety", "INFO",
                                          "sensör verisi geri geldi, bölge normal çalışmaya döndü"))
                continue
            closed = []
            for act in zone.actuators.values():
                if act.kind in checks.SAFE_OFF_KINDS and act.state == "ON":
                    act.power = act.power.turn_off(act)
                    self._pending.pop(act.actuator_id, None)
                    closed.append(act.actuator_id)
                    out.append(self.state_msg(act))
            if name not in self._blind or closed:
                self._blind.add(name)
                what = f"{', '.join(closed)} kapatıldı" if closed else "vana ve dozaj açılmayacak"
                out.append(self.alert(name, "twin-safety", "CRITICAL",
                                      f"bölgeden hiç sensör verisi gelmiyor, güvenli duruma geçildi: {what}"))
        return out

    def _verify(self, now: float) -> Out:
        out: Out = []
        for aid, chk in list(self._pending.items()):
            if now < chk.due:
                continue
            del self._pending[aid]
            act = self._actuator(chk.zone, aid)
            agg = self.aggregates(chk.zone)
            seen = checks.effect_seen(act.kind, chk.before, agg, ranges_of(chk.zone))
            if seen is None:
                continue   # bu arada sensörler sustu, karar verilemez
            if seen:
                act.failed_checks = 0
                after = {s: agg[s]["avg"] for s in chk.before if s in agg}
                log.info("doğrulandı: %s beklenen etkiyi gösterdi %s -> %s (%d sn)", aid, chk.before, after,
                         int(now - chk.started))
                continue
            act.failed_checks += 1
            after = {s: agg[s]["avg"] for s in chk.before if s in agg}
            out.append(self.alert(
                chk.zone, "twin-verify", "WARNING",
                f"{aid} açıldı ama beklenen etki görülmedi: {checks.EFFECTS[act.kind].text} "
                f"({int(now - chk.started)} sn, art arda {act.failed_checks}. kez)",
                {"before": chk.before, "after": after, "commandId": chk.command_id}))
            if self.fault_after and act.failed_checks >= self.fault_after and act.state != "FAULT":
                act.fail()
                out.append(self.state_msg(act))
                out.append(self.alert(chk.zone, "twin-fault", "CRITICAL",
                                       f"{aid} {act.failed_checks} kez etki göstermedi, arızalı sayıldı"))
        return out

    def _watch_sensors(self, now: float) -> Out:
        out: Out = []
        for name, zone in self.zones.items():
            zone.forget(now, self.forget_sec, self.stale_sec)
            stale = set(zone.stale_sensors(now, self.stale_sec))
            known = {sid for by in zone.sensors.values() for sid in by}
            reported = self._stale_reported[name] & known   # unutulanları da listeden düş
            new, back = stale - reported, (reported - stale)
            if new:
                out.append(self.alert(name, "twin-stale", "WARNING",
                                       f"{int(self.stale_sec)} sn'dir veri gelmiyor: {', '.join(sorted(new))}"))
            if back:
                out.append(self.alert(name, "twin-stale", "INFO",
                                       f"veri yeniden geliyor: {', '.join(sorted(back))}"))
            self._stale_reported[name] = stale
        return out

    def actuator_states(self) -> Out:
        """Tüm cihazların güncel durumu. Açılışta yayınlanır: ikiz kapanırken açık olan cihazın eski
        "ON" mesajı broker'da saklı kalır, simülatör ve panel cihazı hâlâ açık sanırdı."""
        return [self.state_msg(a) for z in self.zones.values() for a in z.actuators.values()]

    def snapshots(self) -> Out:
        now = self._clock()
        return [(topics.twin_state(z.name), z.to_msg(now, self.stale_sec)) for z in self.zones.values()]

"""Kural motoru çekirdeği: telemetri al -> (topic, mesaj) listesi döndür.
MQTT'den bağımsızdır; bu yüzden testlerde ve replay modunda aynen kullanılır.

Her (kural, zone) çifti küçük bir durum makinesidir (State deseni, bkz. rule_states.py):

    IdleState --koşul sağlandı--> PendingState --forSec doldu--> TETİKLE
                                                                   |
        darbeli kural (release yok): cooldownSec sonra tekrar tetiklenebilir
        histerezisli kural (release var): ActiveState, release sağlanınca onRelease + IdleState

Çakışma çözümü (hakem): bir aktüatörü aynı anda birden fazla AKTİF kural istiyorsa
önceliği en yüksek olan (priority sayısı en küçük) yönetir. Güvenlik kuralları
(örn. CO2 kritik) bu yüzden küçük priority değeriyle yazılır.

Geri besleme: dijital ikizin cihaz durumları (sera/actuator/+/+/state) da dinlenir. AKTİF bir
kuralın istediği durumda olmayan OTOMATİK cihaza komut yeniden gönderilir (on_actuator_state).
"""
import logging
import time
import uuid

from sera_common import now_iso, topics

from .conditions import Window, compile_condition
from .evaluator import explain
from .metrics import LatencyStats, latency_ms
from .rule_states import FIRE, RELEASE, RuleRun
from .state import ZoneView

log = logging.getLogger("rule-engine.core")

STALE_RULE_ID = "system-stale-sensor"   # bayat sensör alarmlarının ruleId'si (gerçek bir kural değil)
STALE_CHECK_SEC = 5.0                   # bayat sensör taraması en fazla bu sıklıkta yapılır
REASSERT_SEC = 30.0                     # aynı cihaza en fazla bu sıklıkta komut yeniden gönderilir


class RuleEngine:
    def __init__(self, rules: list[dict], clock=time.monotonic, max_age_sec: float = 30.0,
                 stale_alerts: bool = False) -> None:
        self._clock = clock
        self.view = ZoneView(clock=clock, max_age_sec=max_age_sec)
        self._runs: dict[tuple[str, str], RuleRun] = {}
        # actuatorId -> {ruleId: priority}  (o aktüatörü şu an isteyen AKTİF kurallar)
        self._claims: dict[str, dict[str, int]] = {}
        self.suppressed = 0           # öncelik nedeniyle bastırılan komut sayısı
        # Gecikme ölçümü (bkz. metrics.py): motorun işlem süresi ve sensör -> komut uçtan uca süre
        self.proc_latency = LatencyStats()
        self.e2e_latency = LatencyStats()
        self._perf = time.perf_counter
        # Bayat sensör alarmı: varsayılan KAPALI. Susan sensörü dijital ikiz bildirir (twin-stale) ve
        # bölgeyi güvenli duruma alır; ikisi birden açık olursa panelde aynı olay için iki uyarı çıkar.
        # Bayat okumaları kurallarda yok sayma (ZoneView) her zaman açıktır, bu sadece alarm mesajıdır.
        self.stale_alerts = stale_alerts
        # zaten bildirilmiş sensörler (tekrar tekrar alarm üretmemek için)
        self._reported_stale: dict[str, set[str]] = {}
        self._last_stale_check: float | None = None
        # Cihaz geri beslemesi: dijital ikizin yayınladığı son cihaz durumları ve son yeniden gönderim
        self.actuators: dict[str, dict] = {}          # actuatorId -> son actuator_state mesajı
        self._last_reassert: dict[str, float] = {}    # actuatorId -> son yeniden gönderim anı
        self.reasserted = 0                           # toplam yeniden gönderilen komut sayısı
        self.set_rules(rules)

    # --- Observer: kural seti değişince (sera/config/rules) çağrılır --------------
    def set_rules(self, rules: list[dict]) -> None:
        self.rules = sorted((r for r in rules if r.get("enabled", True)),
                            key=lambda r: r.get("priority", 100))
        ids = {r["id"] for r in self.rules}
        # Zaman penceresi: aktif kuralların ihtiyaç duyduğu pencereler (Composite: ağacın kendisi söyler)
        self._windows: set[Window] = set()
        for r in self.rules:
            for key in ("when", "release"):
                if key in r:
                    self._windows |= compile_condition(r[key]).windows()
        self._window_sensors = {w.sensor for w in self._windows}
        self._runs = {k: v for k, v in self._runs.items() if k[0] in ids}
        for claims in self._claims.values():
            for rid in [r for r in claims if r not in ids]:
                del claims[rid]

    # --- Ana akış ------------------------------------------------------------------
    def on_telemetry(self, t: dict) -> list[tuple[str, dict]]:
        started = self._perf()
        self.view.update(t)
        zone = t["zone"]
        if t["type"] in self._window_sensors:      # geçmiş sadece pencereli kural varsa tutulur
            self.view.record(zone, t["type"])
        values = self.view.values(zone)
        for w in self._windows:                    # örn. values["temperature:avg60"] = 33.1
            v = self.view.window(zone, w.sensor, w.sec, w.agg)
            if v is not None:
                values[w.key] = v
        out: list[tuple[str, dict]] = []
        for rule in self.rules:
            if rule["zone"] not in ("*", zone):
                continue
            out.extend(self._step(rule, zone, values))
        if out:
            self._record_latency(t, out, started)
        if self.stale_alerts:
            out.extend(self.check_stale())
        return out

    # --- Cihaz geri beslemesi (Observer: sera/actuator/+/+/state) -----------------------
    def on_actuator_state(self, s: dict) -> list[tuple[str, dict]]:
        """Dijital ikizden gelen cihaz durumu. Bir histerezisli kural bu cihazı AKTİF olarak
        istiyor ama cihaz o durumda değilse komut yeniden gönderilir.

        Neden gerekli? Kural tetiklenince komutu BİR KEZ gönderir ve AKTİF kalır. Komut uygulanmadıysa
        (cihaz o an MANUAL'deydi, arızalıydı...) kural bunu bilmez; cihaz OTOMATİK'e dönse bile
        sıcaklık düşene kadar yeni komut gitmezdi. İkiz mod değişince ve onarımdan sonra durum
        yayınladığı için bu mesaj tam o anlarda gelir.

        Yeniden gönderilmeyen durumlar: cihaz MANUAL'de (kullanıcı yönetir) veya FAULT'ta (önce
        onarılmalı), cihazı isteyen aktif kural yok, cihaz zaten istenen durumda, son gönderimden
        beri REASSERT_SEC geçmedi (ikiz komutu yine reddederse döngü olmasın)."""
        aid = s["actuatorId"]
        self.actuators[aid] = s
        if s.get("mode", "AUTO") != "AUTO" or s["state"] == "FAULT":
            return []
        claims = self._claims.get(aid)
        if not claims:
            return []
        rule_id = min(claims, key=claims.get)          # hakem: en öncelikli aktif kural
        zone = topics.zone_of_actuator(aid)
        want = self._wanted_command(rule_id, zone, aid)
        if want is None or self._satisfied(want, s):
            return []
        now = self._clock()
        last = self._last_reassert.get(aid)
        if last is not None and now - last < REASSERT_SEC:
            return []
        self._last_reassert[aid] = now
        self.reasserted += 1
        reason = (f"yeniden gönderildi: cihaz {s['state']} (%{s.get('level', 0):g}), "
                  f"{rule_id} hâlâ aktif")
        log.info("yeniden gönderim: %s %s -> %s", aid, s["state"], want["action"])
        return [self._command_msg(rule_id, zone, aid, want, reason, now_iso())]

    def _wanted_command(self, rule_id: str, zone: str, aid: str) -> dict | None:
        """Aktif kuralın bu cihaz için istediği komut (rule["then"] içinden)."""
        rule = next((r for r in self.rules if r["id"] == rule_id), None)
        if rule is None:
            return None
        for action in rule["then"]:
            c = action.get("command")
            if c and topics.actuator_id(zone, c["actuator"], c.get("index", 1)) == aid:
                # Süreli komut (durationSec) süre bitince kendiliğinden kapanır; onu "uygulanmadı"
                # sanıp tekrar açmak darbeli davranışı bozar, bu yüzden yeniden gönderilmez.
                return None if "durationSec" in c else c
        return None

    @staticmethod
    def _satisfied(c: dict, s: dict) -> bool:
        """Cihazın şu anki durumu komutun istediğiyle aynı mı?"""
        action = c["action"]
        if action == "OFF" or (action == "SET" and c.get("level", 0) == 0):
            return s["state"] == "OFF"
        if s["state"] != "ON":
            return False
        wanted_level = 100 if action == "ON" else c.get("level")   # ikiz ON'u %100 uygular
        return float(s.get("level", 0)) == float(wanted_level)

    # --- Gecikme ölçümü ----------------------------------------------------------------
    def _record_latency(self, t: dict, out: list[tuple[str, dict]], started: float) -> None:
        self.proc_latency.record((self._perf() - started) * 1000)
        try:
            self.e2e_latency.record(latency_ms(t["ts"], out[0][1]["ts"]))
        except (KeyError, ValueError):  # ts yok / bozuk: uçtan uca ölçülemez, işlem süresi yine kayıtlı
            pass

    # --- Bayat sensör alarmı -------------------------------------------------------------
    def check_stale(self) -> list[tuple[str, dict]]:
        """max_age_sec boyunca veri göndermeyen sensörler için zone başına bir INFO alarmı.
        Aynı sensör tekrar veri gönderene kadar ikinci kez bildirilmez. Tarama en fazla
        STALE_CHECK_SEC'te bir yapılır (saniyede yüzlerce telemetri gelir)."""
        now = self._clock()
        if self._last_stale_check is not None and now - self._last_stale_check < STALE_CHECK_SEC:
            return []
        self._last_stale_check = now
        msgs = []
        for zone in self.view.zones():
            stale = set(self.view.stale_sensors(zone))
            reported = self._reported_stale.setdefault(zone, set())
            reported &= stale                  # yeniden veri gönderenler listeden çıkar
            new = sorted(stale - reported)
            if not new:
                continue
            reported.update(new)
            msgs.append((topics.alert(zone), {
                "schemaVersion": 1,
                "alertId": str(uuid.uuid4()),
                "zone": zone,
                "ruleId": STALE_RULE_ID,
                "severity": "INFO",
                "message": (f"{len(new)} sensörden {self.view.max_age_sec:.0f} sn'dir veri gelmiyor: "
                            + ", ".join(new)),
                "snapshot": self.view.values(zone),
                "ts": now_iso(),
            }))
        return msgs

    def _step(self, rule: dict, zone: str, values: dict) -> list[tuple[str, dict]]:
        run = self._runs.setdefault((rule["id"], zone), RuleRun())
        # State deseni: ne yapılacağına o anki durum nesnesi karar verir (rule_states.py)
        decision = run.state.step(run, rule, values, self._clock())
        if decision == FIRE:
            return self._emit(rule, zone, values, rule["then"], rule["when"], releasing=False)
        if decision == RELEASE:
            return self._emit(rule, zone, values, rule["onRelease"], rule["release"], releasing=True)
        return []

    # --- Komut / alarm üretimi (Command) + hakem -------------------------------------
    def _emit(self, rule: dict, zone: str, values: dict, actions: list[dict], cond: dict,
              releasing: bool) -> list[tuple[str, dict]]:
        reason = explain(cond, values)
        if releasing:
            reason = "bırakıldı: " + reason
        ts = now_iso()
        prio = rule.get("priority", 100)
        msgs = []
        for action in actions:
            if "command" in action:
                c = action["command"]
                aid = topics.actuator_id(zone, c["actuator"], c.get("index", 1))
                if not self._arbitrate(rule["id"], prio, aid, hysteresis="release" in rule,
                                       releasing=releasing):
                    continue
                msgs.append(self._command_msg(rule["id"], zone, aid, c, reason, ts))
            elif "alert" in action:
                a = action["alert"]
                msgs.append((topics.alert(zone), {
                    "schemaVersion": 1,
                    "alertId": str(uuid.uuid4()),
                    "zone": zone,
                    "ruleId": rule["id"],
                    "severity": a["severity"],
                    "message": a["message"],
                    "snapshot": values,
                    "ts": ts,
                }))
        return msgs

    @staticmethod
    def _command_msg(rule_id: str, zone: str, aid: str, c: dict, reason: str,
                     ts: str) -> tuple[str, dict]:
        """Kuraldaki {"actuator", "action", "level"?, "durationSec"?} tanımından komut mesajı."""
        msg = {
            "schemaVersion": 1,
            "commandId": str(uuid.uuid4()),
            "actuatorId": aid,
            "zone": zone,
            "action": c["action"],
            "ts": ts,
            "source": {"ruleId": rule_id, "reason": reason},
        }
        if "level" in c:
            msg["level"] = c["level"]
        if "durationSec" in c:
            msg["durationSec"] = c["durationSec"]
        return topics.command(zone, aid), msg

    def _arbitrate(self, rule_id: str, prio: int, aid: str, hysteresis: bool, releasing: bool) -> bool:
        """Komut gönderilsin mi? Daha öncelikli bir kural bu aktüatörü yönetiyorsa hayır."""
        claims = self._claims.setdefault(aid, {})
        if releasing:
            claims.pop(rule_id, None)
            if claims:  # başka aktif kural hâlâ bu cihazı istiyor -> kapatma
                log.info("bastırıldı: %s %s kapatmak istedi ama %s aktif", rule_id, aid, list(claims))
                self.suppressed += 1
                return False
            return True
        stronger = [r for r, p in claims.items() if r != rule_id and p < prio]
        if hysteresis:
            claims[rule_id] = prio
        if stronger:
            log.info("bastırıldı: %s %s komutu, daha öncelikli %s aktif", rule_id, aid, stronger)
            self.suppressed += 1
            return False
        return True

"""Kural motoru çekirdeği: telemetri al -> (topic, mesaj) listesi döndür.
MQTT'den bağımsızdır; bu yüzden testlerde ve replay modunda aynen kullanılır.

Her (kural, zone) çifti küçük bir durum makinesidir (State):

    PASİF --koşul sağlandı--> BEKLİYOR --forSec doldu--> TETİKLENDİ
                                                          |
        darbeli kural (release yok): cooldownSec sonra tekrar tetiklenebilir
        histerezisli kural (release var): AKTİF kalır, release sağlanınca onRelease + PASİF

Çakışma çözümü (hakem): bir aktüatörü aynı anda birden fazla AKTİF kural istiyorsa
önceliği en yüksek olan (priority sayısı en küçük) yönetir. Güvenlik kuralları
(örn. CO2 kritik) bu yüzden küçük priority değeriyle yazılır.
"""
import logging
import time
import uuid
from dataclasses import dataclass

from sera_common import now_iso, topics

from .evaluator import evaluate, explain
from .state import ZoneView

log = logging.getLogger("rule-engine.core")

IDLE, PENDING, ACTIVE = "IDLE", "PENDING", "ACTIVE"


@dataclass
class RuleRun:
    phase: str = IDLE
    since: float = 0.0            # koşulun kesintisiz sağlanmaya başladığı an
    last_fired: float | None = None


class RuleEngine:
    def __init__(self, rules: list[dict], clock=time.monotonic, max_age_sec: float = 30.0) -> None:
        self._clock = clock
        self.view = ZoneView(clock=clock, max_age_sec=max_age_sec)
        self._runs: dict[tuple[str, str], RuleRun] = {}
        # actuatorId -> {ruleId: priority}  (o aktüatörü şu an isteyen AKTİF kurallar)
        self._claims: dict[str, dict[str, int]] = {}
        self.suppressed = 0           # öncelik nedeniyle bastırılan komut sayısı
        self.set_rules(rules)

    # --- Observer: kural seti değişince (sera/config/rules) çağrılır --------------
    def set_rules(self, rules: list[dict]) -> None:
        self.rules = sorted((r for r in rules if r.get("enabled", True)),
                            key=lambda r: r.get("priority", 100))
        ids = {r["id"] for r in self.rules}
        self._runs = {k: v for k, v in self._runs.items() if k[0] in ids}
        for claims in self._claims.values():
            for rid in [r for r in claims if r not in ids]:
                del claims[rid]

    # --- Ana akış ------------------------------------------------------------------
    def on_telemetry(self, t: dict) -> list[tuple[str, dict]]:
        self.view.update(t)
        zone = t["zone"]
        values = self.view.values(zone)
        out: list[tuple[str, dict]] = []
        for rule in self.rules:
            if rule["zone"] not in ("*", zone):
                continue
            out.extend(self._step(rule, zone, values))
        return out

    def _step(self, rule: dict, zone: str, values: dict) -> list[tuple[str, dict]]:
        run = self._runs.setdefault((rule["id"], zone), RuleRun())
        now = self._clock()
        hysteresis = "release" in rule

        if run.phase == ACTIVE:
            if evaluate(rule["release"], values):
                run.phase = IDLE
                return self._emit(rule, zone, values, rule["onRelease"], rule["release"], releasing=True)
            return []

        if not evaluate(rule["when"], values):
            run.phase = IDLE
            return []
        if run.phase == IDLE:
            run.phase, run.since = PENDING, now
        if now - run.since < rule.get("forSec", 0):
            return []
        if run.last_fired is not None and now - run.last_fired < rule.get("cooldownSec", 30):
            return []
        run.last_fired = now
        if hysteresis:
            run.phase = ACTIVE
        return self._emit(rule, zone, values, rule["then"], rule["when"], releasing=False)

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
                msg = {
                    "schemaVersion": 1,
                    "commandId": str(uuid.uuid4()),
                    "actuatorId": aid,
                    "zone": zone,
                    "action": c["action"],
                    "ts": ts,
                    "source": {"ruleId": rule["id"], "reason": reason},
                }
                if "level" in c:
                    msg["level"] = c["level"]
                if "durationSec" in c:
                    msg["durationSec"] = c["durationSec"]
                msgs.append((topics.command(zone, aid), msg))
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

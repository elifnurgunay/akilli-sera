"""Seranın bellek içi temsili (Digital Twin)."""
import logging
import time
from dataclasses import dataclass, field

from sera_common import ACTUATOR_KINDS, NORMAL_RANGES, now_iso, topics

log = logging.getLogger("digital-twin.model")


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


@dataclass
class Actuator:
    actuator_id: str
    zone: str
    state: str = "OFF"          # ON | OFF | FAULT
    level: float = 0.0          # 0-100
    last_command_id: str | None = None
    off_at: float | None = None  # monotonic zaman; durationSec için
    mode: Mode = field(default_factory=lambda: MODES["AUTO"])

    def set_mode(self, name: str) -> None:
        self.mode = MODES[name]
        if name == "MANUAL":
            self.off_at = None  # kullanıcı devraldı: kuralın başlattığı süre sayacı iptal

    def apply(self, cmd: dict, now: float) -> bool:
        """Komutu uygular. Mod kabul etmezse False döner (komut reddedildi)."""
        if not self.mode.accepts(cmd):
            log.info("reddedildi: %s %s modunda, komut kaynağı %s", self.actuator_id,
                     self.mode.name, cmd["source"])
            return False
        action = cmd["action"]
        if self.state == "FAULT":
            return False  # TODO(twin): arızalı cihaz komut reddi + alarm
        if action == "ON":
            self.state, self.level = "ON", 100.0
        elif action == "OFF":
            self.state, self.level = "OFF", 0.0
        elif action == "SET":
            self.level = float(cmd.get("level", 0))
            self.state = "ON" if self.level > 0 else "OFF"
        self.last_command_id = cmd["commandId"]
        self.off_at = now + cmd["durationSec"] if cmd.get("durationSec") and self.state == "ON" else None
        return True

    def to_msg(self) -> dict:
        return {
            "schemaVersion": 1, "actuatorId": self.actuator_id, "zone": self.zone,
            "state": self.state, "level": self.level, "mode": self.mode.name,
            "lastCommandId": self.last_command_id, "ts": now_iso(),
        }


@dataclass
class Zone:
    name: str
    sensors: dict[str, dict[str, float]] = field(default_factory=dict)  # type -> sensorId -> value
    actuators: dict[str, Actuator] = field(default_factory=dict)

    def __post_init__(self):
        for kind in ACTUATOR_KINDS:
            aid = topics.actuator_id(self.name, kind, 1)
            self.actuators[aid] = Actuator(aid, self.name)

    def aggregates(self) -> dict:
        out = {}
        for type_, by_sensor in self.sensors.items():
            vals = list(by_sensor.values())
            if vals:
                out[type_] = {"avg": round(sum(vals) / len(vals), 2), "min": min(vals),
                              "max": max(vals), "count": len(vals)}
        return out

    def health(self) -> str:
        # TODO(twin): daha iyi sağlık modeli (eşik dışı süre, aktüatör FAULT, stale sensör)
        worst = "OK"
        for type_, agg in self.aggregates().items():
            lo, hi = NORMAL_RANGES[type_]
            span = hi - lo
            if agg["avg"] < lo - span * 0.5 or agg["avg"] > hi + span * 0.5:
                return "CRITICAL"
            if agg["avg"] < lo or agg["avg"] > hi:
                worst = "WARNING"
        if any(a.state == "FAULT" for a in self.actuators.values()):
            worst = "CRITICAL"
        return worst

    def to_msg(self) -> dict:
        return {
            "schemaVersion": 1, "zone": self.name, "ts": now_iso(),
            "sensors": self.aggregates(),
            "actuators": {aid: {"state": a.state, "level": a.level, "mode": a.mode.name}
                          for aid, a in self.actuators.items()},
            "health": self.health(),
        }


class Greenhouse:
    def __init__(self, zones: list[str], clock=time.monotonic) -> None:
        self.zones = {z: Zone(z) for z in zones}
        self._clock = clock

    def on_telemetry(self, t: dict) -> None:
        zone = self.zones.get(t["zone"])
        if zone is None:
            return
        zone.sensors.setdefault(t["type"], {})[t["sensorId"]] = float(t["value"])

    def _actuator(self, zone: str, actuator_id: str) -> Actuator | None:
        z = self.zones.get(zone)
        return z.actuators.get(actuator_id) if z else None

    def on_command(self, cmd: dict) -> list[tuple[str, dict]]:
        """Komutu uygular, yayınlanacak aktüatör durumlarını döndürür (reddedilirse boş)."""
        act = self._actuator(cmd["zone"], cmd["actuatorId"])
        if act is None:
            return []  # TODO(twin): bilinmeyen aktüatör -> alarm
        if not act.apply(cmd, self._clock()):
            return []
        return [(topics.actuator_state(act.zone, act.actuator_id), act.to_msg())]

    def on_mode(self, msg: dict) -> list[tuple[str, dict]]:
        """sera/mode/... mesajı: aktüatörün AUTO/MANUAL modunu değiştirir."""
        act = self._actuator(msg["zone"], msg["actuatorId"])
        if act is None:
            return []
        act.set_mode(msg["mode"])
        return [(topics.actuator_state(act.zone, act.actuator_id), act.to_msg())]

    def tick(self) -> list[tuple[str, dict]]:
        """Periyodik: süresi dolan aktüatörleri kapat."""
        now = self._clock()
        out = []
        for zone in self.zones.values():
            for act in zone.actuators.values():
                if act.off_at is not None and now >= act.off_at:
                    act.state, act.level, act.off_at = "OFF", 0.0, None
                    out.append((topics.actuator_state(act.zone, act.actuator_id), act.to_msg()))
        return out

    def snapshots(self) -> list[tuple[str, dict]]:
        return [(topics.twin_state(z.name), z.to_msg()) for z in self.zones.values()]

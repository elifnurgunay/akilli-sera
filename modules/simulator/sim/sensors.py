"""Sanal sensör modeli."""
import math
import random
from dataclasses import dataclass, field

from sera_common import NORMAL_RANGES, UNITS, now_iso, topics


@dataclass
class VirtualSensor:
    zone: str
    type: str
    index: int
    value: float = field(default=0.0)
    offset: float = 0.0  # senaryoların uyguladığı sapma
    _fan_ticks: int = field(default=0, init=False, repr=False)

    def __post_init__(self):
        lo, hi = NORMAL_RANGES[self.type]
        self.value = random.uniform(lo, hi)

    @property
    def sensor_id(self) -> str:
        return topics.sensor_id(self.zone, self.type, self.index)

    @property
    def topic(self) -> str:
        return topics.telemetry(self.zone, self.type, self.sensor_id)

    def _day_night_delta(self, tick: int) -> float:
        """24 adımlık döngüde gündüz/gece kaynaklı yumuşak değişim."""
        lo, hi = NORMAL_RANGES[self.type]
        span = hi - lo
        # tick=6 civarı tepe (gündüz ortası), tick=18 civarı dip (gece yarısı)
        phase = 2.0 * math.pi * ((tick - 6) % 24) / 24.0
        wave = math.sin(phase)

        if self.type == "temperature":
            return wave * min(span * 0.04, 1.2)
        if self.type == "humidity":
            # Sıcaklık artarken bağıl nem hafif düşer, gece hafif artar
            return -wave * min(span * 0.03, 1.5)
        return 0.0

    def _has_active_fan(self, zone_actuators: dict[str, dict] | None) -> bool:
        if not zone_actuators:
            return False
        for act_id, act_state in zone_actuators.items():
            if str(act_state.get("state", "")).upper() != "ON":
                continue
            name = str(act_state.get("actuatorId") or act_id).lower()
            if "fan" in name or "cool" in name or "ac" in name:
                return True
        return False

    def _fan_ramp_factor(self) -> float:
        """Fan açık kaldıkça etkiyi kademeli olarak 0.25 -> 1.0 bandına çıkarır."""
        return min(1.0, 0.25 + 0.15 * self._fan_ticks)

    def _actuator_delta(self, zone_actuators: dict[str, dict] | None) -> float:
        """Bölgedeki açık (state == 'ON') aktüatörlerin level etkisini hesaplar."""
        if not zone_actuators:
            return 0.0

        delta = 0.0
        ramp = self._fan_ramp_factor()
        for act_id, act_state in zone_actuators.items():
            if str(act_state.get("state", "")).upper() != "ON":
                continue

            raw_level = act_state.get("level", 100)
            try:
                factor = max(0.0, min(float(raw_level), 100.0)) / 100.0
            except (TypeError, ValueError):
                factor = 1.0

            name = str(act_state.get("actuatorId") or act_id).lower()

            if self.type == "temperature":
                if "fan" in name or "cool" in name or "ac" in name:
                    delta -= 0.45 * factor * ramp
                elif "heat" in name or "heater" in name:
                    delta += 0.45 * factor
            elif self.type == "humidity":
                if "valve" in name or "irr" in name or "humid" in name or "mist" in name:
                    delta += 0.60 * factor
                elif "fan" in name or "vent" in name:
                    delta -= 0.20 * factor * ramp

        return delta

    def step(self, tick: int = 0, zone_actuators: dict[str, dict] | None = None) -> None:
        if self._has_active_fan(zone_actuators):
            self._fan_ticks += 1
        else:
            self._fan_ticks = 0

        lo, hi = NORMAL_RANGES[self.type]
        noise = (hi - lo) * 0.01

        self.value += (
            random.uniform(-noise, noise)
            + self._day_night_delta(tick)
            + self._actuator_delta(zone_actuators)
        )
        self.value = min(max(self.value, lo), hi)

    def read(self) -> dict:
        return {
            "schemaVersion": 1,
            "sensorId": self.sensor_id,
            "zone": self.zone,
            "type": self.type,
            "value": round(self.value + self.offset, 2),
            "unit": UNITS[self.type],
            "ts": now_iso(),
            "quality": "ok",
        }


def build_fleet(zones: list[str], types: list[str], per_type: int) -> list[VirtualSensor]:
    return [VirtualSensor(z, t, i) for z in zones for t in types for i in range(1, per_type + 1)]

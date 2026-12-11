"""Sanal sensör modeli."""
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

    def __post_init__(self):
        lo, hi = NORMAL_RANGES[self.type]
        self.value = random.uniform(lo, hi)

    @property
    def sensor_id(self) -> str:
        return topics.sensor_id(self.zone, self.type, self.index)

    @property
    def topic(self) -> str:
        return topics.telemetry(self.zone, self.type, self.sensor_id)

    def step(self) -> None:
        # TODO(simulator): random walk + gün/gece döngüsü + aktüatör etkisi
        lo, hi = NORMAL_RANGES[self.type]
        noise = (hi - lo) * 0.01
        self.value += random.uniform(-noise, noise)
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

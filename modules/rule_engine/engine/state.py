"""Kural motorunun hafif zone durumu: sensör başına son değer -> tip ortalaması.

Filtreler (Pipes and Filters'ın "filtre" adımı):
- quality != "ok" olan okuma o sensörün değerini geçersiz kılar (ortalamaya girmez)
- max_age_sec'ten eski (bayat / kopmuş sensör) değerler ortalamaya girmez
"""
import time
from collections import defaultdict


class ZoneView:
    def __init__(self, clock=time.monotonic, max_age_sec: float = 30.0) -> None:
        self._clock = clock
        self.max_age_sec = max_age_sec
        # zone -> type -> sensorId -> (value, alındığı an)
        self._latest: dict[str, dict[str, dict[str, tuple[float, float]]]] = defaultdict(
            lambda: defaultdict(dict))

    def update(self, t: dict) -> None:
        by_sensor = self._latest[t["zone"]][t["type"]]
        if t.get("quality", "ok") != "ok":
            by_sensor.pop(t["sensorId"], None)
            return
        by_sensor[t["sensorId"]] = (float(t["value"]), self._clock())

    def values(self, zone: str) -> dict[str, float]:
        now = self._clock()
        out = {}
        for type_, by_sensor in self._latest[zone].items():
            fresh = [v for v, seen in by_sensor.values() if now - seen <= self.max_age_sec]
            if fresh:
                out[type_] = round(sum(fresh) / len(fresh), 2)
        return out

    def zones(self) -> list[str]:
        """Şimdiye kadar telemetri gelmiş zone'lar."""
        return sorted(self._latest)

    def stale_sensors(self, zone: str) -> list[str]:
        """max_age_sec boyunca veri göndermeyen sensörler (dashboard/alarm için kullanılabilir)."""
        now = self._clock()
        return sorted(sid for by_sensor in self._latest[zone].values()
                      for sid, (_, seen) in by_sensor.items() if now - seen > self.max_age_sec)

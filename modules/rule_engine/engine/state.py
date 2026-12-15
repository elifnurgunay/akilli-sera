"""Kural motorunun hafif zone durumu: sensör başına son değer -> tip ortalaması.

Filtreler (Pipes and Filters'ın "filtre" adımı):
- quality != "ok" olan okuma o sensörün değerini geçersiz kılar (ortalamaya girmez)
- max_age_sec'ten eski (bayat / kopmuş sensör) değerler ortalamaya girmez

Zaman penceresi: kurallar "son 60 sn ortalaması" isteyebilir. Bunun için her (zone, tip) için
zone ortalamasının saniyede BİR örneği saklanır (400 sensör saniyede yüzlerce mesaj gönderse de
bellek pencere uzunluğuyla sınırlı kalır: en fazla MAX_WINDOW_SEC örnek).
"""
import time
from collections import defaultdict, deque

MAX_WINDOW_SEC = 3600   # rule.schema.json'daki window.sec üst sınırı ile aynı

AGGREGATES = {
    "avg": lambda xs: sum(xs) / len(xs),
    "min": min,
    "max": max,
}


class ZoneView:
    def __init__(self, clock=time.monotonic, max_age_sec: float = 30.0) -> None:
        self._clock = clock
        self.max_age_sec = max_age_sec
        # zone -> type -> sensorId -> (value, alındığı an)
        self._latest: dict[str, dict[str, dict[str, tuple[float, float]]]] = defaultdict(
            lambda: defaultdict(dict))
        # (zone, type) -> [(saniye, o saniyedeki zone ortalaması), ...]  eskiden yeniye
        self._history: dict[tuple[str, str], deque[tuple[int, float]]] = defaultdict(deque)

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

    # --- Zaman penceresi -------------------------------------------------------------
    def record(self, zone: str, type_: str) -> None:
        """Bu (zone, tip) için güncel ortalamayı geçmişe yazar; aynı saniyede gelen yeni
        okumalar o saniyenin örneğini günceller (saniyede tek örnek)."""
        avg = self.values(zone).get(type_)
        if avg is None:
            return
        sec = int(self._clock())
        hist = self._history[(zone, type_)]
        if hist and hist[-1][0] == sec:
            hist[-1] = (sec, avg)
        else:
            hist.append((sec, avg))
        while hist and hist[0][0] < sec - MAX_WINDOW_SEC:
            hist.popleft()

    def window(self, zone: str, type_: str, sec: int, agg: str = "avg") -> float | None:
        """Son `sec` saniyedeki değerlerin ortalaması / en küçüğü / en büyüğü.
        None döner (koşul sağlanmamış sayılır) eğer:
        - pencere henüz dolmadıysa (en eski örnek `sec` saniyeden yeni): yarım pencereyle karar verilmez
        - sensörler sustuysa (son örnek max_age_sec'ten eski): eski veriyle karar verilmez"""
        hist = self._history.get((zone, type_))
        if not hist:
            return None
        now = int(self._clock())
        if hist[0][0] > now - sec or hist[-1][0] < now - self.max_age_sec:
            return None
        vals = [v for s, v in hist if s > now - sec]
        if not vals:
            return None
        return round(AGGREGATES[agg](vals), 2)

    def zones(self) -> list[str]:
        """Şimdiye kadar telemetri gelmiş zone'lar."""
        return sorted(self._latest)

    def stale_sensors(self, zone: str) -> list[str]:
        """max_age_sec boyunca veri göndermeyen sensörler (dashboard/alarm için kullanılabilir)."""
        now = self._clock()
        return sorted(sid for by_sensor in self._latest[zone].values()
                      for sid, (_, seen) in by_sensor.items() if now - seen > self.max_age_sec)

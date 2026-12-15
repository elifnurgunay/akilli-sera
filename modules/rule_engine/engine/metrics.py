"""Gecikme ölçümü: kural motoru ne kadar hızlı karar veriyor? (hedef < 50 ms)

İki ayrı ölçüm tutulur:
- işlem süresi (proc): telemetri motora girdi -> komut/alarm üretildi. Sadece motorun kendi hızı.
- uçtan uca (e2e): telemetrinin `ts` alanı (sensörün ölçtüğü an) -> komutun `ts` alanı.
  MQTT yolculuğu da dahildir; iki saat aynı makinede olduğu için anlamlıdır.
"""
from sera_common.timeutil import parse_iso


def latency_ms(src_ts: str, dst_ts: str) -> float:
    """İki ISO-8601 zaman damgası arasındaki fark (milisaniye)."""
    return (parse_iso(dst_ts) - parse_iso(src_ts)).total_seconds() * 1000


class LatencyStats:
    """Basit, bellek dostu istatistik: sayı, son, ortalama, en büyük, hedefi aşan sayısı."""

    def __init__(self, target_ms: float = 50.0) -> None:
        self.target_ms = target_ms
        self.count = 0
        self.total = 0.0
        self.max = 0.0
        self.last = 0.0
        self.over_target = 0

    def record(self, ms: float) -> None:
        self.count += 1
        self.total += ms
        self.last = ms
        self.max = max(self.max, ms)
        if ms > self.target_ms:
            self.over_target += 1

    @property
    def avg(self) -> float:
        return self.total / self.count if self.count else 0.0

    def summary(self) -> str:
        return (f"n={self.count} son={self.last:.1f}ms ort={self.avg:.1f}ms "
                f"max={self.max:.1f}ms >{self.target_ms:.0f}ms={self.over_target}")

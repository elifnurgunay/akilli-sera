"""Sanal sensör modeli.

Her sensörün bir çalışma noktası (base) ve ondan sapması (drift) vardır:

    drift' = (offset - drift) / TAU  +  açık cihazların etkisi

- offset: senaryonun iklimi götürmek istediği yer (ör. kuraklıkta nem -20). Senaryo yazar.
- TAU:    ortamın yavaşlığı. Değerler tek adımda sıçramaz, birkaç on saniyede kayar.
- cihaz:  vana nemi yükseltir, fan soğutup havalandırır, lamba az ısıtır, dozaj pH'ı 6,0'a çeker.
          Cihaz kapanınca etki de yavaş yavaş kaybolur.

Üstüne küçük bir gürültü ve yavaş bir gün/gece dalgası eklenir.
"""
import math
import os
import random
from dataclasses import dataclass, field

from sera_common import UNITS, now_iso, ranges_of, topics

TAU = {"temperature": 45.0, "humidity": 45.0, "co2": 60.0, "ph": 240.0}      # saniye
LIMITS = {"temperature": (5.0, 45.0), "humidity": (5.0, 95.0), "co2": (250.0, 3000.0), "ph": (4.0, 9.0)}
# Sensörler arası fark, hedef aralığının oranı olarak (gaz havada eşit dağılır, o yüzden küçük)
SPREAD = {"temperature": 0.3, "humidity": 0.3, "co2": 0.05, "ph": 0.3}
DAY_AMPLITUDE = {"temperature": 0.5, "humidity": -1.0}      # gündüz: sıcaklık artar, nem azalır
DAY_SEC = float(os.getenv("SIM_DAY_SEC", "600"))            # bir "gün" kaç adım (sn) sürsün

# Cihaz tam güçte (%100) çalışırken saniyedeki etki
VALVE_HUMIDITY, VALVE_COOLING = 0.78, 0.09
FAN_COOLING, FAN_DRYING, FAN_VENTILATION, OUTSIDE_CO2 = 0.32, 0.30, 0.04, 420.0
LAMP_HEATING = 0.11          # yüksek basınçlı sodyum lamba: ışıkla birlikte ısı da verir
DOSER_PH = 0.08


def _level(zone_actuators: dict[str, dict] | None, kind: str) -> float:
    """Bölgedeki bu türden AÇIK cihazların gücü (0.0-1.0). Kapalı ve arızalı cihaz 0 sayılır."""
    best = 0.0
    for act_id, state in (zone_actuators or {}).items():
        if state.get("state") == "ON" and f"-{kind}-" in act_id:
            best = max(best, min(float(state.get("level", 100)), 100.0) / 100.0)
    return best


@dataclass
class VirtualSensor:
    zone: str
    type: str
    index: int
    base: float | None = None       # normal koşuldaki değer; verilmezse aralığın ortasına yakın seçilir
    offset: float = 0.0             # senaryonun hedef sapması
    drift: float = field(default=0.0, init=False)      # o anki gerçek sapma (yavaş değişir)
    _noise: float = field(default=0.0, init=False, repr=False)
    _wave: float = field(default=0.0, init=False, repr=False)

    def __post_init__(self):
        lo, hi = self.target
        if self.base is None:
            self.base = (lo + hi) / 2 + random.uniform(-1, 1) * SPREAD[self.type] * (hi - lo)

    @property
    def target(self) -> tuple[float, float]:
        """Bölgedeki ürünün bu sensör için hedef aralığı."""
        return ranges_of(self.zone)[self.type]

    @property
    def sensor_id(self) -> str:
        return topics.sensor_id(self.zone, self.type, self.index)

    @property
    def topic(self) -> str:
        return topics.telemetry(self.zone, self.type, self.sensor_id)

    @property
    def value(self) -> float:
        lo, hi = LIMITS[self.type]
        return min(max(self.base + self.drift + self._wave + self._noise, lo), hi)

    def _actuator_rate(self, zone_actuators: dict[str, dict] | None) -> float:
        """Açık cihazların bu sensöre saniyedeki etkisi."""
        fan = _level(zone_actuators, "fan")
        valve = _level(zone_actuators, "valve")
        if self.type == "humidity":
            return VALVE_HUMIDITY * valve - FAN_DRYING * fan
        if self.type == "temperature":
            return LAMP_HEATING * _level(zone_actuators, "lamp") - VALVE_COOLING * valve - FAN_COOLING * fan
        if self.type == "co2":           # havalandırma: dışarıdaki CO2'ye yaklaştırır
            return -FAN_VENTILATION * fan * (self.base + self.drift - OUTSIDE_CO2)
        # pH: dozaj, sapma ne yöndeyse tersine çeker; hedefi aşmaz
        return -math.copysign(min(DOSER_PH, abs(self.drift)), self.drift) * _level(zone_actuators, "doser")

    def step(self, tick: int = 0, zone_actuators: dict[str, dict] | None = None) -> None:
        lo, hi = self.target
        self.drift += (self.offset - self.drift) / TAU[self.type] + self._actuator_rate(zone_actuators)
        self._noise = 0.8 * self._noise + random.gauss(0, (hi - lo) * 0.004)
        self._wave = DAY_AMPLITUDE.get(self.type, 0.0) * math.sin(2 * math.pi * tick / DAY_SEC)

    def read(self) -> dict:
        return {
            "schemaVersion": 1,
            "sensorId": self.sensor_id,
            "zone": self.zone,
            "type": self.type,
            "value": round(self.value, 2),
            "unit": UNITS[self.type],
            "ts": now_iso(),
            "quality": "ok",
        }


def build_fleet(zones: list[str], types: list[str], per_type: int) -> list[VirtualSensor]:
    """Bölge x tür x adet kadar sensör. Her grubun ortalaması aralığın ortasına çekilir, böylece
    senaryolar her çalıştırmada aynı eşikleri aynı sürede geçer (rastgele sensörler ortalamayı kaydırmaz)."""
    fleet = []
    for z in zones:
        for t in types:
            group = [VirtualSensor(z, t, i) for i in range(1, per_type + 1)]
            shift = sum(ranges_of(z)[t]) / 2 - sum(s.base for s in group) / per_type
            for s in group:
                s.base += shift
            fleet += group
    return fleet

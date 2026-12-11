"""Senaryolar: sensör filosuna zamanla artan sapmalar uygular.

Her senaryo `apply(fleet, tick)` fonksiyonudur. tick = kaçıncı adım.
"""
from collections.abc import Callable

from .sensors import VirtualSensor

Scenario = Callable[[list[VirtualSensor], int], None]


def normal(fleet: list[VirtualSensor], tick: int) -> None:
    pass


def drought(fleet: list[VirtualSensor], tick: int, zone: str = "zone-A") -> None:
    """Nem düşer, sıcaklık artar → 'nem < 40 VE sıcaklık > 30' kuralını tetiklemeli."""
    ramp = min(tick / 30, 1.0)  # ~30 adımda tam etki
    for s in fleet:
        if s.zone != zone:
            continue
        if s.type == "humidity":
            s.offset = -30 * ramp
        elif s.type == "temperature":
            s.offset = +8 * ramp


def heatwave(fleet: list[VirtualSensor], tick: int) -> None:
    """Tüm zone'larda sıcaklık ~+10°C, CO2 hafif artar → fan kuralı (histerezis) tetiklenmeli.
    TODO(simulator): fan açılınca sıcaklığın düşmesi (aktüatör geri beslemesi)."""
    ramp = min(tick / 40, 1.0)
    for s in fleet:
        if s.type == "temperature":
            s.offset = +10 * ramp
        elif s.type == "co2":
            s.offset = +150 * ramp


def ph_drift(fleet: list[VirtualSensor], tick: int, zone: str = "zone-B") -> None:
    """Bir zone'da pH yavaşça ~7.5'e kayar → dozaj pompası kuralı tetiklenmeli."""
    ramp = min(tick / 60, 1.0)
    for s in fleet:
        if s.zone == zone and s.type == "ph":
            s.offset = +1.5 * ramp


SCENARIOS: dict[str, Scenario] = {
    "normal": normal,
    "drought": drought,
    "heatwave": heatwave,
    "ph_drift": ph_drift,
}

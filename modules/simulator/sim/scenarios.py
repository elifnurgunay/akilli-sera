"""Senaryolar: sensör filosuna zamanla artan sapmalar uygular.

Her senaryo `apply(fleet, tick)` fonksiyonudur. tick = kaçıncı adım.
"""
from collections.abc import Callable

from .sensors import VirtualSensor

Scenario = Callable[[list[VirtualSensor], int], None]
ActuatorMap = dict[str, dict[str, dict]]


def _is_actuator_active(
    zone_actuators: ActuatorMap | None,
    zone: str,
    keywords: tuple[str, ...],
) -> float:
    """Belirtilen bölgede anahtar kelimelere uyan açık aktüatörlerin 0.0-1.0 arası etkisini döndürür."""
    if not zone_actuators:
        return 0.0

    actuators = zone_actuators.get(zone, {})
    if not actuators:
        return 0.0

    strength = 0.0
    for act_id, act_state in actuators.items():
        if not isinstance(act_state, dict):
            continue
        if str(act_state.get("state", "")).upper() != "ON":
            continue

        name = str(act_state.get("actuatorId") or act_id).lower()
        if any(kw in name for kw in keywords):
            raw_level = act_state.get("level", 100)
            try:
                level_factor = max(0.0, min(float(raw_level), 100.0)) / 100.0
            except (TypeError, ValueError):
                level_factor = 1.0
            strength = max(strength, level_factor)

    return strength


def normal(
    fleet: list[VirtualSensor],
    tick: int,
    zone_actuators: ActuatorMap | None = None,
) -> None:
    for s in fleet:
        s.offset = 0.0


def drought(
    fleet: list[VirtualSensor],
    tick: int,
    zone: str = "zone-A",
    zone_actuators: ActuatorMap | None = None,
) -> None:
    """Nem düşer, sıcaklık artar → 'nem < 40 VE sıcaklık > 30' kuralını tetiklemeli."""
    ramp = min(tick / 30, 1.0)  # ~30 adımda tam etki
    cooling_factor = _is_actuator_active(
        zone_actuators, zone, ("valve", "irr", "humid", "mist")
    )
    # Aktüatör açıksa sapmayı en fazla %60 sönümle
    damping = 1.0 - (0.60 * cooling_factor)

    for s in fleet:
        if s.zone != zone:
            continue
        if s.type == "humidity":
            s.offset = -30 * ramp * damping
        elif s.type == "temperature":
            s.offset = +8 * ramp * damping


def heatwave(
    fleet: list[VirtualSensor],
    tick: int,
    zone_actuators: ActuatorMap | None = None,
) -> None:
    """Tüm zone'larda sıcaklık ~+10°C, CO2 hafif artar → fan kuralı (histerezis) tetiklenmeli."""
    ramp = min(tick / 40, 1.0)

    for s in fleet:
        fan_factor = _is_actuator_active(
            zone_actuators, s.zone, ("fan", "cool", "ac", "vent")
        )
        # Fan açıldığında sıcaklık sapmasını kademeli aşağı çek
        temp_damping = 1.0 - (0.65 * fan_factor)

        if s.type == "temperature":
            s.offset = +10 * ramp * temp_damping
        elif s.type == "co2":
            s.offset = +150 * ramp


def ph_drift(
    fleet: list[VirtualSensor],
    tick: int,
    zone: str = "zone-B",
    zone_actuators: ActuatorMap | None = None,
) -> None:
    """Bir zone'da pH yavaşça ~7.5'e kayar → dozaj pompası kuralı tetiklenmeli."""
    ramp = min(tick / 60, 1.0)
    dose_factor = _is_actuator_active(
        zone_actuators, zone, ("pump", "dose", "ph", "acid", "base")
    )
    damping = 1.0 - (0.60 * dose_factor)

    for s in fleet:
        if s.zone == zone and s.type == "ph":
            s.offset = +1.5 * ramp * damping


SCENARIOS: dict[str, Scenario] = {
    "normal": normal,
    "drought": drought,
    "heatwave": heatwave,
    "ph_drift": ph_drift,
}
import json
import random
import sys

import pytest

from sera_common import SENSOR_TYPES, ZONES, is_valid, ranges_of
from sim import main as sim_main
from sim.scenarios import SCENARIOS, drought
from sim.sensors import VirtualSensor, build_fleet


def _on(zone, kind, state="ON", level=100):
    aid = f"{zone}-{kind}-01"
    return {aid: {"actuatorId": aid, "state": state, "level": level}}


def _avg(fleet, zone, type_):
    vals = [s.value for s in fleet if s.zone == zone and s.type == type_]
    return sum(vals) / len(vals)


def _play(scenario, ticks, actuators=None, fleet=None, start=0):
    """Senaryoyu ticks adım çalıştırır; actuators: {zone: {id: durum}}."""
    random.seed(1)
    fleet = fleet or build_fleet(ZONES, SENSOR_TYPES, 5)
    for t in range(start, start + ticks):
        SCENARIOS[scenario](fleet, t)
        for s in fleet:
            s.step(t, (actuators or {}).get(s.zone, {}))
    return fleet


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_every_scenario_produces_valid_telemetry(scenario):
    fleet = _play(scenario, 200)
    assert len(fleet) == 4 * 4 * 5
    assert all(is_valid("telemetry", s.read()) for s in fleet)


def test_normal_stays_in_target_range():
    fleet = _play("normal", 600)
    for s in fleet:
        lo, hi = ranges_of(s.zone)[s.type]
        assert lo <= s.value <= hi, s.sensor_id


# --- Senaryolar kural eşiklerini gerçekten geçiyor mu? --------------------------------

@pytest.mark.parametrize("scenario,zone,type_,check", [
    ("drought", "zone-A", "humidity", lambda v: v < 60),
    ("humid", "zone-B", "humidity", lambda v: v > 70),
    ("heatwave", "zone-B", "temperature", lambda v: v > 24),
    ("heat_extreme", "zone-C", "temperature", lambda v: v > 27),
    ("cold", "zone-D", "temperature", lambda v: v < 15),
    ("ph_drift", "zone-B", "ph", lambda v: v > 6.0),
    ("ph_low", "zone-B", "ph", lambda v: v < 5.6),
    ("co2_high", "zone-C", "co2", lambda v: v > 900),
])
def test_scenario_crosses_rule_threshold_within_two_minutes(scenario, zone, type_, check):
    assert check(_avg(_play(scenario, 120), zone, type_))


def test_drought_only_touches_its_zone():
    fleet = build_fleet(ZONES, SENSOR_TYPES, 1)
    drought(fleet, 0)
    assert {s.zone for s in fleet if s.offset} == {"zone-A"}


def test_demo_triggers_one_rule_per_zone():
    fleet = _play("demo", 130)
    assert _avg(fleet, "zone-A", "humidity") < 60
    assert _avg(fleet, "zone-B", "ph") > 6.0
    assert _avg(fleet, "zone-C", "co2") > 900
    assert _avg(fleet, "zone-D", "temperature") > 24


# --- Cihaz geri beslemesi ---------------------------------------------------------------

@pytest.mark.parametrize("scenario,zone,kind,type_,ticks,direction,at_least", [
    ("drought", "zone-A", "valve", "humidity", 60, +1, 15),
    ("heatwave", "zone-B", "fan", "temperature", 60, -1, 5),
    ("co2_high", "zone-C", "fan", "co2", 60, -1, 300),
    ("ph_drift", "zone-B", "doser", "ph", 10, -1, 0.4),
    ("cold", "zone-D", "lamp", "temperature", 60, +1, 3),
])
def test_actuator_moves_the_right_sensor(scenario, zone, kind, type_, ticks, direction, at_least):
    fleet = _play(scenario, 180)
    before = _avg(fleet, zone, type_)
    _play(scenario, ticks, {zone: _on(zone, kind)}, fleet, start=180)
    assert (_avg(fleet, zone, type_) - before) * direction > at_least


def test_change_is_gradual_and_fades_after_device_stops():
    fleet = _play("drought", 180)
    values = [_avg(fleet, "zone-A", "humidity")]
    for i, acts in enumerate([{"zone-A": _on("zone-A", "valve")}] * 60 + [{}] * 120):
        _play("drought", 1, acts, fleet, start=180 + i)
        values.append(_avg(fleet, "zone-A", "humidity"))
    assert max(abs(b - a) for a, b in zip(values, values[1:], strict=False)) < 2     # sıçrama yok
    assert values[60] > values[0] + 15 and values[-1] < values[60] - 15              # çıktı, geri indi


def test_level_scales_effect():
    def cooled(level):
        fleet = _play("heatwave", 180)
        _play("heatwave", 30, {"zone-A": _on("zone-A", "fan", level=level)}, fleet, start=180)
        return _avg(fleet, "zone-A", "temperature")
    assert cooled(100) < cooled(50) < cooled(0)


def test_off_or_faulty_device_has_no_effect():
    free = _avg(_play("drought", 200), "zone-A", "humidity")
    for state in ("OFF", "FAULT"):
        fleet = _play("drought", 200, {"zone-A": _on("zone-A", "valve", state=state)})
        assert _avg(fleet, "zone-A", "humidity") == pytest.approx(free)


def test_doser_does_not_overshoot_target():
    s = VirtualSensor("zone-B", "ph", 1, base=6.0)
    s.drift = 0.3
    for t in range(30):
        s.step(t, _on("zone-B", "doser"))
    assert 5.9 < s.value < 6.1


def test_dry_run_prints_valid_telemetry(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["sim", "--dry-run", "--sensors-per-type", "1", "--ticks", "2"])
    sim_main.main()
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 2 * 4 * 4 and all(is_valid("telemetry", json.loads(x)) for x in lines)

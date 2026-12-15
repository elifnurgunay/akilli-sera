from sera_common import SENSOR_TYPES, ZONES, is_valid
from sim.scenarios import drought
from sim.sensors import VirtualSensor, build_fleet


def test_every_reading_matches_contract():
    fleet = build_fleet(ZONES, SENSOR_TYPES, 2)
    assert len(fleet) == 4 * 4 * 2
    for s in fleet:
        s.step()
        assert is_valid("telemetry", s.read()), s.read()


def test_drought_lowers_humidity_in_zone_a():
    fleet = build_fleet(["zone-A"], ["humidity", "temperature"], 3)
    drought(fleet, tick=100)
    hum = [s.read()["value"] for s in fleet if s.type == "humidity"]
    tmp = [s.read()["value"] for s in fleet if s.type == "temperature"]
    assert max(hum) < 50
    assert min(tmp) > 26


def test_every_scenario_runs_without_error():
    from sim.scenarios import SCENARIOS
    for name, scenario in SCENARIOS.items():
        fleet = build_fleet(ZONES, SENSOR_TYPES, 1)
        for tick in (0, 10, 100):
            scenario(fleet, tick)
        for s in fleet:
            assert is_valid("telemetry", s.read()), name


def _run(actuators, ticks=10, seed=1):
    import random

    random.seed(seed)
    s = VirtualSensor("zone-A", "humidity", 1)
    s.value = 60.0
    for t in range(ticks):
        s.step(tick=t, zone_actuators=actuators)
    return s.value


def test_valve_on_raises_humidity():
    valve_on = {"zone-A-valve-01": {"actuatorId": "zone-A-valve-01", "state": "ON", "level": 100}}
    assert _run(valve_on) > _run({}) + 3


def test_faulty_or_off_valve_has_no_effect():
    for state in ("OFF", "FAULT"):
        valve = {"zone-A-valve-01": {"actuatorId": "zone-A-valve-01", "state": state, "level": 0}}
        assert _run(valve) == _run({})


def test_actuators_damp_scenarios():
    from sim.scenarios import heatwave, ph_drift

    def offsets(scn, zone, kind, typ):
        fleet = build_fleet([zone], [typ], 1)
        acts = {zone: {f"{zone}-{kind}-01": {"actuatorId": f"{zone}-{kind}-01", "state": "ON", "level": 100}}}
        scn(fleet, 100, zone_actuators={})
        free = fleet[0].offset
        scn(fleet, 100, zone_actuators=acts)
        return free, fleet[0].offset

    for scn, zone, kind, typ in [
        (drought, "zone-A", "valve", "humidity"),
        (heatwave, "zone-A", "fan", "temperature"),
        (ph_drift, "zone-B", "doser", "ph"),
    ]:
        free, damped = offsets(scn, zone, kind, typ)
        assert abs(damped) < abs(free) * 0.5, (scn.__name__, free, damped)


def test_fan_cools_and_day_night_changes_temperature():
    s = VirtualSensor("zone-A", "temperature", 1)
    s.value = 23.0
    fan = {"zone-A-fan-01": {"actuatorId": "zone-A-fan-01", "state": "ON", "level": 100}}
    assert s._actuator_delta(fan) < 0
    assert s._day_night_delta(6) != s._day_night_delta(18)


def test_dry_run_prints_valid_telemetry(capsys, monkeypatch):
    import json
    import sys

    from sera_common import is_valid
    from sim import main as sim_main
    monkeypatch.setattr(sys, "argv", ["sim", "--dry-run", "--sensors-per-type", "1", "--ticks", "2"])
    sim_main.main()
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 2 * 4 * 4 and all(is_valid("telemetry", json.loads(x)) for x in lines)



def _run(actuators, ticks=10, seed=1):
    import random

    from sim.sensors import VirtualSensor
    random.seed(seed)
    s = VirtualSensor("zone-A", "humidity", 1)
    s.value = 60.0
    for t in range(ticks):
        s.step(tick=t, zone_actuators=actuators)
    return s.value


def test_valve_on_raises_humidity():
    valve_on = {"zone-A-valve-01": {"actuatorId": "zone-A-valve-01", "state": "ON", "level": 100}}
    assert _run(valve_on) > _run({}) + 3


def test_faulty_or_off_valve_has_no_effect():
    for state in ("OFF", "FAULT"):
        valve = {"zone-A-valve-01": {"actuatorId": "zone-A-valve-01", "state": state, "level": 0}}
        assert _run(valve) == _run({})


def test_actuators_damp_scenarios():
    from sim.scenarios import heatwave, ph_drift
    from sim.sensors import build_fleet

    def offsets(scn, zone, kind, typ):
        fleet = build_fleet([zone], [typ], 1)
        acts = {zone: {f"{zone}-{kind}-01": {"actuatorId": f"{zone}-{kind}-01", "state": "ON", "level": 100}}}
        scn(fleet, 100, zone_actuators={})
        free = fleet[0].offset
        scn(fleet, 100, zone_actuators=acts)
        return free, fleet[0].offset

    for scn, zone, kind, typ in [(drought, "zone-A", "valve", "humidity"),
                                 (heatwave, "zone-A", "fan", "temperature"),
                                 (ph_drift, "zone-B", "doser", "ph")]:
        free, damped = offsets(scn, zone, kind, typ)
        assert abs(damped) < abs(free) * 0.5, (scn.__name__, free, damped)


def test_fan_cools_and_day_night_changes_temperature():
    from sim.sensors import VirtualSensor
    s = VirtualSensor("zone-A", "temperature", 1)
    s.value = 23.0
    fan = {"zone-A-fan-01": {"actuatorId": "zone-A-fan-01", "state": "ON", "level": 100}}
    assert s._actuator_delta(fan) < 0
    assert s._day_night_delta(6) != s._day_night_delta(18)


def test_dry_run_prints_valid_telemetry(capsys, monkeypatch):
    import json
    import sys

    from sera_common import is_valid
    from sim import main as sim_main
    monkeypatch.setattr(sys, "argv", ["sim", "--dry-run", "--sensors-per-type", "1", "--ticks", "2"])
    sim_main.main()
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 2 * 4 * 4 and all(is_valid("telemetry", json.loads(x)) for x in lines)

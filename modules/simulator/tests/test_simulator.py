from sera_common import SENSOR_TYPES, ZONES, is_valid
from sim.scenarios import drought
from sim.sensors import build_fleet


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

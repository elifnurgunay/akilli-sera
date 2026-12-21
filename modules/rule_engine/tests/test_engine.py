from pathlib import Path

from engine.core import RuleEngine
from engine.evaluator import evaluate
from engine.rules import load_rules
from sera_common import is_valid, iter_jsonl, topics

RULES = load_rules(Path(__file__).resolve().parent.parent / "rules")


def tele(zone, type_, value, idx=1):
    units = {"humidity": "%", "temperature": "C", "co2": "ppm", "ph": "pH"}
    return {"schemaVersion": 1, "sensorId": f"{zone}-{type_}-{idx:03d}", "zone": zone,
            "type": type_, "value": value, "unit": units[type_], "ts": "2026-12-08T12:00:00.000Z"}


def test_evaluator_all_any_not():
    v = {"humidity": 35, "temperature": 31}
    assert evaluate({"all": [{"sensor": "humidity", "op": "<", "value": 40},
                             {"sensor": "temperature", "op": ">", "value": 30}]}, v)
    assert not evaluate({"not": {"sensor": "humidity", "op": "<", "value": 40}}, v)
    assert evaluate({"any": [{"sensor": "ph", "op": "<", "value": 5},
                             {"sensor": "humidity", "op": "<", "value": 40}]}, v)
    assert not evaluate({"sensor": "co2", "op": ">", "value": 1}, v)  # eksik veri -> False


def test_drought_opens_valve_once_with_cooldown():
    clock = [0.0]
    eng = RuleEngine(RULES, clock=lambda: clock[0])
    eng.on_telemetry(tele("zone-A", "temperature", 24))
    out = eng.on_telemetry(tele("zone-A", "humidity", 35))
    cmds = [m for t, m in out if t.startswith("sera/command/")]
    assert [c["actuatorId"] for c in cmds] == ["zone-A-valve-01"]
    assert all(is_valid(topics.kind_of(t), m) for t, m in out)
    # cooldown içinde tekrar tetiklenmez
    assert eng.on_telemetry(tele("zone-A", "humidity", 34)) == []
    clock[0] = 61
    assert eng.on_telemetry(tele("zone-A", "humidity", 34))


def test_other_zone_unaffected():
    eng = RuleEngine(RULES)
    assert eng.on_telemetry(tele("zone-B", "humidity", 55)) == []       # marul için normal
    out = eng.on_telemetry(tele("zone-A", "humidity", 55))                # aynı değer domates için düşük
    assert {m["zone"] for _, m in out} == {"zone-A"}


def test_sample_drought_stream_triggers_valve():
    eng = RuleEngine(RULES)
    topics_out = [t for msg in iter_jsonl("telemetry_stream_drought") for t, _ in eng.on_telemetry(msg)]
    assert "sera/command/zone-A/zone-A-valve-01" in topics_out


# --- Histerezis, forSec, hakem, bayat veri, hot reload -----------------------------

FAN = "sera/command/zone-A/zone-A-fan-01"


def fan_rule(rid="heat", prio=20, on=32, off=29, for_sec=10, level=80):
    return {"id": rid, "enabled": True, "zone": "*", "priority": prio, "cooldownSec": 0,
            "forSec": for_sec,
            "when": {"sensor": "temperature", "op": ">", "value": on},
            "release": {"sensor": "temperature", "op": "<", "value": off},
            "then": [{"command": {"actuator": "fan", "action": "SET", "level": level}}],
            "onRelease": [{"command": {"actuator": "fan", "action": "OFF"}}]}


def fan_cmds(out):
    return [m["action"] for t, m in out if t == FAN]


def test_for_sec_waits_and_resets_when_condition_breaks():
    clock = [0.0]
    eng = RuleEngine([fan_rule()], clock=lambda: clock[0])
    assert eng.on_telemetry(tele("zone-A", "temperature", 33)) == []   # bekliyor
    clock[0] = 5
    assert eng.on_telemetry(tele("zone-A", "temperature", 31)) == []   # koşul bozuldu -> sıfırla
    clock[0] = 6
    eng.on_telemetry(tele("zone-A", "temperature", 33))
    clock[0] = 15
    assert eng.on_telemetry(tele("zone-A", "temperature", 33)) == []   # 9 sn, henüz değil
    clock[0] = 16
    assert fan_cmds(eng.on_telemetry(tele("zone-A", "temperature", 33))) == ["SET"]


def test_hysteresis_no_flapping_and_release_turns_fan_off():
    clock = [0.0]
    eng = RuleEngine([fan_rule(for_sec=0)], clock=lambda: clock[0])
    assert fan_cmds(eng.on_telemetry(tele("zone-A", "temperature", 33))) == ["SET"]
    # 32 civarında gidip gelirken yeni komut yok (titreşim yok)
    for v in (31.9, 32.1, 30.0, 32.5, 29.5):
        clock[0] += 1
        assert eng.on_telemetry(tele("zone-A", "temperature", v)) == []
    out = eng.on_telemetry(tele("zone-A", "temperature", 28.9))
    assert fan_cmds(out) == ["OFF"]
    assert all(is_valid(topics.kind_of(t), m) for t, m in out)


def test_higher_priority_rule_owns_actuator():
    clock = [0.0]
    safety = fan_rule("co2-like", prio=5, on=40, off=35, for_sec=0, level=100)
    heat = fan_rule("heat", prio=20, on=32, off=29, for_sec=0, level=80)
    eng = RuleEngine([heat, safety], clock=lambda: clock[0])
    assert fan_cmds(eng.on_telemetry(tele("zone-A", "temperature", 41))) == ["SET"]  # sadece güvenlik
    assert eng.suppressed == 1                                                       # heat bastırıldı
    # güvenlik bırakıldı ama heat hâlâ aktif -> fan kapanmaz, heat'in istediği güce iner
    out = eng.on_telemetry(tele("zone-A", "temperature", 34))
    assert fan_cmds(out) == ["SET"] and out[0][1]["level"] == 80 and is_valid("command", out[0][1])
    # heat de bırakılınca kapanır
    assert fan_cmds(eng.on_telemetry(tele("zone-A", "temperature", 28))) == ["OFF"]


def test_stale_and_faulty_sensors_are_ignored():
    clock = [0.0]
    eng = RuleEngine([], clock=lambda: clock[0], max_age_sec=30)
    eng.on_telemetry(tele("zone-A", "temperature", 20, idx=1))
    clock[0] = 25
    eng.on_telemetry(tele("zone-A", "temperature", 30, idx=2))
    assert eng.view.values("zone-A")["temperature"] == 25
    clock[0] = 40                                     # sensör 1 artık bayat
    assert eng.view.values("zone-A")["temperature"] == 30
    assert eng.view.stale_sensors("zone-A") == ["zone-A-temperature-001"]
    bad = tele("zone-A", "temperature", 99, idx=2) | {"quality": "fault"}
    eng.on_telemetry(bad)
    assert "temperature" not in eng.view.values("zone-A")


def test_set_rules_hot_reload_and_disabled_rules():
    eng = RuleEngine([fan_rule(for_sec=0)])
    eng.set_rules([fan_rule(for_sec=0) | {"enabled": False}])
    assert eng.on_telemetry(tele("zone-A", "temperature", 40)) == []


def test_default_rules_have_hysteresis_for_fans():
    fans = [r for r in RULES if r["then"][0]["command"]["actuator"] == "fan"]
    assert fans and all("release" in r for r in fans)

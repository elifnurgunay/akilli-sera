from ingestor.mapping import insert_sql, to_row
from sera_common import load_sample, topics


def test_telemetry_row():
    t = load_sample("telemetry")
    table, row = to_row(topics.telemetry(t["zone"], t["type"], t["sensorId"]), t)
    assert table == "telemetry"
    assert row["sensor_id"] == "zone-A-humidity-007" and row["value"] == 37.4


def test_all_sample_kinds_map():
    c, s, a = load_sample("command"), load_sample("actuator_state"), load_sample("alert")
    assert to_row(topics.command(c["zone"], c["actuatorId"]), c)[0] == "commands"
    assert to_row(topics.actuator_state(s["zone"], s["actuatorId"]), s)[0] == "actuator_states"
    assert to_row(topics.alert(a["zone"]), a)[0] == "alerts"


def test_insert_sql_uses_named_params():
    sql = insert_sql("telemetry", {"ts": 1, "value": 2})
    assert sql == ("INSERT INTO telemetry (ts, value) VALUES (%(ts)s, %(value)s) "
                   "ON CONFLICT DO NOTHING")


def test_manual_command_keeps_user():
    m = load_sample("command__manual")
    _, row = to_row(topics.command(m["zone"], m["actuatorId"]), m)
    assert row["issued_by"] == "admin" and row["rule_id"] is None

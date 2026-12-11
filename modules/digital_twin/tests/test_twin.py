from sera_common import is_valid, iter_jsonl, load_sample
from twin.model import Greenhouse


def test_command_turns_valve_on_and_duration_turns_it_off():
    clock = [0.0]
    gh = Greenhouse(["zone-A"], clock=lambda: clock[0])
    out = gh.on_command(load_sample("command"))  # ON, durationSec=120
    (topic, msg), = out
    assert topic == "sera/actuator/zone-A/zone-A-valve-01/state"
    assert msg["state"] == "ON" and is_valid("actuator_state", msg)
    clock[0] = 119
    assert gh.tick() == []
    clock[0] = 121
    (_, msg2), = gh.tick()
    assert msg2["state"] == "OFF"


def test_snapshot_is_valid_and_reports_warning_in_drought():
    gh = Greenhouse(["zone-A"])
    for t in iter_jsonl("telemetry_stream_drought"):
        gh.on_telemetry(t)
    (_, snap), = gh.snapshots()
    assert is_valid("twin_state", snap)
    assert snap["health"] in ("WARNING", "CRITICAL")


# --- Otomatik / Manuel mod (State deseni) -------------------------------------------

def _mode(mode, aid="zone-A-fan-01"):
    return {"schemaVersion": 1, "actuatorId": aid, "zone": "zone-A", "mode": mode,
            "by": "admin", "ts": "2026-12-08T12:00:00.000Z"}


def test_auto_mode_rejects_manual_command():
    gh = Greenhouse(["zone-A"])
    assert gh.on_command(load_sample("command__manual")) == []


def test_manual_mode_accepts_user_and_rejects_rules():
    gh = Greenhouse(["zone-A"])
    (_, st), = gh.on_mode(_mode("MANUAL"))
    assert st["mode"] == "MANUAL" and is_valid("actuator_state", st)
    (_, st), = gh.on_command(load_sample("command__manual"))       # SET 60
    assert st["level"] == 60 and st["state"] == "ON"
    rule_cmd = load_sample("command") | {"actuatorId": "zone-A-fan-01", "action": "OFF"}
    assert gh.on_command(rule_cmd) == []                            # kural yok sayıldı
    (_, snap), = gh.snapshots()
    assert snap["actuators"]["zone-A-fan-01"] == {"state": "ON", "level": 60.0, "mode": "MANUAL"}
    assert is_valid("twin_state", snap)


def test_switching_to_manual_cancels_rule_timer():
    clock = [0.0]
    gh = Greenhouse(["zone-A"], clock=lambda: clock[0])
    gh.on_command(load_sample("command"))                           # vana ON, 120 sn
    gh.on_mode(_mode("MANUAL", "zone-A-valve-01"))
    clock[0] = 500
    assert gh.tick() == []                                          # kapanmadı, kullanıcıda

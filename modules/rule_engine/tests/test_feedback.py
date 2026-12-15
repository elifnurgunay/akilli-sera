"""Cihaz geri beslemesi: uygulanmamış komutun yeniden gönderilmesi (on_actuator_state)."""
from test_engine import FAN, fan_cmds, fan_rule, tele

from engine.core import REASSERT_SEC, RuleEngine
from sera_common import is_valid, topics

FAN_ID = "zone-A-fan-01"


def state(st="OFF", level=0, mode="AUTO", aid=FAN_ID):
    return {"schemaVersion": 1, "actuatorId": aid, "zone": topics.zone_of_actuator(aid),
            "state": st, "level": level, "mode": mode, "ts": "2026-12-15T12:00:00.000Z"}


def hot_engine(rules=None):
    """Fan kuralı tetiklenmiş (AKTİF) bir motor ve sahte saat."""
    clock = [0.0]
    eng = RuleEngine(rules or [fan_rule(for_sec=0)], clock=lambda: clock[0])
    assert len(fan_cmds(eng.on_telemetry(tele("zone-A", "temperature", 35)))) == 1   # kural tetiklendi
    return eng, clock


def test_manual_then_auto_resends_command():
    """Asıl senaryo: komut gittiğinde fan MANUAL'deydi (ikiz yok saydı); fan OTOMATİK'e dönünce
    sıcaklık hâlâ yüksek -> komut yeniden gönderilir."""
    eng, _ = hot_engine()
    assert eng.on_actuator_state(state("OFF", mode="MANUAL")) == []      # kullanıcı yönetiyor
    out = eng.on_actuator_state(state("OFF", mode="AUTO"))              # otomatiğe döndü
    assert [(t, m["action"], m["level"]) for t, m in out] == [(FAN, "SET", 80)]
    msg = out[0][1]
    assert msg["source"]["ruleId"] == "heat" and "yeniden" in msg["source"]["reason"]
    assert is_valid(topics.kind_of(FAN), msg)
    assert eng.reasserted == 1


def test_no_resend_when_device_already_in_wanted_state():
    eng, _ = hot_engine()
    assert eng.on_actuator_state(state("ON", level=80)) == []


def test_wrong_level_is_corrected():
    eng, _ = hot_engine()
    out = eng.on_actuator_state(state("ON", level=30))                  # kullanıcı %30'da bırakmış
    assert [m["level"] for _, m in out] == [80]


def test_resend_is_throttled():
    eng, clock = hot_engine()
    assert eng.on_actuator_state(state("OFF"))
    clock[0] = REASSERT_SEC - 1
    assert eng.on_actuator_state(state("OFF")) == []                    # çok erken: döngü olmasın
    clock[0] = REASSERT_SEC
    assert eng.on_actuator_state(state("OFF"))


def test_faulty_device_is_left_alone_until_repaired():
    eng, _ = hot_engine()
    assert eng.on_actuator_state(state("FAULT")) == []
    assert eng.on_actuator_state(state("OFF"))                          # onarıldı -> tekrar dene


def test_nothing_after_rule_released():
    eng, _ = hot_engine()
    assert fan_cmds(eng.on_telemetry(tele("zone-A", "temperature", 25))) == ["OFF"]
    assert eng.on_actuator_state(state("OFF")) == []                    # kimse fanı istemiyor


def test_highest_priority_rule_command_is_resent():
    safety = fan_rule("co2-like", prio=5, on=40, off=35, for_sec=0, level=100)
    heat = fan_rule("heat", prio=20, on=32, off=29, for_sec=0, level=80)
    clock = [0.0]
    eng = RuleEngine([heat, safety], clock=lambda: clock[0])
    eng.on_telemetry(tele("zone-A", "temperature", 41))                 # ikisi de aktif, güvenlik kazanır
    out = eng.on_actuator_state(state("ON", level=80))
    assert [(m["source"]["ruleId"], m["level"]) for _, m in out] == [("co2-like", 100)]


def test_on_action_expects_full_power():
    rule = fan_rule(for_sec=0)
    rule["then"] = [{"command": {"actuator": "fan", "action": "ON"}}]
    eng, _ = hot_engine([rule])
    assert eng.on_actuator_state(state("ON", level=100)) == []
    assert eng.on_actuator_state(state("ON", level=80))                 # ikiz ON'u %100 uygular


def test_timed_commands_are_not_resent():
    """durationSec'li komut süre bitince kendiliğinden kapanır; bu 'uygulanmadı' sayılmaz."""
    rule = fan_rule(for_sec=0)
    rule["then"] = [{"command": {"actuator": "fan", "action": "ON", "durationSec": 60}}]
    clock = [0.0]
    eng = RuleEngine([rule], clock=lambda: clock[0])
    eng.on_telemetry(tele("zone-A", "temperature", 35))
    assert eng.on_actuator_state(state("OFF")) == []


def test_other_devices_and_zones_are_ignored():
    eng, _ = hot_engine()
    assert eng.on_actuator_state(state("OFF", aid="zone-A-valve-01")) == []
    assert eng.on_actuator_state(state("OFF", aid="zone-B-fan-01")) == []
    assert set(eng.actuators) == {"zone-A-valve-01", "zone-B-fan-01"}   # durumlar yine de saklanır

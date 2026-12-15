"""State deseni: durum sınıflarının geçişleri (motor olmadan, doğrudan)."""
from engine.rule_states import (
    ACTIVE_STATE,
    FIRE,
    IDLE_STATE,
    PENDING_STATE,
    RELEASE,
    ActiveState,
    IdleState,
    PendingState,
    RuleRun,
)

HOT = {"temperature": 33}
WARM = {"temperature": 30}
COOL = {"temperature": 28}


def rule(for_sec=10, hysteresis=True, cooldown=0):
    r = {"id": "heat", "forSec": for_sec, "cooldownSec": cooldown,
         "when": {"sensor": "temperature", "op": ">", "value": 32}}
    if hysteresis:
        r["release"] = {"sensor": "temperature", "op": "<", "value": 29}
    return r


def test_new_run_starts_idle_and_states_are_shared_singletons():
    a, b = RuleRun(), RuleRun()
    assert a.state is IDLE_STATE and a.phase == "IDLE"
    assert a.state is b.state                       # durum nesnesi paylaşılır, veri RuleRun'da
    assert isinstance(IDLE_STATE, IdleState)
    assert isinstance(PENDING_STATE, PendingState)
    assert isinstance(ACTIVE_STATE, ActiveState)


def test_full_cycle_idle_pending_active_idle():
    r, run = rule(for_sec=10), RuleRun()
    assert run.state.step(run, r, COOL, 0) is None and run.phase == "IDLE"
    assert run.state.step(run, r, HOT, 1) is None and run.phase == "PENDING"   # saymaya başladı
    assert run.state.step(run, r, HOT, 5) is None and run.phase == "PENDING"   # 4 sn, yetmez
    assert run.state.step(run, r, HOT, 11) == FIRE and run.phase == "ACTIVE"   # 10 sn doldu
    assert run.state.step(run, r, WARM, 12) is None and run.phase == "ACTIVE"  # 29-32 arası: kalır
    assert run.state.step(run, r, COOL, 13) == RELEASE and run.phase == "IDLE"


def test_pending_resets_to_idle_when_condition_breaks():
    r, run = rule(for_sec=10), RuleRun()
    run.state.step(run, r, HOT, 0)
    assert run.state.step(run, r, WARM, 5) is None and run.phase == "IDLE"
    run.state.step(run, r, HOT, 6)                  # sayaç baştan başlar
    assert run.since == 6
    assert run.state.step(run, r, HOT, 15) is None  # 9 sn
    assert run.state.step(run, r, HOT, 16) == FIRE


def test_for_sec_zero_fires_in_same_step():
    r, run = rule(for_sec=0), RuleRun()
    assert run.state.step(run, r, HOT, 0) == FIRE and run.phase == "ACTIVE"


def test_pulse_rule_stays_pending_and_respects_cooldown():
    r, run = rule(for_sec=0, hysteresis=False, cooldown=60), RuleRun()
    assert run.state.step(run, r, HOT, 0) == FIRE and run.phase == "PENDING"   # ACTIVE'e geçmez
    assert run.state.step(run, r, HOT, 30) is None                             # cooldown
    assert run.state.step(run, r, HOT, 60) == FIRE                             # tekrar tetiklenir

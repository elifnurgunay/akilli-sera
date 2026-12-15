"""Zaman penceresi: "son N sn ortalaması / en düşük / en yüksek" koşulları."""
import pytest
from test_engine import FAN, fan_cmds, tele

from engine.conditions import Window, parse, window_key
from engine.core import RuleEngine
from engine.state import MAX_WINDOW_SEC, ZoneView
from sera_common import SchemaError, is_valid, topics, validate


def avg_fan_rule(sec=60, agg="avg", on=32):
    """Son `sec` sn'nin (agg) sıcaklığı > on ise fan %80; anlık değer < 29 olunca kapat."""
    return {"id": "heat-avg", "enabled": True, "zone": "*", "priority": 20, "cooldownSec": 0,
            "when": {"sensor": "temperature", "op": ">", "value": on,
                     "window": {"sec": sec, "agg": agg}},
            "release": {"sensor": "temperature", "op": "<", "value": 29},
            "then": [{"command": {"actuator": "fan", "action": "SET", "level": 80}}],
            "onRelease": [{"command": {"actuator": "fan", "action": "OFF"}}]}


def feed(eng, clock, temps, start=0):
    """Saniyede bir sıcaklık okuması gönderir; her saniyenin fan komutlarını döndürür."""
    out = []
    for i, v in enumerate(temps):
        clock[0] = start + i
        out.append(fan_cmds(eng.on_telemetry(tele("zone-A", "temperature", v))))
    return out


# --- Şema ------------------------------------------------------------------------

def test_schema_accepts_window_and_rejects_bad_values():
    validate("rule", avg_fan_rule())
    bad = avg_fan_rule()
    bad["when"]["window"] = {"sec": 0}
    assert not is_valid("rule", bad)
    bad["when"]["window"] = {"sec": 60, "agg": "median"}
    assert not is_valid("rule", bad)
    bad["when"]["window"] = {"sec": 60, "typo": 1}
    with pytest.raises(SchemaError):
        validate("rule", bad)


# --- Koşul ağacı -------------------------------------------------------------------

def test_comparison_reads_window_key_and_explains_it():
    c = parse({"sensor": "temperature", "op": ">", "value": 32, "window": {"sec": 60}})
    assert c.windows() == {Window("temperature", 60, "avg")}
    assert not c.evaluate({"temperature": 40})                     # anlık değer YETMEZ
    assert c.evaluate({window_key("temperature", 60): 33.1})
    assert c.explain({"temperature:avg60": 33.1}) == "temperature(son 60 sn ort.)=33.1 > 32"


def test_windows_are_collected_through_the_tree():
    tree = parse({"all": [
        {"sensor": "temperature", "op": ">", "value": 32, "window": {"sec": 60}},
        {"not": {"sensor": "humidity", "op": "<", "value": 40, "window": {"sec": 30, "agg": "min"}}},
        {"sensor": "co2", "op": ">", "value": 1000},
    ]})
    assert tree.windows() == {Window("temperature", 60, "avg"), Window("humidity", 30, "min")}


# --- ZoneView geçmişi ---------------------------------------------------------------

def test_zone_view_window_avg_min_max_and_one_sample_per_second():
    clock = [0.0]
    view = ZoneView(clock=lambda: clock[0])
    for sec, v in enumerate([30, 32, 34, 36]):
        clock[0] = sec
        view.update(tele("zone-A", "temperature", v))
        view.record("zone-A", "temperature")
    clock[0] = 3.5                                        # aynı saniye: örnek güncellenir, eklenmez
    view.update(tele("zone-A", "temperature", 38))
    view.record("zone-A", "temperature")
    assert len(view._history[("zone-A", "temperature")]) == 4
    assert view.window("zone-A", "temperature", 3) == 34.67        # (32 + 34 + 38) / 3
    assert view.window("zone-A", "temperature", 3, "min") == 32
    assert view.window("zone-A", "temperature", 3, "max") == 38


def test_window_not_full_yet_or_sensor_silent_gives_none():
    clock = [0.0]
    view = ZoneView(clock=lambda: clock[0], max_age_sec=30)
    view.update(tele("zone-A", "temperature", 35))
    view.record("zone-A", "temperature")
    clock[0] = 10
    view.update(tele("zone-A", "temperature", 35))
    view.record("zone-A", "temperature")
    assert view.window("zone-A", "temperature", 60) is None        # 10 sn'lik geçmiş, 60 isteniyor
    assert view.window("zone-A", "temperature", 10) == 35
    clock[0] = 45
    assert view.window("zone-A", "temperature", 40) is None        # sensör 45 sn'dir susuyor


def test_history_is_bounded():
    clock = [0.0]
    view = ZoneView(clock=lambda: clock[0])
    for sec in range(MAX_WINDOW_SEC + 500):
        clock[0] = sec
        view.update(tele("zone-A", "temperature", 20))
        view.record("zone-A", "temperature")
    assert len(view._history[("zone-A", "temperature")]) <= MAX_WINDOW_SEC + 1


# --- Motor --------------------------------------------------------------------------

def test_short_spike_does_not_trigger_but_sustained_heat_does():
    """Asıl fayda: anlık bir sıçrama fanı açmaz, ortalama yükselince açar."""
    clock = [0.0]
    eng = RuleEngine([avg_fan_rule(sec=10)], clock=lambda: clock[0])
    feed(eng, clock, [25] * 10)                                   # pencere doldu, ortalama 25
    spike = feed(eng, clock, [40, 25, 25], start=10)              # tek saniyelik 40°C
    assert spike == [[], [], []]                                  # ortalama ~26.5 -> fan yok
    heat = feed(eng, clock, [36] * 10, start=13)
    assert sum(heat, []) == ["SET"]                               # ortalama 32'yi geçince bir kez


def test_rule_waits_until_window_is_full():
    clock = [0.0]
    eng = RuleEngine([avg_fan_rule(sec=10)], clock=lambda: clock[0])
    out = feed(eng, clock, [40] * 12)
    assert out[:10] == [[]] * 10                                  # ilk 10 sn: pencere dolmadı
    assert out[10] == ["SET"]


def test_reason_and_snapshot_show_window_value():
    clock = [0.0]
    eng = RuleEngine([avg_fan_rule(sec=5)], clock=lambda: clock[0])
    msgs = []
    for i in range(7):
        clock[0] = i
        msgs += eng.on_telemetry(tele("zone-A", "temperature", 35))
    cmd = next(m for t, m in msgs if t == FAN)
    assert "temperature(son 5 sn ort.)=35.0 > 32" in cmd["source"]["reason"]
    assert all(is_valid(topics.kind_of(t), m) for t, m in msgs)


def test_no_history_kept_without_window_rules():
    eng = RuleEngine([])
    eng.on_telemetry(tele("zone-A", "temperature", 25))
    assert eng.view._history == {}                                # bellek harcanmaz

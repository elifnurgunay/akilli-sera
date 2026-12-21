"""Ürüne özel varsayılan kurallar: her ürünün her değeri için doğru kural doğru sınırda çalışmalı."""
import subprocess
import sys
from pathlib import Path

import pytest
from test_engine import RULES, tele

from engine.core import RuleEngine
from sera_common import CROPS

ROOT = Path(__file__).resolve().parents[3]
CROP = list(CROPS.values())
BY_ID = {r["id"]: r for r in RULES}

# (kural, sensör, hangi sınır, yön, cihaz, komut)
CASES = [
    ("sicaklik-yuksek", "temperature", 1, +1, "fan", ("SET", 80)),
    ("sicaklik-dusuk", "temperature", 0, -1, "lamp", ("ON", None)),
    ("nem-dusuk", "humidity", 0, -1, "valve", ("ON", None)),
    ("nem-yuksek", "humidity", 1, +1, "fan", ("SET", 80)),
    ("co2-yuksek", "co2", 1, +1, "fan", ("SET", 60)),
    ("ph-aralik-disi", "ph", 1, +1, "doser", ("ON", None)),
    ("ph-aralik-disi", "ph", 0, -1, "doser", ("ON", None)),
]


def _engine():
    clock = [0.0]
    return RuleEngine(RULES, clock=lambda: clock[0]), clock


def _feed(eng, clock, zone, seconds=12, **values):
    """Değerleri saniyede bir gönderir; üretilen komutları (kural, cihaz türü, işlem, seviye) döndürür."""
    out = []
    for _ in range(seconds):
        for type_, v in values.items():
            out += eng.on_telemetry(tele(zone, type_, v))
        clock[0] += 1
    return [(m["source"]["ruleId"], m["actuatorId"].split("-")[2], m["action"], m.get("level"))
            for t, m in out if t.startswith("sera/command/")]


def _middle(p):
    return {t: (lo + hi) / 2 for t, (lo, hi) in p.ranges.items()}


@pytest.mark.parametrize("p", CROP, ids=lambda p: p.slug)
def test_nothing_fires_in_target_or_exactly_on_its_edges(p):
    for pick in (_middle(p), {t: lo for t, (lo, _) in p.ranges.items()}, {t: hi for t, (_, hi) in p.ranges.items()}):
        eng, clock = _engine()
        assert _feed(eng, clock, p.zone, **pick) == []


@pytest.mark.parametrize("p", CROP, ids=lambda p: p.slug)
@pytest.mark.parametrize("name,sensor,edge,sign,actuator,command", CASES)
def test_rule_fires_just_outside_target(p, name, sensor, edge, sign, actuator, command):
    eng, clock = _engine()
    values = _middle(p) | {sensor: p.ranges[sensor][edge] + sign * {"co2": 1}.get(sensor, 0.1)}
    assert _feed(eng, clock, p.zone, **values) == [(f"{p.slug}-{name}", actuator, *command)]


@pytest.mark.parametrize("p", CROP, ids=lambda p: p.slug)
def test_low_co2_ventilates(p):
    eng, clock = _engine()
    assert _feed(eng, clock, p.zone, **_middle(p) | {"co2": 349}) == [(f"{p.slug}-co2-dusuk", "fan", "SET", 60)]


@pytest.mark.parametrize("p", CROP, ids=lambda p: p.slug)
def test_critical_heat_takes_over_and_hands_back(p):
    eng, clock = _engine()
    hi = p.ranges["temperature"][1]
    high, crit = f"{p.slug}-sicaklik-yuksek", f"{p.slug}-sicaklik-kritik"
    assert _feed(eng, clock, p.zone, temperature=hi + 0.5) == [(high, "fan", "SET", 80)]
    assert _feed(eng, clock, p.zone, 1, temperature=p.temp_critical + 0.1) == [(crit, "fan", "SET", 100)]
    assert _feed(eng, clock, p.zone, 1, temperature=hi - 0.5) == [(high, "fan", "SET", 80)]   # %80'e iner
    assert _feed(eng, clock, p.zone, 1, temperature=hi - 2.1) == [(high, "fan", "OFF", None)]


def test_stronger_fan_request_always_has_priority():
    """Hakem küçük sayıyı seçer; fanı daha güçlü isteyen kural daha küçük sayı almalı."""
    for p in CROP:
        fans = [(r["priority"], r["then"][0]["command"]["level"]) for r in RULES
                if r["zone"] == p.zone and r["then"][0]["command"]["actuator"] == "fan"]
        levels = [level for _, level in sorted(fans)]
        assert levels == sorted(levels, reverse=True)


def test_every_crop_has_eight_rules():
    assert len(RULES) == 8 * len(CROPS) and all(r["zone"] in CROPS for r in RULES)


def test_generated_files_match_crop_profiles():
    """crops.py değişince kurallar, migration ve init.sql de güncellenmeli (python tools/make_crop_rules.py)."""
    r = subprocess.run([sys.executable, str(ROOT / "tools/make_crop_rules.py"), "--check"],  # noqa: S603
                       capture_output=True, text=True, check=False)
    assert r.returncode == 0, r.stdout + r.stderr

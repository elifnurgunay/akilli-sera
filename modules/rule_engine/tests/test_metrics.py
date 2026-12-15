"""Gecikme ölçümü ve bayat sensör alarmı testleri."""
from datetime import UTC, datetime, timedelta

from test_engine import fan_rule, tele  # pytest tests/ klasörünü sys.path'e ekler

from engine.core import STALE_RULE_ID, RuleEngine
from engine.metrics import LatencyStats, latency_ms
from sera_common import is_valid, topics


def iso(dt: datetime) -> str:
    return dt.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def stale_alerts(out):
    return [m for t, m in out if t.startswith("sera/alert/") and m["ruleId"] == STALE_RULE_ID]


# --- Gecikme ölçümü ----------------------------------------------------------------

def test_latency_ms_between_iso_timestamps():
    assert latency_ms("2026-12-08T12:00:00.000Z", "2026-12-08T12:00:00.042Z") == 42
    assert latency_ms("2026-12-08T12:00:01.000Z", "2026-12-08T12:00:00.000Z") == -1000


def test_latency_stats_summary():
    s = LatencyStats(target_ms=50)
    for ms in (10, 30, 80):
        s.record(ms)
    assert (s.count, s.last, s.max, s.over_target) == (3, 80, 80, 1)
    assert s.avg == 40
    assert "n=3" in s.summary() and ">50ms=1" in s.summary()
    assert LatencyStats().avg == 0  # boşken sıfıra bölme yok


def test_latency_recorded_only_when_rule_fires():
    eng = RuleEngine([fan_rule(for_sec=0)])
    now = datetime.now(UTC)
    eng.on_telemetry(tele("zone-A", "temperature", 25) | {"ts": iso(now)})
    assert eng.proc_latency.count == 0 and eng.e2e_latency.count == 0   # kural tetiklenmedi

    sent = now - timedelta(milliseconds=20)   # sensör 20 ms önce ölçmüş
    eng.on_telemetry(tele("zone-A", "temperature", 33) | {"ts": iso(sent)})
    assert eng.proc_latency.count == 1 and eng.e2e_latency.count == 1
    assert 0 <= eng.proc_latency.last < 50                     # motorun kendisi hızlı
    assert 20 <= eng.e2e_latency.last < 1000                   # en az sensörden bu yana geçen süre


def test_bad_ts_does_not_break_engine():
    eng = RuleEngine([fan_rule(for_sec=0)])
    out = eng.on_telemetry(tele("zone-A", "temperature", 33) | {"ts": "bozuk"})
    assert out                                                 # komut yine üretildi
    assert eng.proc_latency.count == 1 and eng.e2e_latency.count == 0


# --- Bayat sensör alarmı -----------------------------------------------------------

def test_stale_sensor_alert_once_and_rearms_after_recovery():
    clock = [0.0]
    eng = RuleEngine([], clock=lambda: clock[0], max_age_sec=30, stale_alerts=True)
    eng.on_telemetry(tele("zone-A", "temperature", 20, idx=1))
    eng.on_telemetry(tele("zone-A", "temperature", 20, idx=2))

    clock[0] = 35                                              # sensör 1 susmuş, sensör 2 yaşıyor
    out = eng.on_telemetry(tele("zone-A", "temperature", 21, idx=2))
    alerts = stale_alerts(out)
    assert len(alerts) == 1
    assert alerts[0]["severity"] == "INFO" and "zone-A-temperature-001" in alerts[0]["message"]
    assert all(is_valid(topics.kind_of(t), m) for t, m in out)

    clock[0] = 45                                              # hâlâ bayat -> tekrar alarm yok
    assert stale_alerts(eng.on_telemetry(tele("zone-A", "temperature", 21, idx=2))) == []

    clock[0] = 50                                              # sensör 1 geri geldi
    eng.on_telemetry(tele("zone-A", "temperature", 20, idx=1))
    clock[0] = 85                                              # ve yine sustu -> yeniden alarm
    out = eng.on_telemetry(tele("zone-A", "temperature", 21, idx=2))
    assert len(stale_alerts(out)) == 1


def test_stale_check_is_throttled_and_covers_silent_zones():
    clock = [0.0]
    eng = RuleEngine([], clock=lambda: clock[0], max_age_sec=30, stale_alerts=True)
    eng.on_telemetry(tele("zone-B", "humidity", 60))           # zone-B'den bir okuma, sonra sessizlik
    clock[0] = 31
    out = eng.on_telemetry(tele("zone-A", "humidity", 60))     # zone-A'dan gelen veri taramayı tetikler
    assert [m["zone"] for m in stale_alerts(out)] == ["zone-B"]

    clock[0] = 33                                              # son taramadan beri < 5 sn: tarama yok
    assert stale_alerts(eng.on_telemetry(tele("zone-D", "humidity", 60))) == []
    clock[0] = 40                                              # 5 sn doldu, ama zone-B zaten bildirildi
    assert stale_alerts(eng.on_telemetry(tele("zone-D", "humidity", 60))) == []


def test_stale_alerts_are_off_by_default():
    """Susan sensörü dijital ikiz bildirir (twin-stale); kural motoru varsayılan olarak alarm üretmez."""
    clock = [0.0]
    eng = RuleEngine([], clock=lambda: clock[0], max_age_sec=30)
    eng.on_telemetry(tele("zone-A", "temperature", 20, idx=1))
    clock[0] = 35
    assert stale_alerts(eng.on_telemetry(tele("zone-A", "temperature", 21, idx=2))) == []

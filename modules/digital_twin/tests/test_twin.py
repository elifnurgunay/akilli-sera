import pytest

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
    (al,) = gh.on_command(rule_cmd | {"action": "ON"})              # kural uygulanmadı, bilgi verildi
    assert al[1]["ruleId"] == "twin-mode"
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


# --- Yardımcılar ---------------------------------------------------------------------

def _gh(**kw):
    clock = [0.0]
    return Greenhouse(["zone-A"], clock=lambda: clock[0], **kw), clock


def _tel(type_, value, idx=1):
    return {"schemaVersion": 1, "sensorId": f"zone-A-{type_}-{idx:03d}", "zone": "zone-A",
            "type": type_, "value": value, "unit": "%", "ts": "2026-12-08T12:00:00.000Z"}


def _rule_cmd(actuator="valve", action="ON", **extra):
    return load_sample("command") | {"actuatorId": f"zone-A-{actuator}-01", "action": action,
                                     "commandId": "c-1"} | extra


def _alerts(out, rule_id=None):
    return [m for t, m in out if t.startswith("sera/alert/") and rule_id in (None, m["ruleId"])]


# --- Cihaz durumu (State deseni: OffState / OnState / FaultState) --------------------

def test_power_states_follow_on_set_off():
    gh, _ = _gh()
    act = gh.zones["zone-A"].actuators["zone-A-fan-01"]
    assert act.state == "OFF"
    gh.on_command(_rule_cmd("fan", "SET", level=40))
    assert (act.state, act.level) == ("ON", 40.0)
    gh.on_command(_rule_cmd("fan", "SET", level=0))
    assert (act.state, act.level) == ("OFF", 0.0)


def test_fault_rejects_commands_and_makes_zone_critical():
    gh, _ = _gh()
    out = gh.on_fault(load_sample("actuator_fault"))                     # vana arızalandı
    (_, st), (_, al) = out
    assert st["state"] == "FAULT" and is_valid("actuator_state", st)
    assert al["severity"] == "CRITICAL" and is_valid("alert", al)
    out = gh.on_command(load_sample("command"))                          # vana ON -> reddedilir
    (al,) = _alerts(out, "twin-guard")
    assert "arızalı" in al["message"] and is_valid("alert", al)
    (_, snap), = gh.snapshots()
    assert snap["health"] == "CRITICAL"
    (_, st), _ = gh.on_fault(load_sample("actuator_fault__repair"))      # onarıldı
    assert st["state"] == "OFF"
    (_, st), = gh.on_command(load_sample("command"))
    assert st["state"] == "ON"


def test_fault_while_on_cancels_timer():
    gh, clock = _gh()
    gh.on_command(load_sample("command"))                                # ON, 120 sn
    gh.on_fault(load_sample("actuator_fault"))
    clock[0] = 500
    assert [m for _, m in gh.tick() if "actuatorId" in m] == []          # FAULT kalır, OFF'a dönmez


def test_unknown_actuator_raises_alert():
    gh, _ = _gh()
    (al,) = _alerts(gh.on_command(_rule_cmd() | {"actuatorId": "zone-A-valve-09"}))
    assert "bilinmeyen" in al["message"] and is_valid("alert", al)


# --- Komut koruması (twin-guard) -----------------------------------------------------

def test_guard_rejects_valve_when_humidity_already_high():
    gh, _ = _gh()
    gh.on_telemetry(_tel("humidity", 90, 1))
    gh.on_telemetry(_tel("humidity", 88, 2))
    out = gh.on_command(load_sample("command"))
    (al,) = _alerts(out, "twin-guard")
    assert al["severity"] == "WARNING" and "nem zaten yüksek" in al["message"]
    assert is_valid("alert", al)
    assert gh.zones["zone-A"].actuators["zone-A-valve-01"].state == "OFF"


def test_guard_allows_when_any_single_sensor_needs_it():
    gh, _ = _gh()
    gh.on_telemetry(_tel("humidity", 90, 1))
    gh.on_telemetry(_tel("humidity", 35, 2))     # biri kuru: kural haklı, vana açılmalı
    (_, st), = gh.on_command(load_sample("command"))
    assert st["state"] == "ON"


def test_guard_never_blocks_off_and_doser_only_when_ph_out_of_range():
    gh, _ = _gh()
    gh.on_telemetry(_tel("ph", 6.0))
    assert _alerts(gh.on_command(_rule_cmd("doser")), "twin-guard")      # pH iyi -> dozaj yok
    assert not _alerts(gh.on_command(_rule_cmd("doser", "OFF")))         # OFF her zaman serbest
    gh.on_telemetry(_tel("ph", 7.1, 2))
    (_, st), = gh.on_command(_rule_cmd("doser"))
    assert st["state"] == "ON"


def test_guard_ignores_stale_readings():
    gh, clock = _gh()
    gh.on_telemetry(_tel("humidity", 95))
    clock[0] = 31                                # nem sensörü sustu: eski %95'e güvenilmez
    gh.on_telemetry(_tel("temperature", 31))     # bölge kör değil, başka sensör konuşuyor
    (_, st), = gh.on_command(load_sample("command"))
    assert st["state"] == "ON"


# --- Sonuç doğrulama (twin-verify) ---------------------------------------------------

def test_verify_ok_when_effect_seen():
    gh, clock = _gh(verify_sec=60)
    gh.on_telemetry(_tel("humidity", 35))
    gh.on_command(load_sample("command"))
    clock[0] = 30
    gh.on_telemetry(_tel("humidity", 41))        # nem arttı
    clock[0] = 61
    assert _alerts(gh.tick(), "twin-verify") == []


def test_verify_warns_when_no_effect_and_faults_after_n():
    gh, clock = _gh(verify_sec=60, fault_after=2)
    act = gh.zones["zone-A"].actuators["zone-A-valve-01"]
    for i in range(2):
        gh.on_telemetry(_tel("humidity", 35))
        gh.on_command(_rule_cmd(durationSec=1))
        clock[0] += 61
        gh.on_telemetry(_tel("humidity", 35.5))  # neredeyse değişmedi
        out = gh.tick()
        (al,) = _alerts(out, "twin-verify")
        assert is_valid("alert", al) and f"{i + 1}. kez" in al["message"]
    assert act.state == "FAULT"
    (fa,) = _alerts(out, "twin-fault")
    assert fa["severity"] == "CRITICAL"


def test_verify_disabled_and_success_resets_counter():
    gh, clock = _gh(verify_sec=0)
    gh.on_telemetry(_tel("humidity", 35))
    gh.on_command(load_sample("command"))
    clock[0] = 1000
    gh.on_telemetry(_tel("humidity", 35))
    assert _alerts(gh.tick(), "twin-verify") == []


def test_fan_verified_by_co2_too():
    gh, clock = _gh(verify_sec=60)
    gh.on_telemetry(_tel("temperature", 25))
    gh.on_telemetry(_tel("co2", 1600))
    gh.on_command(_rule_cmd("fan"))
    clock[0] = 61
    gh.on_telemetry(_tel("temperature", 25))
    gh.on_telemetry(_tel("co2", 1300))           # sıcaklık aynı ama CO₂ düştü: fan çalışıyor
    assert _alerts(gh.tick(), "twin-verify") == []


# --- Sensör kopması (stale) ----------------------------------------------------------

def test_stale_sensor_excluded_from_average_and_reported_once():
    gh, clock = _gh(stale_sec=30)
    gh.on_telemetry(_tel("humidity", 60, 1))
    gh.on_telemetry(_tel("humidity", 20, 2))
    clock[0] = 25
    gh.on_telemetry(_tel("humidity", 62, 1))     # 2 numara bir daha konuşmuyor
    clock[0] = 40
    out = gh.tick()
    (al,) = _alerts(out, "twin-stale")
    assert "zone-A-humidity-002" in al["message"] and is_valid("alert", al)
    assert _alerts(gh.tick(), "twin-stale") == []                        # ikinci kez yazmaz
    (_, snap), = gh.snapshots()
    assert snap["sensors"]["humidity"] == {"avg": 62.0, "min": 62.0, "max": 62.0, "count": 1}
    assert snap["staleSensors"] == ["zone-A-humidity-002"]
    assert snap["health"] == "WARNING" and is_valid("twin_state", snap)
    gh.on_telemetry(_tel("humidity", 61, 2))     # geri geldi
    (al,) = _alerts(gh.tick(), "twin-stale")
    assert al["severity"] == "INFO"


def test_dead_sensor_forgotten_but_blind_zone_is_not():
    gh, clock = _gh(stale_sec=30, forget_sec=600)
    gh.on_telemetry(_tel("humidity", 60, 1))
    gh.on_telemetry(_tel("humidity", 60, 2))
    for t in range(0, 700, 20):                  # 1 konuşmaya devam ediyor, 2 sustu
        clock[0] = t
        gh.on_telemetry(_tel("humidity", 60, 1))
        gh.tick()
    (_, snap), = gh.snapshots()
    assert snap["staleSensors"] == [] and snap["health"] == "OK"   # 2 sökülmüş sayıldı
    clock[0] = 2000                              # şimdi hepsi sustu: kimse unutulmaz
    gh.tick()
    (_, snap), = gh.snapshots()
    assert snap["staleSensors"] == ["zone-A-humidity-001"] and snap["health"] == "CRITICAL"


# --- Chain of Responsibility: Güvenlik > Manuel > Otomatik ---------------------------

def test_chain_order_is_safety_then_mode_then_execute():
    from twin.chain import BlindZoneGuard, Execute, FaultGuard, ModeGate, SanityGuard
    gh, _ = _gh()
    order, h = [], gh._chain
    while h:
        order.append(type(h))
        h = h._next
    assert order == [BlindZoneGuard, FaultGuard, SanityGuard, ModeGate, Execute]


def test_safety_outranks_manual_user():
    gh, _ = _gh()
    gh.on_mode(_mode("MANUAL", "zone-A-valve-01"))
    gh.on_telemetry(_tel("humidity", 92))
    user_cmd = load_sample("command__manual") | {"actuatorId": "zone-A-valve-01", "action": "ON"}
    (al,) = _alerts(gh.on_command(user_cmd), "twin-guard")    # kullanıcı da olsa reddedilir
    assert "nem zaten yüksek" in al["message"]


def test_blind_zone_goes_to_safe_state_even_in_manual():
    gh, clock = _gh(stale_sec=30)
    gh.on_mode(_mode("MANUAL", "zone-A-valve-01"))
    gh.on_telemetry(_tel("humidity", 40))
    gh.on_telemetry(_tel("ph", 7.2))
    user_cmd = load_sample("command__manual") | {"actuatorId": "zone-A-valve-01", "action": "ON"}
    (_, st), = gh.on_command(user_cmd)
    gh.on_command(_rule_cmd("doser"))
    gh.on_command(_rule_cmd("fan"))
    assert st["state"] == "ON"
    clock[0] = 31                                # bütün sensörler sustu: bölge kör
    out = gh.tick()
    states = {m["actuatorId"]: m["state"] for t, m in out if "/actuator/" in t}
    assert states == {"zone-A-valve-01": "OFF", "zone-A-doser-01": "OFF"}     # fan dokunulmadı
    (al,) = _alerts(out, "twin-safety")
    assert al["severity"] == "CRITICAL" and is_valid("alert", al)
    assert gh.zones["zone-A"].actuators["zone-A-fan-01"].state == "ON"
    assert _alerts(gh.tick(), "twin-safety") == []                          # bir kez yazar
    (al,) = _alerts(gh.on_command(user_cmd), "twin-safety")                 # körken açılmaz
    assert "körlemesine" in al["message"]
    assert gh.on_command(user_cmd | {"action": "OFF"})                      # OFF serbest
    gh.on_telemetry(_tel("humidity", 45))                                   # veri geri geldi
    (al,) = _alerts(gh.tick(), "twin-safety")
    assert al["severity"] == "INFO"
    (_, st), = gh.on_command(user_cmd)
    assert st["state"] == "ON"


def test_short_command_is_verified_when_it_ends():
    gh, clock = _gh(verify_sec=60)
    gh.on_telemetry(_tel("ph", 7.4))
    gh.on_command(_rule_cmd("doser", durationSec=10))             # 10 sn dozaj
    clock[0] = 5
    gh.on_telemetry(_tel("ph", 6.6))                              # pH düştü
    clock[0] = 11
    out = gh.tick()                                               # kapandı, hemen kontrol edildi
    assert [m["state"] for t, m in out if "/actuator/" in t] == ["OFF"]
    assert _alerts(out, "twin-verify") == []
    clock[0] = 61
    assert _alerts(gh.tick(), "twin-verify") == []                # sonradan pH geri dönse de alarm yok


def test_short_command_without_effect_is_reported_at_end():
    gh, clock = _gh(verify_sec=60)
    gh.on_telemetry(_tel("ph", 7.4))
    gh.on_command(_rule_cmd("doser", durationSec=10))
    clock[0] = 11
    gh.on_telemetry(_tel("ph", 7.4))
    (al,) = _alerts(gh.tick(), "twin-verify")
    assert "11 sn" in al["message"]


# --- MANUAL -> AUTO dönüşü ve kullanıcı bilgilendirmesi --------------------------------

def _user_cmd(actuator="valve", action="ON", **extra):
    return load_sample("command__manual") | {"actuatorId": f"zone-A-{actuator}-01", "action": action} | extra


def test_returning_to_auto_closes_device_left_open_by_user():
    gh, _ = _gh()
    gh.on_mode(_mode("MANUAL", "zone-A-valve-01"))
    gh.on_command(_user_cmd())
    (_, st), = gh.on_mode(_mode("AUTO", "zone-A-valve-01"))
    assert (st["state"], st["level"], st["mode"]) == ("OFF", 0.0, "AUTO") and is_valid("actuator_state", st)


def test_repeated_auto_message_does_not_stop_rule_controlled_device():
    gh, _ = _gh()
    gh.on_command(_rule_cmd("fan", "SET", level=80))
    (_, st), = gh.on_mode(_mode("AUTO"))
    assert (st["state"], st["level"]) == ("ON", 80.0)


def test_returning_to_auto_keeps_fault():
    gh, _ = _gh()
    gh.on_mode(_mode("MANUAL", "zone-A-valve-01"))
    gh.on_fault(load_sample("actuator_fault"))
    (_, st), = gh.on_mode(_mode("AUTO", "zone-A-valve-01"))
    assert st["state"] == "FAULT"


def test_ignored_rule_is_reported_once_per_manual_period():
    gh, _ = _gh()
    for _ in range(2):
        gh.on_mode(_mode("MANUAL", "zone-A-valve-01"))
        (al,) = _alerts(gh.on_command(_rule_cmd()), "twin-mode")
        assert "MANUEL modda" in al["message"] and al["severity"] == "INFO" and is_valid("alert", al)
        assert gh.on_command(_rule_cmd()) == []                 # aynı kural ikinci kez bildirilmez
        gh.on_mode(_mode("AUTO", "zone-A-valve-01"))


# --- Doğrulama: tekrar eden komut sayacı sıfırlamasın ----------------------------------

def test_repeated_rule_command_does_not_postpone_verification():
    """Darbeli kural her 60 sn'de yeni ON gönderir; bozuk vana yine de 3 kontrolde yakalanmalı."""
    gh, clock = _gh(verify_sec=60, fault_after=3)
    warnings = 0
    for t in range(0, 400, 2):
        clock[0] = t
        gh.on_telemetry(_tel("humidity", 35))                   # vana açık ama nem artmıyor
        if t % 60 == 0:
            gh.on_command(_rule_cmd(durationSec=120, commandId=f"c-{t}"))
        warnings += len(_alerts(gh.tick(), "twin-verify"))
    assert warnings == 3
    assert gh.zones["zone-A"].actuators["zone-A-valve-01"].state == "FAULT"


def test_verified_open_device_is_not_checked_again():
    gh, clock = _gh(verify_sec=60, fault_after=1)
    gh.on_telemetry(_tel("humidity", 35))
    gh.on_command(_rule_cmd())
    clock[0] = 61
    gh.on_telemetry(_tel("humidity", 60))                       # etki görüldü
    assert _alerts(gh.tick(), "twin-verify") == []
    gh.on_command(_rule_cmd())                                  # açıkken tekrar ON
    clock[0] = 130
    gh.on_telemetry(_tel("humidity", 60))                       # artık yükselmiyor: arıza değil
    assert _alerts(gh.tick()) == []


def test_no_false_alarm_when_value_already_at_limit():
    gh, clock = _gh(verify_sec=60)
    gh.on_telemetry(_tel("humidity", 81, 1))
    gh.on_telemetry(_tel("humidity", 79.5, 2))                  # ortalama sınırda, koruma izin verir
    gh.on_command(_rule_cmd())
    clock[0] = 61
    gh.on_telemetry(_tel("humidity", 81, 1))
    gh.on_telemetry(_tel("humidity", 79.5, 2))
    assert _alerts(gh.tick(), "twin-verify") == []


def test_startup_publishes_state_of_every_actuator():
    gh = Greenhouse(["zone-A", "zone-B"])
    out = gh.actuator_states()
    assert len(out) == 8
    assert all(t.endswith("/state") and is_valid("actuator_state", m) and m["state"] == "OFF" for t, m in out)


# --- MANUEL gözetimi: hedef dışına çıkınca uyar, düzelmezse AUTO'ya al -------------------

def _states(out):
    return [m for t, m in out if "/actuator/" in t]


@pytest.mark.parametrize("kind,bad", [
    ("valve", {"humidity": 45}), ("fan", {"temperature": 29}), ("fan", {"co2": 1300}), ("doser", {"ph": 6.8}),
    ("doser", {"ph": 5.2}),
])
def test_manual_off_device_is_taken_over_after_grace(kind, bad):
    gh, clock = _gh()
    aid = f"zone-A-{kind}-01"
    gh.on_mode(_mode("MANUAL", aid))
    for t in range(0, 24, 2):
        clock[0] = t
        for type_, v in bad.items():
            gh.on_telemetry(_tel(type_, v))
        out = gh.tick()
        if t == 0:
            (al,) = _alerts(out, "twin-manual")
            assert "AUTO'ya geçilecek" in al["message"] and is_valid("alert", al)
        elif t < 20:
            assert out == []                                    # tekrar tekrar uyarmaz
        elif t == 20:
            (topic, mode), (_, st), (_, al) = out
            assert topic == f"sera/mode/zone-A/{aid}" and mode["mode"] == "AUTO" and is_valid("actuator_mode", mode)
            assert st["mode"] == "AUTO" and "AUTO'ya alındı" in al["message"]
    assert gh.zones["zone-A"].actuators[aid].mode.name == "AUTO"


@pytest.mark.parametrize("kind,bad", [("valve", {"humidity": 85}), ("fan", {"temperature": 17}),
                                      ("lamp", {"temperature": 29})])
def test_device_forgotten_on_is_closed(kind, bad):
    """Uyarıdan sonra değer hedefe dönse de (ör. vana açıkken fan nemi düşürür) cihaz geri alınır."""
    gh, clock = _gh(verify_sec=0)
    aid = f"zone-A-{kind}-01"
    gh.on_mode(_mode("MANUAL", aid))
    gh.on_command(_user_cmd(kind))
    for t, values in ((0, bad), (10, {"humidity": 70, "temperature": 22}), (20, {})):
        clock[0] = t
        for type_, v in values.items():
            gh.on_telemetry(_tel(type_, v))
        out = gh.tick()
    assert _states(out)[0]["state"] == "OFF" and _states(out)[0]["mode"] == "AUTO"


def test_user_who_is_fixing_the_problem_is_left_alone():
    gh, clock = _gh(verify_sec=0)
    gh.on_mode(_mode("MANUAL", "zone-A-valve-01"))
    for t in range(0, 100, 2):
        clock[0] = t
        gh.on_telemetry(_tel("humidity", 40))
        if t == 10:
            gh.on_command(_user_cmd())                          # uyarıyı gördü, vanayı açtı
        gh.tick()
    act = gh.zones["zone-A"].actuators["zone-A-valve-01"]
    assert (act.state, act.mode.name) == ("ON", "MANUAL")


def test_rule_takes_over_immediately_when_zone_is_out_of_target():
    gh, _ = _gh()
    gh.on_mode(_mode("MANUAL", "zone-A-valve-01"))
    gh.on_telemetry(_tel("humidity", 35))
    out = gh.on_command(_rule_cmd(durationSec=120))
    assert _states(out)[-1]["state"] == "ON" and _states(out)[-1]["mode"] == "AUTO"
    assert len(_alerts(out, "twin-manual")) == 1


def test_manual_watch_can_be_disabled():
    gh, clock = _gh(manual_grace_sec=0)
    gh.on_mode(_mode("MANUAL", "zone-A-valve-01"))
    for t in (0, 100):
        clock[0] = t
        gh.on_telemetry(_tel("humidity", 35))
        assert gh.tick() == []


# --- Ürüne özel hedefler ---------------------------------------------------------------

def test_same_value_is_judged_by_crop():
    """%55 nem marul (50-70) için normal, domates (60-80) için düşüktür."""
    gh = Greenhouse(["zone-A", "zone-B"])
    for zone in ("zone-A", "zone-B"):
        gh.on_telemetry(_tel("humidity", 55) | {"zone": zone, "sensorId": f"{zone}-humidity-001"})
    health = {m["zone"]: m["health"] for _, m in gh.snapshots()}
    assert health == {"zone-A": "WARNING", "zone-B": "OK"}

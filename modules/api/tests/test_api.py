import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app, seed_rules
from tests.fakes import SETTINGS, FakeBus, FakeRules, make_repos

SEED = Path(__file__).resolve().parents[2] / "rule_engine" / "rules"
SEED_RULES = json.loads((SEED / "default.json").read_text(encoding="utf-8"))
RULE = SEED_RULES[1]      # domates-sicaklik-yuksek


@pytest.fixture
def ctx():
    bus, repos = FakeBus(), make_repos([RULE])
    app = create_app(settings=SETTINGS, repos=repos, bus=bus, start_background=False)
    client = TestClient(app)
    token = client.post("/api/auth/login", json={"username": "admin", "password": "test-sifre"}).json()
    client.headers["Authorization"] = f"Bearer {token['access_token']}"
    return client, bus, repos


# --- Giriş ---------------------------------------------------------------------------

def test_login_wrong_password_and_protected_endpoints():
    app = create_app(settings=SETTINGS, repos=make_repos(), bus=FakeBus(), start_background=False)
    c = TestClient(app)
    assert c.post("/api/auth/login", json={"username": "admin", "password": "yanlis"}).status_code == 401
    assert c.get("/api/rules").status_code == 401
    c.headers["Authorization"] = "Bearer bozuk-token"
    assert c.get("/api/rules").status_code == 401


# --- Kurallar (Modül 2) -------------------------------------------------------------------

def test_rule_crud_publishes_rule_set(ctx):
    c, bus, _ = ctx
    new = RULE | {"id": "frost-lamp", "when": {"sensor": "temperature", "op": "<", "value": 5},
                  "release": {"sensor": "temperature", "op": ">", "value": 8}}
    assert c.post("/api/rules", json=new).status_code == 201
    topic, msg, retain = bus.published[-1]
    assert topic == "sera/config/rules" and retain
    assert {r["id"] for r in msg["rules"]} == {RULE["id"], "frost-lamp"}
    assert c.post("/api/rules", json=new).status_code == 409                 # aynı id
    assert c.put("/api/rules/frost-lamp", json=new | {"enabled": False}).status_code == 200
    assert c.delete("/api/rules/frost-lamp").status_code == 204
    assert [r["id"] for r in bus.published[-1][1]["rules"]] == [RULE["id"]]


def test_invalid_rule_rejected_with_reason(ctx):
    c, bus, _ = ctx
    bad = RULE | {"id": "bozuk", "when": {"sensor": "temperature", "op": "~", "value": 5}}
    r = c.post("/api/rules", json=bad)
    assert r.status_code == 422 and "Kural geçersiz" in r.json()["detail"]
    assert bus.published == []


def test_seed_rules_only_when_empty():
    repo = FakeRules()
    seed_rules(repo, str(SEED))
    assert len(repo.list()) == len(SEED_RULES)
    seed_rules(repo, str(SEED))
    assert len(repo.list()) == len(SEED_RULES)


# --- Manuel kontrol (Modül 3) --------------------------------------------------------------

def test_manual_command_requires_manual_mode(ctx):
    c, bus, _ = ctx
    url = "/api/actuators/zone-A-fan-01"
    assert c.post(f"{url}/command", json={"action": "ON"}).status_code == 409
    r = c.put(f"{url}/mode", json={"mode": "MANUAL"})
    assert r.status_code == 200 and bus.published[-1][0] == "sera/mode/zone-A/zone-A-fan-01"
    r = c.post(f"{url}/command", json={"action": "SET", "level": 40})
    assert r.status_code == 202
    topic, msg, _ = bus.published[-1]
    assert topic == "sera/command/zone-A/zone-A-fan-01" and msg["source"]["user"] == "admin"
    assert c.post(f"{url}/command", json={"action": "SET"}).status_code == 422   # level yok
    assert c.put("/api/actuators/zone-A-heater-01/mode", json={"mode": "AUTO"}).status_code == 422


def test_zones_include_live_twin(ctx):
    c, bus, _ = ctx
    bus.live.apply("twin_state", {"zone": "zone-A", "actuators": {}, "health": "OK"})
    (z,) = c.get("/api/zones").json()
    assert z["crop"] == "Domates" and z["twin"]["health"] == "OK"
    assert z["targets"]["temperature"] == [18.0, 26.0]            # ürünün hedefi panele buradan gider


def test_websocket_requires_token_and_sends_snapshot(ctx):
    c, bus, _ = ctx
    bus.live.apply("twin_state", {"zone": "zone-A", "actuators": {}, "health": "OK"})
    with pytest.raises(Exception):  # noqa: B017
        with c.websocket_connect("/api/ws?token=yok") as ws:
            ws.receive_json()
    token = c.headers["Authorization"].split()[1]
    with c.websocket_connect(f"/api/ws?token={token}") as ws:
        first = ws.receive_json()
        assert first["type"] == "snapshot" and first["twins"][0]["zone"] == "zone-A"


# --- Geçmiş, hasat, rapor (Modül 4) -------------------------------------------------------

def test_history_validates_params(ctx):
    c, _, _ = ctx
    assert c.get("/api/history?zone=zone-A&type=temperature&range=7d").status_code == 200
    assert c.get("/api/history?zone=zone-A&range=1y").status_code == 422
    assert c.get("/api/history?zone=A;DROP").status_code == 422


def test_harvest_create_and_analysis(ctx):
    c, _, _ = ctx
    body = {"zone": "zone-A", "crop": "Domates", "period_start": "2026-11-01T00:00:00Z",
            "period_end": "2026-12-01T00:00:00Z", "yield_kg": 42.5}
    assert c.post("/api/harvests", json=body).status_code == 201
    bad = body | {"period_end": "2026-10-01T00:00:00Z"}
    assert c.post("/api/harvests", json=bad).status_code == 422
    (h,) = c.get("/api/harvests").json()
    assert h["yield_kg"] == 42.5 and h["hours_out_of_range"] == 3
    assert c.delete(f"/api/harvests/{h['id']}").status_code == 204


def test_reports_csv_and_pdf(ctx):
    c, _, _ = ctx
    r = c.get("/api/reports/telemetry.csv?zone=zone-A")
    assert r.status_code == 200 and "bolge" in r.content.decode("utf-8-sig").splitlines()[0]
    r = c.get("/api/reports/summary.pdf")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert c.get("/api/reports/telemetry.csv?start=2026-01-01T00:00:00Z&end=2026-12-01T00:00:00Z"
                 ).status_code == 422                                         # 31 günden uzun


def test_reports_savings_totals_and_validation(ctx):
    c, _, _ = ctx
    r = c.get("/api/reports/savings?zone=zone-A")
    assert r.status_code == 200
    body = r.json()
    assert len(body["rows"]) == 3
    su = next(t for t in body["totals"] if t["resource"] == "su")
    assert su == {"resource": "su", "unit": "L", "actual": 60.0, "timer": 1200.0, "saved": 1140.0, "saved_pct": 95.0}
    assert c.get("/api/reports/savings?zone=A;DROP").status_code == 422
    assert c.get("/api/reports/savings?start=2026-01-01T00:00:00Z&end=2026-12-01T00:00:00Z").status_code == 422

"""Testler için bellek içi sahte depolar ve MQTT köprüsü (DB ve broker gerekmez)."""
from datetime import UTC, datetime

from app.bus import LiveHub, LiveState
from app.config import Settings
from app.deps import Repos
from sera_common import topics, validate

SETTINGS = Settings(db_dsn="unused", admin_username="admin", admin_password="test-sifre",
                    jwt_secret="test-anahtar-en-az-32-karakter-uzunlukta")


class FakeBus:
    def __init__(self) -> None:
        self.live, self.hub, self.published = LiveState(), LiveHub(), []

    def publish(self, topic, msg, retain=False):
        validate(topics.kind_of(topic), msg)          # gerçek köprü gibi sözleşmeyi doğrula
        self.published.append((topic, msg, retain))
        self.live.apply(topics.kind_of(topic), msg)


class FakeRules:
    def __init__(self, rules=()):
        self.data = {r["id"]: r for r in rules}

    def list(self):
        return sorted(self.data.values(), key=lambda r: (r.get("priority", 100), r["id"]))

    def get(self, rid):
        return self.data.get(rid)

    def create(self, r):
        if r["id"] in self.data:
            return False
        self.data[r["id"]] = r
        return True

    def update(self, r):
        if r["id"] not in self.data:
            return False
        self.data[r["id"]] = r
        return True

    def delete(self, rid):
        return self.data.pop(rid, None) is not None


class FakeZones:
    def list(self):
        return [{"zone": "zone-A", "name": "Bölge A", "crop": "Domates"}]


class FakeEvents:
    def list(self, zone, kind, limit):
        return [{"ts": "2026-12-08T12:00:00Z", "kind": "alert", "zone": "zone-A"}][:limit]


class FakeHistory:
    def series(self, zone, type_, range_):
        return [{"ts": "2026-12-08T12:00:00Z", "avg": 24.0, "min": 23.0, "max": 25.0}]

    def csv_rows(self, zone, start, end):
        return [{"ts": datetime(2026, 12, 8, 12, tzinfo=UTC), "zone": "zone-A", "type": "temperature",
                 "avg": 24.1, "min": 23.0, "max": 25.2, "n": 600}]

    def summary(self, zone, start, end):
        return {"sensors": [{"zone": "zone-A", "type": "temperature", "avg": 24.1, "min": 23, "max": 31}],
                "alerts": [{"severity": "WARNING", "n": 3}], "commands": {"by_rule": 5, "manual": 1}}
    def savings(self, zone, start, end):
        return [{"zone": "zone-A", "kind": "fan", "resource": "enerji", "unit": "kWh", "on_hours": 1.0,
                 "actual": 0.6, "timer": 6.0, "saved": 5.4, "saved_pct": 90.0},
                {"zone": "zone-A", "kind": "valve", "resource": "su", "unit": "L", "on_hours": 0.1,
                 "actual": 60.0, "timer": 600.0, "saved": 540.0, "saved_pct": 90.0},
                {"zone": "zone-B", "kind": "valve", "resource": "su", "unit": "L", "on_hours": 0.0,
                 "actual": 0.0, "timer": 600.0, "saved": 600.0, "saved_pct": 100.0}]

class FakeHarvests:
    def __init__(self):
        self.rows = []

    def list_with_climate(self, zone=None):
        return [r | {"avg_temperature": 24.5, "avg_humidity": 61.0, "avg_co2": 800, "avg_ph": 6.1,
                     "hours_out_of_range": 3, "hours_with_data": 700}
                for r in self.rows if zone in (None, r["zone"])]

    def create(self, h):
        self.rows.append(h | {"id": len(self.rows) + 1})
        return len(self.rows)

    def delete(self, hid):
        before = len(self.rows)
        self.rows = [r for r in self.rows if r["id"] != hid]
        return len(self.rows) < before


def make_repos(rules=()):
    return Repos(rules=FakeRules(rules), events=FakeEvents(), zones=FakeZones(),
                 history=FakeHistory(), harvests=FakeHarvests())

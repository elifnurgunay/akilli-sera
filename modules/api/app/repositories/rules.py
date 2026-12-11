"""Kural deposu (Repository deseni). (Sahibi: Modül 2)
Router SQL bilmez; testte InMemoryRuleRepository ile değiştirilir."""
from psycopg.types.json import Jsonb


class RuleRepository:
    def __init__(self, pool) -> None:
        self.pool = pool

    def list(self) -> list[dict]:
        with self.pool.connection() as c:
            rows = c.execute("SELECT body FROM rules "
                             "ORDER BY coalesce((body->>'priority')::int, 100), id").fetchall()
        return [r["body"] for r in rows]

    def get(self, rule_id: str) -> dict | None:
        with self.pool.connection() as c:
            row = c.execute("SELECT body FROM rules WHERE id = %s", (rule_id,)).fetchone()
        return row["body"] if row else None

    def create(self, rule: dict) -> bool:
        """Eklendiyse True, aynı id varsa False."""
        with self.pool.connection() as c:
            row = c.execute("INSERT INTO rules (id, body) VALUES (%s, %s) "
                            "ON CONFLICT (id) DO NOTHING RETURNING id",
                            (rule["id"], Jsonb(rule))).fetchone()
        return row is not None

    def update(self, rule: dict) -> bool:
        with self.pool.connection() as c:
            cur = c.execute("UPDATE rules SET body = %s, updated_at = now() WHERE id = %s",
                            (Jsonb(rule), rule["id"]))
        return cur.rowcount == 1

    def delete(self, rule_id: str) -> bool:
        with self.pool.connection() as c:
            cur = c.execute("DELETE FROM rules WHERE id = %s", (rule_id,))
        return cur.rowcount == 1

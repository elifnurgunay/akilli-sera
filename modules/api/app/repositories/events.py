"""Olay günlüğü: kural/manuel komutlar + alarmlar tek listede. (Sahibi: Modül 2)"""


class EventRepository:
    def __init__(self, pool) -> None:
        self.pool = pool

    def list(self, zone: str | None, kind: str | None, limit: int) -> list[dict]:
        sql = """
        SELECT * FROM (
            SELECT ts, 'command' AS kind, zone, actuator_id AS target,
                   action || coalesce(' ' || level::text, '') AS detail,
                   coalesce(rule_id, 'manuel: ' || issued_by) AS source,
                   reason AS message, NULL::text AS severity
            FROM commands
            UNION ALL
            SELECT ts, 'alert', zone, NULL, severity, rule_id, message, severity
            FROM alerts
        ) e
        WHERE (%(zone)s::text IS NULL OR zone = %(zone)s)
          AND (%(kind)s::text IS NULL OR kind = %(kind)s)
        ORDER BY ts DESC
        LIMIT %(limit)s"""
        with self.pool.connection() as c:
            return c.execute(sql, {"zone": zone, "kind": kind, "limit": limit}).fetchall()

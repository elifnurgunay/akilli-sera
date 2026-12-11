"""Geçmiş grafikleri ve rapor sorguları — Batch/Serving Layer okuma modeli. (Sahibi: Modül 4)

CQRS (hafif): yazma yolu ingestor, okuma yolu bu sınıf. Uzun aralıklar ham tablodan değil
hazır saatlik özetten (telemetry_hourly) okunur.
"""
from datetime import datetime

from ..db import plain

# Aralık -> (kaynak, kova büyüklüğü). Kullanıcı girdisi SQL'e doğrudan girmesin diye beyaz liste.
RANGES = {
    "24h": ("raw", "10 minutes", "24 hours"),
    "7d": ("hourly", "1 hour", "7 days"),
    "30d": ("hourly", "6 hours", "30 days"),
}


class HistoryRepository:
    def __init__(self, pool) -> None:
        self.pool = pool

    def series(self, zone: str, type_: str, range_: str) -> list[dict]:
        source, bucket, span = RANGES[range_]
        if source == "raw":
            sql = """SELECT time_bucket(%(bucket)s::interval, ts) AS ts,
                            avg(value) AS avg, min(value) AS min, max(value) AS max
                     FROM telemetry
                     WHERE zone = %(zone)s AND type = %(type)s AND ts > now() - %(span)s::interval
                     GROUP BY 1 ORDER BY 1"""
        else:
            sql = """SELECT time_bucket(%(bucket)s::interval, bucket) AS ts,
                            avg(avg_value) AS avg, min(min_value) AS min, max(max_value) AS max
                     FROM telemetry_hourly
                     WHERE zone = %(zone)s AND type = %(type)s AND bucket > now() - %(span)s::interval
                     GROUP BY 1 ORDER BY 1"""
        with self.pool.connection() as c:
            return c.execute(sql, {"bucket": bucket, "span": span, "zone": zone, "type": type_}).fetchall()

    def csv_rows(self, zone: str | None, start: datetime, end: datetime) -> list[dict]:
        sql = """SELECT time_bucket('10 minutes', ts) AS ts, zone, type,
                        round(avg(value)::numeric, 2) AS avg, round(min(value)::numeric, 2) AS min,
                        round(max(value)::numeric, 2) AS max, count(*) AS n
                 FROM telemetry
                 WHERE ts >= %(start)s AND ts < %(end)s AND (%(zone)s::text IS NULL OR zone = %(zone)s)
                 GROUP BY 1, 2, 3 ORDER BY 1, 2, 3"""
        with self.pool.connection() as c:
            return c.execute(sql, {"zone": zone, "start": start, "end": end}).fetchall()

    def summary(self, zone: str | None, start: datetime, end: datetime) -> dict:
        p = {"zone": zone, "start": start, "end": end}
        where = "%(zone)s::text IS NULL OR zone = %(zone)s"
        with self.pool.connection() as c:
            sensors = c.execute(f"""
                SELECT zone, type, round(avg(avg_value)::numeric, 2) AS avg,
                       round(min(min_value)::numeric, 2) AS min, round(max(max_value)::numeric, 2) AS max
                FROM telemetry_hourly
                WHERE bucket >= %(start)s AND bucket < %(end)s AND ({where})
                GROUP BY zone, type ORDER BY zone, type""", p).fetchall()
            alerts = c.execute(f"""
                SELECT severity, count(*) AS n FROM alerts
                WHERE ts >= %(start)s AND ts < %(end)s AND ({where})
                GROUP BY severity ORDER BY severity""", p).fetchall()
            commands = c.execute(f"""
                SELECT count(*) FILTER (WHERE rule_id IS NOT NULL) AS by_rule,
                       count(*) FILTER (WHERE issued_by IS NOT NULL) AS manual
                FROM commands WHERE ts >= %(start)s AND ts < %(end)s AND ({where})""", p).fetchone()
        return {"sensors": plain(sensors), "alerts": alerts, "commands": commands}

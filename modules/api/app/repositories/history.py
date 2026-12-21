"""Geçmiş grafikleri ve rapor sorguları — Batch/Serving Layer okuma modeli. (Sahibi: Modül 4)

CQRS (hafif): yazma yolu ingestor, okuma yolu bu sınıf. Grafikler ve CSV ham tablodan değil
hazır özetlerden okunur (Adım 3.4): 24 saat ve CSV -> telemetry_10m, 7/30 gün -> telemetry_hourly.
"""
from datetime import datetime

from ..db import plain

# Aralık -> (özet tablo, kova büyüklüğü, süre). Kullanıcı girdisi SQL'e doğrudan girmesin diye beyaz liste;
# tablo adı da yalnızca buradan gelir.
RANGES = {
    "24h": ("telemetry_10m", "10 minutes", "24 hours"),
    "7d": ("telemetry_hourly", "1 hour", "7 days"),
    "30d": ("telemetry_hourly", "6 hours", "30 days"),
}


class HistoryRepository:
    def __init__(self, pool) -> None:
        self.pool = pool

    def series(self, zone: str, type_: str, range_: str) -> list[dict]:
        table, bucket, span = RANGES[range_]
        sql = f"""SELECT time_bucket(%(bucket)s::interval, bucket) AS ts,
                         avg(avg_value) AS avg, min(min_value) AS min, max(max_value) AS max
                  FROM {table}
                  WHERE zone = %(zone)s AND type = %(type)s AND bucket > now() - %(span)s::interval
                  GROUP BY 1 ORDER BY 1"""
        with self.pool.connection() as c:
            return c.execute(sql, {"bucket": bucket, "span": span, "zone": zone, "type": type_}).fetchall()

    def csv_rows(self, zone: str | None, start: datetime, end: datetime) -> list[dict]:
        # telemetry_10m zaten 10 dakikalık kovalarda; yeniden gruplamaya gerek yok.
        sql = """SELECT bucket AS ts, zone, type,
                        round(avg_value::numeric, 2) AS avg, round(min_value::numeric, 2) AS min,
                        round(max_value::numeric, 2) AS max, n
                 FROM telemetry_10m
                 WHERE bucket >= %(start)s AND bucket < %(end)s AND (%(zone)s::text IS NULL OR zone = %(zone)s)
                 ORDER BY 1, 2, 3"""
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

    def savings(self, zone: str | None, start: datetime, end: datetime) -> list[dict]:
        """Su/enerji tasarrufu: gerçek açık kalma süresi x tüketim, sabit zamanlayıcı senaryosuyla kıyas.
        Hesap veritabanındaki savings_report() fonksiyonunda (Grafana da aynısını kullanır)."""
        with self.pool.connection() as c:
            rows = c.execute("SELECT * FROM savings_report(%(start)s, %(end)s, %(zone)s)",
                             {"zone": zone, "start": start, "end": end}).fetchall()
        return plain(rows)
"""Hasat kayıtları + iklim kıyası (verim analizi 1. aşama). (Sahibi: Modül 4)"""
from ..db import plain


class HarvestRepository:
    def __init__(self, pool) -> None:
        self.pool = pool

    def list_with_climate(self, zone: str | None = None) -> list[dict]:
        with self.pool.connection() as c:
            return plain(c.execute("""SELECT * FROM harvest_climate
                                WHERE %(zone)s::text IS NULL OR zone = %(zone)s
                                ORDER BY period_end DESC""", {"zone": zone}).fetchall())

    def create(self, h: dict) -> int:
        with self.pool.connection() as c:
            row = c.execute("""INSERT INTO harvests (zone, crop, period_start, period_end, yield_kg, note)
                               VALUES (%(zone)s, %(crop)s, %(period_start)s, %(period_end)s,
                                       %(yield_kg)s, %(note)s)
                               RETURNING id""", h).fetchone()
        return row["id"]

    def delete(self, harvest_id: int) -> bool:
        with self.pool.connection() as c:
            return c.execute("DELETE FROM harvests WHERE id = %s", (harvest_id,)).rowcount == 1

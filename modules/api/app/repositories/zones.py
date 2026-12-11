"""Bölge listesi (ad + bitki). (Sahibi: Modül 3)"""


class ZoneRepository:
    def __init__(self, pool) -> None:
        self.pool = pool

    def list(self) -> list[dict]:
        with self.pool.connection() as c:
            return c.execute("SELECT zone, name, crop FROM zones ORDER BY zone").fetchall()

"""Disk tamponu (store-and-forward). DB'ye yazılamayan satırlar burada bekler.

Python'un kendi sqlite3 modülü kullanılır: ek bağımlılık ve ek servis yok.
Dosya bir Docker volume'unda durduğu için ingestor yeniden başlasa da satırlar kaybolmaz.
Yalnızca yazıcı thread'i kullanır (tek thread), bu yüzden kilit gerekmez.
"""
import json
import logging
import os
import sqlite3

log = logging.getLogger("storage.spool")

Row = tuple[str, dict]


class Spool:
    def __init__(self, path: str, max_rows: int = 5_000_000) -> None:
        self.max_rows = max_rows
        self.dropped = 0
        if os.path.dirname(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=WAL")     # hızlı ve çökmeye dayanıklı
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._db.execute("CREATE TABLE IF NOT EXISTS spool ("
                         "id INTEGER PRIMARY KEY AUTOINCREMENT, tbl TEXT NOT NULL, row TEXT NOT NULL)")
        self._db.commit()
        n = self.count()
        if n:
            log.warning("Diskte önceki çalışmadan kalan %d satır var, DB'ye aktarılacak", n)

    def count(self) -> int:
        return self._db.execute("SELECT count(*) FROM spool").fetchone()[0]

    def push(self, rows: list[Row]) -> None:
        if not rows:
            return
        with self._db:   # tek sqlite transaction'ı
            self._db.executemany("INSERT INTO spool (tbl, row) VALUES (?, ?)",
                                 [(t, json.dumps(r, ensure_ascii=False)) for t, r in rows])
        over = self.count() - self.max_rows
        if over > 0:     # disk sınırı: en ESKİ satırları at (en yeni veri daha değerli)
            with self._db:
                self._db.execute("DELETE FROM spool WHERE id IN "
                                 "(SELECT id FROM spool ORDER BY id LIMIT ?)", (over,))
            self.dropped += over
            log.error("Disk tamponu dolu (%d satır), en eski %d satır atıldı", self.max_rows, over)

    def peek(self, n: int) -> tuple[list[int], list[Row]]:
        """En eski n satırı döndürür ama SİLMEZ: DB'ye yazıldıktan sonra delete() çağrılır."""
        cur = self._db.execute("SELECT id, tbl, row FROM spool ORDER BY id LIMIT ?", (n,))
        ids, rows = [], []
        for i, t, r in cur:
            ids.append(i)
            rows.append((t, json.loads(r)))
        return ids, rows

    def delete(self, ids: list[int]) -> None:
        if ids:
            with self._db:
                self._db.executemany("DELETE FROM spool WHERE id = ?", [(i,) for i in ids])

    def close(self) -> None:
        self._db.close()
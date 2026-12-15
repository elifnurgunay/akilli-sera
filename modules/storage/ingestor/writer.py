"""Toplu yazıcı (Repository + Producer/Consumer + Store-and-Forward).

    MQTT thread'i ──put()──► bellek kuyruğu ──► yazıcı thread'i ──► TimescaleDB (tek transaction)
                                                      │  DB kopuk
                                                      ▼
                                                 disk tamponu (Spool, sqlite) ──► DB dönünce aktarılır

- put() satırı kuyruğa koyar ve hemen döner: MQTT ağ döngüsü DB'yi hiç beklemez.
- Yazıcı, kuyruktan en fazla batch_size satır ya da flush_sec süre biriktirir ve tek
  transaction içinde yazar.
- DB koparsa parti diske yazılır; yazıcı beklemeden kuyruğu boşaltmaya devam eder.
  DB'ye artan aralıklarla (1, 2, 4 ... 30 sn) yeniden denenir; dönünce diskteki satırlar
  eskiden yeniye aktarılır.
- Partide bozuk satır varsa (DataError vb.) parti satır satır yazılır, yalnızca bozuk satır atlanır.
- Çift yazım güvenli: INSERT ... ON CONFLICT DO NOTHING (bkz. mapping.insert_sql) sayesinde
  aynı satır iki kez gelirse ikincisi yok sayılır.
"""
import logging
import queue
import threading
import time
from collections import defaultdict
from collections.abc import Callable

import psycopg

from .mapping import insert_sql
from .spool import Spool

log = logging.getLogger("storage.writer")

Row = tuple[str, dict]   # (tablo, satır)


class TelemetryWriter:
    def __init__(self, connect: Callable[[], "psycopg.Connection"], spool: Spool,
                 batch_size: int = 500, flush_sec: float = 1.0, max_queue: int = 50_000,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._connect = connect          # DI: testte sahte bağlantı verilir
        self._conn = None
        self.spool = spool
        self._clock = clock
        self.batch_size, self.flush_sec = batch_size, flush_sec
        self.queue: queue.Queue[Row] = queue.Queue(maxsize=max_queue)
        self.stats = {"written": 0, "skipped": 0, "dropped": 0, "retries": 0, "spooled": 0}
        self._down_until: float | None = None   # DB kopuksa bir sonraki deneme zamanı
        self._delay = 1.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # --- Üretici tarafı (MQTT thread'i) ------------------------------------------------
    def put(self, table: str, row: dict) -> None:
        try:
            self.queue.put_nowait((table, row))
        except queue.Full:   # yazıcı disk dahil hiçbir yere yetişemiyor: son çare
            self.stats["dropped"] += 1
            if self.stats["dropped"] % 1000 == 1:
                log.error("Kuyruk dolu (%d), satırlar düşürülüyor. Toplam düşen: %d",
                          self.queue.maxsize, self.stats["dropped"])

    # --- Tüketici tarafı (yazıcı thread'i) ----------------------------------------------
    def start(self) -> None:
        self._thread = threading.Thread(target=self.run, name="storage-writer", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 15.0) -> None:
        """Kuyrukta kalanları DB'ye (olmazsa diske) yazıp durur. compose: stop_grace_period 20s."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)
        log.info("yazıcı durdu: %s, kuyrukta: %d, diskte: %d",
                 self.stats, self.queue.qsize(), self.spool.count())

    def run(self) -> None:
        last_report = self._clock()
        while not (self._stop.is_set() and self.queue.empty()):
            batch = self._collect()
            if batch:
                self.handle_batch(batch)
            if not self._stop.is_set():
                self.drain_spool()
            if self._clock() - last_report >= 60:
                log.info("durum: %s, kuyruk: %d, disk: %d",
                         self.stats, self.queue.qsize(), self.spool.count())
                last_report = self._clock()

    def _collect(self) -> list[Row]:
        """En fazla batch_size satır ya da flush_sec süre bekler (hangisi önce olursa)."""
        batch: list[Row] = []
        deadline = self._clock() + self.flush_sec
        while len(batch) < self.batch_size:
            remaining = deadline - self._clock()
            if remaining <= 0:
                break
            try:
                batch.append(self.queue.get(timeout=remaining))
            except queue.Empty:
                break
        return batch

    def handle_batch(self, batch: list[Row]) -> None:
        """Kuyruktan gelen parti: DB'ye yaz; olmuyorsa diske."""
        if self._db_resting():
            self._to_spool(batch)
            return
        left = self.try_write(batch)
        if left:
            self._to_spool(left)

    def drain_spool(self, max_batches: int = 20) -> None:
        """DB çalışıyorsa diskteki en eski satırları aktar. Kuyruk birikmeye başlarsa durur,
        böylece canlı veri gecikmez; birikmiş veri boş zamanlarda hızla aktarılır."""
        for _ in range(max_batches):
            if self._db_resting() or self.queue.qsize() >= self.batch_size:
                return
            ids, rows = self.spool.peek(self.batch_size)
            if not rows:
                return
            left = self.try_write(rows)
            done = len(rows) - len(left)          # yazılanlar her zaman baştaki satırlardır
            self.spool.delete(ids[:done])
            if left:
                return
            if self.spool.count() == 0:
                log.info("Disk tamponu boşaldı, bekleyen tüm satırlar DB'de")

    def try_write(self, rows: list[Row]) -> list[Row]:
        """Satırları yazar. DB'ye ulaşılamazsa yazılAMAYAN satırları döndürür ([] = hepsi tamam)."""
        pending = list(rows)
        try:
            try:
                self._write_all(pending)
                self.stats["written"] += len(pending)
                pending = []
            except psycopg.OperationalError:
                raise
            except psycopg.Error as e:            # veri sorunu: hangi satır, bul
                log.warning("Partide hatalı satır var (%s), satır satır yazılıyor", e)
                self._write_individually(pending)
        except psycopg.OperationalError as e:     # bağlantı / sunucu sorunu: veri sağlam
            self._mark_down(e, len(pending))
            return pending
        self._down_until, self._delay = None, 1.0
        return []

    def _write_all(self, batch: list[Row]) -> None:
        groups: dict[tuple[str, tuple[str, ...]], list[dict]] = defaultdict(list)
        for table, row in batch:
            groups[(table, tuple(row))].append(row)
        conn = self._db()
        with conn.transaction(), conn.cursor() as cur:    # ya hepsi ya hiçbiri
            for (table, _cols), rows in groups.items():
                cur.executemany(insert_sql(table, rows[0]), rows)

    def _write_individually(self, pending: list[Row]) -> None:
        conn = self._db()
        while pending:
            table, row = pending[0]
            try:
                with conn.transaction():
                    conn.execute(insert_sql(table, row), row)
                self.stats["written"] += 1
            except psycopg.OperationalError:
                raise                                       # bağlantı gitti: kalanlar beklesin
            except psycopg.Error as e:
                self.stats["skipped"] += 1
                log.error("Hatalı satır atlandı (%s): %s %s", e, table, row)
            pending.pop(0)

    # --- DB durumu ------------------------------------------------------------------------
    def _db_resting(self) -> bool:
        return self._down_until is not None and self._clock() < self._down_until

    def _mark_down(self, e: Exception, n: int) -> None:
        self.stats["retries"] += 1
        log.warning("DB'ye yazılamadı (%s). %d satır diske alınıyor, %.0f sn sonra tekrar denenecek",
                    e, n, self._delay)
        self._reset()
        self._down_until = self._clock() + self._delay
        self._delay = min(self._delay * 2, 30.0)

    def _to_spool(self, rows: list[Row]) -> None:
        self.spool.push(rows)
        self.stats["spooled"] += len(rows)

    def _db(self):
        if self._conn is None or self._conn.closed:
            self._conn = self._connect()
            log.info("DB bağlandı")
        return self._conn

    def _reset(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:  # noqa: BLE001
                pass
        self._conn = None
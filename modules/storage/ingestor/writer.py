"""Toplu yazıcı (Repository + Producer/Consumer). Ingestor'un veritabanına tek erişim noktası.

    MQTT thread'i ──put()──► kuyruk ──► yazıcı thread'i ──► TEK transaction'da toplu INSERT

- put() satırı kuyruğa koyar ve hemen döner: MQTT ağ döngüsü DB'yi hiç beklemez.
- Yazıcı, kuyruktan en fazla batch_size satır ya da flush_sec süre biriktirir ve hepsini
  tek transaction içinde yazar (saniyede yüzlerce commit yerine ~1 commit).
- DB koparsa parti ATILMAZ: artan beklemeyle (1, 2, 4 ... 30 sn) yeniden bağlanıp tekrar dener.
- Partide bozuk bir satır varsa (DataError vb.) transaction geri alınır, parti satır satır
  yazılır ve yalnızca bozuk satır atlanır (loglanır).
- Kuyruk dolarsa yeni satır düşürülür ve sayılır (Adım 3.2'de diske taşma ile değişecek).
"""
import logging
import queue
import threading
import time
from collections import defaultdict
from collections.abc import Callable

import psycopg

from .mapping import insert_sql

log = logging.getLogger("storage.writer")

Row = tuple[str, dict]   # (tablo, satır)


class TelemetryWriter:
    def __init__(self, connect: Callable[[], "psycopg.Connection"], batch_size: int = 500,
                 flush_sec: float = 1.0, max_queue: int = 50_000,
                 sleep: Callable[[float], None] = time.sleep,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._connect = connect          # DI: testte sahte bağlantı verilir
        self._conn = None
        self._sleep, self._clock = sleep, clock
        self.batch_size, self.flush_sec = batch_size, flush_sec
        self.queue: queue.Queue[Row] = queue.Queue(maxsize=max_queue)
        self.stats = {"written": 0, "skipped": 0, "dropped": 0, "retries": 0}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # --- Üretici tarafı (MQTT thread'i) ------------------------------------------------
    def put(self, table: str, row: dict) -> None:
        try:
            self.queue.put_nowait((table, row))
        except queue.Full:
            self.stats["dropped"] += 1
            if self.stats["dropped"] % 1000 == 1:
                log.error("Kuyruk dolu (%d), satırlar düşürülüyor. Toplam düşen: %d",
                          self.queue.maxsize, self.stats["dropped"])

    # --- Tüketici tarafı (yazıcı thread'i) ----------------------------------------------
    def start(self) -> None:
        self._thread = threading.Thread(target=self.run, name="storage-writer", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 8.0) -> None:
        """Kuyrukta kalanları yazıp durur (docker stop ~10 sn bekler)."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)
        log.info("yazıcı durdu: %s, kuyrukta kalan: %d", self.stats, self.queue.qsize())

    def run(self) -> None:
        last_report = self._clock()
        while not (self._stop.is_set() and self.queue.empty()):
            batch = self._collect()
            if batch:
                self.write_batch(batch)
            if self._clock() - last_report >= 60:
                log.info("durum: %s, kuyruk: %d", self.stats, self.queue.qsize())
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

    def write_batch(self, batch: list[Row]) -> None:
        """Partiyi yazılana kadar dener. DB hatası → bekle + tekrar; veri hatası → satır satır."""
        pending = list(batch)
        one_by_one = False
        delay = 1.0
        while pending:
            try:
                if one_by_one:
                    self._write_individually(pending)      # pending'i yazdıkça boşaltır
                else:
                    self._write_all(pending)
                    self.stats["written"] += len(pending)
                    pending = []
            except psycopg.OperationalError as e:         # bağlantı / sunucu sorunu: veri sağlam
                self.stats["retries"] += 1
                log.warning("DB'ye yazılamadı (%s). %d satır bekliyor, %.0f sn sonra tekrar",
                            e, len(pending), delay)
                self._reset()
                self._sleep(delay)
                delay = min(delay * 2, 30.0)
            except psycopg.Error as e:                     # veri sorunu: hangi satır, bul
                log.warning("Partide hatalı satır var (%s), satır satır yazılıyor", e)
                one_by_one = True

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

    # --- Bağlantı ------------------------------------------------------------------------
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
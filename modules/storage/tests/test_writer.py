"""TelemetryWriter testleri: gerçek DB yerine sahte bağlantı (DI)."""
import contextlib

import psycopg

from ingestor.writer import TelemetryWriter


class FakeConn:
    """psycopg.Connection'ın writer'ın kullandığı kadarını taklit eder."""

    def __init__(self, db, fail_executemany=None, bad_value=None):
        self.db, self.closed = db, False
        self.fail_executemany = fail_executemany   # executemany'de fırlatılacak hata
        self.bad_value = bad_value                 # bu değeri içeren satır DataError verir

    @contextlib.contextmanager
    def transaction(self):
        staged = []
        self._staged = staged
        yield
        self.db["rows"].extend(staged)            # hata yoksa commit
        self.db["commits"] += 1

    @contextlib.contextmanager
    def cursor(self):
        yield self

    def _insert(self, row):
        if self.bad_value is not None and self.bad_value in row.values():
            raise psycopg.DataError("geçersiz değer")
        self._staged.append(row)

    def executemany(self, sql, rows):
        if self.fail_executemany:
            raise self.fail_executemany
        for r in rows:
            self._insert(r)

    def execute(self, sql, row):
        self._insert(row)

    def close(self):
        self.closed = True


def make_writer(conns, **kw):
    """conns: sırayla döndürülecek bağlantılar veya fırlatılacak hatalar."""
    db = {"rows": [], "commits": 0}
    seq = iter(conns)
    sleeps = []

    def connect():
        c = next(seq)
        if isinstance(c, Exception):
            raise c
        return c(db)

    w = TelemetryWriter(connect, sleep=sleeps.append, **kw)
    return w, db, sleeps


def tele(v):
    return ("telemetry", {"ts": "2026-12-15T12:00:00Z", "sensor_id": "s", "value": v})


def test_batch_is_written_in_one_transaction_grouped_by_table():
    w, db, _ = make_writer([FakeConn])
    batch = [tele(1), tele(2), ("alerts", {"ts": "t", "alert_id": "a"}), tele(3)]
    w.write_batch(batch)
    assert db["commits"] == 1 and len(db["rows"]) == 4
    assert w.stats["written"] == 4


def test_db_outage_does_not_lose_rows():
    down = psycopg.OperationalError("bağlantı yok")
    w, db, sleeps = make_writer([down, down, FakeConn])
    w.write_batch([tele(1), tele(2)])
    assert len(db["rows"]) == 2 and w.stats["retries"] == 2
    assert sleeps == [1.0, 2.0]                     # artan bekleme


def test_connection_lost_during_write_retries_whole_batch():
    w, db, _ = make_writer([lambda d: FakeConn(d, fail_executemany=psycopg.OperationalError("koptu")),
                            FakeConn])
    w.write_batch([tele(1), tele(2)])
    assert len(db["rows"]) == 2 and db["commits"] == 1   # ilk deneme geri alındı, tekrar yok


def test_bad_row_is_skipped_others_are_written():
    w, db, _ = make_writer([lambda d: FakeConn(d, fail_executemany=psycopg.DataError("x"),
                                               bad_value="bozuk")])
    w.write_batch([tele(1), tele("bozuk"), tele(3)])
    assert [r["value"] for r in db["rows"]] == [1, 3]
    assert w.stats == {"written": 2, "skipped": 1, "dropped": 0, "retries": 0}


def test_full_queue_drops_and_counts():
    w, _, _ = make_writer([FakeConn], max_queue=2)
    for i in range(5):
        w.put(*tele(i))
    assert w.queue.qsize() == 2 and w.stats["dropped"] == 3


def test_collect_respects_batch_size():
    w, _, _ = make_writer([FakeConn], batch_size=3, flush_sec=0.05)
    for i in range(7):
        w.put(*tele(i))
    assert [len(w._collect()) for _ in range(4)] == [3, 3, 1, 0]


def test_stop_flushes_remaining_rows():
    w, db, _ = make_writer([FakeConn], flush_sec=0.05)
    for i in range(10):
        w.put(*tele(i))
    w.start()
    w.stop()
    assert len(db["rows"]) == 10 and w.queue.empty()
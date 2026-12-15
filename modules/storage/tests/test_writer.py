"""TelemetryWriter + Spool testleri: gerçek DB yerine sahte bağlantı (DI), disk için geçici sqlite."""
import contextlib

import psycopg
import pytest

from ingestor.spool import Spool
from ingestor.writer import TelemetryWriter


class FakeConn:
    """psycopg.Connection'ın writer'ın kullandığı kadarını taklit eder."""

    def __init__(self, db, fail_executemany=None, bad_value=None):
        self.db, self.closed = db, False
        self.fail_executemany = fail_executemany   # executemany'de fırlatılacak hata
        self.bad_value = bad_value                 # bu değeri içeren satır DataError verir

    @contextlib.contextmanager
    def transaction(self):
        self._staged = []
        yield
        self.db["rows"].extend(self._staged)       # hata yoksa commit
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


DOWN = psycopg.OperationalError("bağlantı yok")


@pytest.fixture
def make_writer(tmp_path):
    def factory(conns, **kw):
        """conns: sırayla döndürülecek bağlantı sınıfları veya fırlatılacak hatalar."""
        db = {"rows": [], "commits": 0}
        seq = iter(conns)
        clock = [0.0]

        def connect():
            c = next(seq)
            if isinstance(c, Exception):
                raise c
            return c(db)

        spool = Spool(str(tmp_path / "spool.db"), max_rows=kw.pop("max_rows", 1000))
        w = TelemetryWriter(connect, spool, clock=lambda: clock[0], **kw)
        return w, db, clock
    return factory


def tele(v):
    return ("telemetry", {"ts": "2026-12-15T12:00:00Z", "sensor_id": "s", "value": v})


def test_batch_is_written_in_one_transaction_grouped_by_table(make_writer):
    w, db, _ = make_writer([FakeConn])
    w.handle_batch([tele(1), tele(2), ("alerts", {"ts": "t", "alert_id": "a"}), tele(3)])
    assert db["commits"] == 1 and len(db["rows"]) == 4
    assert w.stats["written"] == 4 and w.spool.count() == 0


def test_db_outage_moves_batch_to_disk_and_drains_when_db_returns(make_writer):
    w, db, clock = make_writer([DOWN, FakeConn])
    w.handle_batch([tele(1), tele(2)])                 # DB yok -> diske
    assert w.spool.count() == 2 and db["rows"] == []
    w.handle_batch([tele(3)])                          # bekleme süresinde: DB denenmeden diske
    assert w.spool.count() == 3 and w.stats["retries"] == 1
    clock[0] = 1.0                                     # 1 sn sonra yeniden dene
    w.drain_spool()
    assert [r["value"] for r in db["rows"]] == [1, 2, 3]   # eskiden yeniye, kayıpsız
    assert w.spool.count() == 0


def test_backoff_doubles_up_to_30_sec(make_writer):
    w, _, clock = make_writer([DOWN] * 10)
    waits = []
    for _ in range(7):
        w.handle_batch([tele(1)])
        waits.append(w._down_until - clock[0])
        clock[0] = w._down_until
    assert waits == [1, 2, 4, 8, 16, 30, 30]


def test_connection_lost_during_write_keeps_whole_batch(make_writer):
    w, db, clock = make_writer([lambda d: FakeConn(d, fail_executemany=psycopg.OperationalError("koptu")),
                                FakeConn])
    w.handle_batch([tele(1), tele(2)])
    assert db["rows"] == [] and w.spool.count() == 2   # transaction geri alındı, diskte
    clock[0] = 1.0
    w.drain_spool()
    assert len(db["rows"]) == 2 and db["commits"] == 1


def test_bad_row_is_skipped_others_are_written(make_writer):
    w, db, _ = make_writer([lambda d: FakeConn(d, fail_executemany=psycopg.DataError("x"),
                                               bad_value="bozuk")])
    w.handle_batch([tele(1), tele("bozuk"), tele(3)])
    assert [r["value"] for r in db["rows"]] == [1, 3]
    assert w.stats["written"] == 2 and w.stats["skipped"] == 1 and w.spool.count() == 0


def test_spool_survives_restart(tmp_path):
    path = str(tmp_path / "spool.db")
    s1 = Spool(path)
    s1.push([tele(1), tele(2)])
    s1.close()
    s2 = Spool(path)                                    # ingestor yeniden başladı
    ids, rows = s2.peek(10)
    assert [r["value"] for _, r in rows] == [1, 2]
    s2.delete(ids)
    assert s2.count() == 0


def test_spool_limit_drops_oldest(tmp_path):
    s = Spool(str(tmp_path / "spool.db"), max_rows=3)
    s.push([tele(i) for i in range(5)])
    _, rows = s.peek(10)
    assert [r["value"] for _, r in rows] == [2, 3, 4] and s.dropped == 2


def test_full_queue_drops_and_counts(make_writer):
    w, _, _ = make_writer([FakeConn], max_queue=2)
    for i in range(5):
        w.put(*tele(i))
    assert w.queue.qsize() == 2 and w.stats["dropped"] == 3


def test_stop_flushes_remaining_rows(tmp_path):
    db = {"rows": [], "commits": 0}
    w = TelemetryWriter(lambda: FakeConn(db), Spool(str(tmp_path / "s.db")), flush_sec=0.05)
    for i in range(10):
        w.put(*tele(i))
    w.start()
    w.stop()
    assert len(db["rows"]) == 10 and w.queue.empty()


def test_stop_while_db_down_keeps_rows_on_disk(tmp_path):
    def down():
        raise DOWN
    w = TelemetryWriter(down, Spool(str(tmp_path / "s.db")), flush_sec=0.05)
    for i in range(10):
        w.put(*tele(i))
    w.start()
    w.stop()
    assert w.spool.count() == 10                        # bir sonraki açılışta aktarılacak
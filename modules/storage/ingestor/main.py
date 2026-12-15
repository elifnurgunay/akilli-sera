"""python -m ingestor.main [--dry-run]"""
import argparse
import logging
import os
import signal

from sera_common import iter_jsonl, load_sample, topics

from .mapping import insert_sql, to_row

log = logging.getLogger("storage")

SUBSCRIPTIONS = [
    (topics.TELEMETRY_ALL, 1),   # QoS 1: kalıcı oturumda broker bizim için saklasın
    (topics.COMMAND_ALL, 1),
    (topics.ACTUATOR_STATE_ALL, 1),
    (topics.ALERT_ALL, 1),
]


def dry_run() -> None:
    msgs = [(topics.telemetry(m["zone"], m["type"], m["sensorId"]), m)
            for m in iter_jsonl("telemetry_stream_drought")][:4]
    c = load_sample("command")
    msgs.append((topics.command(c["zone"], c["actuatorId"]), c))
    a = load_sample("alert")
    msgs.append((topics.alert(a["zone"]), a))
    for topic, m in msgs:
        table, row = to_row(topic, m)
        print(insert_sql(table, row), row)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    if args.dry_run:
        return dry_run()

    import psycopg

    from sera_common.mqtt import connect, make_client, subscribe_json

    from .spool import Spool
    from .writer import TelemetryWriter

    dsn = os.environ["DB_DSN"]  # şifre koda yazılmaz: .env -> docker-compose -> DB_DSN
    spool = Spool(os.getenv("STORAGE_SPOOL_PATH", "/app/spool/spool.db"),
                  max_rows=int(os.getenv("STORAGE_SPOOL_MAX_ROWS", "5000000")))
    writer = TelemetryWriter(
        connect=lambda: psycopg.connect(dsn, autocommit=True, connect_timeout=5),
        spool=spool,
        batch_size=int(os.getenv("STORAGE_BATCH_SIZE", "500")),
        flush_sec=float(os.getenv("STORAGE_FLUSH_SEC", "1.0")),
        max_queue=int(os.getenv("STORAGE_MAX_QUEUE", "50000")),
    )
    writer.start()

    # Kalıcı oturum: ingestor kapalıyken gelen mesajları broker saklar, açılınca teslim eder
    client = make_client("storage", persistent=True)

    def handle(topic: str, m: dict) -> None:
        mapped = to_row(topic, m)
        if mapped is not None:
            writer.put(*mapped)       # sadece kuyruğa koyar, DB'yi beklemez

    # docker stop -> SIGTERM: MQTT'den ayrıl, kuyrukta kalanları yaz, çık
    signal.signal(signal.SIGTERM, lambda *_: client.disconnect())

    subscribe_json(client, SUBSCRIPTIONS, handle)
    connect(client)
    try:
        client.loop_forever()
    except KeyboardInterrupt:
        client.disconnect()
    finally:
        writer.stop()
        spool.close()


if __name__ == "__main__":
    main()
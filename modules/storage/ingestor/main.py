"""python -m ingestor.main [--dry-run]"""
import argparse
import logging
import os
import time

from sera_common import iter_jsonl, load_sample, topics

from .mapping import insert_sql, to_row

log = logging.getLogger("storage")

SUBSCRIPTIONS = [
    (topics.TELEMETRY_ALL, 0),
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

    dsn = os.environ["DB_DSN"]  # şifre koda yazılmaz: .env -> docker-compose -> DB_DSN
    state = {"conn": None}

    def db():
        """Bağlantı yoksa / koptuysa yeniden bağlanır."""
        if state["conn"] is None or state["conn"].closed:
            state["conn"] = psycopg.connect(dsn, autocommit=True)
            log.info("DB bağlandı")
        return state["conn"]

    client = make_client("storage")

    def handle(topic: str, m: dict) -> None:
        mapped = to_row(topic, m)
        if mapped is None:
            return
        table, row = mapped
        # TODO(storage): toplu yazma (tampon + executemany/COPY), kopukken mesajları tamponla
        for attempt in (1, 2):
            try:
                db().execute(insert_sql(table, row), row)
                return
            except psycopg.OperationalError as e:
                log.warning("DB hatası (%s), yeniden bağlanılıyor (deneme %d)", e, attempt)
                state["conn"] = None
                time.sleep(1)
        log.error("Mesaj yazılamadı, atlandı: %s", topic)

    subscribe_json(client, SUBSCRIPTIONS, handle)
    connect(client)
    client.loop_forever()


if __name__ == "__main__":
    main()

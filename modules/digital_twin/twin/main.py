"""python -m twin.main [--demo]"""
import argparse
import json
import logging
import os
import time

from sera_common import ZONES, iter_jsonl, load_sample, topics, validate

from .model import Greenhouse

log = logging.getLogger("digital-twin")


def demo() -> None:
    gh = Greenhouse(ZONES)
    for t in iter_jsonl("telemetry_stream_drought"):
        gh.on_telemetry(t)
    for topic, msg in gh.on_command(load_sample("command")):
        validate("actuator_state", msg)
        print(topic, json.dumps(msg, ensure_ascii=False))
    topic, snap = gh.snapshots()[0]
    validate("twin_state", snap)
    print(topic, json.dumps(snap, ensure_ascii=False, indent=2))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--demo", action="store_true")
    p.add_argument("--publish-every", type=float, default=float(os.getenv("TWIN_PUBLISH_SEC", "2")))
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    if args.demo:
        return demo()

    from sera_common.mqtt import connect, make_client, publish_json, subscribe_json
    gh = Greenhouse(ZONES)
    client = make_client("digital-twin")

    def handle(topic: str, msg: dict) -> None:
        kind = topics.kind_of(topic)
        if kind == "telemetry":
            gh.on_telemetry(msg)
        elif kind in ("command", "actuator_mode"):
            out = gh.on_command(msg) if kind == "command" else gh.on_mode(msg)
            for t, m in out:
                publish_json(client, t, m, qos=1, retain=True)
                log.info("aktüatör %s -> %s (%s)", m["actuatorId"], m["state"], m["mode"])

    subscribe_json(client, [(topics.TELEMETRY_ALL, 0), (topics.COMMAND_ALL, 1),
                            (topics.MODE_ALL, 1)], handle)
    connect(client)
    client.loop_start()
    while True:
        time.sleep(args.publish_every)
        for t, m in gh.tick():
            publish_json(client, t, m, qos=1, retain=True)
        for t, m in gh.snapshots():
            publish_json(client, t, m, retain=True)


if __name__ == "__main__":
    main()

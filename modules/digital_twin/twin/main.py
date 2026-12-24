"""python -m twin.main [--demo]"""
import argparse
import json
import logging
import os
import threading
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
    gh = Greenhouse(ZONES,
                    stale_sec=float(os.getenv("TWIN_STALE_SEC", "30")),
                    verify_sec=float(os.getenv("TWIN_VERIFY_SEC", "60")),
                    fault_after=int(os.getenv("TWIN_FAULT_AFTER", "3")),
                    manual_grace_sec=float(os.getenv("TWIN_MANUAL_GRACE_SEC", "20")))
    client = make_client("digital-twin")
    lock = threading.Lock()   # MQTT mesajları ayrı thread'de gelir, tick() ana thread'de çalışır

    def send(out) -> None:
        for t, m in out:
            if topics.kind_of(t) == "alert":
                publish_json(client, t, m, qos=1)              # alarm olaydır, saklanmaz
            else:
                publish_json(client, t, m, qos=1, retain=True)  # durum: son hali saklanır
                if "state" in m:
                    log.info("aktüatör %s -> %s (%s)", m["actuatorId"], m["state"], m["mode"])

    handlers = {"command": gh.on_command, "actuator_mode": gh.on_mode, "actuator_fault": gh.on_fault}

    def handle(topic: str, msg: dict) -> None:
        kind = topics.kind_of(topic)
        with lock:
            if kind == "telemetry":
                gh.on_telemetry(msg)
                return
            out = handlers[kind](msg) if kind in handlers else []
        send(out)

    subscribe_json(client, [(topics.TELEMETRY_ALL, 0), (topics.COMMAND_ALL, 1),
                            (topics.MODE_ALL, 1), (topics.FAULT_ALL, 1)], handle)
    connect(client)
    client.loop_start()
    first = True
    while True:
        time.sleep(args.publish_every)     # ilk turda saklı mod mesajları (MANUAL) gelmiş olur
        with lock:
            out, snaps = gh.tick(), gh.snapshots()
            if first:
                out, first = gh.actuator_states() + out, False
        send(out)
        for t, m in snaps:
            publish_json(client, t, m, retain=True)


if __name__ == "__main__":
    main()

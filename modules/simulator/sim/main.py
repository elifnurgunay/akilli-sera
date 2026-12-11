"""Simülatör giriş noktası.

python -m sim.main --dry-run --sensors-per-type 2 --ticks 3
"""
import argparse
import json
import logging
import os
import time

from sera_common import SENSOR_TYPES, ZONES, validate

from .scenarios import SCENARIOS
from .sensors import build_fleet

log = logging.getLogger("simulator")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--scenario", default=os.getenv("SIM_SCENARIO", "normal"), choices=SCENARIOS)
    p.add_argument("--sensors-per-type", type=int, default=int(os.getenv("SIM_SENSORS_PER_TYPE", "5")))
    p.add_argument("--interval", type=float, default=float(os.getenv("SIM_INTERVAL_SEC", "1.0")))
    p.add_argument("--ticks", type=int, default=0, help="0 = sonsuz")
    p.add_argument("--dry-run", action="store_true", help="MQTT yerine stdout'a JSONL bas")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")

    fleet = build_fleet(ZONES, SENSOR_TYPES, args.sensors_per_type)
    scenario = SCENARIOS[args.scenario]
    log.info("%d sensör, senaryo=%s", len(fleet), args.scenario)

    client = None
    if not args.dry_run:
        from sera_common.mqtt import connect, make_client, publish_json
        client = make_client("simulator")
        connect(client)
        client.loop_start()
        # TODO(simulator): aktüatör geri beslemesi için sera/actuator/+/+/state'e abone ol

    tick = 0
    while args.ticks == 0 or tick < args.ticks:
        scenario(fleet, tick)
        for s in fleet:
            s.step()
            msg = s.read()
            if client is None:
                validate("telemetry", msg)
                print(json.dumps(msg, ensure_ascii=False))
            else:
                publish_json(client, s.topic, msg)
        tick += 1
        time.sleep(args.interval if not args.dry_run else 0)


if __name__ == "__main__":
    main()

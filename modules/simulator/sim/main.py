"""Simülatör giriş noktası.

python -m sim.main --dry-run --sensors-per-type 2 --ticks 3
"""
import argparse
import inspect
import json
import logging
import os
import time

from sera_common import SENSOR_TYPES, ZONES, topics, validate

from .scenarios import SCENARIOS
from .sensors import build_fleet

log = logging.getLogger("simulator")


def _apply_scenario(scenario_fn, fleet, tick: int, actuator_states: dict[str, dict[str, dict]]) -> None:
    """Senaryo fonksiyonu zone_actuators parametresi kabul ediyorsa iletir."""
    params = inspect.signature(scenario_fn).parameters
    if "zone_actuators" in params:
        scenario_fn(fleet, tick, zone_actuators=actuator_states)
    else:
        scenario_fn(fleet, tick)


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
    actuator_states: dict[str, dict[str, dict]] = {}
    log.info("%d sensör, senaryo=%s", len(fleet), args.scenario)

    client = None
    publish_json = None
    if not args.dry_run:
        from sera_common.mqtt import connect, make_client, subscribe_json
        from sera_common.mqtt import publish_json as _publish_json

        publish_json = _publish_json
        client = make_client("simulator")

        def on_state(_topic: str, msg: dict) -> None:
            actuator_states.setdefault(msg["zone"], {})[msg["actuatorId"]] = msg

        subscribe_json(client, [(topics.ACTUATOR_STATE_ALL, 1)], on_state)
        connect(client)
        log.info("Aktüatör durum konusuna abone olundu: %s", topics.ACTUATOR_STATE_ALL)
        client.loop_start()

    tick = 0
    try:
        while args.ticks == 0 or tick < args.ticks:
            _apply_scenario(scenario, fleet, tick, actuator_states)
            for s in fleet:
                s.step(tick=tick, zone_actuators=actuator_states.get(s.zone, {}))
                msg = s.read()
                validate("telemetry", msg)
                if client is None:
                    print(json.dumps(msg, ensure_ascii=False))
                else:
                    publish_json(client, s.topic, msg)
            tick += 1
            time.sleep(args.interval if not args.dry_run else 0)
    except KeyboardInterrupt:
        log.info("Simülatör durduruldu (Ctrl+C).")
    finally:
        if client is not None:
            client.loop_stop()
            client.disconnect()


if __name__ == "__main__":
    main()
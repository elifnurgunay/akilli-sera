"""python -m engine.main [--replay drought] [--rules rules/]"""
import argparse
import json
import logging
import os
from pathlib import Path

from sera_common import iter_jsonl, topics, validate

from .core import RuleEngine
from .rules import load_rules, validate_rules

log = logging.getLogger("rule-engine")
DEFAULT_RULES = Path(__file__).resolve().parent.parent / "rules"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--rules", default=os.getenv("RULES_DIR", str(DEFAULT_RULES)))
    p.add_argument("--replay", help="contracts/samples/telemetry_stream_<ad>.jsonl dosyasını MQTT'siz işle")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")

    rules = load_rules(args.rules)
    engine = RuleEngine(rules)
    log.info("dosyadan %d aktif kural yüklendi: %s", len(engine.rules), [r["id"] for r in engine.rules])

    if args.replay:
        for t in iter_jsonl(f"telemetry_stream_{args.replay}"):
            for topic, msg in engine.on_telemetry(t):
                validate(topics.kind_of(topic), msg)
                print(topic, json.dumps(msg, ensure_ascii=False))
        return

    from sera_common.mqtt import connect, make_client, publish_json, subscribe_json
    client = make_client("rule-engine")

    def handle(topic: str, msg: dict) -> None:
        if topics.kind_of(topic) == "rule_set":
            # Observer / hot reload: dashboard'dan kural değişti
            try:
                engine.set_rules(validate_rules(msg["rules"]))
            except Exception as e:  # noqa: BLE001
                log.error("Geçersiz kural seti reddedildi, eski kurallar sürüyor: %s", e)
                return
            log.info("kural seti güncellendi: %s", [r["id"] for r in engine.rules])
            return
        for out_topic, out in engine.on_telemetry(msg):
            publish_json(client, out_topic, out, qos=1)
            log.info("→ %s %s", out_topic, out.get("action") or out.get("severity"))

    subscribe_json(client, [(topics.TELEMETRY_ALL, 0), (topics.CONFIG_RULES, 1)], handle)
    connect(client)
    client.loop_forever()


if __name__ == "__main__":
    main()

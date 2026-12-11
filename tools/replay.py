"""contracts/samples/<ad>.jsonl dosyasındaki telemetri akışını broker'a oynatır.

python tools/replay.py telemetry_stream_drought --interval 0.2 --loop
"""
import argparse
import time

from sera_common import iter_jsonl, now_iso, topics
from sera_common.mqtt import connect, make_client, publish_json

p = argparse.ArgumentParser()
p.add_argument("name", nargs="?", default="telemetry_stream_drought")
p.add_argument("--interval", type=float, default=0.2)
p.add_argument("--loop", action="store_true")
args = p.parse_args()

c = make_client("replay")
connect(c)
c.loop_start()
while True:
    for m in iter_jsonl(args.name):
        m["ts"] = now_iso()  # canlı görünsün
        publish_json(c, topics.telemetry(m["zone"], m["type"], m["sensorId"]), m)
        time.sleep(args.interval)
    if not args.loop:
        break
time.sleep(0.5)

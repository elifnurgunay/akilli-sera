"""Broker'daki mesajları canlı izler ve şemaya uymayanları işaretler.

python tools/mqtt_tail.py                 # sera/#
python tools/mqtt_tail.py 'sera/command/#'
"""
import json
import sys

from sera_common import is_valid, topics
from sera_common.mqtt import connect, make_client

pattern = sys.argv[1] if len(sys.argv) > 1 else "sera/#"
c = make_client("tail")


def on_connect(cl, u, f, rc, props):
    cl.subscribe(pattern)
    print("dinleniyor:", pattern)


def on_message(cl, u, m):
    try:
        payload = json.loads(m.payload)
        ok = is_valid(topics.kind_of(m.topic), payload)
    except Exception:  # noqa: BLE001
        payload, ok = m.payload, False
    print(("✓ " if ok else "✗ ŞEMA DIŞI ") + m.topic, payload)


c.on_connect, c.on_message = on_connect, on_message
connect(c)
c.loop_forever()

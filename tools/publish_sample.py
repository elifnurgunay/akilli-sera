"""Örnek bir mesajı broker'a yayınlar (diğer modül hazır değilken test için).

python tools/publish_sample.py command
python tools/publish_sample.py telemetry
python tools/publish_sample.py alert
python tools/publish_sample.py command__manual
python tools/publish_sample.py actuator_mode
python tools/publish_sample.py actuator_fault          # zone-A vanasını arızalı yapar
python tools/publish_sample.py actuator_fault__repair  # onarır
"""
import sys
import time

from sera_common import load_sample, topics
from sera_common.mqtt import connect, make_client, publish_json

TOPIC_FOR = {
    "telemetry": lambda m: topics.telemetry(m["zone"], m["type"], m["sensorId"]),
    "command": lambda m: topics.command(m["zone"], m["actuatorId"]),
    "actuator_state": lambda m: topics.actuator_state(m["zone"], m["actuatorId"]),
    "twin_state": lambda m: topics.twin_state(m["zone"]),
    "alert": lambda m: topics.alert(m["zone"]),
    "actuator_mode": lambda m: topics.mode(m["zone"], m["actuatorId"]),
    "rule_set": lambda m: topics.CONFIG_RULES,
    "actuator_fault": lambda m: topics.fault(m["zone"], m["actuatorId"]),
}

if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "telemetry"
    msg = load_sample(name)
    c = make_client("publish-sample")
    connect(c)
    c.loop_start()
    topic = TOPIC_FOR[name.split("__")[0]](msg)
    publish_json(c, topic, msg, qos=1)
    time.sleep(0.5)
    c.loop_stop()
    c.disconnect()
    print("yayınlandı:", topic)

"""MQTT köprüsü: API ile olay yolu arasındaki tek bağlantı. (Sahibi: Modül 3)

- Yayınlama: komut, mod, kural seti (hepsi sözleşmeye göre doğrulanarak; Facade = sera_common)
- Dinleme: ikiz/aktüatör durumu ve alarmlar → bellekte son durum + WebSocket istemcilerine yayın
  (Observer: paho thread'i olayı asyncio döngüsüne güvenli şekilde aktarır)
"""
import asyncio
import logging

from sera_common import topics

log = logging.getLogger("api.bus")


class LiveHub:
    """WebSocket abonelerine olay dağıtır (her istemci için bir asyncio.Queue)."""

    def __init__(self) -> None:
        self._queues: set[asyncio.Queue] = set()
        self.loop: asyncio.AbstractEventLoop | None = None

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=500)
        self._queues.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._queues.discard(q)

    def _broadcast(self, event: dict) -> None:
        for q in list(self._queues):
            if q.full():          # yavaş istemci: en eskiyi at, sistemi bekletme
                q.get_nowait()
            q.put_nowait(event)

    def publish_threadsafe(self, event: dict) -> None:
        if self.loop is not None:
            self.loop.call_soon_threadsafe(self._broadcast, event)


class LiveState:
    """Son ikiz görüntüleri ve aktüatör modları (dashboard ilk açılışta buradan okur)."""

    def __init__(self) -> None:
        self.twins: dict[str, dict] = {}
        self.modes: dict[str, str] = {}     # actuatorId -> AUTO | MANUAL

    def apply(self, kind: str, msg: dict) -> None:
        if kind == "twin_state":
            self.twins[msg["zone"]] = msg
            for aid, a in msg["actuators"].items():
                if "mode" in a:
                    self.modes[aid] = a["mode"]
        elif kind == "actuator_state" and "mode" in msg:
            self.modes[msg["actuatorId"]] = msg["mode"]
        elif kind == "actuator_mode":
            self.modes[msg["actuatorId"]] = msg["mode"]

    def mode_of(self, actuator_id: str) -> str:
        return self.modes.get(actuator_id, "AUTO")


class MqttBus:
    def __init__(self) -> None:
        self.live = LiveState()
        self.hub = LiveHub()
        self._client = None

    def start(self) -> None:
        from sera_common.mqtt import connect, make_client, subscribe_json
        self.hub.loop = asyncio.get_running_loop()
        self._client = make_client("api")

        def handle(topic: str, msg: dict) -> None:
            kind = topics.kind_of(topic)
            self.live.apply(kind, msg)
            self.hub.publish_threadsafe({"type": kind, "data": msg})

        subscribe_json(self._client, [(topics.TWIN_STATE_ALL, 0), (topics.ACTUATOR_STATE_ALL, 1),
                                      (topics.ALERT_ALL, 1), (topics.MODE_ALL, 1)], handle)
        connect(self._client)
        self._client.loop_start()

    def stop(self) -> None:
        if self._client is not None:
            self._client.loop_stop()
            self._client.disconnect()

    def publish(self, topic: str, msg: dict, retain: bool = False) -> None:
        from sera_common.mqtt import publish_json
        publish_json(self._client, topic, msg, qos=1, retain=retain)
        # kendi yayınladığımız modu da hemen yansıt (broker'dan dönüşü beklemeden)
        kind = topics.kind_of(topic)
        self.live.apply(kind, msg)

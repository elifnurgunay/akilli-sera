"""Ortak MQTT yardımcıları (paho-mqtt 2.x)."""
import json
import logging
import os
import time
from collections.abc import Callable

import paho.mqtt.client as mqtt

from .schema import validate
from .topics import kind_of

log = logging.getLogger("sera.mqtt")

MessageHandler = Callable[[str, dict], None]


def make_client(name: str, persistent: bool = False) -> mqtt.Client:
    """persistent=True: sabit client_id + clean_session=False. Broker, istemci kapalıyken gelen
    mesajları saklar ve yeniden bağlanınca teslim eder (bkz. infra/mosquitto/mosquitto.conf).
    Aynı client_id ile iki istemci açılırsa birbirini düşürür: kalıcı istemciden tek örnek çalıştırın."""
    if persistent:
        return mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                           client_id=os.getenv("MQTT_CLIENT_ID", name), clean_session=False)
    return mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"{name}-{os.getpid()}")

def _apply_credentials(client: mqtt.Client) -> None:
    """Kullanıcı adı/şifre ve (istenirse) TLS ayarı. Değerler yalnızca ortam değişkeninden gelir.

    MQTT_USERNAME / MQTT_PASSWORD : broker kullanıcısı (bkz. infra/mosquitto/acl)
    MQTT_TLS=1                    : şifreli bağlantı (bulut broker'ı için; MQTT_PORT genelde 8883)
    MQTT_CA_FILE                  : özel CA sertifikası (boşsa sistemin sertifikaları)
    """
    user = os.getenv("MQTT_USERNAME")
    if user:
        client.username_pw_set(user, os.getenv("MQTT_PASSWORD", ""))
    else:
        log.warning("MQTT_USERNAME tanımlı değil: broker anonim bağlantıyı reddedecek")
    if os.getenv("MQTT_TLS", "0") == "1":
        client.tls_set(ca_certs=os.getenv("MQTT_CA_FILE") or None)

def connect(client: mqtt.Client, max_wait_sec: float = 60.0) -> None:
    """Broker'a bağlanır. Broker henüz açılmadıysa (docker compose sırası) artan
    aralıklarla tekrar dener. Bağlantı sonradan koparsa paho kendisi yeniden bağlanır
    (reconnect_delay_set) ve on_connect içinde abonelikler yenilenir."""
    host = os.getenv("MQTT_HOST", "localhost")
    port = int(os.getenv("MQTT_PORT", "1883"))
    _apply_credentials(client)
    client.reconnect_delay_set(min_delay=1, max_delay=30)
    delay, waited = 1.0, 0.0
    while True:
        try:
            log.info("MQTT'ye bağlanılıyor %s:%s", host, port)
            client.connect(host, port, keepalive=30)
            return
        except OSError as e:
            if waited >= max_wait_sec:
                raise
            log.warning("Broker'a ulaşılamadı (%s), %.0f sn sonra tekrar denenecek", e, delay)
            time.sleep(delay)
            waited += delay
            delay = min(delay * 2, 10.0)


def publish_json(client: mqtt.Client, topic: str, msg: dict, qos: int = 0,
                 retain: bool = False, check: bool = True) -> None:
    """Mesajı (varsayılan olarak) şemaya göre doğrulayıp yayınlar."""
    if check:
        validate(kind_of(topic), msg)
    client.publish(topic, json.dumps(msg, ensure_ascii=False), qos=qos, retain=retain)


def subscribe_json(client: mqtt.Client, topics: list[tuple[str, int]],
                   handler: MessageHandler, check: bool = True) -> None:
    """Bağlanınca abone olur; gelen her geçerli mesaj için handler(topic, dict) çağrılır.
    Şemaya uymayan mesajlar loglanıp atlanır (sistemi düşürmez)."""

    def on_connect(c, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            log.error("Broker bağlantıyı reddetti: %s (kullanıcı adı/şifre veya ACL'i kontrol edin)",
                      reason_code)
            return
        log.info("Bağlandı (%s), abone olunuyor: %s", reason_code, [t for t, _ in topics])
        c.subscribe(topics)

    def on_message(c, userdata, m):
        try:
            payload = json.loads(m.payload)
            if check:
                validate(kind_of(m.topic), payload)
        except Exception as e:  # noqa: BLE001
            log.warning("Geçersiz mesaj atlandı topic=%s hata=%s", m.topic, e)
            return
        try:
            handler(m.topic, payload)
        except Exception:  # noqa: BLE001
            log.exception("Handler hatası topic=%s", m.topic)

    client.on_connect = on_connect
    client.on_message = on_message

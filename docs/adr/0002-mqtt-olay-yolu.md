# ADR-0002: Modüller arası iletişim için MQTT (Publish/Subscribe)

- **Durum:** Kabul · **Tarih:** 2026-12-08

## Bağlam
Yüzlerce sensör sürekli veri üretiyor; aynı veriyi 3 farklı tüketici (kural motoru, dijital ikiz, depolama) okuyor. Modüller bağımsız geliştirilip bağımsız çalışmalı. Gerçek IoT cihazları da genelde MQTT konuşur.

## Karar
Tüm modüller yalnızca Eclipse Mosquitto üzerinden MQTT mesajlarıyla haberleşir. Doğrudan fonksiyon çağrısı veya HTTP yoktur. Topic hiyerarşisi `sera/<tür>/<zone>/...` (bkz. `contracts/README.md`).

## Alternatifler
| Alternatif | Artı | Eksi |
|---|---|---|
| Apache Kafka | Kalıcı log, replay, yüksek ölçek → gerçek Kappa | Kurulumu ve işletmesi ağır, öğrenci projesi için fazla |
| REST (HTTP) çağrıları | Basit, bilinen | Sıkı bağlılık, 1→N yayın yok, gecikme |
| RabbitMQ | Gelişmiş yönlendirme | IoT cihaz desteği MQTT kadar doğal değil |

## Sonuçlar
+ Gevşek bağlılık (Observer deseninin dağıtık hali): yeni tüketici eklemek için kimsenin kodu değişmez.
+ Wildcard abonelik (`sera/telemetry/#`), QoS seviyeleri, retained mesajlar (son durum).
+ Hafif; gerçek ESP32 / Raspberry Pi cihazları ileride doğrudan bağlanabilir.
− MQTT kalıcı log tutmaz → replay için ham veri TimescaleDB'den okunur (ADR-0004).
− Broker tek hata noktası (SPOF); demo için kabul edilebilir, üretimde kümeleme gerekir.

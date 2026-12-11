# ADR-0004: Lambda katmanları, Kappa tarzı tek akış

- **Durum:** Kabul · **Tarih:** 2026-12-08

## Bağlam
İki farklı ihtiyaç var: milisaniyelik alarm kararları (vana aç) ve haftalık verim tahmini. İkisi aynı veri kaynağından beslenmeli ve birbirini yavaşlatmamalı.

## Karar
- **Tek giriş akışı:** Tüm telemetri yalnızca `sera/telemetry/#` üzerinden akar (Kappa ilkesi: tek kaynak, ayrı batch giriş hattı yok).
- **Speed Layer:** Kural motoru akışı bellekte, anlık işler; DB'ye hiç dokunmaz.
- **Batch / Serving Layer:** Depolama modülü aynı akışı TimescaleDB'ye ham olarak yazar; continuous aggregate (`telemetry_hourly`) ve verim tahmini buradan okunur.
- **Replay:** Ham olaylar saklandığı için batch sonuçlar (ve yeni kurallar) geçmiş veri yeniden oynatılarak tekrar üretilebilir (`tools/replay.py`).

## Alternatifler
| Alternatif | Artı | Eksi |
|---|---|---|
| Saf Lambda (ayrı batch giriş hattı, Hadoop/Spark) | Klasik, büyük ölçekte kanıtlanmış | İki ayrı kod yolu, aynı mantığı iki kez yazmak |
| Saf Kappa (Kafka + stream processor her şey için) | Tek kod yolu | Kafka/Flink işletimi ağır; haftalık ML için akış işleme gereksiz karmaşık |
| Her şeyi DB'den sorgulamak | Basit | Alarm gecikmesi DB'ye bağlı, ms hedefi tutmaz |

## Sonuçlar
+ Alarm yolu DB'den bağımsız: DB çökse bile vanalar çalışır.
+ Batch tarafında ayrı veri toplama kodu yok; SQL + pandas yeterli.
− MQTT kalıcı log değil; replay kaynağı TimescaleDB'dir (ham veri 30 gün saklanır, `init.sql` retention).

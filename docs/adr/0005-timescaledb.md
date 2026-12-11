# ADR-0005: Zaman serisi veritabanı olarak TimescaleDB

- **Durum:** Kabul · **Tarih:** 2026-12-08

## Bağlam
Yüksek hızda zaman damgalı veri yazılacak; hem zaman serisi sorguları (Grafana) hem de ilişkisel sorgular (alarm ↔ komut ↔ kural eşleştirme) gerekiyor.

## Karar
PostgreSQL üzerine kurulu TimescaleDB kullanılır: hypertable, continuous aggregate, retention politikası.

## Alternatifler
| Alternatif | Artı | Eksi |
|---|---|---|
| InfluxDB | Zaman serisine özel, yazma hızı yüksek | Ayrı sorgu dili (Flux/InfluxQL), JOIN zayıf, alarm/komut gibi ilişkisel veriye uygun değil |
| Düz PostgreSQL | Herkes biliyor | Büyük zaman serisinde bölümleme/özetleme elle yapılmalı |
| MongoDB | Esnek şema | Zaman serisi ve analitik sorgularda zayıf |

## Sonuçlar
+ Standart SQL: ekip zaten biliyor; Grafana ve pandas doğrudan bağlanır.
+ Telemetri, komut, alarm aynı DB'de JOIN'lenebilir ("hangi kural hangi okuma yüzünden tetiklendi?").
+ Continuous aggregate batch layer'ın hazır okuma modelini sağlar.
− InfluxDB'ye göre ham yazma hızında biraz geride; toplu yazma (batch insert) ile telafi edilir.

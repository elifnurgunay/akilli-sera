# ADR-0003: Contract-first — JSON Schema ile mesaj sözleşmesi

- **Durum:** Kabul · **Tarih:** 2026-12-08

## Bağlam
4 kişi aynı anda, birbirini beklemeden geliştirecek. Entegrasyon hataları (alan adı, birim, tip uyuşmazlığı) genelde en sonda ortaya çıkar.

## Karar
Kod yazmadan önce tüm mesajlar `contracts/schemas/*.json` olarak tanımlanır ve her biri için örnek mesaj (`contracts/samples/`) bulunur. Her mesaj yayınlanırken ve alınırken `sera_common.validate()` ile doğrulanır. Sözleşme değişikliği 4 kişinin onayını gerektirir, geriye uyumsuz değişiklikte `schemaVersion` artırılır.

## Alternatifler
| Alternatif | Artı | Eksi |
|---|---|---|
| Sözleşmesiz, "konuşarak" anlaşmak | Hızlı başlangıç | Entegrasyonda sürprizler |
| Protobuf / Avro | Tip güvenli, kompakt, şema evrimi | Ek derleme adımı, MQTT araçlarında okunması zor |
| Python dataclass'ları paylaşmak | Kolay | Dile bağımlı; Grafana/SQL tarafı faydalanamaz |

## Sonuçlar
+ Her modül örnek mesajlarla tek başına test edilir (mock); paralel geliştirme mümkün olur.
+ Hata yazan kişinin bilgisayarında yakalanır (fail-fast).
+ DDD'deki "Published Language" kavramına karşılık gelir.
− Her mesajda doğrulama maliyeti (~mikrosaniyeler); gerekirse üretimde sadece alıcıda yapılır.

# ADR-0011: Kurallar veritabanında, kural motoruna MQTT (retained) ile dağıtılır

- **Durum:** Kabul · **Tarih:** 2026-12-08 · ADR-0006'yı genişletir

## Bağlam
Kurallar dashboard'dan eklenip düzenlenebilmeli ve kural motoru yeniden başlatılmadan güncellenmeli. Kural motoru (Speed Layer) ise DB'ye bağımlı olmamalı (ADR-0004: DB çökse de vanalar çalışmalı).

## Karar
- Kurallar `rules` tablosunda (JSONB) tutulur; doğruluk kaynağı `rule.schema.json`.
- API her değişiklikten sonra kural setinin **tamamını** `sera/config/rules` topic'ine **retained** yayınlar.
- Kural motoru bu topic'e abonedir; geçerli set gelince `set_rules()` ile değiştirir (Observer / hot reload). Geçersiz set gelirse eski set çalışmaya devam eder.
- API ilk açılışta tablo boşsa `rule_engine/rules/*.json` ile doldurur. API hiç yoksa motor dosyadaki kurallarla çalışır.

## Alternatifler
| Alternatif | Artı | Eksi |
|---|---|---|
| Motor kuralları periyodik DB'den okusun | Basit | Motor DB'ye bağımlı olur, gecikmeli güncelleme |
| Dosya + dosya izleme (watchdog) | DB yok | Dashboard'dan düzenleme için API'nin dosyaya yazması gerekir; container'lar arası paylaşım zor |
| Sadece değişen kuralı yayınlamak (delta) | Küçük mesaj | Kaçan mesajda motor tutarsız kalır; tam set + retained daha sağlam |

## Sonuçlar
+ Yeniden başlayan motor retained mesajla en güncel seti hemen alır.
+ Speed Layer DB'den bağımsız kalır.
− Kural sayısı çok artarsa (binlerce) tam set mesajı büyür; bu proje için sorun değil.

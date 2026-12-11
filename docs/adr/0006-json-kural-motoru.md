# ADR-0006: Kendi JSON tabanlı kural motorumuz

- **Durum:** Kabul · **Tarih:** 2026-12-08

## Bağlam
"Nem < %40 VE sıcaklık > 30°C ise vanayı aç" gibi kurallar sık değişecek; her değişiklikte kod değiştirip yeniden derlemek istemiyoruz. Karar milisaniyeler içinde verilmeli.

## Karar
Kurallar `rules/*.json` dosyalarında, `rule.schema.json` ile doğrulanan küçük bir dil olarak tutulur (`all/any/not` + karşılaştırma). Motor bu dili yorumlar (Interpreter + Composite), tetiklenen kural komut ve alarm mesajı üretir (Command). Cooldown ve öncelik desteklenir.

## Alternatifler
| Alternatif | Artı | Eksi |
|---|---|---|
| Kuralları `if` ile kodlamak | En basit | Her değişiklikte deploy; Open/Closed ilkesine aykırı |
| Drools / Easy Rules (Java) | Olgun, Rete algoritması | Java bağımlılığı, öğrenme yükü, bu ölçek için fazla |
| `eval()` ile Python ifadesi | Esnek | Güvenlik açığı, doğrulanamaz |
| json-logic kütüphanesi | Hazır | Tasarım desenlerini kendimiz gösteremeyiz |

## Sonuçlar
+ Yeni kural = yeni JSON, kod değişmez (Open/Closed). Kurallar şemayla doğrulanır, güvenli.
+ Saf fonksiyon çekirdek → kolay birim testi; ortalama değerlendirme süresi mikrosaniye düzeyinde.
− Dil kasıtlı olarak sınırlı; zaman penceresi gibi özellikler eklendikçe şema ve yorumlayıcı büyür.

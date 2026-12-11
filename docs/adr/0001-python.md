# ADR-0001: Dil olarak Python

- **Durum:** Kabul · **Tarih:** 2026-12-08

## Bağlam
4 kişilik öğrenci ekibi, kısıtlı süre. MQTT istemcisi, veritabanı sürücüsü, JSON Schema doğrulama ve ML (verim tahmini) kütüphanelerine ihtiyaç var.

## Karar
Tüm modüller Python 3.11+ ile yazılır. Ortak kod `sera_common` paketinde toplanır.

## Alternatifler
| Alternatif | Artı | Eksi |
|---|---|---|
| Java / Spring | Güçlü tip sistemi, desenler klasik OOP ile çok görünür | Daha fazla kod, ekip için öğrenme yükü |
| Node.js | Olay güdümlü yapıya doğal uyum | ML/veri analizi tarafı zayıf |
| Go | Yüksek performans, düşük gecikme | Ekip deneyimi az, ML kütüphanesi az |

## Sonuçlar
+ Tek dil: herkes herkesin kodunu okuyabilir; ML (pandas, scikit-learn) aynı dilde.
− GIL ve yorumlanan dil nedeniyle çok yüksek mesaj hızlarında performans sınırı. 400 sensör × 1 Hz için fazlasıyla yeterli; gerekirse kural motoru ayrı süreçlere bölünebilir (zone başına).
− Dinamik tip: type hint + şema doğrulaması + pytest ile telafi edilir.

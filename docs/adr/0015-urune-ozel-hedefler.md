# ADR-0015: Hedef aralıkları ve varsayılan kurallar ürüne özeldir

- **Durum:** Kabul · **Tarih:** 2026-12-22

## Bağlam
Dört bölgede dört farklı ürün var, ama hedef aralıkları (18–28°C, %50–80, 400–1200 ppm, pH 5,5–6,5) ve dört
varsayılan kural bütün bölgelerde aynıydı. %75 nem biber için normal, çilek için yüksektir; ortak eşik ikisinden
birini yanlış değerlendirir. Aralıklar ayrıca Python, SQL ve JavaScript içinde ayrı ayrı yazılıydı.

## Karar
- Hedefler tek yerde: `sera_common/crops.py` (bölge → `CropProfile`). İkiz, simülatör ve API `ranges_of(zone)` okur;
  panel hedefleri `/api/zones` ile alır; veritabanı `zone_targets` tablosunu kullanır.
- Varsayılan kurallar ve `zone_targets` bu tablodan üretilir (`tools/make_crop_rules.py`). Ürün başına 8 kural.
  Üretilen dosyaların güncel olduğunu bir test denetler.
- Kural motorunun dili değişmez; üretilen kurallar düz JSON'dur ve panelden düzenlenebilir.

## Alternatifler
| Alternatif | Artı | Eksi |
|---|---|---|
| Kuralda `value: "crop.max"` gibi değişken | 8 kural yeter | Kural dili karmaşıklaşır; panelde gerçek eşik görünmez |
| 32 kuralı elle yazmak | Araç gerekmez | Bir hedef değişince birden çok yer elle düzeltilir |
| Hedefleri panelden düzenlemek | Kullanıcı değiştirir | Ayrı ekran ve yetki gerekir; şimdilik gerek yok |

## Sonuçlar
+ Aynı ölçüm ürüne göre doğru değerlendirilir; değerlerin kaynağı `docs/URUN-DEGERLERI.md`'de yazılıdır.
− Kural listesi 32 satır oldu → Kurallar sayfasına ürün filtresi eklendi.
− Panelden bir kuralın eşiğini değiştirmek hedef aralığını değiştirmez.

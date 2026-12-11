# ADR-0014: Verim analizi önce basit iklim kıyası, sonra (zaman kalırsa) ML

- **Durum:** Kabul · **Tarih:** 2026-12-08

## Bağlam
"Geriye dönük verim analizi" isteniyor; ancak teslim süresi kısa ve ML için yeterli hasat verisi henüz yok.

## Karar
**1. aşama (yapıldı):** Hasat miktarı dashboard'dan elle girilir (`harvests` tablosu). `harvest_climate` görünümü her hasat dönemi için iklim ortalamalarını ve normal aralık dışında geçen sensör-saat sayısını hesaplar; Hasat sayfasında ve PDF raporda gösterilir.
**2. aşama (zaman kalırsa):** Aynı görünüm doğrudan eğitim verisi olur (girdi: iklim kolonları, hedef: `yield_kg`); scikit-learn ile basit regresyon. Yapılmazsa raporda "gelecek çalışma" olarak yazılır.

## Alternatifler
| Alternatif | Artı | Eksi |
|---|---|---|
| Doğrudan ML | Etkileyici | Az veriyle anlamsız sonuç; süre riski |
| Hiç yapmamak | Süre kazanır | Batch Layer'ın amacı gösterilemez |

## Sonuçlar
+ 1. aşamada yapılan iş 2. aşamanın veri hazırlığıdır; boşa gitmez.
− Kıyas korelasyon gösterir, nedensellik değil (raporda belirtilmeli).

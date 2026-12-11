# ADR-0012: Ana arayüz React dashboard, Grafana opsiyonel geliştirici aracı

- **Durum:** Kabul · **Tarih:** 2026-12-08

## Bağlam
Kullanıcı canlı değerleri izlemenin yanında kural düzenlemeli, cihazları elle kontrol etmeli, hasat girmeli ve rapor indirmeli. İlk iskelette Grafana vardı.

## Karar
Ana arayüz **React 18 + Vite** ile yazılan tek sayfalık uygulamadır (`web/`). Üretimde nginx statik dosyaları sunar ve `/api` isteklerini (WebSocket dahil) API'ye iletir. Grafik kütüphanesi Recharts. Grafana `docker compose --profile grafana up` ile isteğe bağlı açılır (veritabanını hızlı incelemek için).

## Alternatifler
| Alternatif | Artı | Eksi |
|---|---|---|
| Sadece Grafana | Kod yazmadan pano | Veri girişi/kontrol yok; desen gösterilemez; giriş ekranı Grafana'nın |
| Streamlit (Python) | Ekip Python biliyor | WebSocket ile canlı itme ve özelleştirme sınırlı |
| Vue | Öğrenmesi kolay | Ekip React'i seçti, kaynak daha fazla |

## Sonuçlar
+ Tüm kullanıcı ihtiyaçları tek arayüzde; sayfalar modül sahiplerine bölünebiliyor.
− Frontend kodu bakım yükü getirir; Kişi 1 iskeleti ve ortak bileşenleri sahiplenir.

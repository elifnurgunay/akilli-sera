# ADR-0007: Dijital ikiz bellekte, tek süreçte

- **Durum:** Kabul · **Tarih:** 2026-12-08

## Bağlam
Seranın anlık durumu (sensör ortalamaları, aktüatör durumları) çok sık güncelleniyor ve hızlı okunmalı. Komutlar uygulanmadan önce ikiz üzerinden doğrulanmalı.

## Karar
İkiz, `Greenhouse → Zone → Actuator` nesne ağacı olarak tek bir Python sürecinin belleğinde tutulur. Durum her N saniyede `sera/twin/{zone}/state` ve aktüatör başına `.../state` olarak **retained** yayınlanır. Kalıcı geçmiş Depolama modülündedir.

## Alternatifler
| Alternatif | Artı | Eksi |
|---|---|---|
| Durumu Redis'te tutmak | Çok süreç paylaşabilir, kalıcı | Ek bileşen; nesne davranışı (State deseni) kaybolur |
| Durumu her seferinde DB'den hesaplamak | Tek doğruluk kaynağı | Yavaş, ms hedefi tutmaz |
| Azure Digital Twins / Eclipse Ditto | Endüstri standardı | Bulut bağımlılığı / ağır kurulum |

## Sonuçlar
+ En hızlı okuma/yazma; davranış nesnelerin içinde (State, Command desenleri).
+ Retained mesajlar sayesinde yeniden başlatılan ikiz, aktüatörlerin son durumunu broker'dan geri alır (Memento).
− Tek süreç = tek hata noktası ve yatay ölçek yok. Gerekirse zone başına bir ikiz süreci (sharding) yapılabilir.

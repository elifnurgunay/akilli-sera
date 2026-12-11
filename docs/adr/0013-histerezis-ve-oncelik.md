# ADR-0013: Titreşim önleme (forSec + histerezis) ve öncelik hakemi

- **Durum:** Kabul · **Tarih:** 2026-12-08

## Bağlam
Sıcaklık eşik civarında (ör. 32°C) gidip gelirken fan saniyede bir açılıp kapanmamalı. İlk iskelette fanı açan kurallar vardı ama kapatan yoktu (fan sonsuza kadar açık kalıyordu). Ayrıca aynı cihazı iki kural farklı şekilde isteyebilir (CO2 kritik → fan %100, sıcaklık → fan %80).

## Karar
- `forSec`: koşul bu süre **kesintisiz** sağlanmadan kural tetiklenmez.
- `release` + `onRelease`: kural tetiklenince **AKTİF** kalır, yeni komut üretmez; `release` koşulu sağlanınca `onRelease` çalışır (ör. 32'de aç, 29'da kapat). `release` olmayan kurallar eskisi gibi `cooldownSec` aralıklarla tekrar tetiklenir (darbeli sulama gibi).
- **Hakem:** Bir aktüatörü aynı anda isteyen aktif kurallardan `priority` değeri en küçük olan yönetir. Daha önemli bir kural aktifken zayıf kuralın komutu ve başka kural aktifken "kapat" komutu bastırılır. Güvenlik kuralları küçük priority ile yazılır.

## Alternatifler
| Alternatif | Artı | Eksi |
|---|---|---|
| Sadece cooldown | Basit | Titreşimi geciktirir ama çözmez; kapatma kuralı ayrıca yazılmalı |
| Ayrı "fanı kapat" kuralı | Şema değişmez | İki kural birbirinden habersiz; eşikler kolayca çakışır |
| Son gelen komut kazanır | Kod yok | Güvenlik kuralı daha az önemli bir kuralla ezilebilir |

## Sonuçlar
+ Fan/vana titreşmez; her açma kuralının eşleşen kapatması aynı kuralda durur.
+ Çakışma davranışı belirli ve test edilebilir (`test_higher_priority_rule_owns_actuator`).
− Kural motoru artık durum tutuyor; yeniden başlarsa aktif kurallar PASİF başlar (bir sonraki ölçümde yeniden değerlendirilir).

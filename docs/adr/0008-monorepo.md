# ADR-0008: Tek repo (monorepo), modül başına klasör ve sahip

- **Durum:** Kabul · **Tarih:** 2026-12-08

## Bağlam
4 kişi paralel çalışacak, ortak sözleşmeyi paylaşacak ve tek komutla tüm sistemi ayağa kaldırmak istiyor.

## Karar
Tek Git reposu: `contracts/` + `common/` ortak, her modül `modules/<ad>/` altında ve tek sorumlusu var (`docs/ROLLER.md`); tüm PR'ları repo sahibi onaylar (CODEOWNERS). Branch adı `feat/<modül>/<konu>`, `main`'e yalnızca PR + yeşil CI ile girilir. Tüm sistem `docker compose up` ile çalışır.

## Alternatifler
| Alternatif | Artı | Eksi |
|---|---|---|
| Modül başına ayrı repo | Tam bağımsızlık | Sözleşme senkronizasyonu zor, 4 ayrı CI |
| Tek klasörde serbest çalışma | Basit | Sürekli merge çakışması |

## Sonuçlar
+ Sözleşme değişikliği ve onu kullanan kod aynı PR geçmişinde görülür.
+ Klasör sahipliği sayesinde çakışma neredeyse yok.
− Modüller ayrı servis olsa da aynı repoda; disiplin (başkasının klasörüne dokunmamak) PR incelemesiyle sağlanır.

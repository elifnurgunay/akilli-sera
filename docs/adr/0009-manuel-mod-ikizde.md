# ADR-0009: Otomatik/Manuel mod dijital ikizde uygulanır

- **Durum:** Kabul · **Tarih:** 2026-12-08

## Bağlam
Kullanıcı dashboard'dan bir fanı elle açtığında kural motoru onu hemen kapatabilir (veya tersi). Hangi komutun geçerli olacağına tek bir yerde karar verilmeli.

## Karar
Her aktüatörün bir **modu** vardır: `AUTO` (sadece kural komutları uygulanır) veya `MANUAL` (sadece kullanıcı komutları uygulanır). Mod `sera/mode/{zone}/{actuatorId}` topic'ine **retained** yayınlanır ve **dijital ikiz** tarafından uygulanır (State deseni: `AutoMode`, `ManualMode`). MANUAL'e geçince kuralın başlattığı süre sayacı iptal edilir. API, AUTO moddaki cihaza manuel komutu 409 ile reddeder (kullanıcıya anlaşılır hata için); asıl koruma ikizdedir.

## Alternatifler
| Alternatif | Artı | Eksi |
|---|---|---|
| Modu kural motorunda uygulamak | Kural hiç komut üretmez | Manuel komutlar kural motorundan geçmiyor; iki yerde kontrol gerekir |
| Modu sadece API'de kontrol etmek | Basit | Başka bir kaynak (ör. `tools/publish_sample.py`) korumayı atlar |
| "Manuel komut belli süre öncelikli" (zaman aşımlı) | Kullanıcı unutsa da otomatiğe döner | Davranışı tahmin etmek zor; ekip anahtar modelini seçti |

## Sonuçlar
+ Tek karar noktası (ikiz) → tutarlılık. Retained mesaj sayesinde ikiz yeniden başlasa da mod korunur.
− Kullanıcı MANUAL'de bırakırsa kurallar o cihazı hiç yönetmez → dashboard'da mod rozeti belirgin gösterilir.

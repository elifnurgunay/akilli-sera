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

## Güncelleme (22.12.2026): Güvenlik > Manuel
MANUAL'de unutulan cihaz bölgeyi hedef dışında bırakabiliyordu. İkiz artık bunu izler (`_watch_manual`):
değeri düzeltecek cihaz kapalıysa ya da açık unutulan cihaz değeri hedefin öbür tarafına itiyorsa uyarır,
`TWIN_MANUAL_GRACE_SEC` (20 sn) içinde düzelmezse cihazı AUTO'ya alır. Bu, reddedilen "zaman aşımlı manuel"
seçeneği değildir: değerler hedefteyken ya da kullanıcı doğru cihazı açmışken MANUAL süresiz kalır.
AUTO'ya dönen cihaz kapalıdan başlar; aktif kural varsa kural motoru yeniden açar.

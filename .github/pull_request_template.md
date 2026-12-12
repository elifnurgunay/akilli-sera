## Ne değişti?

## Hangi modül?
- [ ] simulator / web iskeleti (Kişi 1)  - [ ] rule_engine + kurallar API/sayfa (Kişi 2)
- [ ] digital_twin + API çekirdeği (Kişi 3)  - [ ] storage + geçmiş/hasat/rapor (Kişi 4)
- [ ] contracts/common/docker-compose (4 onay gerekir)

## Kontrol listesi
- [ ] `make lint` ve `make test` geçiyor (web değiştiyse `cd web && npm run build`)
- [ ] Sadece kendi dosyalarımı değiştirdim (değilse nedenini yazdım, bkz. docs/ROLLER.md)
- [ ] Yeni/değişen mesaj alanı varsa önce `contracts/` PR'ı açıldı ve merge edildi
- [ ] Koda şifre/anahtar yazmadım; yeni gizli değer gerekiyorsa `.env.example`'a sadece değişken adını ekledim
- [ ] README'deki TODO listesini güncelledim

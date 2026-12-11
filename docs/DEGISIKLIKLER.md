# İlk iskelete göre değişiklikler (2026-12-08)

İş bölümü aynı kaldı (Kişi 1–4); yeni parçalar her kişinin dilimine eklendi (bkz. `docs/ROLLER.md`).

## Düzeltilen hatalar
- **Fanlar hiç kapanmıyordu:** fan kuralları artık histerezisli (`heat-fan-on`: 32'de aç / 29'da kapat, `co2-critical`: 1500'de aç / 1200'de kapat).
- **Şifreler koddaydı** (`POSTGRES_PASSWORD: sera`, Grafana `admin`): hepsi `.env`'e taşındı, compose `${DB_PASSWORD:?}` kullanıyor; `tools/make_env.py` rastgele üretir.
- **`heatwave` ve `ph_drift` simülatörü çökertiyordu** (`NotImplementedError`): basit halleri yazıldı.
- **Broker geç açılırsa modüller kapanıyordu:** `sera_common.mqtt.connect` tekrar dener, compose'da `restart: unless-stopped`.
- **Depolama DB koparsa duruyordu:** yeniden bağlanma eklendi.
- **Kural motoru bayat/arızalı sensörü ortalamaya katıyordu:** `quality != ok` ve 30 sn'den eski okumalar elenir.
- CI ruff çalıştırmıyordu: `ruff.toml` + `make lint` + CI'da lint ve web build.

## Eklenenler
| Parça | Kişi | Dosyalar |
|---|---|---|
| Histerezis, `forSec`, öncelik hakemi, kural seti hot reload | 2 | `modules/rule_engine/engine/*`, `rule.schema.json`, ADR-0011, ADR-0013 |
| Otomatik/Manuel mod (State deseni) | 3 | `modules/digital_twin/twin/model.py`, `actuator_mode.schema.json`, ADR-0009 |
| FastAPI: giriş (JWT), WebSocket, manuel kontrol | 3 | `modules/api/app/{main,auth,bus,config,deps}.py`, `routers/{live,control}.py`, ADR-0010 |
| FastAPI: kurallar, olaylar | 2 | `modules/api/app/routers/{rules,events}.py` |
| FastAPI: geçmiş, hasat, CSV/PDF rapor | 4 | `modules/api/app/routers/{history,harvests,reports}.py`, ADR-0014 |
| DB: `zones`, `rules`, `harvests`, `harvest_climate`, komutta `issued_by`, aktüatörde `mode` | 4 | `infra/timescaledb/init.sql` |
| React dashboard (iskelet + Canlı Panel) | 1 | `web/`, ADR-0012 |
| Dashboard sayfaları | 2, 3, 4 | `web/src/pages/*`, `components/ActuatorControl.jsx` |
| Yeni sözleşmeler | ortak | `sera/mode/...`, `sera/config/rules`, `command.source.user` |
| "Kullanmadığımız desenler ve nedenleri" | ortak | `docs/ROLLER.md` sonu |

Grafana kaldırılmadı, opsiyonel oldu: `docker compose --profile grafana up`.

## Doğrulama
- 32 birim/API testi (`make test`), lint temiz (`make lint`), `npm run build` başarılı.
- Uçtan uca: broker + PostgreSQL ile 6 servis birlikte çalıştırıldı. Sıcak hava senaryosunda fanlar 10 sn gecikmeyle tek komutla açıldı. AUTO'daki cihaza manuel komut 409 ile reddedildi, MANUAL'de uygulandı. API'den eklenen kural motora yeniden başlatmadan ulaştı. Geçmiş, olaylar, hasat kıyası, CSV ve PDF doğru veri döndürdü.
- Docker imajları bu ortamda derlenemedi (Docker servisi yok); `docker compose config` geçerli. **İlk `docker compose up --build` denemesini ekip yapmalı.**

## Yerel veritabanını güncelleme
`init.sql` değiştiği için eski volume'u olan herkes bir kez `docker compose down -v` çalıştırmalı.

## SonarQube entegrasyonu
- `sonar-project.properties`, `.github/workflows/sonar.yml` (SonarQube Cloud), `docker-compose.yml` içinde `sonar` profilli yerel sunucu.
- `make coverage`: her modülün testleri kapsam raporuyla (`coverage/*.xml`); `tools/fix_coverage_paths.py` yolları depo köküne çevirir.
- `SONAR_TOKEN` yalnızca GitHub Secret'ta veya `.env` içinde durur; `make_env.py` bu satırı rastgele doldurmaz.
- Kurulum adımları: `docs/SONARQUBE.md`.

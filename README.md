# 🌱 Akıllı Sera — Dijital İkiz, Kural Motoru ve Dashboard

Yüzlerce sensörden gelen nem, sıcaklık, CO2 ve pH verisini simüle eden; tehlike anında
sanal vana/fan/lamba/dozaj pompasını tetikleyen; aynı veri akışından hem **anlık karar (Speed Layer)**
hem **geçmiş analiz (Batch Layer)** besleyen olay güdümlü (event-driven) sistem. Kullanıcı
bir web panelinden canlı izler, kuralları düzenler, cihazları elle kontrol eder, hasat girer ve rapor indirir.

**Dil:** Python 3.11+ (arka uç), React 18 (arayüz). **Olay yolu:** MQTT (Mosquitto).
**Depolama:** TimescaleDB. **API:** FastAPI (REST + WebSocket).

## Mimari

```
                 ┌──────────────────────────── MQTT (Mosquitto) ────────────────────────────┐
 [1] Simülatör ──┼─ telemetry ─▶ [2] Kural Motoru ── command / alert ─▶ [3] Dijital İkiz     │
                 │                  ▲ (Speed Layer)                       │  (AUTO/MANUAL)    │
                 │                  │ sera/config/rules                   │ actuator / twin   │
                 │                  │                                     ▼  state            │
                 │   [4] Depolama ◀─┴──────── hepsi ──────────────────────┘                   │
                 └──────│───────────────────────────────▲──────────────────────────────────────┘
                        ▼                               │ mode, command (manuel), rule set
                   TimescaleDB ◀──── okuma ──── [API] FastAPI ──── WebSocket / REST ───▶ [Web] React
                   (Batch Layer)                 giriş (JWT)                               dashboard
```

| Bileşen | Klasör | Dinler | Yayınlar / Yazar | Sahibi |
|---|---|---|---|---|
| Sensör Simülatörü | `modules/simulator` | (ops.) aktüatör durumu | telemetry | Kişi 1 |
| Kural Motoru | `modules/rule_engine` | telemetry, config/rules | command, alert | Kişi 2 |
| Dijital İkiz + Aktüatörler | `modules/digital_twin` | telemetry, command, mode | actuator state, twin state | Kişi 3 |
| Depolama | `modules/storage` | telemetry, command, actuator, alert | TimescaleDB | Kişi 4 |
| API | `modules/api` | twin, actuator, alert, mode | mode, command (manuel), config/rules | router başına modül sahibi |
| Dashboard | `web/` | API (REST + WebSocket) | — | sayfa başına modül sahibi |

## Hızlı Başlangıç

```bash
python tools/make_env.py        # .env oluşturur / eksik şifreleri ekler (.env git'e girmez)
docker compose up -d            # her şey: broker + db + 4 modül + api + web
docker compose stop             # işiniz bitince kapatın (servisler kendiliğinden başlamaz)
```
- Kendi yazdığımız servisler `pull_policy: build` ile tanımlı: `docker compose up` her açılışta kodu kontrol eder,
  değiştiyse yeniden derler. `git pull` sonrası ayrıca `--build` yazmanız gerekmez.
- `git pull` sonrası compose "… .env içinde tanımlı olmalı" derse `python tools/make_env.py` çalıştırın
  (mevcut şifrelere dokunmaz, sadece eksikleri ekler).
- Windows'ta 5432 portu için "access permissions" hatası alırsanız `.env`'e `DB_HOST_PORT=15432` ekleyin.
- **Dashboard:** http://localhost:8080 → kullanıcı adı `admin`, şifre `.env` içindeki `ADMIN_PASSWORD`
- **API dokümanı (OpenAPI):** http://localhost:8000/docs
- **Grafana (opsiyonel):** `docker compose --profile grafana up` → http://localhost:3000
- `init.sql` değişirse veritabanını sıfırlayın: `docker compose down -v`
- Docker imajları bağımlılıkları `modules/*/requirements.lock` dosyalarından kurar (sabit sürüm + hash doğrulaması).
  `requirements.txt`'ye ya da `common/pyproject.toml`'a paket ekleyen kişi `pip install uv` ve `make lock`
  çalıştırıp kilit dosyalarını da commit'lemeli, yoksa yeni paket imaja girmez.

Geliştirirken (Docker'sız testler):
```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
make lint && make test           # tüm modüllerin testleri, Docker/DB/broker gerekmez
docker compose up -d mosquitto timescaledb     # sadece altyapı, sonra kendi modülünü yerelde çalıştır
cd web && npm install && npm run dev            # dashboard → http://localhost:5173 (API'yi 8000'de bekler)
python tools/mqtt_tail.py                       # akan mesajları izle (✓ şemaya uygun / ✗ değil)
```

## Gizli bilgiler (şifreler)

- Şifre, anahtar ve bağlantı bilgisi **hiçbir dosyaya yazılmaz**; `docker-compose.yml` ve kod sadece
  `${DB_PASSWORD}`, `${JWT_SECRET}` gibi ortam değişkenlerini kullanır. Değişken yoksa sistem açılmaz.
- Değerler `.env` dosyasındadır ve `.env` **`.gitignore`'dadır**. Repoya sadece `.env.example` (değişken adları) girer.
- Her ekip üyesi kendi `.env`'ini `python tools/make_env.py` ile üretir.

## 4 Kişi Aynı Anda Nasıl Çalışır?

### 1. Dikey dilimler
Her kişi kendi modülünü **uçtan uca** sahiplenir: arka uç + API router'ı + dashboard sayfası.
Ayrıntı: [`docs/ROLLER.md`](docs/ROLLER.md). Her PR repo sahibinin onayıyla merge edilir ([`.github/CODEOWNERS`](.github/CODEOWNERS)).

| Kişi | Arka uç | API | Dashboard |
|---|---|---|---|
| 1 | Simülatör | — | İskelet (giriş, menü, canlı bağlantı), Canlı Panel |
| 2 | Kural motoru | `rules`, `events` | Kurallar, Olaylar |
| 3 | Dijital ikiz (+ manuel mod) | çekirdek: giriş, MQTT köprüsü, WebSocket, `control` | Cihaz kontrol bileşeni |
| 4 | Depolama | `history`, `harvests`, `reports` | Geçmiş, Hasat, Raporlar |

### 2. Contract-first: önce sözleşme, sonra kod
Modüller birbirinin **kodunu** değil, sadece **mesajlarını** bilir: [`contracts/`](contracts/README.md) (JSON Schema + örnekler).
Dashboard ↔ API sözleşmesi OpenAPI'dir (`/docs`). Bu sayede:
- Kural motoru, simülatör bitmeden `contracts/samples/telemetry_stream_drought.jsonl` ile çalışır.
- Dijital ikiz, kural motoru bitmeden `tools/publish_sample.py command` ile test edilir.
- API testleri DB ve broker olmadan sahte depolarla çalışır (`modules/api/tests/fakes.py`).
- Her `publish_json` mesajı yayınlamadan önce şemaya göre doğrular → uyumsuzluk **yazan kişinin bilgisayarında** yakalanır.

### 3. Git akışı
- `main` her zaman çalışır durumda. Doğrudan push yok (branch protection açın).
- Branch adı: `feat/<modül>/<kısa-açıklama>` → `feat/rule-engine/time-window`
- Küçük ve sık PR (ideal: 1–2 günde bir). En az 1 kişi review eder, CI (`make lint`, `make test`, web build) yeşil olmalı.
- **Sözleşme değişikliği** (`contracts/`, `common/`, `docker-compose.yml`): ayrı PR, 4 kişinin onayı.

### 4. Ritim önerisi
| Hafta | Hedef |
|---|---|
| 1 | Herkes kendi dilimini çalıştırır, sözleşmeyi birlikte gözden geçirip **dondurur**. README TODO'larının ilk yarısı. |
| 2 | Uçtan uca demo: `docker compose up` → kuraklık/sıcak hava senaryosu → vana/fan açılıyor mu, panelde görünüyor mu, manuel mod çalışıyor mu? |
| 3 | 🛠️ desen dönüşümleri, geri besleme döngüsü, yük testi (400+ sensör), hasat verisiyle kıyas |
| 4 | Sağlamlaştırma, demo senaryosu, rapor (UML + ADR'ler + "kullanmadığımız desenler") |

## Uçtan uca kabul testi (Definition of Done)
1. `python tools/make_env.py && SIM_SCENARIO=heatwave docker compose up --build`
2. http://localhost:8080 → giriş yap → 4 bölge kartı canlı güncelleniyor
3. ~1 dk içinde bütün bölgelerde sıcaklık ürünün hedefini geçer; geçen bölgede **10 sn sonra** fan %80 açılır, sağ altta uyarı çıkar (tek komut, titreşim yok)
4. Bir fanı **Manuel**'e al → Aç/Kapat/% çalışır; kural motoru o fana dokunamaz. **Otomatik**'e geri al: fan kapanır, gerekirse kural yeniden açar.
5. Kurallar sayfasında `cilek-sicaklik-yuksek` eşiğini 23 yap → kural motoru yeniden başlatılmadan yeni eşikle çalışır
6. Olaylar sayfasında kural ve manuel komutlar kaynaklarıyla görünür; Geçmiş grafiği dolar
7. Hasat ekle → iklim ortalamaları yanında görünür; Raporlar'dan CSV ve PDF iner

## Roller, Tasarım Desenleri ve Mimari Kararlar
- [`docs/ROLLER.md`](docs/ROLLER.md): kişi başına teknolojiler, desenler, dosyalar ve **kullanmadığımız desenler + nedenleri**
- [`docs/adr/`](docs/adr/README.md): mimari karar kayıtları (neden MQTT, neden TimescaleDB, manuel mod nerede, histerezis…)
- [`docs/URUN-DEGERLERI.md`](docs/URUN-DEGERLERI.md): domates, marul, biber ve çilek için hedef değerler, kaynakları ve kurallar
- [`docs/kullanim-rehberi.pdf`](docs/kullanim-rehberi.pdf): kurulum ve dashboard kullanım rehberi
- [`docs/DEGISIKLIKLER.md`](docs/DEGISIKLIKLER.md): ilk sürüme göre yapılan değişiklikler
- [`docs/SONARQUBE.md`](docs/SONARQUBE.md): SonarQube ile kod kalitesi taraması (bulut veya yerel)

## Klasör Yapısı
```
contracts/          ← ORTAK: topic tablosu, JSON şemaları, örnek mesajlar (4 onay)
common/sera_common/ ← ORTAK: topic sabitleri, validate(), MQTT yardımcıları (4 onay)
modules/
  simulator/        ← Kişi 1
  rule_engine/      ← Kişi 2   (rules/*.json = ilk açılış kuralları)
  digital_twin/     ← Kişi 3
  storage/          ← Kişi 4
  api/              ← FastAPI; router'lar modül sahiplerine ait (bkz. CODEOWNERS)
web/                ← React dashboard; sayfalar modül sahiplerine ait
infra/              ← mosquitto, timescaledb init.sql, grafana provisioning
docs/               ← ROLLER.md (desenler), adr/ (mimari kararlar), kullanım rehberi, SonarQube, değişiklikler
tools/              ← make_env, publish_sample, replay, mqtt_tail, validate_samples, fix_coverage_paths
docker-compose.yml, Makefile, ruff.toml, sonar-project.properties, .github/ (CI, SonarQube, CODEOWNERS, PR şablonu)
```

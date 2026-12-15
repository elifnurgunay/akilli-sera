# Roller: Teknolojiler, Tasarım Desenleri ve Sorumlu Olunan Dosyalar

Proje mimari kararlar ve tasarım desenleri üzerinden puanlanacağı için her kişi
**kendi modülündeki desenleri anlatabilmeli** ve **ortak kararları (ADR'ler) savunabilmelidir.**

İş bölümü **dikey dilimlerdir**: her kişi kendi modülünün arka ucunu, o modülün API router'ını
ve dashboard'daki sayfasını birlikte sahiplenir. Böylece "kural motorunu" anlatan kişi
kuralların ekrandan nasıl düzenlendiğini de anlatabilir.

Durum sütunu: ✅ kodda var (anlayıp geliştirin) · 🛠️ basit hali var, desene dönüştürülecek · 📝 sıfırdan yazılacak

---

## 0. Herkesin bilmesi gerekenler (ortak)

| Konu | Neden önemli | Dosya |
|---|---|---|
| Olay güdümlü mimari (Event-Driven) + Publish/Subscribe | Modüller birbirini çağırmaz, sadece mesaj yayınlar/dinler → gevşek bağlılık (loose coupling) | `common/sera_common/mqtt.py`, `docs/adr/0002-mqtt-olay-yolu.md` |
| Lambda / Kappa mimarisi | Aynı akıştan Speed Layer (kural motoru) ve Batch Layer (TimescaleDB) beslenir | `docs/adr/0004-lambda-kappa.md` |
| Contract-first / Published Language (DDD) | Modüller arası tek ortak dil JSON şemaları; dashboard ↔ API arası sözleşme OpenAPI (`/docs`) | `contracts/`, `docs/adr/0003-contract-first.md` |
| Facade | `sera_common` paketi MQTT + doğrulama ayrıntılarını `publish_json` / `subscribe_json` arkasına saklar | `common/sera_common/mqtt.py`, `schema.py` |
| Fail-fast doğrulama | Her mesaj yayınlanmadan önce şemaya göre doğrulanır | `common/sera_common/schema.py` |
| İnce API katmanı (Backend for Frontend) | API iş kuralı içermez: MQTT'ye sözleşmeye uygun mesaj yayınlar, DB'den okur | `modules/api/app/main.py`, `docs/adr/0010-api-katmani.md` |
| Repository + Dependency Injection | Router'lar SQL bilmez; testte sahte depo verilir, kod değişmez | `modules/api/app/deps.py`, `modules/api/tests/fakes.py` |
| Gizli bilgi yönetimi | Şifreler sadece `.env`'de (git'e girmez); kodda ve compose'da sadece `${DB_PASSWORD}` gibi değişkenler | `.env.example`, `tools/make_env.py`, `docker-compose.yml` |

Ortak teknolojiler: **Python 3.11+, MQTT (Mosquitto), paho-mqtt 2.x, JSON Schema, FastAPI, React 18 + Vite, Docker Compose, Git + GitHub (PR, CODEOWNERS, Actions CI), pytest, ruff.**

---

## 1. Kişi 1 — Sensör Simülatörü + Dashboard İskeleti / Canlı Panel

**Ne üzerinde çalışılacak:**
- *Simülatör:* gerçekçi veri (gürültü, gün/gece, sürüklenme), senaryolar (kuraklık, sıcak hava, pH kayması, sensör arızası), aktüatör geri beslemesi (fan açılınca sıcaklık düşsün), 400+ sensör yük testi.
- *Dashboard:* React uygulamasının iskeleti (giriş, menü, API istemcisi, canlı WebSocket bağlantısı, alarm bildirimleri) ve **Canlı Panel** sayfası (bölge kartları, sensör değerleri, cihaz durumları).

**Teknolojiler:** Python, paho-mqtt, NumPy (ops.), React 18, Vite, React Router, WebSocket, nginx (üretimde statik dosya + `/api` yönlendirme).

| Desen | Nerede | Durum |
|---|---|---|
| **Strategy** | Senaryolar aynı imzaya (`apply(fleet, tick)`) sahip, çalışma anında `--scenario` ile seçilir | ✅ `sim/scenarios.py`. 🛠️ `Scenario` soyut sınıfına çevirin |
| **Factory Method** | Sensör filosunu yapılandırmadan üretmek; tip başına sensör sınıfı | 🛠️ `sim/sensors.py` → `build_fleet()` |
| **Template Method** | `VirtualSensor.step()` iskeleti sabit, alt sınıflar fiziksel davranışı override eder | 📝 |
| **Observer** (simülatör) | Aktüatör durumunu dinleyip sensör değerlerini etkilemek (geri besleme) | 📝 `sim/main.py` TODO |
| **Observer** (arayüz) | `useLive` WebSocket'e abone olur, gelen ikiz/alarm olayıyla ekranı günceller | ✅ `web/src/useLive.js` |
| **Facade** (arayüz) | Tüm sayfalar sunucuyla sadece `api.js` üzerinden konuşur (token, hata, 401 → çıkış) | ✅ `web/src/api.js` |
| **Composite** (arayüz) | Sayfa → bölge kartı → sensör / cihaz bileşenleri ağacı | ✅ `web/src/pages/LivePage.jsx` |

**Hakim olunması gereken dosyalar:** `modules/simulator/**`, `web/src/App.jsx`, `api.js`, `useLive.js`, `pages/Login.jsx`, `pages/LivePage.jsx`, `components/Toasts.jsx`, `web/nginx.conf`, `web/Dockerfile`, `contracts/schemas/telemetry.schema.json`.

**Savunacağı karar:** Neden gerçek donanım yerine simülasyon? Neden Grafana değil kendi React panelimiz? (ADR-0012) Canlı veri neden polling değil WebSocket?

---

## 2. Kişi 2 — Kural Motoru (Speed Layer) + Kural Yönetimi + Olay Günlüğü

**Ne üzerinde çalışılacak:** Kuralların JSON'da durması ve dashboard'dan değiştirilebilmesi (hot reload), **histerezis** ve "X saniye boyunca" şartı, öncelikle çakışma çözümü, bayat/bozuk veriyi eleme, zaman penceresi operatörleri, gecikme ölçümü (< 50 ms); API'de kural CRUD ve olay günlüğü; dashboard'da **Kurallar** ve **Olaylar** sayfaları.

**Teknolojiler:** Python, JSON Schema, paho-mqtt, FastAPI router, PostgreSQL (JSONB), React.

| Desen | Nerede | Durum |
|---|---|---|
| **Rule Engine pattern** | Kurallar (veri) ile motor (kod) ayrı; yeni kural = yeni JSON | ✅ `engine/core.py` |
| **Interpreter** + **Composite** | `all/any/not` + karşılaştırma küçük bir dil; JSON koşul `parse()` ile ağaca çevrilir, her düğüm kendini değerlendirir ve açıklar | ✅ `engine/conditions.py` (`Comparison`, `AndCondition`, `OrCondition`, `NotCondition`) |
| **State** | Her (kural, bölge) çifti bir durum makinesi: PASİF → BEKLİYOR (forSec) → AKTİF → (release) PASİF | ✅ `engine/rule_states.py` (`IdleState`, `PendingState`, `ActiveState`) |
| **Strategy** | Operatörler (`<`, `>=`…) tablo ile seçilir (`OPS`) | ✅ `engine/conditions.py::Comparison` |
| **Command** (üretici) | Tetiklenen kural bir komut mesajı üretir; çalıştıran dijital ikizdir | ✅ `engine/core.py::_emit` |
| **Hakem / Chain of Responsibility** | Aynı aktüatörü isteyen aktif kurallardan önceliği yüksek olan kazanır | ✅ `engine/core.py::_arbitrate` |
| **Observer** (hot reload) | `sera/config/rules` (retained) gelince motor kural setini değiştirir | ✅ `engine/main.py`, `RuleEngine.set_rules` |
| **Observer** (geri besleme) | Cihaz durumunu (`sera/actuator/+/+/state`) dinler; AKTİF kuralın istediği durumda olmayan OTOMATİK cihaza komutu yeniden gönderir (örn. Manuel → Otomatik dönüşü) | ✅ `RuleEngine.on_actuator_state` |
| **Pipes and Filters** | telemetri → filtre (quality/bayat) → durum → değerlendir → hakem → yayınla | ✅ `engine/state.py` + `core.py` |
| **Repository** | `RuleRepository` / `EventRepository`: router SQL bilmez | ✅ `modules/api/app/repositories/rules.py`, `events.py` |

**Hakim olunması gereken dosyalar:** `modules/rule_engine/**`, `modules/api/app/routers/rules.py`, `events.py`, `modules/api/app/repositories/rules.py`, `events.py`, `web/src/pages/RulesPage.jsx`, `EventsPage.jsx`, `contracts/schemas/rule.schema.json`, `rule_set.schema.json`, `command.schema.json`, `alert.schema.json`.

**Savunacağı karar:** Neden kendi JSON motorumuz? (ADR-0006) Kurallar neden DB'de ama motor DB'ye hiç dokunmuyor? (ADR-0011) Histerezis ve öncelik neden böyle çözüldü? (ADR-0013)

---

## 3. Kişi 3 — Dijital İkiz + Manuel Mod + API Çekirdeği

**Ne üzerinde çalışılacak:** Seranın bellekte nesne modeli, komutların uygulanması ve doğrulanması, **Otomatik/Manuel mod**, aktüatör durum makinesi (OFF/ON/FAULT), süreli komutlar, sağlık hesabı; API çekirdeği: **tek admin girişi (JWT)**, MQTT köprüsü, WebSocket canlı akış, manuel kontrol uçları; dashboard'da **cihaz kontrol bileşeni**.

**Teknolojiler:** Python (dataclasses), paho-mqtt (retained), FastAPI, PyJWT, asyncio, WebSocket, React.

| Desen | Nerede | Durum |
|---|---|---|
| **Digital Twin** | Fiziksel seranın canlı bellek temsili | ✅ `twin/model.py` |
| **State** (çalışma modu) | `AutoMode` sadece kural komutunu, `ManualMode` sadece kullanıcı komutunu kabul eder | ✅ `twin/model.py::Mode` |
| **State** (cihaz durumu) | OFF / ON / FAULT: arızalı cihaz komut işlemez, sadece onarımla çıkar | ✅ `twin/model.py::OffState, OnState, FaultState` |
| **Chain of Responsibility** | Komut zinciri: Kör bölge → Arıza → Mantık kontrolü → Mod → Uygula (Güvenlik > Manuel > Otomatik) | ✅ `twin/chain.py` |
| **Strategy** | Cihaz türüne göre koruma kuralı ve beklenen etki (`GUARDS`, `EFFECTS`) | ✅ `twin/checks.py` |
| **Command** (alıcı) | Gelen komut `apply()` ile çalıştırılır; `commandId` ile izlenir | ✅ / 🛠️ undo |
| **Composite** | `Greenhouse → Zone → Actuator` ağacı; sağlık ağaç boyunca toplanır | ✅ |
| **Guard / Proxy** | Komut aktüatöre ulaşmadan mod, arıza ve mantık kontrolünden geçer (API'de 409, ikizde ret + alarm) | ✅ `twin/chain.py` |
| **Fail-safe (güvenli durum)** | Bölge kör kalınca vana ve dozaj kapanır | ✅ `Greenhouse._safe_state` |
| **Memento / Snapshot** | Retained mesajlarla yeniden başlayan ikiz durumu geri alır | ✅ / 📝 geri yükleme |
| **Observer** + **Adapter** (köprü) | `MqttBus` MQTT olaylarını asyncio'ya, oradan WebSocket istemcilerine aktarır | ✅ `modules/api/app/bus.py` |
| **Dependency Injection** | `create_app(settings, repos, bus)` — testte sahte nesne verilir | ✅ `app/main.py`, `app/deps.py` |

**Hakim olunması gereken dosyalar:** `modules/digital_twin/**`, `modules/api/app/main.py`, `auth.py`, `bus.py`, `config.py`, `deps.py`, `routers/live.py`, `routers/control.py`, `repositories/zones.py`, `tests/fakes.py`, `web/src/components/ActuatorControl.jsx`, `contracts/schemas/actuator_mode.schema.json`, `actuator_state.schema.json`, `twin_state.schema.json`.

**Savunacağı karar:** İkiz neden bellekte? (ADR-0007) Manuel mod neden API'de değil ikizde uygulanıyor? (ADR-0009) Neden kullanıcı tablosu yok, tek admin env değişkeninde? (ADR-0010)

---

## 4. Kişi 4 — Depolama (Batch Layer) + Geçmiş, Hasat, Raporlar

**Ne üzerinde çalışılacak:** Tüm mesajların zaman serisi DB'ye arşivlenmesi, toplu yazma ve bağlantı kopmasına dayanıklılık, hypertable / continuous aggregate / retention; API'de geçmiş, hasat ve rapor (CSV/PDF) uçları; dashboard'da **Geçmiş**, **Hasat** ve **Raporlar** sayfaları; verim analizi (1. aşama: iklim kıyası, 2. aşama: ML tahmini).

**Teknolojiler:** TimescaleDB (PostgreSQL 16), SQL, psycopg 3 + bağlantı havuzu, FastAPI, fpdf2, Recharts, (2. aşama) pandas + scikit-learn, Grafana (opsiyonel geliştirici aracı).

| Desen | Nerede | Durum |
|---|---|---|
| **Data Mapper / Adapter** | Sözleşme mesajı → tablo satırı (camelCase → snake_case) | ✅ `ingestor/mapping.py` |
| **Repository** | `HistoryRepository`, `HarvestRepository` (API) | ✅ API · 🛠️ ingestor hâlâ doğrudan SQL çalıştırıyor |
| **Unit of Work / Buffer** | Mesajları tamponlayıp tek işlemde yazmak | 📝 |
| **CQRS (hafif)** | Yazma yolu (ingestor) ile okuma yolu (API repository'leri, saatlik özet) ayrı | ✅ artık kodda görünür |
| **Materialized View / Continuous Aggregate** | `telemetry_hourly`; 7/30 günlük grafikler ve hasat kıyası buradan okur | ✅ `infra/timescaledb/init.sql` |
| **Builder** (rapor) | PDF satır satır kurulur (`_Pdf.row`) | 🛠️ `routers/reports.py` (ayrı `ReportBuilder` sınıfına çıkarın) |
| **Event Sourcing / Replay (Kappa)** | Ham olaylar saklanır, sonuçlar yeniden oynatılarak üretilebilir | 📝 `tools/replay.py` temel alınabilir |

**Hakim olunması gereken dosyalar:** `modules/storage/**`, `infra/timescaledb/init.sql`, `modules/api/app/db.py`, `routers/history.py`, `harvests.py`, `reports.py`, `repositories/history.py`, `harvests.py`, `web/src/pages/HistoryPage.jsx`, `HarvestsPage.jsx`, `ReportsPage.jsx`, `tools/replay.py`.

**Savunacağı karar:** Neden TimescaleDB? (ADR-0005) Lambda mı Kappa mı? (ADR-0004) Verim analizi neden önce basit kıyas, sonra ML? (ADR-0014)

---

## Desen → Kişi özet matrisi

| Desen | Kişi 1 | Kişi 2 | Kişi 3 | Kişi 4 |
|---|:-:|:-:|:-:|:-:|
| Publish/Subscribe (Observer) | ✔ | ✔ | ✔ | ✔ |
| Strategy | ✔ | ✔ | ✔ | |
| Factory Method / Template Method | ✔ | | | |
| Facade (`sera_common`, `api.js`) | ✔ | ortak | ortak | ortak |
| Interpreter / Composite | ✔ (UI) | ✔ | ✔ | |
| State | | ✔ (kural) | ✔ (mod, cihaz) | |
| Command | | ✔ (üretir) | ✔ (çalıştırır) | ✔ (saklar) |
| Chain of Responsibility / Hakem | | ✔ | ✔ | |
| Memento / Snapshot | | | ✔ | |
| Guard / Proxy | | | ✔ | |
| Dependency Injection | | | ✔ | |
| Repository | | ✔ | ✔ | ✔ |
| Data Mapper / Unit of Work | | | | ✔ |
| CQRS / Event Sourcing (hafif) | | | | ✔ |
| Builder | | | | ✔ |

---

## Kullanmadığımız desenler / yaklaşımlar ve nedenleri

Hoca "neden bunu kullanmadınız?" diye sorabilir. Cevaplar (her biri bir cümleyle savunulabilir):

| Desen / yaklaşım | Neden kullanmadık |
|---|---|
| **Singleton** | Paylaşılan nesneler (`MqttBus`, depolar) `create_app()` içinde bir kez oluşturulup enjekte ediliyor. Global tekil nesne testte değiştirilemez ve gizli bağımlılık yaratır; DI aynı "tek örnek" ihtiyacını test edilebilir şekilde karşılıyor. |
| **Mikroservis + Kafka / RabbitMQ** | Ölçeğimiz (400 sensör, saniyede ~400 küçük mesaj) için MQTT yeterli ve IoT standardı. Kafka'nın işletim yükü 4 kişilik ekip için fazla (ADR-0002). |
| **Tam Event Sourcing** | Ham telemetri saklanıyor ama sistemin durumu olaylardan yeniden kurulmuyor; ikiz bellekte, son durum retained mesajda. Tam ES, snapshot/versiyonlama gibi bu proje için gereksiz karmaşıklık getirir. |
| **Tam CQRS (ayrı okuma veritabanı)** | Okuma için ayrı DB yerine aynı TimescaleDB'deki continuous aggregate yeterli. İki DB'yi senkron tutmak fayda getirmeden risk ekler. |
| **Saga / dağıtık işlem** | Birden fazla servisin birlikte "ya hep ya hiç" yapması gereken bir işlem yok. Komutlar tek yönlü ve tekrar edilebilir. |
| **Abstract Factory** | Tek bir ürün ailemiz var (sanal sensör). Farklı donanım aileleri (ör. Arduino vs. endüstriyel PLC) olsaydı anlamlı olurdu. |
| **Visitor** | Koşul ağacı küçük ve üzerinde iki işlem var (`evaluate`, `explain`). Interpreter fonksiyonları yeterince okunur; Visitor sınıf sayısını artırır. |
| **Hazır kural motoru (Drools, json-logic)** | Desenleri kendimiz göstermek ve Python'da kalmak istedik (ADR-0006). |
| **Redux / global state kütüphanesi** | Paylaşılan durum sadece canlı ikiz verisi; tek bir hook (`useLive`) yeterli. |
| **GraphQL** | Az sayıda sabit ekran var; REST + otomatik OpenAPI dokümanı daha basit. |
| **Kullanıcı tablosu + roller** | İhtiyaç tek admin (ADR-0010). Rol eklemek gerekirse `require_admin` bağımlılığının yanına `require_role` eklenir. |
| **Grafana'yı ana panel yapmak** | Veri girişi (kural, hasat, manuel kontrol) yapılamıyor ve tasarım desenlerimizi göstermiyor. Grafana geliştirici aracı olarak kaldı (ADR-0012). |

## Sunum / puanlama için öneri

- Her kişi kendi dilimindeki **2–3 deseni** kod üzerinde göstersin ("bu sınıf State desenidir, çünkü…").
- 🛠️ işaretli dönüşümleri yapın: değerlendirmede "desen adı geçiyor" değil "desen kodda görülüyor" önemli.
- Her ADR'yi bir kişi sahiplensin; "alternatifler + neden bunu seçtik + bedeli" kısmını anlatabilsin.
- "Kullanmadığımız desenler" tablosundaki her satırı en az bir kişi savunabilsin.

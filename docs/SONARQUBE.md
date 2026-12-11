# SonarQube ile kod kalitesi

SonarQube kodu tarar; hataları, güvenlik açıklarını, kopya kodu ve test kapsamını raporlar.
Projede iki yol hazır. **Birini seçmeniz yeterli.**

| | A) SonarQube Cloud (sonarcloud.io) | B) Yerel SonarQube (Docker) |
|---|---|---|
| Nerede çalışır | İnternette, GitHub'a bağlı | Kendi bilgisayarınızda, http://localhost:9000 |
| Ne zaman tarar | Her push ve Pull Request'te otomatik | Siz komut çalıştırınca |
| Ücret | Public repoda ücretsiz | Ücretsiz |
| Ekip görür mü | Evet, herkes aynı sayfayı görür | Sadece sizin bilgisayarınızda |
| Öneri | **Repo public ise bunu seçin** | Repo private ise ya da internet bağlantısı yoksa |

Hiçbir yolda token koda veya bir dosyaya yazılmaz: GitHub'da **Secret** olarak, yerelde `.env` içinde durur
(`.env` git'e girmez).

---

## A) SonarQube Cloud + GitHub Actions

1. https://sonarcloud.io adresine **GitHub hesabınızla** girin.
2. **+ → Analyze new project** → GitHub organizasyonunuzu/hesabınızı seçin → `akilli-sera` reposunu seçin.
3. Proje oluşunca **Administration → Analysis Method** sayfasında **Automatic Analysis'i kapatın**
   (biz GitHub Actions ile tarıyoruz; ikisi aynı anda açık olursa tarama hata verir).
4. Aynı sayfada **GitHub Actions** seçeneğini açın. SonarCloud size bir **SONAR_TOKEN** gösterir.
5. **Project key** ve **Organization key** değerlerini not edin (Project Information sayfasında yazar).
   Project key `akilli-sera` değilse `sonar-project.properties` dosyasındaki `sonar.projectKey` satırını ona göre değiştirin.
6. GitHub'da repo → **Settings → Secrets and variables → Actions**:
   - **Secrets** sekmesi → *New repository secret* → ad: `SONAR_TOKEN`, değer: 4. adımdaki token
   - **Variables** sekmesi → *New repository variable* →
     - `SONAR_HOST_URL` = `https://sonarcloud.io`
     - `SONAR_ORGANIZATION` = 5. adımdaki organization key
7. `main` dalına bir push yapın. **Actions** sekmesinde `sonar` iş akışı çalışır; bitince sonuç SonarCloud'da görünür.

Pull Request açtığınızda SonarCloud PR'a yorum olarak kalite sonucunu da yazar.

## B) Yerel SonarQube (Docker)

PowerShell'de proje klasöründe:

```powershell
# 1) Sunucuyu başlat (ilk seferde imaj iner, 1-2 dakika açılır)
docker compose --profile sonar up -d sonarqube
```

2. http://localhost:9000 adresini açın. İlk giriş `admin` / `admin`; sistem hemen yeni şifre ister.
3. **Create a local project** → Project key: `akilli-sera` → *Use the global setting* → **Locally** seçin.
4. **Generate a token** deyin ve token'ı kopyalayın.
5. `.env` dosyasını açın, `SONAR_TOKEN=` satırının sonuna token'ı yapıştırın, kaydedin.
   (`SONAR_TOKEN` satırı yoksa en alta ekleyin.)
6. Testleri kapsam raporuyla çalıştırın ve taramayı başlatın:

```powershell
pip install -r requirements-dev.txt

cd modules/simulator;    python -m pytest -q --cov=sim      --cov-report=xml:../../coverage/simulator.xml;    cd ../..
cd modules/rule_engine;  python -m pytest -q --cov=engine   --cov-report=xml:../../coverage/rule_engine.xml;  cd ../..
cd modules/digital_twin; python -m pytest -q --cov=twin     --cov-report=xml:../../coverage/digital_twin.xml; cd ../..
cd modules/storage;      python -m pytest -q --cov=ingestor --cov-report=xml:../../coverage/storage.xml;      cd ../..
cd modules/api;          python -m pytest -q --cov=app      --cov-report=xml:../../coverage/api.xml;          cd ../..
python tools/fix_coverage_paths.py

docker run --rm --env-file .env -e SONAR_HOST_URL=http://host.docker.internal:9000 -v "${PWD}:/usr/src" sonarsource/sonar-scanner-cli
```

Linux/macOS'ta veya `make` kuruluysa aynı işi `make sonar-up` ve `make sonar` yapar.

7. Tarama bitince http://localhost:9000 sayfasında sonuçlar görünür.

Sunucuyu kapatmak için: `docker compose --profile sonar stop sonarqube`

---

## Dosyalar

| Dosya | Görevi |
|---|---|
| `sonar-project.properties` | Neyin taranacağı: kaynak klasörler, testler, kapsam raporları, hariç tutulanlar |
| `.github/workflows/sonar.yml` | GitHub'da otomatik tarama (A yolu). `SONAR_TOKEN` yoksa adım atlanır, CI kırmızı olmaz |
| `docker-compose.yml` → `sonarqube` | Yerel sunucu (B yolu), `sonar` profilinde; normal `docker compose up` ile açılmaz |
| `tools/fix_coverage_paths.py` | Kapsam raporlarındaki dosya yollarını depo köküne göre düzeltir |
| `Makefile` → `coverage`, `sonar-up`, `sonar` | Kısayollar |

## Sonuçları raporda nasıl kullanırsınız

- **Quality Gate** (Geçti/Kaldı) ekran görüntüsü → "kod kalitesi" bölümüne.
- **Coverage** yüzdesi → test bölümüne. Şu an kapsam en düşük olan modül `storage`.
- **Code Smells / Bugs** listesinden birkaçını düzeltip "SonarQube bulgusu → yaptığımız düzeltme" şeklinde yazmak
  hocaya kod kalitesine dikkat ettiğinizi gösterir.

## Sık sorunlar

| Belirti | Çözüm |
|---|---|
| CI'da *"You are running CI analysis while Automatic Analysis is enabled"* | SonarCloud'da Automatic Analysis'i kapatın (A-3) |
| CI'da *"Project not found"* | `sonar.projectKey` ve `SONAR_ORGANIZATION` SonarCloud'dakiyle aynı olmalı |
| Yerelde *"Not authorized"* | `.env` içindeki `SONAR_TOKEN` yanlış veya boş |
| Yerel sunucu açılmıyor | `docker compose logs sonarqube`; Docker Desktop'a en az 4 GB RAM verin |
| Coverage %0 görünüyor | Taramadan önce testleri kapsamla çalıştırıp `fix_coverage_paths.py`'yi çalıştırın |

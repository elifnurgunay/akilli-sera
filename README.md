# 🌱 Akıllı Sera

Domates, marul, biber ve çilek yetiştirilen dört bölgeli bir serayı sensör verisine göre yöneten, olay güdümlü bir yazılım sistemi. Kurallar cihazları otomatik çalıştırır, dijital ikiz her komutu uygulamadan önce denetler, web paneli her şeyi canlı gösterir.

> Gerçek donanım kullanılmaz: 400 sensörün verisini ve cihazların etkisini simülatör üretir.

![Canlı Panel: dört bölgenin sensör değerleri ve cihazları](docs/images/canli-panel.png)

**İçindekiler:** [Özellikler](#özellikler) · [Kurulum](#kurulum) · [Senaryolar](#senaryolar) · [Olası sorunlar](#olası-sorunlar) · [Ekran görüntüleri](#ekran-görüntüleri) · [Teknolojiler](#teknolojiler) · [Geliştiriciler](#geliştiriciler)

## Özellikler

- **Ürüne özel kurallar:** Her ürünün kendi sıcaklık, nem, CO₂ ve pH hedefleri ile 8 kuralı vardır (toplam 32). Kurallar panelden, kod yazmadan değiştirilir.
- **Otomatik ve manuel mod:** Her cihaz ayrı ayrı elle yönetilebilir. Manuelde unutulan cihaz bölgeyi hedef dışında bırakırsa sistem uyarır ve kontrolü geri alır.
- **Güvenli komut zinciri:** Komut; sensör verisi, arıza, mantık ve yetki kontrolünden geçmeden uygulanmaz.
- **Etki doğrulama:** Komuttan sonra beklenen değişim görülmezse cihaz arızalı sayılır.
- **Geçmiş ve raporlar:** 24 saat, 7 gün ve 30 günlük grafikler, hasat kaydı, CSV ve PDF raporları, su ve enerji karşılaştırması.

## Kurulum

### Gerekenler

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (açık ve çalışır durumda)
- [Python 3](https://www.python.org/downloads/) (yalnızca şifre dosyasını oluşturmak için)

### 1. Projeyi indirin

**Release ile:** Deponun **Releases** bölümünden en son sürümün **Source code (zip)** dosyasını indirin ve bir klasöre çıkarın. Zip'in içinden çalıştırmayın.

**Git ile:**

```bash
git clone https://github.com/elifnurgunay/akilli-sera.git
```

### 2. Proje klasöründe terminal açın

`docker-compose.yml` dosyasının bulunduğu klasörde olmalısınız.

### 3. Şifre dosyasını oluşturun

```bash
python tools/make_env.py
```

Bu komut rastgele şifrelerle bir `.env` dosyası üretir. `.env` depoya gönderilmez, kimseyle paylaşmayın.

### 4. Sistemi başlatın

```bash
docker compose up -d --build
```

İlk açılış birkaç dakika sürebilir. `docker compose ps` komutu 8 servisi de `Up` göstermelidir.

### 5. Paneli açın

| Adres | Ne |
|---|---|
| http://localhost:8080 | Web paneli |
| http://localhost:8000/docs | API belgeleri |

Kullanıcı adı `admin`, şifre `.env` dosyasında `ADMIN_PASSWORD=` satırındaki değerdir.

### Durdurma

```bash
docker compose stop       # durdurur, veriler kalır
docker compose down -v    # her şeyi ve kayıtlı verileri siler
```

## Senaryolar

Simülatörün ne yaşatacağını `.env` dosyasındaki `SIM_SCENARIO` satırı belirler. Sistemi tanımak için `demo` önerilir:

```ini
SIM_SCENARIO=demo
```

Değiştirdikten sonra `docker compose up -d` çalıştırın.

| Senaryo | Ne olur |
|---|---|
| `demo` | Her bölgede farklı bir sorun çıkar; ilk 1–2 dakikada dört bölgede de bir cihaz çalışır |
| `normal` | Bütün değerler hedefte kalır |
| `drought` | Domateste nem düşer, vana açılır (varsayılan) |
| `humid` | Nem yükselir, fan açılır |
| `heatwave`, `heat_extreme` | Sıcaklık artar, fan açılır |
| `cold` | Sıcaklık düşer, lamba ısıtır |
| `ph_drift`, `ph_low` | Marulda pH kayar, dozaj pompası çalışır |
| `co2_high`, `co2_low` | Biberde CO₂ artar ya da azalır, fan havalandırır |

Süreler gösterim için hızlandırılmıştır.

## Olası sorunlar

<details>
<summary><b>"ports are not available ... 5432 ... access permissions" hatası</b></summary>

Windows 5432 portunu ayırmıştır. `.env` dosyasının sonuna şu satırı ekleyip `docker compose up -d` komutunu yeniden çalıştırın:

```ini
DB_HOST_PORT=15432
```

Yine olmazsa `25432` gibi başka bir sayı deneyin. Panel bu porttan etkilenmez.
</details>

<details>
<summary><b>Panelde "Bad Gateway" yazıyor</b></summary>

API henüz hazır değildir. Bir dakika bekleyip sayfayı Ctrl+F5 ile yenileyin. Düzelmezse:

```bash
docker compose restart api
docker compose restart web
```
</details>

<details>
<summary><b><code>index.html</code> dosyasını açınca sayfa boş geliyor</b></summary>

Panel dosyaya tıklanarak açılmaz. Sistemi Docker ile başlatıp http://localhost:8080 adresini kullanın.
</details>

<details>
<summary><b>Şifre kabul edilmiyor</b></summary>

`.env` içindeki `ADMIN_PASSWORD` değerini kullanın. Projenin her kopyasının şifresi farklıdır. `.env` dosyasını sonradan değiştirdiyseniz `docker compose up -d` çalıştırın.
</details>

<details>
<summary><b>"port is already allocated" hatası</b></summary>

8080, 8000 ya da 1883 portunu başka bir program kullanıyordur. Projenin başka bir kopyası açıksa o klasörde `docker compose stop` çalıştırın.
</details>

<details>
<summary><b>"... .env içinde tanımlı olmalı" hatası</b></summary>

`.env` yoktur ya da eksiktir. `python tools/make_env.py` çalıştırın; var olan şifrelere dokunmaz, yalnızca eksikleri ekler.
</details>

<details>
<summary><b>"python" komutu bulunamıyor</b></summary>

Windows'ta `py tools/make_env.py`, macOS ve Linux'ta `python3 tools/make_env.py` deneyin.
</details>

Başka bir sorunda önce `docker compose ps`, ardından ilgili servisin kaydına bakın: `docker compose logs api --tail 50`.

## Ekran görüntüleri

| Kurallar | Olaylar |
|---|---|
| ![Kurallar sayfası](docs/images/kurallar.png) | ![Olaylar sayfası](docs/images/olaylar.png) |
| **Geçmiş** (örnek veriyle) | **Raporlar** |
| ![Geçmiş sayfası](docs/images/gecmis.png) | ![Raporlar sayfası](docs/images/raporlar.png) |

## Teknolojiler

| Alan | Kullanılan |
|---|---|
| Arka uç | Python 3.12, FastAPI, paho-mqtt, JSON Schema |
| Arayüz | React 18, React Router, Recharts, Vite, nginx |
| Mesajlaşma | MQTT (Eclipse Mosquitto 2), WebSocket |
| Veritabanı | TimescaleDB (PostgreSQL 16) |
| Güvenlik | JWT ile giriş, MQTT'de servis başına kullanıcı ve yetki |
| Çalıştırma | Docker Compose |
| Test | pytest (184 test), GitHub Actions |

## Testler

Testler Docker gerektirmez. Kurulum proje klasöründe bir kez yapılır, sonra her modül kendi klasöründe test edilir:

```bash
pip install -r requirements-dev.txt
cd modules/digital_twin
python -m pytest
```

## Sınırlar

- Bütün veriler simülasyondur, gerçek cihazla denenmemiştir.
- Hedef değerler gündüz koşulları içindir; gerçek üretimden önce bir ziraat uzmanı doğrulamalıdır.
- Su ve enerji tüketimi ölçüm değil, varsayımdır.

## Geliştiriciler

| Ad | Sorumluluk |
|---|---|
| **Zehra Kelahmetoğlu** | Sensör simülatörü, web paneli iskeleti, Canlı Panel |
| **Sevda Tuba Ehlibeyt** | Kural motoru, Kurallar ve Olaylar sayfaları |
| **Elif Nur Günay** | Dijital ikiz, manuel mod, API çekirdeği |
| **Zeynep Ötegen** | Depolama, Geçmiş, Hasat ve Raporlar sayfaları |

Fırat Üniversitesi, Yazılım Mühendisliği

# API — Dashboard için REST + WebSocket katmanı

**Sahipleri:** router başına modül sahibi (bkz. `.github/CODEOWNERS`) · Çekirdek: Kişi 3

İnce bir katmandır (iş kuralı yok): MQTT'ye sözleşmeye uygun mesaj yayınlar, TimescaleDB'den okur,
canlı veriyi WebSocket ile tarayıcıya iter. Dokümantasyon: http://localhost:8000/docs

| Uç nokta | Ne yapar | Sahibi |
|---|---|---|
| `POST /api/auth/login` | Tek admin girişi → JWT | Kişi 3 |
| `GET /api/zones`, `WS /api/ws?token=` | Bölgeler + canlı ikiz/alarm akışı | Kişi 3 |
| `PUT /api/actuators/{id}/mode`, `POST /api/actuators/{id}/command` | Otomatik/Manuel + manuel komut (AUTO'da 409) | Kişi 3 |
| `GET/POST/PUT/DELETE /api/rules` | Kural yönetimi → `sera/config/rules` yayını | Kişi 2 |
| `GET /api/events` | Komut + alarm günlüğü | Kişi 2 |
| `GET /api/history` | 24h / 7d / 30d seri | Kişi 4 |
| `GET/POST/DELETE /api/harvests` | Hasat + iklim kıyası | Kişi 4 |
| `GET /api/reports/telemetry.csv`, `/summary.pdf` | Rapor indirme | Kişi 4 |

## Çalıştırma
```bash
pip install -e ../../common -r requirements.txt
pytest                                           # DB ve broker gerekmez (tests/fakes.py)
# Yerelde gerçek servislerle (önce: docker compose up -d mosquitto timescaledb)
set -a; . ../../.env; set +a                     # şifreler .env'den ortama
export DB_DSN="postgresql://$DB_USER:$DB_PASSWORD@localhost:5432/$DB_NAME" SEED_RULES_DIR=../rule_engine/rules
uvicorn --factory app.main:create_app --reload
```

## Yapı
```
app/main.py        create_app(): DI ile depolar + MQTT köprüsü, açılışta kural tohumlama
app/config.py      ayarlar sadece ortam değişkeninden; şifre için varsayılan yok
app/auth.py        giriş + JWT + require_admin
app/bus.py         MqttBus (yayınla/dinle), LiveState (son durum), LiveHub (WebSocket dağıtımı)
app/deps.py        Repos + get_repos/get_bus (testte sahteleri verilir)
app/repositories/  SQL burada; router'lar SQL bilmez (Repository)
app/routers/       uç noktalar (sahiplerine göre dosyalar)
tests/fakes.py     bellek içi depolar + sahte MQTT köprüsü
```

## Ortam değişkenleri
`DB_DSN`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `JWT_SECRET`, `MQTT_HOST`, `SEED_RULES_DIR`,
(ops.) `JWT_HOURS`, `CORS_ORIGINS`, `PDF_FONT`. Değerler `.env`'de durur, koda ve compose'a yazılmaz.

# Modül 4 — Depolama (TimescaleDB) + Grafana (Batch Layer)

**Sahibi:** _(isim yazın)_  ·  **Branch:** `feat/storage/...`

MQTT'deki **tüm** mesajları (telemetri, komut, aktüatör durumu, alarm) zaman serisi
veritabanına arşivler. Saatlik özet (continuous aggregate) haftalık verim tahmini için
batch layer'ı besler. Dashboard'un Geçmiş, Hasat ve Raporlar sayfaları bu veriyi API üzerinden okur.

## Girdi / Çıktı
- **Dinler:** `sera/telemetry/#`, `sera/command/#`, `sera/actuator/+/+/state`, `sera/alert/#`
- **Yazar:** TimescaleDB tabloları → `infra/timescaledb/init.sql`
- **Gösterir:** Dashboard (Geçmiş / Hasat / Raporlar). Opsiyonel: `docker compose --profile grafana up` → http://localhost:3000

## Çalıştırma
```bash
pip install -e ../../common -r requirements.txt
python -m ingestor.main --dry-run   # DB'siz: örnek mesajları satıra çevirip basar
docker compose up -d timescaledb grafana mosquitto   # kök klasörde
python -m ingestor.main             # DB_DSN ortam değişkeni ile bağlanır (şifre .env'den, koda yazılmaz)
pytest
```

## Başkalarına bağımlı mısın? Hayır.
Diğer modüller hazır olmasa da `python tools/replay.py telemetry_stream_drought --loop`
ile broker'a sürekli örnek veri basabilirsin. Tablo şeması sözleşmeden türetildi.

## TODO
- [x] Kuyruk dolarsa / DB uzun süre kopuksa diske taşma (`spool.py`, sqlite)
- [x] MQTT kalıcı oturum: ingestor kapalıyken gelen mesajlar broker'da bekliyor
- [x] Idempotent INSERT: `ON CONFLICT DO NOTHING` + benzersiz indeksler
- [ ] TimescaleDB sıkıştırma + diğer tablolara retention (Adım 3.4)

## API ve dashboard'daki parçaların
- `modules/api/app/db.py` — bağlantı havuzu
- `routers/history.py` + `repositories/history.py` — 24 sa (ham, 10 dk) / 7 gün (saatlik) / 30 gün (6 saatlik)
- `routers/harvests.py` + `repositories/harvests.py` — hasat CRUD + iklim kıyası
- `routers/reports.py` — CSV (Excel uyumlu) ve PDF özet (Türkçe font)
- `web/src/pages/HistoryPage.jsx`, `HarvestsPage.jsx`, `ReportsPage.jsx`

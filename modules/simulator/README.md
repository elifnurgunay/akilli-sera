# Modül 1 — Sensör Simülatörü

**Sahibi:** _(isim yazın)_  ·  **Branch:** `feat/simulator/...`

Yüzlerce sanal sensör üretir ve `sera/telemetry/{zone}/{type}/{sensorId}` topic'ine
`telemetry.schema.json` formatında yayınlar. Senaryolar (kuraklık, sıcak hava dalgası,
pH kayması...) ile tehlikeli durumlar yaratarak diğer modülleri test eder.

## Girdi / Çıktı
- **Dinler:** _(opsiyonel)_ `sera/actuator/+/+/state` → vana açılınca nemi artırmak gibi geri besleme
- **Yayınlar:** `sera/telemetry/...`

## Çalıştırma
```bash
pip install -e ../../common -r requirements.txt
python -m sim.main --dry-run --sensors-per-type 5      # MQTT'siz, ekrana basar
python -m sim.main --scenario drought --sensors-per-type 25   # broker gerekli (docker compose up mosquitto)
pytest
```

## Başkalarına bağımlı mısın? Hayır.
Broker yoksa `--dry-run` ile çalış. Çıktının doğru olduğunu `sera_common.validate` testleri garanti eder.

## TODO
- [x] Sensör başına gürültü ve yavaş değişim (birinci derece gecikme) — `sim/sensors.py`
- [x] Senaryolar: `normal`, `drought`, `humid`, `heatwave`, `heat_extreme`, `cold`, `ph_drift`, `ph_low`, `co2_high`, `co2_low`, `demo` (sunum: her bölgede bir kural)
- [ ] Senaryo: `sensor_fault` (sensör susar → kural motorunun bayat veri filtresi test edilir)
- [ ] 🛠️ Senaryoları `Scenario` soyut sınıfına çevirin (Strategy daha görünür olsun)
- [x] Gün/gece döngüsü (sıcaklık ve nem için sinüs; bir gün `SIM_DAY_SEC`=600 sn)
- [x] Aktüatör geri beslemesi: vana → nem, fan → sıcaklık + CO2, dozaj → pH, lamba → sıcaklık (kademeli)
- [ ] Ara sıra bozuk veri (`quality: "fault"`, uç değer) üret → kural motorunun dayanıklılığını test et
- [ ] Yük testi: 4 zone × 4 tip × 25 sensör = 400 sensör, saniyede 1 mesaj

## Dashboard'daki parçaların (iskelet + Canlı Panel)
`web/` klasörü (bkz. `web/README.md`): `App.jsx` (giriş, menü, alarm bildirimleri), `api.js`,
`useLive.js` (WebSocket), `pages/Login.jsx`, `pages/LivePage.jsx`, `components/Toasts.jsx`, `nginx.conf`.
- [ ] Canlı panelde bayat bölge uyarısı (ikiz görüntüsü 10 sn'den eskiyse kartı soluklaştır)
- [ ] Sensör kartına mini grafik (son 5 dk)

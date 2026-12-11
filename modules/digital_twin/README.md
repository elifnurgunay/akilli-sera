# Modül 3 — Dijital İkiz + Sanal Aktüatörler

**Sahibi:** _(isim yazın)_  ·  **Branch:** `feat/digital-twin/...`

Fiziksel seranın bellekte canlı bir nesne temsilini tutar (`Greenhouse → Zone → Sensor/Actuator`).
Kural motorunun komutlarını alır, sanal vana/lamba/fan/dozaj pompasını çalıştırır,
durumlarını ve zone özetini yayınlar. "Tüm hesaplamalar ikiz üzerinden doğrulanır."

## Girdi / Çıktı
- **Dinler:** `sera/telemetry/#`, `sera/command/#`, `sera/mode/#` (Otomatik/Manuel)
- **Yayınlar:** `sera/actuator/{zone}/{actuatorId}/state` (retained), `sera/twin/{zone}/state` (her N sn, retained)

## Çalıştırma
```bash
pip install -e ../../common -r requirements.txt
python -m twin.main --demo     # MQTT'siz: örnek telemetri + komutu uygular, twin_state basar
python -m twin.main            # broker'a bağlanır
pytest
```

## Otomatik / Manuel mod (State deseni)
| Mod | Kabul edilen komut | Reddedilen |
|---|---|---|
| `AUTO` (varsayılan) | `source.ruleId` (kural motoru) | `source.user` (dashboard) |
| `MANUAL` | `source.user` | `source.ruleId` |

MANUAL'e geçince kuralın başlattığı süre sayacı iptal edilir. Mod `sera/mode/...` retained olduğu için
ikiz yeniden başlasa da korunur. Ayrıntı: `docs/adr/0009-manuel-mod-ikizde.md`.

## Başkalarına bağımlı mısın? Hayır.
Kural motoru hazır değilse komutu elle gönder:
`python tools/publish_sample.py command` (kural komutu), `python tools/publish_sample.py actuator_mode`
(zone-A fanını MANUAL yapar), `python tools/publish_sample.py command__manual` (manuel komut).

## TODO
- [x] Otomatik/Manuel mod (`Mode`, `AutoMode`, `ManualMode`)
- [ ] 🛠️ Cihaz durumunu State sınıflarına çevirin: `OffState`, `OnState`, `FaultState`
- [ ] `durationSec` dolunca aktüatörü otomatik OFF yap (şu an `tick()` içinde basit hali var, test et)
- [ ] Komut doğrulama: ikiz üzerinden "bu komut mantıklı mı?" (örn. nem %90 iken vana ON → reddet + logla)
- [ ] Aktüatör arıza simülasyonu (`FAULT`) ve sağlık hesabına etkisi
- [ ] Sensör kopması: 30 sn veri gelmeyen sensörü `stale` işaretle
- [ ] (Bonus) Basit fizik modeli: vana açıkken nem dakikada +x artar → simülatöre geri besleme
- [ ] Reddedilen komut için alarm (`sera/alert/...`, ruleId: `twin-guard`) → dashboard'da görünsün

## API ve dashboard'daki parçaların (API çekirdeği)
- `modules/api/app/main.py`, `config.py`, `deps.py` — uygulama kurulumu, DI
- `auth.py` — tek admin girişi, JWT · `bus.py` — MQTT köprüsü + WebSocket yayını
- `routers/live.py` (bölgeler, `/api/ws`), `routers/control.py` (mod + manuel komut)
- `web/src/components/ActuatorControl.jsx`

# Modül 3 — Dijital İkiz + Sanal Aktüatörler

**Sahibi:** _(isim yazın)_  ·  **Branch:** `feat/digital-twin/...`

Fiziksel seranın bellekte canlı bir nesne temsilini tutar (`Greenhouse → Zone → Sensor/Actuator`).
Kural motorunun komutlarını alır, sanal vana/lamba/fan/dozaj pompasını çalıştırır,
durumlarını ve zone özetini yayınlar. "Tüm hesaplamalar ikiz üzerinden doğrulanır."

## Girdi / Çıktı
- **Dinler:** `sera/telemetry/#`, `sera/command/#`, `sera/mode/#` (Otomatik/Manuel), `sera/fault/#` (arıza simülasyonu)
- **Yayınlar:** `sera/actuator/{zone}/{actuatorId}/state` (retained), `sera/twin/{zone}/state` (her N sn, retained),
  `sera/alert/{zone}` (ruleId: `twin-guard`, `twin-verify`, `twin-fault`, `twin-stale`)

## Bir komutun yolculuğu (Chain of Responsibility)
Her komut aynı zincirden geçer (`twin/chain.py`). Her halka komutu ya durdurur ya da sıradakine iletir.
Sıra, öncelik hiyerarşisinin kendisidir: **Güvenlik > Manuel > Otomatik**.

```
komut ─► BlindZoneGuard  bölge kör mü? (vana/dozaj) ──── evet ─► reddet + WARNING (twin-safety)  ┐
         FaultGuard      cihaz arızalı mı? ───────────── evet ─► reddet + CRITICAL (twin-guard)  │ GÜVENLİK
         SanityGuard     komut mantıklı mı? ──────────── hayır ─► reddet + WARNING (twin-guard)  ┘
         ModeGate        MANUAL: kullanıcı, AUTO: kural ─ değil ─► yok say, bir kez bildir          YETKİ
         Execute         uygula, durumu yayınla, doğrulamayı zamanla
                           ▼  TWIN_VERIFY_SEC sonra
                         etki görüldü mü? ──────────────── hayır ─► WARNING (twin-verify)
                                                            art arda TWIN_FAULT_AFTER kez ─► FAULT
```
Güvenlik halkaları moddan önce gelir: MANUAL'deki kullanıcı da arızalı cihazı çalıştıramaz, nem %90'ken
vanayı açamaz. Yeni bir kural (örn. bakım modu) eklemek için zincire bir halka eklemek yeter.

## Güvenli durum
Bir bölgenin **hiçbir** sensöründen `TWIN_STALE_SEC` boyunca veri gelmezse bölge "kör" sayılır:
- Açık vana ve dozaj pompası **kendiliğinden kapatılır** (MANUAL'de bile) ve CRITICAL alarm (`twin-safety`) verilir.
- Veri geri gelene kadar bu iki cihaz açılamaz. Fan ve lamba zarar vermediği için olduğu gibi kalır.
- Veri gelince INFO alarmı verilir, cihazlar tekrar kullanılabilir (kapatılanlar kendiliğinden açılmaz).

| Cihaz | Koruma: şu durumda reddedilir | Doğrulama: beklenen etki |
|---|---|---|
| Vana | Tüm nem sensörleri ≥ %80 | Nem en az +2 artar |
| Fan | Tüm sıcaklıklar < 18°C **ve** CO₂ < 1200 | Sıcaklık ya da CO₂ en az 0,5 düşer |
| Dozaj | Tüm pH sensörleri ürünün hedef aralığında | pH hedefin ortasına en az 0,1 yaklaşır |
| Lamba | — (ışık sensörü yok) | — |

Koruma ortalamaya değil min/max'a bakar: kural motoru tek bir sensör eşik dışına çıkınca tetiklenir,
o yüzden doğru veriyle tetiklenmiş bir kural komutu asla reddedilmez. OFF komutu her zaman serbesttir.

## Sensör kopması
`TWIN_STALE_SEC` (30 sn) boyunca veri göndermeyen sensör "susmuş" sayılır: ortalamaya katılmaz,
`twin_state.staleSensors` listesinde görünür, bölge sağlığı en az WARNING olur (hiç taze veri yoksa CRITICAL).
Sustuğunda ve geri geldiğinde birer alarm üretilir. 10 dk susan sensör sökülmüş sayılıp takipten çıkar
(bölgede başka konuşan sensör varsa; hepsi sustuysa bölge kör kalır, bkz. Güvenli durum).

## Ayarlar (docker-compose / .env)
| Değişken | Varsayılan | Anlamı |
|---|---|---|
| `TWIN_STALE_SEC` | 30 | Sensör kaç sn sessiz kalınca susmuş sayılır |
| `TWIN_VERIFY_SEC` | 60 | Cihaz açıldıktan kaç sn sonra etkisine bakılır (0 = kapalı) |
| `TWIN_FAULT_AFTER` | 0 | Art arda kaç başarısız doğrulamada cihaz FAULT olur (0 = kapalı) |

> ⚠️ Simülatör henüz cihazlara tepki vermiyor (vana açılınca nemi artırmıyor). Bu yüzden canlı sistemde
> doğrulama genelde "etki görülmedi" der. Otomatik FAULT bu nedenle kapalı; simülatöre geri besleme
> eklenince `TWIN_FAULT_AFTER=3` yapın.

## Arıza simülasyonu (demo)
```bash
python tools/publish_sample.py actuator_fault          # zone-A vanası arızalanır → bölge CRITICAL
python tools/publish_sample.py actuator_fault__repair  # onarılır
```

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
ikiz yeniden başlasa da korunur.

**Manuel gözetim (`twin-manual`):** MANUEL'deki cihaz bölgeyi hedef dışında bırakırsa ikiz uyarır, 20 sn
(`TWIN_MANUAL_GRACE_SEC`) içinde düzelmezse cihazı AUTO'ya alır. Kullanıcı doğru cihazı açmışsa karışmaz. Ayrıntı: `docs/adr/0009-manuel-mod-ikizde.md`.

## Başkalarına bağımlı mısın? Hayır.
Kural motoru hazır değilse komutu elle gönder:
`python tools/publish_sample.py command` (kural komutu), `python tools/publish_sample.py actuator_mode`
(zone-A fanını MANUAL yapar), `python tools/publish_sample.py command__manual` (manuel komut).

## TODO
- [x] Otomatik/Manuel mod (`Mode`, `AutoMode`, `ManualMode`)
- [x] Cihaz durumu State sınıflarında: `OffState`, `OnState`, `FaultState`
- [x] `durationSec` dolunca otomatik OFF (testli)
- [x] Komut zinciri (Chain of Responsibility): Güvenlik > Manuel > Otomatik (`twin/chain.py`)
- [x] Güvenli durum: kör bölgede vana/dozaj kapanır
- [x] Komut koruması: ikiz üzerinden "bu komut mantıklı mı?" (`twin/checks.py`)
- [x] Sonuç doğrulama: açılan cihazın etkisi görüldü mü?
- [x] Aktüatör arıza simülasyonu (`FAULT`) ve sağlık hesabına etkisi
- [x] Sensör kopması: 30 sn veri gelmeyen sensör `staleSensors`
- [x] Reddedilen komut / görülmeyen etki / arıza / susan sensör için alarm → dashboard'da görünür
- [ ] (Bonus, simülatör tarafı) Basit fizik modeli: simülatör `sera/actuator/+/+/state` dinler,
      vana açıkken nemi artırır vb. Bu gelince `TWIN_FAULT_AFTER=3` açılabilir.

## API ve dashboard'daki parçaların (API çekirdeği)
- `modules/api/app/main.py`, `config.py`, `deps.py` — uygulama kurulumu, DI
- `auth.py` — tek admin girişi, JWT · `bus.py` — MQTT köprüsü + WebSocket yayını
- `routers/live.py` (bölgeler, `/api/ws`), `routers/control.py` (mod + manuel komut)
- `web/src/components/ActuatorControl.jsx`

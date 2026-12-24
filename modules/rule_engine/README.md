# Modül 2 — JSON Tabanlı Dinamik Kural Motoru (Speed Layer)

**Sahibi:** _(isim yazın)_  ·  **Branch:** `feat/rule-engine/...`

Akan telemetriyi milisaniyeler içinde kurallardan geçirir; koşul sağlanırsa
aktüatöre komut (`sera/command/...`) ve alarm (`sera/alert/...`) yayınlar.
Kurallar kodda değil, JSON'dadır (şema: `contracts/schemas/rule.schema.json`). Dashboard'dan
düzenlenen kurallar API tarafından `sera/config/rules` (retained) topic'ine yayınlanır; motor
yeniden başlatılmadan güncellenir. `rules/*.json` sadece ilk açılış / API yokken kullanılır.

Darbeli kural: domateste nem %60'ın altına inince vana 45 sn açılır.
```json
{ "id": "domates-nem-dusuk", "zone": "zone-A", "priority": 10, "cooldownSec": 60,
  "when": {"sensor":"humidity","op":"<","value":60},
  "then": [ {"command": {"actuator":"valve","action":"ON","durationSec":45}} ] }
```

Histerezisli kural (titreşim önleme): çilekte 10 sn boyunca > 24 ise fan %80, 22'nin altına inince kapat.
```json
{ "id": "cilek-sicaklik-yuksek", "zone": "zone-D", "priority": 10, "forSec": 10,
  "when":    {"sensor":"temperature","op":">","value":24},
  "release": {"sensor":"temperature","op":"<","value":22},
  "then":      [ {"command": {"actuator":"fan","action":"SET","level":80}} ],
  "onRelease": [ {"command": {"actuator":"fan","action":"OFF"}} ] }
```

`rules/default.json` ürün hedeflerinden üretilir (ürün başına 8 kural): `python tools/make_crop_rules.py`.
Değerler ve kaynakları: `docs/URUN-DEGERLERI.md`.

## Girdi / Çıktı
- **Dinler:** `sera/telemetry/#`, `sera/config/rules` (kural seti, hot reload),
  `sera/actuator/+/+/state` (cihaz durumu, geri besleme)
- **Yayınlar:** `sera/command/{zone}/{actuatorId}`, `sera/alert/{zone}`

## Çalıştırma
```bash
pip install -e ../../common -r requirements.txt
python -m engine.main --replay drought     # MQTT'siz: örnek kuraklık akışını kurallardan geçirir
python -m engine.main                      # broker'a bağlanır
pytest
```

## Başkalarına bağımlı mısın? Hayır.
Simülatör hazır olmasa da `contracts/samples/telemetry_stream_drought.jsonl` ile çalışır.
Komutların aktüatöre gidip gitmediğini görmek için: `python tools/mqtt_tail.py 'sera/command/#'`.

## Değerlendirme modeli
Her zone için her sensör tipinin **son taze değerlerinin ortalaması** tutulur (`engine/state.py`);
`quality != ok` ve 30 sn'den eski okumalar ortalamaya girmez. Bir telemetri gelince sadece o zone'un
kuralları değerlendirilir. Her (kural, zone) bir durum makinesidir (`RuleRun`: PASİF → BEKLİYOR → AKTİF).
Aynı aktüatörü isteyen aktif kurallardan `priority` değeri küçük olan kazanır (`_arbitrate`).

| Durum | Ne zaman |
|---|---|
| PASİF | koşul sağlanmıyor |
| BEKLİYOR | koşul sağlanıyor, `forSec` dolmadı (veya darbeli kuralda cooldown bekleniyor) |
| AKTİF | histerezisli kural tetiklendi; `release` sağlanınca `onRelease` + PASİF |

## TODO
- [x] Hot reload: `sera/config/rules` (API'den) → `set_rules()`
- [x] "X sn boyunca" (`forSec`) ve histerezis (`release` / `onRelease`)
- [x] `quality != "ok"` olan / bayat (stale) okumaları yok say
- [x] Çakışan kurallar → `priority` hakemi
- [x] `RuleRun` durumlarını State sınıflarına bölün (`IdleState`, `PendingState`, `ActiveState`) → `engine/rule_states.py`
- [x] Koşulları sınıflara çevirin (`AndCondition`, `Comparison`…) → Composite/Interpreter görünür olsun → `engine/conditions.py`
- [ ] Zaman penceresi operatörü: "son 60 sn ortalaması" (`window` alanı, şema PR'ı gerekir)
- [x] Bayat sensör alarmı: `view.stale_sensors()` boş değilse INFO alarm (`RuleEngine.check_stale`, sensör başına bir kez).
  Varsayılan **kapalı**: susan sensörü dijital ikiz bildiriyor (`twin-stale`), panelde çift uyarı olmasın.
  Açmak için `RULE_STALE_ALERTS=1`.
- [x] Gecikme ölçümü: telemetri `ts` → komut `ts` farkını logla (hedef < 50 ms) (`engine/metrics.py`, dakikada bir özet)
- [ ] Dashboard: Kurallar sayfasında JSON yerine alan alan form (`web/src/pages/RulesPage.jsx`)
- [x] (Bonus) Dijital ikizle doğrulama. Komut öncesi mantık kontrolünü ikiz yapıyor (`twin/chain.py`);
  motor da cihaz durumunu (`sera/actuator/+/+/state`) dinleyip uygulanmamış komutu yeniden gönderiyor
  (`RuleEngine.on_actuator_state`: Manuel → Otomatik dönüşü, onarım sonrası; cihaz başına en fazla 30 sn'de bir)

## API ve dashboard'daki parçaların
- `modules/api/app/routers/rules.py` + `repositories/rules.py` — kural CRUD, her değişiklikte kural setini yayınlar
- `modules/api/app/routers/events.py` + `repositories/events.py` — komut + alarm günlüğü
- `web/src/pages/RulesPage.jsx`, `EventsPage.jsx`

# contracts/ — Ortak Sözleşmeler (Contract-First)

Bu klasör **4 modülün birbirleriyle konuştuğu tek dildir**. Kimse diğerinin
koduna bakmak zorunda değildir; herkes sadece buradaki sözleşmeye uyar.

> ⚠️ Bu klasördeki bir dosyayı değiştirmek **4 kişinin de onayını** gerektirir
> (bkz. `.github/CODEOWNERS`). Değişiklik geriye uyumsuzsa `schemaVersion` artırılır.

## MQTT Topic'leri

| Topic | Yayınlayan | Dinleyen | Şema | QoS |
|---|---|---|---|---|
| `sera/telemetry/{zone}/{type}/{sensorId}` | Simülatör | Kural motoru, Dijital ikiz, Depolama | `telemetry.schema.json` | 0 |
| `sera/command/{zone}/{actuatorId}` | Kural motoru, API (manuel) | Dijital ikiz (aktüatörler) , Depolama | `command.schema.json` | 1 |
| `sera/actuator/{zone}/{actuatorId}/state` | Dijital ikiz | Kural motoru (opsiyonel), Depolama | `actuator_state.schema.json` | 1 (retained) |
| `sera/twin/{zone}/state` | Dijital ikiz | API (WebSocket ile dashboard'a) | `twin_state.schema.json` | 0 (retained) |
| `sera/alert/{zone}` | Kural motoru, Dijital ikiz (`twin-*`) | Depolama, API (canlı uyarı) | `alert.schema.json` | 1 |
| `sera/mode/{zone}/{actuatorId}` | API (dashboard) | Dijital ikiz, API | `actuator_mode.schema.json` | 1 (retained) |
| `sera/config/rules` | API (dashboard) | Kural motoru (hot reload) | `rule_set.schema.json` | 1 (retained) |
| `sera/fault/{zone}/{actuatorId}` | Geliştirici aracı (demo) | Dijital ikiz | `actuator_fault.schema.json` | 1 |

> `sera/command/...` artık iki kaynaktan gelebilir: kural motoru (`source.ruleId`) veya
> dashboard'dan manuel kontrol (`source.user`). Dijital ikiz, aktüatör **AUTO** moddaysa sadece
> kural komutlarını, **MANUAL** moddaysa sadece kullanıcı komutlarını uygular.

Wildcard örnekleri: tüm telemetri `sera/telemetry/#`, sadece zone-A sıcaklık
`sera/telemetry/zone-A/temperature/+`.

## Sabit değerler

- **zone**: `zone-A`, `zone-B`, `zone-C`, `zone-D` (kebab-case, `zone-` önekli)
- **type** (sensör tipi) ve birimi:
  | type | unit | normal aralık |
  |---|---|---|
  | `humidity` | `%` | A 60–80 · B 50–70 · C 65–85 · D 40–60 |
  | `temperature` | `C` | A 18–26 · B 18–24 · C 18–25 · D 15–24 |
  | `co2` | `ppm` | A, B 400–1000 · C 400–900 · D 400–1500 |
  | `ph` | `pH` | A 5.5–6.1 · B 5.6–6.0 · C, D 5.5–6.0 |
- **sensorId**: `{zone}-{type}-{3 haneli no}` → `zone-A-humidity-007`
- **actuatorId**: `{zone}-{kind}-{2 haneli no}` → `zone-A-valve-01`
  - kind: `valve` (sulama vanası), `lamp` (büyüme lambası), `fan` (havalandırma), `doser` (pH dozaj pompası)
- **ts**: ISO-8601 UTC, milisaniyeli: `2026-12-08T12:00:00.123Z`

## Dosyalar

- `schemas/` → JSON Schema (draft 2020-12). Kod içinde `sera_common.validate()` ile kullanılır.
- `samples/` → Her şemaya uyan örnek mesajlar. Mock/test için kullanın.
  Aynı şemanın ikinci örneği `<şema>__<ad>.json` olarak adlandırılır (örn. `command__manual.json`).
- REST API sözleşmesi (dashboard ↔ API): API çalışırken http://localhost:8000/docs (OpenAPI, otomatik üretilir).
- Python sabitleri: `common/sera_common/topics.py` (bu tablo ile birebir aynı tutulmalı).

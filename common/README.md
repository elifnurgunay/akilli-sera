# common/ — `sera_common` ortak Python paketi

Her modül bunu kurar: `pip install -e common/`

- `topics.py` → topic şablonları ve parse fonksiyonları (contracts/README.md ile birebir)
- `schema.py` → `validate(kind, msg)`; mesajı `contracts/schemas/*.json` ile doğrular
- `mqtt.py` → `make_client(name)`, `publish_json(...)` — ortak bağlantı ayarları (env: `MQTT_HOST`, `MQTT_PORT`)
- `timeutil.py` → `now_iso()` → `2026-12-08T12:00:00.123Z`
- `samples.py` → `load_sample("telemetry")`, `iter_jsonl("telemetry_stream_drought")`

Bu paketi değiştirmek de `contracts/` gibi ortak PR gerektirir.

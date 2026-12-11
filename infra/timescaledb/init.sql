-- Akıllı Sera — TimescaleDB şeması (Batch / Storage Layer)
-- docker compose ilk açılışta otomatik çalıştırır. Sahibi: Modül 4.
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- Ham telemetri (contracts/schemas/telemetry.schema.json)
CREATE TABLE IF NOT EXISTS telemetry (
    ts         TIMESTAMPTZ      NOT NULL,
    sensor_id  TEXT             NOT NULL,
    zone       TEXT             NOT NULL,
    type       TEXT             NOT NULL,
    value      DOUBLE PRECISION NOT NULL,
    unit       TEXT             NOT NULL,
    quality    TEXT             NOT NULL DEFAULT 'ok'
);
SELECT create_hypertable('telemetry', 'ts', if_not_exists => TRUE);
CREATE INDEX IF NOT EXISTS telemetry_zone_type_ts ON telemetry (zone, type, ts DESC);

-- Komutlar (command.schema.json)
CREATE TABLE IF NOT EXISTS commands (
    ts           TIMESTAMPTZ NOT NULL,
    command_id   TEXT        NOT NULL,
    actuator_id  TEXT        NOT NULL,
    zone         TEXT        NOT NULL,
    action       TEXT        NOT NULL,
    level        DOUBLE PRECISION,
    duration_sec INTEGER,
    rule_id      TEXT,              -- kural motoru verdiyse
    issued_by    TEXT,              -- dashboard'dan manuel verildiyse kullanıcı
    reason       TEXT
);
SELECT create_hypertable('commands', 'ts', if_not_exists => TRUE);

-- Aktüatör durum geçmişi (actuator_state.schema.json)
CREATE TABLE IF NOT EXISTS actuator_states (
    ts          TIMESTAMPTZ NOT NULL,
    actuator_id TEXT        NOT NULL,
    zone        TEXT        NOT NULL,
    state       TEXT        NOT NULL,
    level       DOUBLE PRECISION NOT NULL,
    mode        TEXT                         -- AUTO | MANUAL
);
SELECT create_hypertable('actuator_states', 'ts', if_not_exists => TRUE);

-- Alarmlar (alert.schema.json)
CREATE TABLE IF NOT EXISTS alerts (
    ts        TIMESTAMPTZ NOT NULL,
    alert_id  TEXT        NOT NULL,
    zone      TEXT        NOT NULL,
    rule_id   TEXT        NOT NULL,
    severity  TEXT        NOT NULL,
    message   TEXT        NOT NULL,
    snapshot  JSONB
);
SELECT create_hypertable('alerts', 'ts', if_not_exists => TRUE);

-- Batch layer: saatlik özet (haftalık verim tahmin modeli bunu okur)
CREATE MATERIALIZED VIEW IF NOT EXISTS telemetry_hourly
WITH (timescaledb.continuous, timescaledb.materialized_only = false) AS  -- son saatler de görünsün (real-time aggregate)
SELECT time_bucket('1 hour', ts) AS bucket, zone, type,
       avg(value) AS avg_value, min(value) AS min_value, max(value) AS max_value, count(*) AS n
FROM telemetry
GROUP BY bucket, zone, type
WITH NO DATA;

SELECT add_continuous_aggregate_policy('telemetry_hourly',
    start_offset => INTERVAL '3 hours', end_offset => INTERVAL '1 minute',
    schedule_interval => INTERVAL '5 minutes', if_not_exists => TRUE);

-- Ham veriyi 30 gün tut (özetler kalır)
SELECT add_retention_policy('telemetry', INTERVAL '30 days', if_not_exists => TRUE);

-- ===================== API / Dashboard tabloları (sahibi: ilgili modül) =====================

-- Bölgeler ve yetiştirilen bitki (dashboard'da gösterilir; hasat formunda varsayılan ürün)
CREATE TABLE IF NOT EXISTS zones (
    zone  TEXT PRIMARY KEY,
    name  TEXT NOT NULL,
    crop  TEXT NOT NULL
);
INSERT INTO zones (zone, name, crop) VALUES
    ('zone-A', 'Bölge A', 'Domates'),
    ('zone-B', 'Bölge B', 'Marul'),
    ('zone-C', 'Bölge C', 'Biber'),
    ('zone-D', 'Bölge D', 'Çilek')
ON CONFLICT (zone) DO NOTHING;

-- Kurallar (Modül 2). body = rule.schema.json'a uyan JSON. API değişince sera/config/rules yayınlar.
CREATE TABLE IF NOT EXISTS rules (
    id          TEXT PRIMARY KEY,
    body        JSONB       NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Hasatlar (Modül 4) — elle girilir
CREATE TABLE IF NOT EXISTS harvests (
    id           SERIAL PRIMARY KEY,
    zone         TEXT         NOT NULL REFERENCES zones(zone),
    crop         TEXT         NOT NULL,
    period_start TIMESTAMPTZ  NOT NULL,
    period_end   TIMESTAMPTZ  NOT NULL,
    yield_kg     NUMERIC(8,2) NOT NULL CHECK (yield_kg >= 0),
    note         TEXT,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CHECK (period_end > period_start)
);

-- Verim analizi 1. aşama: her hasat dönemi için iklim ortalamaları + normal aralık dışında geçen
-- sensör-saat sayısı (her sensör tipinin her saati 1 sayılır; hours_with_data aynı birimde toplamdır).
-- 2. aşamada (ML) bu görünüm doğrudan eğitim verisi olur: girdi = iklim kolonları, hedef = yield_kg.
-- Normal aralıklar contracts/README.md ile aynı tutulmalı.
CREATE OR REPLACE VIEW harvest_climate AS
SELECT h.id, h.zone, h.crop, h.period_start, h.period_end, h.yield_kg,
       round(avg(t.avg_value) FILTER (WHERE t.type = 'temperature')::numeric, 2) AS avg_temperature,
       round(avg(t.avg_value) FILTER (WHERE t.type = 'humidity')::numeric, 2)    AS avg_humidity,
       round(avg(t.avg_value) FILTER (WHERE t.type = 'co2')::numeric, 0)         AS avg_co2,
       round(avg(t.avg_value) FILTER (WHERE t.type = 'ph')::numeric, 2)          AS avg_ph,
       count(*) FILTER (WHERE
            (t.type = 'temperature' AND (t.avg_value < 18  OR t.avg_value > 28))   OR
            (t.type = 'humidity'    AND (t.avg_value < 50  OR t.avg_value > 80))   OR
            (t.type = 'co2'         AND (t.avg_value < 400 OR t.avg_value > 1200)) OR
            (t.type = 'ph'          AND (t.avg_value < 5.5 OR t.avg_value > 6.5))) AS hours_out_of_range,
       count(t.bucket) AS hours_with_data
FROM harvests h
LEFT JOIN telemetry_hourly t
       ON t.zone = h.zone AND t.bucket >= h.period_start AND t.bucket < h.period_end
GROUP BY h.id;

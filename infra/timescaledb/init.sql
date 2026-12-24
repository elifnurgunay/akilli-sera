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
-- 1 günlük chunk (Adım 3.4): ~35 milyon satır/gün; varsayılan 7 gün tek chunk için çok büyük.
SELECT create_hypertable('telemetry', 'ts', chunk_time_interval => INTERVAL '1 day', if_not_exists => TRUE);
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

-- Idempotent INSERT (Adım 3.3): ingestor "INSERT ... ON CONFLICT DO NOTHING" kullanır.
-- MQTT tekrar teslimi veya disk tamponundan yeniden aktarım aynı satırı ikinci kez getirirse
-- bu indeksler sayesinde yok sayılır. Hypertable'da benzersiz indeks ts'yi içermek zorunda.
CREATE UNIQUE INDEX IF NOT EXISTS telemetry_sensor_ts_uniq       ON telemetry (sensor_id, ts);
CREATE UNIQUE INDEX IF NOT EXISTS commands_command_ts_uniq       ON commands (command_id, ts);
CREATE UNIQUE INDEX IF NOT EXISTS actuator_states_act_ts_uniq    ON actuator_states (actuator_id, ts);
CREATE UNIQUE INDEX IF NOT EXISTS alerts_alert_ts_uniq           ON alerts (alert_id, ts);

-- Batch layer: saatlik özet (haftalık verim tahmin modeli bunu okur)
CREATE MATERIALIZED VIEW IF NOT EXISTS telemetry_hourly
WITH (timescaledb.continuous, timescaledb.materialized_only = false) AS  -- son saatler de görünsün (real-time aggregate)
SELECT time_bucket('1 hour', ts) AS bucket, zone, type,
       avg(value) AS avg_value, min(value) AS min_value, max(value) AS max_value, count(*) AS n
FROM telemetry
GROUP BY bucket, zone, type
WITH NO DATA;

-- Pencere 2 gün (Adım 3.4): DB kesintisinden sonra disk tamponundan geç gelen satırlar da özete girer.
SELECT add_continuous_aggregate_policy('telemetry_hourly',
    start_offset => INTERVAL '2 days', end_offset => INTERVAL '1 minute',
    schedule_interval => INTERVAL '5 minutes', if_not_exists => TRUE);

-- 10 dakikalık özet (Adım 3.4): 24 saatlik grafik ve CSV raporu bunu okur, ham tabloyu taramaz.
CREATE MATERIALIZED VIEW IF NOT EXISTS telemetry_10m
WITH (timescaledb.continuous, timescaledb.materialized_only = false) AS
SELECT time_bucket('10 minutes', ts) AS bucket, zone, type,
       avg(value) AS avg_value, min(value) AS min_value, max(value) AS max_value, count(*) AS n
FROM telemetry
GROUP BY bucket, zone, type
WITH NO DATA;

SELECT add_continuous_aggregate_policy('telemetry_10m',
    start_offset => INTERVAL '2 days', end_offset => INTERVAL '10 minutes',
    schedule_interval => INTERVAL '5 minutes', if_not_exists => TRUE);

-- Sıkıştırma (Adım 3.4, TimescaleDB 2.18+): 2 günden eski telemetri chunk'ları sütun formatına çevrilir.
-- segmentby/orderby benzersiz indeks (sensor_id, ts) ile aynı -> ON CONFLICT DO NOTHING çalışmaya devam eder.
ALTER TABLE telemetry SET (
    timescaledb.enable_columnstore = true,
    timescaledb.segmentby = 'sensor_id',
    timescaledb.orderby = 'ts DESC'
);
CALL add_columnstore_policy('telemetry', after => INTERVAL '2 days', if_not_exists => true);

-- Saklama süreleri: ham telemetri 30 gün, 10 dk özet 90 gün, saatlik özet süresiz.
-- actuator_states su/enerji tasarruf raporu için 1 yıl tutulur.
SELECT add_retention_policy('telemetry',       INTERVAL '30 days',  if_not_exists => TRUE);
SELECT add_retention_policy('telemetry_10m',   INTERVAL '90 days',  if_not_exists => TRUE);
SELECT add_retention_policy('commands',        INTERVAL '365 days', if_not_exists => TRUE);
SELECT add_retention_policy('alerts',          INTERVAL '365 days', if_not_exists => TRUE);
SELECT add_retention_policy('actuator_states', INTERVAL '365 days', if_not_exists => TRUE);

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

-- Ürün hedefleri (sera_common/crops.py ile aynı; tools/make_crop_rules.py denetler)
CREATE TABLE IF NOT EXISTS zone_targets (
    zone TEXT             NOT NULL REFERENCES zones(zone),
    type TEXT             NOT NULL,
    lo   DOUBLE PRECISION NOT NULL,
    hi   DOUBLE PRECISION NOT NULL CHECK (hi > lo),
    PRIMARY KEY (zone, type)
);
INSERT INTO zone_targets (zone, type, lo, hi) VALUES
    ('zone-A', 'temperature', 18, 26),
    ('zone-A', 'humidity', 60, 80),
    ('zone-A', 'co2', 400, 1000),
    ('zone-A', 'ph', 5.5, 6.1),
    ('zone-B', 'temperature', 18, 24),
    ('zone-B', 'humidity', 50, 70),
    ('zone-B', 'co2', 400, 1000),
    ('zone-B', 'ph', 5.6, 6),
    ('zone-C', 'temperature', 18, 25),
    ('zone-C', 'humidity', 65, 85),
    ('zone-C', 'co2', 400, 900),
    ('zone-C', 'ph', 5.5, 6),
    ('zone-D', 'temperature', 15, 24),
    ('zone-D', 'humidity', 40, 60),
    ('zone-D', 'co2', 400, 1500),
    ('zone-D', 'ph', 5.5, 6)
ON CONFLICT (zone, type) DO UPDATE SET lo = excluded.lo, hi = excluded.hi;
-- <zone_targets son>

-- Verim analizi 1. aşama: her hasat dönemi için iklim ortalamaları + normal aralık dışında geçen
-- sensör-saat sayısı (her sensör tipinin her saati 1 sayılır; hours_with_data aynı birimde toplamdır).
-- 2. aşamada (ML) bu görünüm doğrudan eğitim verisi olur: girdi = iklim kolonları, hedef = yield_kg.
-- Hedef aralıklar ürüne göre değişir ve zone_targets tablosundan okunur.
CREATE OR REPLACE VIEW harvest_climate AS
SELECT h.id, h.zone, h.crop, h.period_start, h.period_end, h.yield_kg,
       round(avg(t.avg_value) FILTER (WHERE t.type = 'temperature')::numeric, 2) AS avg_temperature,
       round(avg(t.avg_value) FILTER (WHERE t.type = 'humidity')::numeric, 2)    AS avg_humidity,
       round(avg(t.avg_value) FILTER (WHERE t.type = 'co2')::numeric, 0)         AS avg_co2,
       round(avg(t.avg_value) FILTER (WHERE t.type = 'ph')::numeric, 2)          AS avg_ph,
       count(*) FILTER (WHERE t.avg_value < z.lo OR t.avg_value > z.hi) AS hours_out_of_range,
       count(t.bucket) AS hours_with_data
FROM harvests h
LEFT JOIN telemetry_hourly t
       ON t.zone = h.zone AND t.bucket >= h.period_start AND t.bucket < h.period_end
LEFT JOIN zone_targets z ON z.zone = t.zone AND z.type = t.type
GROUP BY h.id;

-- ===================== Su / enerji tasarruf raporu (Adım 4, sahibi: Modül 4) =====================
-- Fikir: aktüatörlerin gerçekte AÇIK kaldığı süreyi actuator_states geçmişinden hesapla, saatlik tüketimle
-- çarp ve "sabit zamanlayıcı" senaryosuyla (klasik sera: vana her gün belli saatlerde açılır) karşılaştır.
-- Tüketim değerleri ÖLÇÜM DEĞİL VARSAYIMDIR; gerçek cihaz bilgisiyle güncelleyin:
--   UPDATE savings_settings SET rate_per_hour = 480 WHERE kind = 'valve';
CREATE TABLE IF NOT EXISTS savings_settings (
    kind                TEXT PRIMARY KEY CHECK (kind IN ('valve', 'fan', 'lamp', 'doser')),
    resource            TEXT NOT NULL CHECK (resource IN ('su', 'enerji')),
    unit                TEXT NOT NULL,                                   -- 'L' veya 'kWh'
    rate_per_hour       DOUBLE PRECISION NOT NULL CHECK (rate_per_hour >= 0),   -- %100 seviyede saatlik tüketim
    timer_hours_per_day DOUBLE PRECISION NOT NULL CHECK (timer_hours_per_day BETWEEN 0 AND 24),  -- karşılaştırma senaryosu
    note                TEXT
);
INSERT INTO savings_settings (kind, resource, unit, rate_per_hour, timer_hours_per_day, note) VALUES
    ('valve', 'su',     'L',   600,  1, 'Varsayım: bölge başına damla sulama hattı 10 L/dk; zamanlayıcı günde 4 x 15 dk açar'),
    ('fan',   'enerji', 'kWh', 0.75, 8, 'Varsayım: 750 W fan; termostatsız zamanlayıcı günde 8 saat çalıştırır')
ON CONFLICT (kind) DO NOTHING;

-- Dönem içindeki açık kalma süresi ve tüketim, bölge x cihaz türü başına.
-- Her durum satırı bir sonraki satıra kadar geçerlidir (lead). Dönem sınırlarına kırpılır.
-- Dönem başında açık olan cihaz için başlangıçtan önceki son durum (en fazla 1 gün geriye) de alınır.
-- Yalnızca bölgeden sensör verisi gelen 10 dakikalık dilimler sayılır (covered): sistem kapalıyken geçen
-- günler ne "tasarruf" ne de (açık kalmış görünen cihaz için) "tüketim" olarak yazılır.
CREATE OR REPLACE FUNCTION savings_report(p_start TIMESTAMPTZ, p_end TIMESTAMPTZ, p_zone TEXT DEFAULT NULL)
RETURNS TABLE (zone TEXT, kind TEXT, resource TEXT, unit TEXT, on_hours NUMERIC,
               actual NUMERIC, timer NUMERIC, saved NUMERIC, saved_pct NUMERIC)
LANGUAGE sql STABLE AS $$
WITH bounds AS (
    SELECT p_start AS s0, LEAST(p_end, now()) AS e0
),
rows AS (
    SELECT a.actuator_id, a.zone, a.ts, a.state, a.level
    FROM actuator_states a, bounds b
    WHERE a.ts >= b.s0 AND a.ts < b.e0 AND (p_zone IS NULL OR a.zone = p_zone)
    UNION ALL
    SELECT * FROM (
        SELECT DISTINCT ON (a.actuator_id) a.actuator_id, a.zone, a.ts, a.state, a.level
        FROM actuator_states a, bounds b
        WHERE a.ts < b.s0 AND a.ts >= b.s0 - INTERVAL '1 day' AND (p_zone IS NULL OR a.zone = p_zone)
        ORDER BY a.actuator_id, a.ts DESC
    ) onceki
),
covered AS MATERIALIZED (
    SELECT t.zone, GREATEST(t.bucket, b.s0) AS s, LEAST(t.bucket + INTERVAL '10 minutes', b.e0) AS e
    FROM (SELECT DISTINCT zone, bucket FROM telemetry_10m, bounds
          WHERE bucket > s0 - INTERVAL '10 minutes' AND bucket < e0 AND (p_zone IS NULL OR zone = p_zone)) t, bounds b
),
hours AS (
    SELECT c.zone, sum(extract(epoch FROM c.e - c.s)) / 3600.0 AS h FROM covered c GROUP BY c.zone
),
intervals AS (
    SELECT r.zone, split_part(r.actuator_id, '-', 3) AS kind, r.state, r.level,
           GREATEST(r.ts, b.s0) AS s,
           COALESCE(lead(r.ts) OVER (PARTITION BY r.actuator_id ORDER BY r.ts), b.e0) AS e
    FROM rows r, bounds b
),
used AS (
    SELECT i.zone, i.kind,
           sum(extract(epoch FROM LEAST(i.e, c.e) - GREATEST(i.s, c.s)) / 3600.0)                     AS on_hours,
           sum(extract(epoch FROM LEAST(i.e, c.e) - GREATEST(i.s, c.s)) / 3600.0 * i.level / 100.0)   AS level_hours
    FROM intervals i
    JOIN covered c ON c.zone = i.zone AND c.s < i.e AND c.e > i.s
    WHERE i.state = 'ON' AND i.e > i.s
    GROUP BY i.zone, i.kind
),
calc AS (
    SELECT z.zone, st.kind, st.resource, st.unit,
           COALESCE(u.on_hours, 0)                                         AS on_hours,
           COALESCE(u.level_hours, 0) * st.rate_per_hour                   AS actual,
           st.timer_hours_per_day * st.rate_per_hour * COALESCE(h.h, 0) / 24.0   AS timer
    FROM zones z CROSS JOIN savings_settings st
    LEFT JOIN hours h ON h.zone = z.zone
    LEFT JOIN used u ON u.zone = z.zone AND u.kind = st.kind
    WHERE p_zone IS NULL OR z.zone = p_zone
)
SELECT c.zone, c.kind, c.resource, c.unit,
       round(c.on_hours::numeric, 2), round(c.actual::numeric, 1), round(c.timer::numeric, 1),
       round((c.timer - c.actual)::numeric, 1),
       CASE WHEN c.timer > 0 THEN round((100 * (c.timer - c.actual) / c.timer)::numeric, 1) END
FROM calc c
ORDER BY c.zone, c.kind;
$$;

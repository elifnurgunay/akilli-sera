-- Adım 3.4: TimescaleDB optimizasyonu (çalışan veritabanına BİR KEZ uygulanır; tekrar çalıştırmak zararsızdır).
-- Yeni kurulumda gerek yok: aynı komutlar init.sql'de var.
-- NOT: BEGIN/COMMIT YOK. Sürekli özet (continuous aggregate) oluşturma ve doldurma işlemleri
-- işlem bloğu (transaction) içinde çalışamaz.
-- Gerekli sürüm: TimescaleDB 2.18 veya üstü (columnstore API). Kontrol:
--   SELECT extversion FROM pg_extension WHERE extname = 'timescaledb';

-- 1) Yeni chunk'lar 1 günlük olsun (400 satır/sn ~ 35 milyon satır/gün; 7 günlük chunk çok büyük olur).
--    Yalnızca bundan sonra açılan chunk'ları etkiler.
SELECT set_chunk_time_interval('telemetry', INTERVAL '1 day');

-- 2) Telemetri sıkıştırma (columnstore): 2 günden eski chunk'lar sütun formatına çevrilir.
--    segmentby = sensor_id, orderby = ts DESC -> benzersiz indeks (sensor_id, ts) ile birebir uyumlu,
--    böylece geç gelen tampon verisi için ON CONFLICT DO NOTHING çalışmaya devam eder.
ALTER TABLE telemetry SET (
    timescaledb.enable_columnstore = true,
    timescaledb.segmentby = 'sensor_id',
    timescaledb.orderby = 'ts DESC'
);
CALL add_columnstore_policy('telemetry', after => INTERVAL '2 days', if_not_exists => true);

-- 3) 10 dakikalık özet: 24 saatlik grafik ve CSV artık ham tabloyu taramaz.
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
SELECT add_retention_policy('telemetry_10m', INTERVAL '90 days', if_not_exists => TRUE);

-- Mevcut ham veriyi (en fazla 30 gün) özete doldur.
CALL refresh_continuous_aggregate('telemetry_10m', now() - INTERVAL '31 days', now() - INTERVAL '10 minutes');

-- 4) Saatlik özetin yenileme penceresini 3 saatten 2 güne çıkar: veritabanı kesintisinden sonra
--    disk tamponundan (Adım 3.2) geç gelen eski satırlar da özete girsin.
SELECT remove_continuous_aggregate_policy('telemetry_hourly', if_exists => TRUE);
SELECT add_continuous_aggregate_policy('telemetry_hourly',
    start_offset => INTERVAL '2 days', end_offset => INTERVAL '1 minute',
    schedule_interval => INTERVAL '5 minutes', if_not_exists => TRUE);

-- 5) Diğer tablolar için saklama süresi (önceden sınırsız büyüyordu).
--    actuator_states su/enerji tasarruf raporu için 1 yıl tutulur.
SELECT add_retention_policy('commands',        INTERVAL '365 days', if_not_exists => TRUE);
SELECT add_retention_policy('alerts',          INTERVAL '365 days', if_not_exists => TRUE);
SELECT add_retention_policy('actuator_states', INTERVAL '365 days', if_not_exists => TRUE);
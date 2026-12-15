-- Adım 3.3: idempotent INSERT için benzersiz indeksler (MEVCUT veritabanları için).
-- Yeni kurulumlarda init.sql zaten bu indeksleri oluşturur; bu dosya volume'u silmeden
-- güncellemek içindir. DBeaver'da veya:
--   docker compose exec -T timescaledb psql -U sera -d sera < infra/timescaledb/migrations/2026-12-15-idempotent-insert.sql
-- Birden fazla kez çalıştırmak güvenlidir.

BEGIN;

-- 1) Daha önce oluşmuş çift satırları temizle (aynı anahtar + aynı ts → birini bırak).
--    Aynı ts aynı chunk'a düştüğü için ctid karşılaştırması hypertable'da da doğrudur.
DELETE FROM telemetry a USING telemetry b
 WHERE a.sensor_id = b.sensor_id AND a.ts = b.ts AND a.ctid < b.ctid;
DELETE FROM commands a USING commands b
 WHERE a.command_id = b.command_id AND a.ts = b.ts AND a.ctid < b.ctid;
DELETE FROM actuator_states a USING actuator_states b
 WHERE a.actuator_id = b.actuator_id AND a.ts = b.ts AND a.ctid < b.ctid;
DELETE FROM alerts a USING alerts b
 WHERE a.alert_id = b.alert_id AND a.ts = b.ts AND a.ctid < b.ctid;

-- 2) Benzersiz indeksler (hypertable'da benzersiz indeks zaman kolonunu içermek zorunda).
CREATE UNIQUE INDEX IF NOT EXISTS telemetry_sensor_ts_uniq       ON telemetry (sensor_id, ts);
CREATE UNIQUE INDEX IF NOT EXISTS commands_command_ts_uniq       ON commands (command_id, ts);
CREATE UNIQUE INDEX IF NOT EXISTS actuator_states_act_ts_uniq    ON actuator_states (actuator_id, ts);
CREATE UNIQUE INDEX IF NOT EXISTS alerts_alert_ts_uniq           ON alerts (alert_id, ts);

COMMIT;
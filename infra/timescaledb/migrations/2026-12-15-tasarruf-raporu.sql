-- Adım 4: su/enerji tasarruf raporu. Çalışan veritabanına bir kez uygulanır; tekrar çalıştırmak zararsızdır.
-- Yeni kurulumda gerek yok: aynı komutlar init.sql'in sonunda var.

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
intervals AS (
    SELECT r.zone, split_part(r.actuator_id, '-', 3) AS kind, r.state, r.level,
           GREATEST(r.ts, b.s0) AS s,
           COALESCE(lead(r.ts) OVER (PARTITION BY r.actuator_id ORDER BY r.ts), b.e0) AS e
    FROM rows r, bounds b
),
used AS (
    SELECT i.zone, i.kind,
           sum(extract(epoch FROM i.e - i.s) / 3600.0)                     AS on_hours,
           sum(extract(epoch FROM i.e - i.s) / 3600.0 * i.level / 100.0)   AS level_hours
    FROM intervals i
    WHERE i.state = 'ON' AND i.e > i.s
    GROUP BY i.zone, i.kind
),
calc AS (
    SELECT z.zone, st.kind, st.resource, st.unit,
           COALESCE(u.on_hours, 0)                                         AS on_hours,
           COALESCE(u.level_hours, 0) * st.rate_per_hour                   AS actual,
           st.timer_hours_per_day * st.rate_per_hour
               * GREATEST(extract(epoch FROM b.e0 - b.s0), 0) / 86400.0    AS timer
    FROM zones z CROSS JOIN savings_settings st CROSS JOIN bounds b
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
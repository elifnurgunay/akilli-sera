-- Tasarruf raporu yalnızca sensör verisi olan zamanı saysın (sistem kapalıyken geçen günler hariç).
-- Çalışan veritabanına bir kez uygulanır; tekrar çalıştırmak zararsızdır. Önce tasarruf-raporu.sql çalışmış olmalı.
-- Yeni kurulumda gerek yok: aynı fonksiyon init.sql'de var.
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

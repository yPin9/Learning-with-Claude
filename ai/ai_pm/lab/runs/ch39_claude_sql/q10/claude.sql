WITH created AS (
  -- 每筆預約只取一次（防重複事件），取最早那筆 booking_created
  SELECT
    json_extract(e.props, '$.booking_id')                    AS booking_id,
    e.tenant_id,
    lower(trim(json_extract(e.props, '$.created_via')))      AS created_via,
    MIN(e.ts)                                                AS created_ts
  FROM pilot_events e
  WHERE e.name = 'booking_created'
  GROUP BY json_extract(e.props, '$.booking_id')
),
scoped AS (
  SELECT c.booking_id, c.created_via, pa.arm
  FROM created c
  JOIN pilot_assignments pa
    ON pa.tenant_id = c.tenant_id
  WHERE date(c.created_ts) BETWEEN pa.pilot_start AND pa.pilot_end
    AND c.created_via IN ('form', 'nl')
),
cancelled AS (
  SELECT DISTINCT json_extract(props, '$.booking_id') AS booking_id
  FROM pilot_events WHERE name = 'booking_cancelled'
),
checked_in AS (
  SELECT DISTINCT json_extract(props, '$.booking_id') AS booking_id
  FROM pilot_events WHERE name = 'checkin_recorded'
),
released AS (
  SELECT DISTINCT json_extract(props, '$.booking_id') AS booking_id
  FROM pilot_events WHERE name = 'no_show_released'
),
flags AS (
  SELECT
    s.arm,
    s.created_via,
    s.booking_id,
    CASE WHEN r.booking_id IS NOT NULL
          AND ci.booking_id IS NULL THEN 1 ELSE 0 END AS is_released
  FROM scoped s
  LEFT JOIN cancelled  c  ON c.booking_id  = s.booking_id
  LEFT JOIN checked_in ci ON ci.booking_id = s.booking_id
  LEFT JOIN released   r  ON r.booking_id  = s.booking_id
  WHERE c.booking_id IS NULL          -- 只留沒被取消的
)
SELECT
  arm,
  created_via,
  COUNT(*)                                        AS not_cancelled,
  SUM(is_released)                                AS released,
  ROUND(100.0 * SUM(is_released) / COUNT(*), 1)   AS ghost_pct
FROM flags
GROUP BY arm, created_via
ORDER BY arm, created_via;

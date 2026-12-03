WITH s AS (
  SELECT
    event_id,
    name,
    ts,
    json_extract(props, '$.session_id') AS sid,
    json_extract(props, '$.device')     AS device
  FROM events
  WHERE name IN ('booking_page_viewed', 'booking_created')
    AND json_extract(props, '$.session_id') IS NOT NULL
    AND ts >= '2026-09-01 00:00:00'
    AND ts <  '2026-12-01 00:00:00'
),
first_view AS (
  SELECT sid, ts, device
  FROM (
    SELECT sid, ts, device,
           ROW_NUMBER() OVER (PARTITION BY sid ORDER BY ts, event_id) AS rn
    FROM s
    WHERE name = 'booking_page_viewed'
  )
  WHERE rn = 1
),
first_created AS (
  SELECT sid, MIN(ts) AS ts
  FROM s
  WHERE name = 'booking_created'
  GROUP BY sid
),
dur AS (
  SELECT v.device,
         unixepoch(c.ts) - unixepoch(v.ts) AS secs
  FROM first_view v
  JOIN first_created c USING (sid)
),
d2 AS (
  SELECT device, secs FROM dur
  UNION ALL
  SELECT 'all', secs FROM dur
),
ranked AS (
  SELECT device, secs,
         ROW_NUMBER() OVER (PARTITION BY device ORDER BY secs) AS rn,
         COUNT(*)     OVER (PARTITION BY device)               AS n
  FROM d2
)
SELECT
  device,
  MAX(n)               AS sessions,
  ROUND(AVG(secs), 1)  AS median_seconds
FROM ranked
WHERE rn IN ((n + 1) / 2, (n + 2) / 2)
GROUP BY device
ORDER BY CASE device WHEN 'all' THEN 0 WHEN 'mobile' THEN 1 WHEN 'web' THEN 2 ELSE 3 END;

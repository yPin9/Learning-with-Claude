WITH RECURSIVE days(day) AS (
  SELECT '2026-11-01'
  UNION ALL
  SELECT date(day, '+1 day') FROM days WHERE day < '2026-11-07'
),
active AS (
  SELECT DISTINCT user_id, substr(ts, 1, 10) AS act_day
  FROM events
  WHERE name = 'booking_page_viewed'
    AND user_id IS NOT NULL
    AND ts >= '2026-10-26 00:00:00'
    AND ts <  '2026-11-08 00:00:00'
)
SELECT
  d.day,
  COUNT(DISTINCT a.user_id) AS l7_users
FROM days AS d
LEFT JOIN active AS a
  ON a.act_day BETWEEN date(d.day, '-6 days') AND d.day
GROUP BY d.day
ORDER BY d.day;

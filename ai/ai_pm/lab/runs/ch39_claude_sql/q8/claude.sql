WITH seg AS (
  SELECT
    b.booking_id,
    b.user_id,
    b.start_ts,
    b.status,
    b.cancelled_ts,
    CASE WHEN EXISTS (
           SELECT 1
           FROM tenants t, json_each(t.offices) o
           WHERE t.tenant_id = b.tenant_id
             AND o.key >= 1               -- 第 0 個是台灣辦公室，其餘才是海外據點
             AND o.value = b.room
         ) THEN '同名' ELSE '其他' END AS segment
  FROM bookings b
),
flagged AS (
  SELECT
    s.segment,
    CASE WHEN s.status = 'cancelled'
          AND s.cancelled_ts IS NOT NULL
          AND EXISTS (
            SELECT 1
            FROM bookings b2
            WHERE b2.user_id = s.user_id
              AND b2.booking_id <> s.booking_id
              AND date(b2.start_ts) = date(s.start_ts)
              AND unixepoch(b2.created_ts) - unixepoch(s.cancelled_ts) BETWEEN 0 AND 600
          )
         THEN 1 ELSE 0 END AS is_rebooked
  FROM seg s
),
labels(segment, ord) AS (
  VALUES ('同名', 1), ('其他', 2)
)
SELECT
  l.segment,
  COUNT(f.segment)                         AS bookings,
  COALESCE(SUM(f.is_rebooked), 0)          AS rebooked,
  ROUND(100.0 * COALESCE(SUM(f.is_rebooked), 0) / NULLIF(COUNT(f.segment), 0), 2) AS rebook_pct
FROM labels l
LEFT JOIN flagged f ON f.segment = l.segment
GROUP BY l.segment, l.ord
ORDER BY l.ord;

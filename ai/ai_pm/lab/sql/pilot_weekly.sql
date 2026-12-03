-- 試點期逐週、逐組（Ch 27；模擬的未來情境）
-- nl_share：有送出一句話（nl_request_submitted）的 session 占比，control 一定是 0。
-- 看第 1 週和後面幾週的差：新功能剛上線大家都想試，熱度退了才是長期的樣子（新奇效應）。
WITH s AS (
  SELECT a.arm, json_extract(p.props, '$.session_id') AS session_id,
         MIN(CASE WHEN p.name = 'booking_page_viewed' THEN p.ts END) AS viewed_ts,
         MIN(CASE WHEN p.name = 'booking_created' THEN p.ts END) AS created_ts,
         MAX(p.name = 'nl_request_submitted') AS used_nl
  FROM pilot_events AS p JOIN pilot_assignments AS a ON a.tenant_id = p.tenant_id
  WHERE p.name IN ('booking_page_viewed', 'booking_created', 'nl_request_submitted')
  GROUP BY a.arm, session_id
),
w AS (
  SELECT CAST((julianday(date(viewed_ts)) - julianday('2027-01-04')) / 7 AS INTEGER) + 1 AS pilot_week, *
  FROM s WHERE viewed_ts IS NOT NULL
)
SELECT pilot_week, date('2027-01-04', '+' || (7 * (pilot_week - 1)) || ' days') AS week_start, arm,
       COUNT(*) AS sessions,
       ROUND(100.0 * SUM(used_nl) / COUNT(*), 1) AS nl_share,
       ROUND(100.0 * SUM(created_ts IS NOT NULL) / COUNT(*), 1) AS conversion,
       ROUND(100.0 * SUM(created_ts IS NOT NULL AND unixepoch(created_ts) - unixepoch(viewed_ts) <= 120) / COUNT(*), 1) AS two_min
FROM w
GROUP BY pilot_week, arm
ORDER BY pilot_week, arm;

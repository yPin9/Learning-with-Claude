-- MET-01 一句話 2 分鐘完成率（北極星）
-- 分母：送出的一句話請求數（nl_request_submitted，以 request_id 計）
-- 分子：其中在送出後 120 秒內，出現同一個 request_id、created_via = 'nl' 的 booking_created
-- 基準期還沒有一句話，所以只有試點期的列。value 是百分比（一位小數）。
-- 附欄 value_kept：分子再扣掉建立後 10 分鐘內就被取消的預約（多半是訂錯後重訂），看品質調整後的版本。
-- 跑法（在 lab/ 底下）：sqlite3 -header -column data/events.db < sql/met01_nl_2min_completion.sql
WITH req AS (
  SELECT period, arm, json_extract(props, '$.request_id') AS request_id, MIN(ts) AS submitted_ts
  FROM metric_events
  WHERE name = 'nl_request_submitted'
  GROUP BY period, arm, request_id
),
booked AS (
  SELECT period, json_extract(props, '$.request_id') AS request_id,
         json_extract(props, '$.booking_id') AS booking_id, ts AS created_ts
  FROM metric_events
  WHERE name = 'booking_created' AND json_extract(props, '$.created_via') = 'nl'
),
quick_cancel AS (
  SELECT b.period, b.booking_id
  FROM booked AS b
  JOIN metric_events AS c
    ON c.period = b.period AND c.name = 'booking_cancelled'
   AND json_extract(c.props, '$.booking_id') = b.booking_id
   AND unixepoch(c.ts) - unixepoch(b.created_ts) <= 600
),
per_req AS (
  SELECT r.period, r.arm, r.request_id,
         MAX(b.created_ts IS NOT NULL AND unixepoch(b.created_ts) - unixepoch(r.submitted_ts) <= 120) AS within_2min,
         MAX(b.created_ts IS NOT NULL AND unixepoch(b.created_ts) - unixepoch(r.submitted_ts) <= 120
             AND q.booking_id IS NULL) AS within_2min_kept
  FROM req AS r
  LEFT JOIN booked AS b ON b.period = r.period AND b.request_id = r.request_id
  LEFT JOIN quick_cancel AS q ON q.period = b.period AND q.booking_id = b.booking_id
  GROUP BY r.period, r.arm, r.request_id
)
SELECT period, arm,
       SUM(within_2min) AS numerator,
       COUNT(*) AS denominator,
       ROUND(100.0 * SUM(within_2min) / COUNT(*), 1) AS value,
       ROUND(100.0 * SUM(within_2min_kept) / COUNT(*), 1) AS value_kept
FROM per_req
GROUP BY period, arm
ORDER BY period, arm;

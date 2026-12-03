-- MET-13 進頁到建立預約的時間中位數（診斷）
-- 母體：同一個 session 裡既有 booking_page_viewed、又有 booking_created 的 session
-- 每個 session 取「第一次進頁」到「第一筆 booking_created」的秒數，再取中位數（偶數筆取中間兩筆平均）。
-- 只看有訂成的 session，沒訂成的不在母體裡（存活者偏差，見 artifacts/metrics.md）。value 是秒。
WITH s AS (
  SELECT period, arm, json_extract(props, '$.session_id') AS session_id,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN ts END) AS viewed_ts,
         MIN(CASE WHEN name = 'booking_created' THEN ts END) AS created_ts
  FROM metric_events
  WHERE name IN ('booking_page_viewed', 'booking_created')
  GROUP BY period, arm, session_id
),
d AS (
  SELECT period, arm, unixepoch(created_ts) - unixepoch(viewed_ts) AS secs,
         ROW_NUMBER() OVER (PARTITION BY period, arm ORDER BY unixepoch(created_ts) - unixepoch(viewed_ts)) AS rn,
         COUNT(*) OVER (PARTITION BY period, arm) AS n
  FROM s
  WHERE viewed_ts IS NOT NULL AND created_ts IS NOT NULL
)
SELECT period, arm, MAX(n) AS n,
       AVG(CASE WHEN rn IN ((n + 1) / 2, (n + 2) / 2) THEN secs END) AS value
FROM d
GROUP BY period, arm
ORDER BY period, arm;

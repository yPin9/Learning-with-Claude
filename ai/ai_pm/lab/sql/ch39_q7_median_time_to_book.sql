-- Ch 39 Q7：基準期「第一次進頁到第一筆預約成立」的秒數中位數，全部與依裝置（參考答案；PM 定稿）
-- 母體：同一個 session 裡既有 booking_page_viewed、又有 booking_created 的 session（同 MET-13，sql/met13_median_time_to_book.sql）。
-- 秒數用 unixepoch() 相減，得到精確的整數秒。不要用 (julianday(b) − julianday(a)) × 86400 再 CAST 成整數：
--   julianday 是浮點數，181 秒常常算成 180.99999…，CAST 會無條件捨去成 180（全量有幾個 session 會少 1 秒，見 sql/ch39_q7_julianday_drift.sql）。
-- 中位數：由小到大排序，奇數筆取中間那筆，偶數筆取中間兩筆平均（ROW_NUMBER 與 COUNT OVER）。
WITH s AS (
  SELECT json_extract(props, '$.session_id') AS session_id,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN json_extract(props, '$.device') END) AS device,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN ts END) AS viewed_ts,
         MIN(CASE WHEN name = 'booking_created' THEN ts END) AS created_ts
  FROM events
  WHERE name IN ('booking_page_viewed', 'booking_created')
  GROUP BY session_id
),
d AS (
  SELECT device, unixepoch(created_ts) - unixepoch(viewed_ts) AS secs FROM s
  WHERE viewed_ts IS NOT NULL AND created_ts IS NOT NULL
  UNION ALL
  SELECT 'all', unixepoch(created_ts) - unixepoch(viewed_ts) FROM s
  WHERE viewed_ts IS NOT NULL AND created_ts IS NOT NULL
),
r AS (
  SELECT device, secs,
         ROW_NUMBER() OVER (PARTITION BY device ORDER BY secs) AS rn,
         COUNT(*) OVER (PARTITION BY device) AS n
  FROM d
)
SELECT device, MAX(n) AS sessions,
       ROUND(AVG(CASE WHEN rn IN ((n + 1) / 2, (n + 2) / 2) THEN secs END), 1) AS median_seconds
FROM r
GROUP BY device
ORDER BY device;

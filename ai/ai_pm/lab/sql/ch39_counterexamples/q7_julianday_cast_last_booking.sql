-- 作者寫的反例（示意）：不是 Claude 的輸出。用來證明 data/sql_samples/q7.csv 這 10 列抓得到常見錯誤。
-- 錯 1：(julianday(b) − julianday(a)) × 86400 再 CAST 成整數 —— 浮點誤差讓 181 秒變 180。
-- 錯 2：取最後一筆 booking_created（MAX），不是第一筆 —— 同一個 session 訂兩筆時耗時被拉長。
WITH s AS (
  SELECT json_extract(props, '$.session_id') AS sid,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN json_extract(props, '$.device') END) AS device,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN ts END) AS v,
         MAX(CASE WHEN name = 'booking_created' THEN ts END) AS c
  FROM events WHERE name IN ('booking_page_viewed', 'booking_created') GROUP BY sid
),
d AS (
  SELECT device, CAST((julianday(c) - julianday(v)) * 86400 AS INTEGER) AS secs FROM s WHERE v IS NOT NULL AND c IS NOT NULL
  UNION ALL
  SELECT 'all', CAST((julianday(c) - julianday(v)) * 86400 AS INTEGER) FROM s WHERE v IS NOT NULL AND c IS NOT NULL
),
r AS (SELECT device, secs, ROW_NUMBER() OVER (PARTITION BY device ORDER BY secs) AS rn, COUNT(*) OVER (PARTITION BY device) AS n FROM d)
SELECT device, MAX(n) AS sessions, ROUND(AVG(CASE WHEN rn IN ((n + 1) / 2, (n + 2) / 2) THEN secs END), 1) AS median_seconds
FROM r GROUP BY device ORDER BY device;

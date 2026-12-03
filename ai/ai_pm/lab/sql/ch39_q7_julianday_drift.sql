-- Ch 39 Q7 的旁證：用 (julianday(b) − julianday(a)) × 86400 再 CAST 成整數，和 unixepoch() 相減的精確秒數差幾個 session。
-- 母體同 Q7：同一個 session 裡既有 booking_page_viewed、又有 booking_created；耗時取第一次進頁到第一筆預約成立。
WITH s AS (
  SELECT json_extract(props, '$.session_id') AS session_id,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN json_extract(props, '$.device') END) AS device,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN ts END) AS v,
         MIN(CASE WHEN name = 'booking_created' THEN ts END) AS c
  FROM events WHERE name IN ('booking_page_viewed', 'booking_created') GROUP BY session_id
)
SELECT device, COUNT(*) AS sessions,
       SUM(CAST((julianday(c) - julianday(v)) * 86400 AS INTEGER) < unixepoch(c) - unixepoch(v)) AS cast_one_second_short,
       SUM(CAST((julianday(c) - julianday(v)) * 86400 AS INTEGER) > unixepoch(c) - unixepoch(v)) AS cast_longer
FROM s WHERE v IS NOT NULL AND c IS NOT NULL
GROUP BY device ORDER BY device;

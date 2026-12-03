-- 問題的代價，逐月（基準期；Ch 12 問題陳述的「代價是…」）
-- booking_hours：每個訂成的 session 從進頁到第一筆 booking_created 的時間加總（小時）
-- ghost_room_hours：幽靈預約（沒來也沒取消）原本佔住的會議室時數加總；系統 15 分鐘後才釋放，
--   在那之前別人在畫面上看到的都是「已被預約」
-- rebooks：被「10 分鐘內同一天重訂」的取消筆數（定義同 MET-11）
-- 月份依 created_ts（預約建立的月份）；幽靈預約依 start_ts（會議那天）。
WITH s AS (
  SELECT json_extract(props, '$.session_id') AS session_id,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN ts END) AS viewed_ts,
         MIN(CASE WHEN name = 'booking_created' THEN ts END) AS created_ts
  FROM events
  WHERE name IN ('booking_page_viewed', 'booking_created')
  GROUP BY session_id
),
t AS (
  SELECT strftime('%Y-%m', created_ts) AS month,
         ROUND(SUM(unixepoch(created_ts) - unixepoch(viewed_ts)) / 3600.0, 1) AS booking_hours
  FROM s WHERE viewed_ts IS NOT NULL AND created_ts IS NOT NULL GROUP BY month
),
b AS (
  SELECT strftime('%Y-%m', created_ts) AS month, COUNT(*) AS bookings FROM bookings GROUP BY month
),
g AS (
  SELECT strftime('%Y-%m', start_ts) AS month, COUNT(*) AS ghost_bookings,
         ROUND(SUM(unixepoch(end_ts) - unixepoch(start_ts)) / 3600.0, 1) AS ghost_room_hours
  FROM bookings WHERE checked_in = 0 AND cancelled_ts IS NULL GROUP BY month
),
r AS (
  SELECT strftime('%Y-%m', a.cancelled_ts) AS month, COUNT(DISTINCT a.booking_id) AS rebooks
  FROM bookings AS a
  JOIN bookings AS b ON b.user_id = a.user_id AND b.booking_id <> a.booking_id
                    AND date(b.start_ts) = date(a.start_ts)
                    AND b.created_ts >= a.cancelled_ts
                    AND unixepoch(b.created_ts) - unixepoch(a.cancelled_ts) <= 600
  WHERE a.cancelled_ts IS NOT NULL
  GROUP BY month
)
SELECT b.month, b.bookings, t.booking_hours, g.ghost_bookings, g.ghost_room_hours, r.rebooks
FROM b
LEFT JOIN t ON t.month = b.month
LEFT JOIN g ON g.month = b.month
LEFT JOIN r ON r.month = b.month
ORDER BY b.month;

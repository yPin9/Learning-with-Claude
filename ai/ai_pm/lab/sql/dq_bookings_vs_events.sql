-- 資料品質：同一個數字用兩個來源算，必須一致（Ch 39）
-- bookings 表是預約的現況；events 是事件流。幽靈預約、跨時區會議、取消數三個數字兩邊各算一次。
-- 任何一列的 diff 不是 0，就代表事件漏送、重送或 bookings 表沒同步。
WITH ev_created AS (
  SELECT json_extract(props, '$.booking_id') AS booking_id, json_extract(props, '$.has_remote_tz') AS remote
  FROM events WHERE name = 'booking_created'
),
ev_cancel AS (SELECT DISTINCT json_extract(props, '$.booking_id') AS booking_id FROM events WHERE name = 'booking_cancelled'),
ev_checkin AS (SELECT DISTINCT json_extract(props, '$.booking_id') AS booking_id FROM events WHERE name = 'checkin_recorded'),
ev AS (
  SELECT COUNT(*) AS bookings,
         SUM(x.booking_id IS NOT NULL) AS cancelled,
         SUM(x.booking_id IS NULL AND k.booking_id IS NULL) AS ghosts,
         SUM(c.remote = 1) AS remote
  FROM ev_created AS c
  LEFT JOIN ev_cancel AS x ON x.booking_id = c.booking_id
  LEFT JOIN ev_checkin AS k ON k.booking_id = c.booking_id
),
tb AS (
  SELECT COUNT(*) AS bookings,
         SUM(cancelled_ts IS NOT NULL) AS cancelled,
         SUM(checked_in = 0 AND cancelled_ts IS NULL) AS ghosts,
         SUM(has_remote_tz) AS remote
  FROM bookings
)
SELECT 'bookings' AS metric, tb.bookings AS from_bookings_table, ev.bookings AS from_events, tb.bookings - ev.bookings AS diff FROM tb, ev
UNION ALL SELECT 'cancelled', tb.cancelled, ev.cancelled, tb.cancelled - ev.cancelled FROM tb, ev
UNION ALL SELECT 'ghosts', tb.ghosts, ev.ghosts, tb.ghosts - ev.ghosts FROM tb, ev
UNION ALL SELECT 'has_remote_tz', tb.remote, ev.remote, tb.remote - ev.remote FROM tb, ev;

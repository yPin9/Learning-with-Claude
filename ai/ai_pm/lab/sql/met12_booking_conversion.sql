-- MET-12 預約漏斗轉換率（診斷）
-- 分母：有 booking_page_viewed 的 session
-- 分子：其中有 booking_created 的 session（一個 session 重訂兩次也只算一次）
-- 附欄 filtered、submitted：分母裡有 room_filter_used、booking_form_submitted 的 session 數（逐步漏斗見 sql/funnel.sql）。
-- 一律用 session 數，不用事件列數：手機 App 5.4.0 的 room_filter_used 會重複送（見 sql/dq_duplicate_events.sql）。
WITH s AS (
  SELECT period, arm, json_extract(props, '$.session_id') AS session_id,
         MAX(name = 'booking_page_viewed') AS viewed,
         MAX(name = 'room_filter_used') AS filtered,
         MAX(name = 'booking_form_submitted') AS submitted,
         MAX(name = 'booking_created') AS created
  FROM metric_events
  WHERE name IN ('booking_page_viewed', 'room_filter_used', 'booking_form_submitted', 'booking_created')
  GROUP BY period, arm, session_id
)
SELECT period, arm,
       SUM(created) AS numerator,
       COUNT(*) AS denominator,
       ROUND(100.0 * SUM(created) / COUNT(*), 1) AS value,
       SUM(filtered) AS filtered,
       SUM(submitted) AS submitted
FROM s
WHERE viewed = 1
GROUP BY period, arm
ORDER BY period, arm;

-- 同一份資料、三種分母：事件層級、session 層級、使用者層級的預約轉換率（基準期；Ch 38）
-- 問題都是「進了預約頁的，有多少訂成了」，差別只在「一個單位」是什麼：
--   event   ：booking_created 的事件列數 ÷ booking_page_viewed 的事件列數（同一個 session 重訂兩次就算兩次）
--   session ：有 booking_created 的 session ÷ 有 booking_page_viewed 的 session（＝ MET-12，sql/met12_booking_conversion.sql）
--   user    ：期間內至少訂成一次的使用者 ÷ 期間內至少進過一次預約頁的使用者（三個月看下來，大部分人都訂過）
-- 下半段（step2_*）是漏斗第 2 步「用篩選」的同一種對照：事件列數會被 2026-11-02 起手機 App 5.4.0
-- 重複送出的 room_filter_used 灌大（見 sql/dq_duplicate_events.sql），session 數不會。
WITH s AS (
  SELECT json_extract(props, '$.session_id') AS session_id,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN json_extract(props, '$.device') END) AS device,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN ts END) AS viewed_ts,
         MAX(name = 'room_filter_used') AS filtered,
         MAX(name = 'booking_created') AS created
  FROM events
  WHERE name IN ('booking_page_viewed', 'room_filter_used', 'booking_created')
  GROUP BY session_id
),
conv AS (
  SELECT 'conversion' AS question, 'event' AS level,
         (SELECT COUNT(*) FROM events WHERE name = 'booking_created') AS numerator,
         (SELECT COUNT(*) FROM events WHERE name = 'booking_page_viewed') AS denominator
  UNION ALL
  SELECT 'conversion', 'session', SUM(created), COUNT(*) FROM s WHERE viewed_ts IS NOT NULL
  UNION ALL
  SELECT 'conversion', 'user',
         (SELECT COUNT(DISTINCT user_id) FROM events WHERE name = 'booking_created'),
         (SELECT COUNT(DISTINCT user_id) FROM events WHERE name = 'booking_page_viewed')
),
step2 AS (
  -- 手機、依進頁月份：用了篩選的「事件列數」與「session 數」各除以進頁 session 數
  SELECT 'step2_mobile_' || strftime('%Y-%m', s.viewed_ts) AS question, 'event' AS level,
         (SELECT COUNT(*) FROM events e
           WHERE e.name = 'room_filter_used' AND json_extract(e.props, '$.device') = 'mobile'
             AND strftime('%Y-%m', e.ts) = strftime('%Y-%m', s.viewed_ts)) AS numerator,
         COUNT(*) AS denominator
  FROM s WHERE s.device = 'mobile' GROUP BY strftime('%Y-%m', s.viewed_ts)
  UNION ALL
  SELECT 'step2_mobile_' || strftime('%Y-%m', viewed_ts), 'session', SUM(filtered), COUNT(*)
  FROM s WHERE device = 'mobile' GROUP BY strftime('%Y-%m', viewed_ts)
)
SELECT question, level, numerator, denominator, ROUND(100.0 * numerator / denominator, 1) AS pct
FROM (SELECT * FROM conv UNION ALL SELECT * FROM step2)
ORDER BY question, CASE level WHEN 'event' THEN 1 WHEN 'session' THEN 2 ELSE 3 END;

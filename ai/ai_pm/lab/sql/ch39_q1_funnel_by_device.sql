-- Ch 39 Q1：2026 年 11 月的四步預約漏斗，依裝置分組，以 session 計（參考答案；PM 定稿）
-- session 歸哪個月、哪個裝置：看這個 session 的 booking_page_viewed（進頁）事件的 ts 與 props.device。
-- 「11 月」＝ ts 在 [2026-11-01 00:00:00, 2026-12-01 00:00:00)；ts 是台北時間字串，不做時區換算。
-- 每一步：這些 session 裡有沒有發生該事件（不管順序、不管發生幾次）；同一個 session 重複送出的事件只算一次。
-- 沒有進頁事件的 session（例如只有 booking_cancelled 的）不算進漏斗。
WITH s AS (
  SELECT json_extract(props, '$.session_id') AS session_id,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN ts END) AS viewed_ts,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN json_extract(props, '$.device') END) AS device,
         MAX(name = 'room_filter_used') AS s2,
         MAX(name = 'booking_form_submitted') AS s3,
         MAX(name = 'booking_created') AS s4
  FROM events
  WHERE json_extract(props, '$.session_id') IS NOT NULL
  GROUP BY session_id
),
nov AS (
  SELECT * FROM s WHERE viewed_ts >= '2026-11-01 00:00:00' AND viewed_ts < '2026-12-01 00:00:00'
),
devices(device) AS (VALUES ('mobile'), ('web')),
steps(step, event_name) AS (
  VALUES (1, 'booking_page_viewed'), (2, 'room_filter_used'), (3, 'booking_form_submitted'), (4, 'booking_created')
),
counts AS (
  SELECT d.device, st.step, st.event_name,
         COALESCE(SUM(CASE st.step WHEN 1 THEN 1 WHEN 2 THEN n.s2 WHEN 3 THEN n.s3 ELSE n.s4 END), 0) AS sessions
  FROM devices AS d CROSS JOIN steps AS st
  LEFT JOIN nov AS n ON n.device = d.device
  GROUP BY d.device, st.step, st.event_name
)
SELECT device, step, event_name, sessions,
       ROUND(100.0 * sessions / MAX(sessions) FILTER (WHERE step = 1) OVER (PARTITION BY device), 1) AS pct_of_step1
FROM counts
ORDER BY device, step;

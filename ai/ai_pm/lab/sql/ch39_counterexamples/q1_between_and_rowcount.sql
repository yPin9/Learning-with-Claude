-- 作者寫的反例（示意）：不是 Claude 的輸出。用來證明 data/sql_samples/q1.csv 這 10 列抓得到常見錯誤。
-- 錯 1：ts BETWEEN '2026-11-01' AND '2026-11-30' —— ts 帶時刻，'2026-11-30 08:10:37' > '2026-11-30'，11-30 整天被丟掉。
-- 錯 2：每一步數事件列數（COUNT(*)），不是 session 數 —— 手機 App 5.4.0 重複送出的 room_filter_used 會被算兩次。
WITH nov AS (
  SELECT json_extract(props, '$.session_id') AS session_id, json_extract(props, '$.device') AS device
  FROM events WHERE name = 'booking_page_viewed' AND ts BETWEEN '2026-11-01' AND '2026-11-30'
),
steps(step, event_name) AS (VALUES (1, 'booking_page_viewed'), (2, 'room_filter_used'), (3, 'booking_form_submitted'), (4, 'booking_created')),
c AS (
  SELECT n.device, st.step, st.event_name, COUNT(e.event_id) AS sessions
  FROM nov AS n CROSS JOIN steps AS st
  LEFT JOIN events AS e ON json_extract(e.props, '$.session_id') = n.session_id AND e.name = st.event_name
  GROUP BY n.device, st.step, st.event_name
)
SELECT device, step, event_name, sessions,
       ROUND(100.0 * sessions / MAX(sessions) FILTER (WHERE step = 1) OVER (PARTITION BY device), 1) AS pct_of_step1
FROM c ORDER BY device, step;

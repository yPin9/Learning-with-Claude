WITH steps(step, event_name) AS (
  VALUES (1, 'booking_page_viewed'),
         (2, 'room_filter_used'),
         (3, 'booking_form_submitted'),
         (4, 'booking_created')
),
devices(device) AS (
  VALUES ('mobile'), ('web')
),
-- 11 月（台北時間）有進預約頁的 session 及其裝置
page_views AS (
  SELECT
    json_extract(props, '$.session_id') AS session_id,
    json_extract(props, '$.device')     AS device,
    ROW_NUMBER() OVER (
      PARTITION BY json_extract(props, '$.session_id')
      ORDER BY ts, event_id
    ) AS rn
  FROM events
  WHERE name = 'booking_page_viewed'
    AND ts >= '2026-11-01 00:00:00'
    AND ts <  '2026-12-01 00:00:00'
    AND json_extract(props, '$.session_id') IS NOT NULL
),
nov_sessions AS (
  SELECT session_id, device
  FROM page_views
  WHERE rn = 1
),
-- 這些 session 各發生過哪幾個漏斗事件（去重）
session_steps AS (
  SELECT DISTINCT
    s.device,
    s.session_id,
    e.name AS event_name
  FROM nov_sessions AS s
  JOIN events AS e
    ON json_extract(e.props, '$.session_id') = s.session_id
  WHERE e.name IN (SELECT event_name FROM steps)
),
counts AS (
  SELECT
    d.device,
    st.step,
    st.event_name,
    COUNT(ss.session_id) AS sessions
  FROM devices AS d
  CROSS JOIN steps AS st
  LEFT JOIN session_steps AS ss
    ON ss.device = d.device
   AND ss.event_name = st.event_name
  GROUP BY d.device, st.step, st.event_name
)
SELECT
  c.device,
  c.step,
  c.event_name,
  c.sessions,
  CASE
    WHEN s1.sessions > 0
      THEN ROUND(c.sessions * 100.0 / s1.sessions, 1)
    ELSE 0
  END AS pct_of_step1
FROM counts AS c
JOIN counts AS s1
  ON s1.device = c.device
 AND s1.step = 1
ORDER BY c.device, c.step;

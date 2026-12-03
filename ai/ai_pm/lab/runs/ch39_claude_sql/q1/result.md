```sql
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
```

**假設**
- `session_id` 在整個 `events` 表中是唯一的，所以只用 `session_id` 把事件連回 session，沒有再對 `user_id` 或 `tenant_id`。
- 如果同一個 session 在 11 月有好幾次 `booking_page_viewed`，裝置取 11 月內最早那一次的 `props.device`，所以每個 session 只算進一種裝置。
- 第 2～4 步的事件沒有限制日期，只要屬於這些 session 就算，跨午夜到 12/1 的也算。`events` 只有到 2026-11-30 的基準期資料，所以實際上影響很小。
- 「台北時間 11/1～11/30 整天」直接用 `ts` 字串比對，因為 schema 說所有時間欄位都已經是台北時間。範圍寫成 `>= '2026-11-01 00:00:00' AND < '2026-12-01 00:00:00'`。
- `device` 不是 `mobile` 或 `web` 的 session 不會出現在輸出裡，但仍算在 `nov_sessions` 裡。`session_id` 是 NULL 的事件直接排除。
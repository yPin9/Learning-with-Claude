-- 預約漏斗（基準期，以 session 計；Ch 38、Ch 39）
-- 四步：booking_page_viewed → room_filter_used → booking_form_submitted → booking_created
-- strict_*：每一步都要發生，而且不早於前一步（跳過篩選、直接送出的 session 會在第 2 步掉出）
-- loose_*：只問這一步有沒有發生，不管前面幾步（所以 loose 的第 4 步會比 strict 多）
-- raw_event_rows：直接數事件列數。它會比 session 數多：重送表單、重訂、
--   以及手機 App 5.4.0 重複送出的 room_filter_used（見 sql/dq_duplicate_events.sql）。拿它當漏斗就錯了。
WITH s AS (
  SELECT json_extract(props, '$.session_id') AS session_id,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN json_extract(props, '$.device') END) AS device,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN ts END) AS t1,
         MIN(CASE WHEN name = 'room_filter_used' THEN ts END) AS t2,
         MIN(CASE WHEN name = 'booking_form_submitted' THEN ts END) AS t3,
         MIN(CASE WHEN name = 'booking_created' THEN ts END) AS t4
  FROM events
  WHERE name IN ('booking_page_viewed', 'room_filter_used', 'booking_form_submitted', 'booking_created')
  GROUP BY session_id
),
f AS (
  SELECT device, t1, t2, t3, t4 FROM s WHERE t1 IS NOT NULL
  UNION ALL
  SELECT 'all', t1, t2, t3, t4 FROM s WHERE t1 IS NOT NULL
),
steps AS (
  SELECT device, 1 AS step, 'booking_page_viewed' AS name, COUNT(*) AS strict_n, COUNT(*) AS loose_n FROM f GROUP BY device
  UNION ALL
  SELECT device, 2, 'room_filter_used', SUM(t2 >= t1), SUM(t2 IS NOT NULL) FROM f GROUP BY device
  UNION ALL
  SELECT device, 3, 'booking_form_submitted', SUM(t2 >= t1 AND t3 >= t2), SUM(t3 IS NOT NULL) FROM f GROUP BY device
  UNION ALL
  SELECT device, 4, 'booking_created', SUM(t2 >= t1 AND t3 >= t2 AND t4 >= t3), SUM(t4 IS NOT NULL) FROM f GROUP BY device
),
raw AS (
  SELECT json_extract(props, '$.device') AS device, name, COUNT(*) AS n FROM events GROUP BY device, name
  UNION ALL
  SELECT 'all', name, COUNT(*) FROM events GROUP BY name
)
SELECT st.device, st.step, st.name,
       st.strict_n,
       ROUND(100.0 * st.strict_n / FIRST_VALUE(st.strict_n) OVER w, 1) AS strict_pct_of_top,
       ROUND(100.0 * st.strict_n / LAG(st.strict_n) OVER w, 1) AS strict_pct_of_prev,
       st.loose_n,
       ROUND(100.0 * st.loose_n / FIRST_VALUE(st.loose_n) OVER w, 1) AS loose_pct_of_top,
       r.n AS raw_event_rows
FROM steps AS st
LEFT JOIN raw AS r ON r.device = st.device AND r.name = st.name
WINDOW w AS (PARTITION BY st.device ORDER BY st.step)
ORDER BY st.device, st.step;

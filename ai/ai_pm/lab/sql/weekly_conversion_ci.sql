-- 每週預約轉換率與 95% 信賴區間（基準期；Ch 38「變化是不是雜訊」）
-- 週：週一開始。9/1 是星期二、11/30 是星期一，所以頭尾兩週天數不滿 7 天（days 欄），最後一週只有一天。
-- 轉換率＝有 booking_created 的 session ÷ 有 booking_page_viewed 的 session（同 MET-12）。
-- 信賴區間用常態近似：p ± 1.96 × sqrt(p(1−p)/n)。同一個 session 不是獨立的租戶樣本，這只是粗估。
WITH s AS (
  SELECT json_extract(props, '$.session_id') AS session_id,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN ts END) AS viewed_ts,
         MAX(name = 'booking_created') AS created
  FROM events
  WHERE name IN ('booking_page_viewed', 'booking_created')
  GROUP BY session_id
),
w AS (
  SELECT date(viewed_ts, '-6 days', 'weekday 1') AS week_start, COUNT(*) AS sessions, SUM(created) AS converted,
         COUNT(DISTINCT date(viewed_ts)) AS days
  FROM s WHERE viewed_ts IS NOT NULL
  GROUP BY week_start
)
SELECT week_start, days, sessions, converted,
       ROUND(100.0 * converted / sessions, 1) AS conv_pct,
       ROUND(100.0 * (1.0 * converted / sessions - 1.96 * sqrt((1.0 * converted / sessions) * (1 - 1.0 * converted / sessions) / sessions)), 1) AS ci_low,
       ROUND(100.0 * (1.0 * converted / sessions + 1.96 * sqrt((1.0 * converted / sessions) * (1 - 1.0 * converted / sessions) / sessions)), 1) AS ci_high
FROM w
ORDER BY week_start;

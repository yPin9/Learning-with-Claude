-- MET-14 手機 session 占比（診斷）
-- 分母：有 booking_page_viewed 的 session
-- 分子：其中進頁時 device = 'mobile' 的 session
-- value 是百分比。
WITH s AS (
  SELECT period, arm, json_extract(props, '$.session_id') AS session_id,
         MIN(json_extract(props, '$.device')) AS device
  FROM metric_events
  WHERE name = 'booking_page_viewed'
  GROUP BY period, arm, session_id
)
SELECT period, arm,
       SUM(device = 'mobile') AS numerator,
       COUNT(*) AS denominator,
       ROUND(100.0 * SUM(device = 'mobile') / COUNT(*), 1) AS value
FROM s
GROUP BY period, arm
ORDER BY period, arm;

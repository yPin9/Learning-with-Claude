-- MET-15 手機轉換率（診斷）
-- 分母：device = 'mobile' 的預約頁 session
-- 分子：其中有 booking_created 的 session
-- 附欄 web_value：同樣算法的桌機（web）轉換率，兩者並排才看得出手機落後多少。value 是百分比。
WITH s AS (
  SELECT period, arm, json_extract(props, '$.session_id') AS session_id,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN json_extract(props, '$.device') END) AS device,
         MAX(name = 'booking_created') AS created
  FROM metric_events
  WHERE name IN ('booking_page_viewed', 'booking_created')
  GROUP BY period, arm, session_id
)
SELECT period, arm,
       SUM(created * (device = 'mobile')) AS numerator,
       SUM(device = 'mobile') AS denominator,
       ROUND(100.0 * SUM(created * (device = 'mobile')) / SUM(device = 'mobile'), 1) AS value,
       ROUND(100.0 * SUM(created * (device = 'web')) / SUM(device = 'web'), 1) AS web_value
FROM s
WHERE device IS NOT NULL
GROUP BY period, arm
ORDER BY period, arm;

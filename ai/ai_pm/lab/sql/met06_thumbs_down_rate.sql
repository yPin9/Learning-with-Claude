-- MET-06 倒讚率（AI 品質訊號）
-- 分母：顯示給使用者的回應數（nl_response_shown，每個 turn 一筆）
-- 分子：rating = 'down' 的 nl_feedback
-- 附欄 rated、down_among_rated：按過讚或倒讚的回應數，以及「倒讚 ÷ 有評分」。兩種分母差很多，引用時要寫清楚。
-- value 是百分比。
WITH shown AS (
  SELECT period, arm, COUNT(*) AS responses
  FROM metric_events
  WHERE name = 'nl_response_shown'
  GROUP BY period, arm
),
fb AS (
  SELECT period, arm,
         SUM(json_extract(props, '$.rating') = 'down') AS downs,
         COUNT(*) AS rated
  FROM metric_events
  WHERE name = 'nl_feedback'
  GROUP BY period, arm
)
SELECT s.period, s.arm,
       COALESCE(f.downs, 0) AS numerator,
       s.responses AS denominator,
       ROUND(100.0 * COALESCE(f.downs, 0) / s.responses, 1) AS value,
       COALESCE(f.rated, 0) AS rated,
       ROUND(100.0 * f.downs / f.rated, 1) AS down_among_rated
FROM shown AS s
LEFT JOIN fb AS f ON f.period = s.period AND f.arm = s.arm
ORDER BY s.period, s.arm;

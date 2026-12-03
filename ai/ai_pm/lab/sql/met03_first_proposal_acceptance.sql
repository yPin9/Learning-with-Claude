-- MET-03 首次提案接受率（AI 品質訊號）
-- 分母：第一個回應（turn = 1）就是 propose 的請求
-- 分子：其中使用者沒改任何欄位、直接確認這個提案（nl_proposal_confirmed 的 turn = 1 且 edited = false）
-- 只有試點期有資料。value 是百分比。
WITH first_propose AS (
  SELECT period, arm, json_extract(props, '$.request_id') AS request_id
  FROM metric_events
  WHERE name = 'nl_response_shown'
    AND json_extract(props, '$.turn') = 1
    AND json_extract(props, '$.action') = 'propose'
),
accepted AS (
  SELECT DISTINCT period, json_extract(props, '$.request_id') AS request_id
  FROM metric_events
  WHERE name = 'nl_proposal_confirmed'
    AND json_extract(props, '$.turn') = 1
    AND json_extract(props, '$.edited') = 0
)
SELECT f.period, f.arm,
       COUNT(a.request_id) AS numerator,
       COUNT(*) AS denominator,
       ROUND(100.0 * COUNT(a.request_id) / COUNT(*), 1) AS value
FROM first_propose AS f
LEFT JOIN accepted AS a ON a.period = f.period AND a.request_id = f.request_id
GROUP BY f.period, f.arm
ORDER BY f.period, f.arm;

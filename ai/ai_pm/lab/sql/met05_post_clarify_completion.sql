-- MET-05 追問後完成率（AI 品質訊號）
-- 分母：至少收到一次追問（nl_response_shown 的 action = 'clarify'）的請求
-- 分子：其中最後用一句話建立了預約（同一個 request_id、created_via = 'nl' 的 booking_created）的請求
-- 附欄 answered：分母裡使用者至少回答過一次追問（nl_clarify_answered）的請求數；問了卻沒人回，是另一種失敗。
-- value 是百分比。
WITH clarified AS (
  SELECT DISTINCT period, arm, json_extract(props, '$.request_id') AS request_id
  FROM metric_events
  WHERE name = 'nl_response_shown' AND json_extract(props, '$.action') = 'clarify'
),
answered AS (
  SELECT DISTINCT period, json_extract(props, '$.request_id') AS request_id
  FROM metric_events
  WHERE name = 'nl_clarify_answered'
),
booked AS (
  SELECT DISTINCT period, json_extract(props, '$.request_id') AS request_id
  FROM metric_events
  WHERE name = 'booking_created' AND json_extract(props, '$.created_via') = 'nl'
)
SELECT c.period, c.arm,
       COUNT(b.request_id) AS numerator,
       COUNT(*) AS denominator,
       ROUND(100.0 * COUNT(b.request_id) / COUNT(*), 1) AS value,
       COUNT(a.request_id) AS answered
FROM clarified AS c
LEFT JOIN answered AS a ON a.period = c.period AND a.request_id = c.request_id
LEFT JOIN booked AS b ON b.period = c.period AND b.request_id = c.request_id
GROUP BY c.period, c.arm
ORDER BY c.period, c.arm;

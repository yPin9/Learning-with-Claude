-- MET-08 每次成功任務成本（護欄）
-- 分子：期間內所有 nl_response_shown 的 cost_usd 加總（包含追問的每一輪、失敗與放棄的請求）
-- 分母：成功任務數＝用一句話建立了預約（created_via = 'nl'）的不重複 request_id
-- value 是美元（六位小數）；cost_usd 是依官方價目換算的等值金額（以 2026-11 官方價目為準），不含人工覆核。
WITH cost AS (
  SELECT period, arm, SUM(json_extract(props, '$.cost_usd')) AS total_cost_usd,
         COUNT(DISTINCT json_extract(props, '$.request_id')) AS requests
  FROM metric_events
  WHERE name = 'nl_response_shown'
  GROUP BY period, arm
),
success AS (
  SELECT period, arm, COUNT(DISTINCT json_extract(props, '$.request_id')) AS successes
  FROM metric_events
  WHERE name = 'booking_created' AND json_extract(props, '$.created_via') = 'nl'
  GROUP BY period, arm
)
SELECT c.period, c.arm,
       ROUND(c.total_cost_usd, 6) AS numerator,
       s.successes AS denominator,
       ROUND(c.total_cost_usd / s.successes, 6) AS value,
       ROUND(c.total_cost_usd / c.requests, 6) AS cost_per_request
FROM cost AS c
JOIN success AS s ON s.period = c.period AND s.arm = c.arm
ORDER BY c.period, c.arm;

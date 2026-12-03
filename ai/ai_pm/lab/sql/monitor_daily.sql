-- 上線後觀測：一句話功能的每日儀表（Ch 33；這裡拿模擬的試點期 treatment 資料示範）
-- params 裡的門檻是示範值，請換成 Ch 33 門檻表定案的數字：
--   p95_ms_max 5000 取自「p95 延遲 ≤ 5 秒」的例子；cost_per_success_max 是佔位值，應換成 Ch 9 算出的上限；
--   min_responses：一天的回應數少於這個數就不判（樣本太少，p95 和倒讚率都只是雜訊）。
WITH params AS (
  SELECT 5000 AS p95_ms_max, 10.0 AS down_pct_max, 0.002 AS cost_per_success_max, 10 AS min_responses
),
resp AS (
  SELECT date(ts) AS day,
         json_extract(props, '$.latency_ms') AS ms,
         json_extract(props, '$.action') AS action,
         json_extract(props, '$.cost_usd') AS cost,
         ROW_NUMBER() OVER (PARTITION BY date(ts) ORDER BY json_extract(props, '$.latency_ms')) AS rn,
         COUNT(*) OVER (PARTITION BY date(ts)) AS n
  FROM pilot_events WHERE name = 'nl_response_shown'
),
daily AS (
  SELECT day, MAX(n) AS responses,
         MAX(CASE WHEN rn = (50 * n + 99) / 100 THEN ms END) AS p50_ms,
         MAX(CASE WHEN rn = (95 * n + 99) / 100 THEN ms END) AS p95_ms,
         ROUND(100.0 * SUM(action = 'decline') / COUNT(*), 1) AS decline_pct,
         SUM(cost) AS cost
  FROM resp GROUP BY day
),
req AS (SELECT date(ts) AS day, COUNT(*) AS requests FROM pilot_events WHERE name = 'nl_request_submitted' GROUP BY day),
fb AS (
  SELECT date(ts) AS day,
         SUM(json_extract(props, '$.rating') = 'down') AS downs,
         SUM(json_extract(props, '$.reason') = 'too_slow') AS too_slow
  FROM pilot_events WHERE name = 'nl_feedback' GROUP BY day
),
succ AS (
  SELECT date(ts) AS day, COUNT(DISTINCT json_extract(props, '$.request_id')) AS successes
  FROM pilot_events WHERE name = 'booking_created' AND json_extract(props, '$.created_via') = 'nl' GROUP BY day
)
SELECT d.day, r.requests, d.responses, d.p50_ms, d.p95_ms,
       COALESCE(f.downs, 0) AS downs,
       ROUND(100.0 * COALESCE(f.downs, 0) / d.responses, 1) AS down_pct,
       COALESCE(f.too_slow, 0) AS too_slow,
       d.decline_pct,
       ROUND(d.cost / s.successes, 6) AS cost_per_success,
       CASE
         WHEN d.responses < p.min_responses THEN '樣本不足'
         ELSE TRIM(
              CASE WHEN d.p95_ms > p.p95_ms_max THEN 'p95 ' ELSE '' END ||
              CASE WHEN 100.0 * COALESCE(f.downs, 0) / d.responses > p.down_pct_max THEN '倒讚 ' ELSE '' END ||
              CASE WHEN d.cost / s.successes > p.cost_per_success_max THEN '成本' ELSE '' END)
       END AS alerts
FROM daily AS d
CROSS JOIN params AS p
LEFT JOIN req AS r ON r.day = d.day
LEFT JOIN fb AS f ON f.day = d.day
LEFT JOIN succ AS s ON s.day = d.day
ORDER BY d.day;

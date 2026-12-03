-- Ch 33 上線後每日儀表：延遲與成本的漂移警報（artifacts/monitoring-plan.md）
-- 拿模擬的試點期（2027-01，合成資料，不是實際發生的結果）treatment 組示範；正式上線時把 pilot_events 換成線上事件表。
-- 和 sql/monitor_daily.sql 的差別：門檻不用寫死的示範值，改成「和自己前 7 個有效日比」：
--   p95_vs_base：當天 p95 ÷ 前 7 個有效日 p95 的中位數；> 2 就是 p95 警報（GATE-05 的「超過兩倍就查原因」沿用到延遲）。
--   另有絕對上限 10000 ms（launch-gates.md GATE-06 的上線欄；那是 claude -p 的代理值，正式路徑要由後端重量後改）。
--   cps_vs_base：當天每次成功成本 ÷ 前 7 個有效日的中位數；> 2 就是成本警報（GATE-05 的兩倍規則）。
--   有效日＝回應數 ≥ 10；不足的日子不判（樣本不足），也不進基準。前 7 個有效日還沒湊滿時標「暖機」。
-- p50／p95 用最近秩法（和 sql/met09_p95_latency.sql 相同）。
WITH resp AS (
  SELECT date(ts) AS day,
         json_extract(props, '$.latency_ms') AS ms,
         json_extract(props, '$.cost_usd') AS cost,
         ROW_NUMBER() OVER (PARTITION BY date(ts) ORDER BY json_extract(props, '$.latency_ms')) AS rn,
         COUNT(*) OVER (PARTITION BY date(ts)) AS n
  FROM pilot_events WHERE name = 'nl_response_shown'
),
succ AS (
  SELECT date(ts) AS day, COUNT(DISTINCT json_extract(props, '$.request_id')) AS successes
  FROM pilot_events WHERE name = 'booking_created' AND json_extract(props, '$.created_via') = 'nl' GROUP BY day
),
daily AS (
  SELECT r.day, MAX(r.n) AS responses,
         MAX(CASE WHEN r.rn = (50 * r.n + 99) / 100 THEN r.ms END) AS p50_ms,
         MAX(CASE WHEN r.rn = (95 * r.n + 99) / 100 THEN r.ms END) AS p95_ms,
         SUM(r.cost) / s.successes AS cps
  FROM resp AS r LEFT JOIN succ AS s ON s.day = r.day
  GROUP BY r.day
),
valid AS (SELECT * FROM daily WHERE responses >= 10),
scored AS (
  SELECT d.*,
         (SELECT COUNT(*) FROM (SELECT 1 FROM valid AS v WHERE v.day < d.day ORDER BY v.day DESC LIMIT 7)) AS base_days,
         (SELECT p95_ms FROM (SELECT p95_ms FROM valid AS v WHERE v.day < d.day ORDER BY v.day DESC LIMIT 7)
            ORDER BY p95_ms LIMIT 1 OFFSET 3) AS p95_base,
         (SELECT cps FROM (SELECT cps FROM valid AS v WHERE v.day < d.day ORDER BY v.day DESC LIMIT 7)
            ORDER BY cps LIMIT 1 OFFSET 3) AS cps_base
  FROM daily AS d
)
SELECT day, responses, p50_ms, p95_ms,
       CASE WHEN base_days = 7 THEN p95_base END AS p95_base,
       CASE WHEN base_days = 7 THEN ROUND(1.0 * p95_ms / p95_base, 2) END AS p95_vs_base,
       ROUND(cps, 6) AS cost_per_success,
       CASE WHEN base_days = 7 THEN ROUND(cps / cps_base, 2) END AS cps_vs_base,
       CASE
         WHEN responses < 10 THEN '樣本不足'
         WHEN base_days < 7 THEN '暖機'
         ELSE TRIM(
              CASE WHEN p95_ms > 2 * p95_base OR p95_ms > 10000 THEN 'p95 ' ELSE '' END ||
              CASE WHEN cps > 2 * cps_base THEN '成本' ELSE '' END)
       END AS alerts
FROM scored
ORDER BY day;

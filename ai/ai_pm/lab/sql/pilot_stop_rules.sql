-- 試點的停止條件（Ch 27 試點計畫 artifacts/pilot-plan.md 第 6 節；模擬的 2027-01 試點，不是實際發生的資料）
-- 門檻寫在 params，是計畫事先寫好的值（PM 的決定），和 monitor_daily.sql 的示範值不同：
--   down_pct_max 10、min_week_responses 50：一週回應至少 50 筆時，週倒讚率超過 10% → 暫停顯示
--   p95_ms_max 5900、min_day_responses 10：單日 p95 超過 5.9 秒（PoC 難題的 p95，KEY_NUMBERS §C）且前一天也超過 → 修改或暫停
--   cost_per_success_max 0.00246：每次成功的模型成本超過 cost_hard_20 Haiku 的兩倍（PRD §7）→ 查原因，不暫停
-- 只看 treatment（control 沒有一句話功能）。每週從 2027-01-04（週一）起算。
WITH params AS (
  SELECT 10.0 AS down_pct_max, 50 AS min_week_responses, 5900 AS p95_ms_max, 10 AS min_day_responses,
         0.00246 AS cost_per_success_max
),
ev AS (
  SELECT p.* FROM pilot_events AS p JOIN pilot_assignments AS a ON a.tenant_id = p.tenant_id
  WHERE a.arm = 'treatment'
),
wk AS (
  SELECT CAST((julianday(date(ts)) - julianday('2027-01-04')) / 7 AS INTEGER) + 1 AS pilot_week, * FROM ev
),
weekly AS (
  SELECT pilot_week,
         SUM(name = 'nl_response_shown') AS responses,
         SUM(name = 'nl_feedback' AND json_extract(props, '$.rating') = 'down') AS downs,
         SUM(CASE WHEN name = 'nl_response_shown' THEN json_extract(props, '$.cost_usd') END) AS cost,
         COUNT(DISTINCT CASE WHEN name = 'booking_created' AND json_extract(props, '$.created_via') = 'nl'
                             THEN json_extract(props, '$.request_id') END) AS successes
  FROM wk GROUP BY pilot_week
),
resp AS (
  SELECT date(ts) AS day, json_extract(props, '$.latency_ms') AS ms,
         ROW_NUMBER() OVER (PARTITION BY date(ts) ORDER BY json_extract(props, '$.latency_ms')) AS rn,
         COUNT(*) OVER (PARTITION BY date(ts)) AS n
  FROM ev WHERE name = 'nl_response_shown'
),
daily AS (
  SELECT day, MAX(n) AS responses, MAX(CASE WHEN rn = (95 * n + 99) / 100 THEN ms END) AS p95_ms
  FROM resp GROUP BY day
),
daily_flag AS (
  SELECT d.*, (d.responses >= p.min_day_responses AND d.p95_ms > p.p95_ms_max) AS over,
         LAG(d.responses >= p.min_day_responses AND d.p95_ms > p.p95_ms_max) OVER (ORDER BY d.day) AS prev_over
  FROM daily AS d, params AS p
)
SELECT 'week' AS kind, 'W' || pilot_week AS period, responses, downs,
       ROUND(100.0 * downs / responses, 1) AS down_pct, NULL AS p95_ms,
       ROUND(cost / successes, 6) AS cost_per_success,
       TRIM(CASE WHEN responses >= p.min_week_responses AND 100.0 * downs / responses > p.down_pct_max THEN '倒讚→暫停 ' ELSE '' END ||
            CASE WHEN cost / successes > p.cost_per_success_max THEN '成本→查原因' ELSE '' END) AS triggered
FROM weekly, params AS p
UNION ALL
SELECT 'day', day, responses, NULL, NULL, p95_ms, NULL,
       CASE WHEN over AND prev_over THEN '延遲連兩天→修改或暫停' WHEN over THEN '延遲單日（觀察）' ELSE '' END
FROM daily_flag
WHERE over OR day IN (SELECT day FROM daily_flag WHERE over) OR prev_over
ORDER BY kind DESC, period;

-- MET-09 p95 延遲（護欄）
-- 母體：nl_response_shown 的 latency_ms（使用者送出到回應顯示在畫面上，每個 turn 一筆）
-- p95 用最近秩法（nearest-rank）：由小到大排序後取第 ceil(0.95 × n) 筆；p50 同理取第 ceil(0.5 × n) 筆。
-- 不用 median()／percentile()：那是 SQLite 3.47 之後才有的選用函式，舊版沒有。value 是毫秒。
-- 注意：逾時、沒有顯示出來的回應不會有這個事件，p95 看不到它們（見 artifacts/metrics.md 的灌水方式）。
WITH x AS (
  SELECT period, arm, json_extract(props, '$.latency_ms') AS ms,
         ROW_NUMBER() OVER (PARTITION BY period, arm ORDER BY json_extract(props, '$.latency_ms')) AS rn,
         COUNT(*) OVER (PARTITION BY period, arm) AS n
  FROM metric_events
  WHERE name = 'nl_response_shown'
)
SELECT period, arm, MAX(n) AS n,
       MAX(CASE WHEN rn = (95 * n + 99) / 100 THEN ms END) AS value,
       MAX(CASE WHEN rn = (50 * n + 99) / 100 THEN ms END) AS p50
FROM x
GROUP BY period, arm
ORDER BY period, arm;

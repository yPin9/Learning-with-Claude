-- 作者寫的反例（示意）：不是 Claude 的輸出。用來證明 data/sql_samples/q5.csv 這 10 列抓得到常見錯誤。
-- 錯：基準期沒有限定參加試點的 20 家，也沒有分組 —— 直接拿 metric_events 的 baseline（arm = 'all'）當兩組共同的「之前」。
WITH s AS (
  SELECT period, arm, json_extract(props, '$.session_id') AS sid,
         MAX(name = 'booking_page_viewed') AS v, MAX(name = 'booking_created') AS c
  FROM metric_events WHERE name IN ('booking_page_viewed', 'booking_created') GROUP BY period, arm, sid
),
pre AS (SELECT SUM(v) AS n, SUM(v AND c) AS k FROM s WHERE period = 'baseline'),
pil AS (SELECT arm, SUM(v) AS n, SUM(v AND c) AS k FROM s WHERE period = 'pilot' GROUP BY arm),
r AS (
  SELECT pil.arm, pre.n AS pre_sessions, pre.k AS pre_converted, ROUND(100.0 * pre.k / pre.n, 1) AS pre_pct,
         pil.n AS pilot_sessions, pil.k AS pilot_converted, ROUND(100.0 * pil.k / pil.n, 1) AS pilot_pct,
         100.0 * pil.k / pil.n - 100.0 * pre.k / pre.n AS chg
  FROM pil, pre
)
SELECT * FROM (
  SELECT arm, pre_sessions, pre_converted, pre_pct, pilot_sessions, pilot_converted, pilot_pct, ROUND(chg, 1) AS change_pp FROM r
  UNION ALL
  SELECT 'did', NULL, NULL, NULL, NULL, NULL, NULL,
         ROUND((SELECT chg FROM r WHERE arm = 'treatment') - (SELECT chg FROM r WHERE arm = 'control'), 1)
) ORDER BY CASE arm WHEN 'control' THEN 1 WHEN 'treatment' THEN 2 ELSE 3 END;

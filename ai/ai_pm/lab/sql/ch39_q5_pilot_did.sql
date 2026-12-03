-- Ch 39 Q5：試點對照——預約轉換率（MET-12，以 session 計）的差中差（參考答案；PM 定稿）
-- 只看參加試點的 20 家租戶（pilot_assignments），基準期也只算這 20 家，組別取自 pilot_assignments.arm。
-- 基準期（pre）＝ events 表（2026-09-01～11-30）；試點期（pilot）＝ pilot_events 表（模擬的 2027-01，不是實際發生的資料）。
-- 轉換率＝有 booking_page_viewed 的 session 中，也有 booking_created 的比例。
-- 注意：metric_events view 把基準期的 arm 寫成 'all'，要分組就得自己 JOIN pilot_assignments。
WITH ev AS (
  SELECT 'pre' AS period, a.arm, e.props, e.name
  FROM events AS e JOIN pilot_assignments AS a ON a.tenant_id = e.tenant_id
  UNION ALL
  SELECT 'pilot', a.arm, p.props, p.name
  FROM pilot_events AS p JOIN pilot_assignments AS a ON a.tenant_id = p.tenant_id
),
s AS (
  SELECT period, arm, json_extract(props, '$.session_id') AS session_id,
         MAX(name = 'booking_page_viewed') AS viewed, MAX(name = 'booking_created') AS created
  FROM ev WHERE name IN ('booking_page_viewed', 'booking_created')
  GROUP BY period, arm, session_id
),
g AS (
  SELECT arm,
         SUM(period = 'pre') AS pre_sessions, SUM(period = 'pre' AND created) AS pre_converted,
         SUM(period = 'pilot') AS pilot_sessions, SUM(period = 'pilot' AND created) AS pilot_converted
  FROM s WHERE viewed = 1 GROUP BY arm
),
r AS (
  SELECT arm, pre_sessions, pre_converted, ROUND(100.0 * pre_converted / pre_sessions, 1) AS pre_pct,
         pilot_sessions, pilot_converted, ROUND(100.0 * pilot_converted / pilot_sessions, 1) AS pilot_pct,
         ROUND(100.0 * pilot_converted / pilot_sessions - 100.0 * pre_converted / pre_sessions, 1) AS change_pp
  FROM g
)
SELECT * FROM (
  SELECT * FROM r
  UNION ALL
  SELECT 'did', NULL, NULL, NULL, NULL, NULL, NULL,
         ROUND((SELECT 100.0 * pilot_converted / pilot_sessions - 100.0 * pre_converted / pre_sessions FROM g WHERE arm = 'treatment')
             - (SELECT 100.0 * pilot_converted / pilot_sessions - 100.0 * pre_converted / pre_sessions FROM g WHERE arm = 'control'), 1)
)
ORDER BY CASE arm WHEN 'control' THEN 1 WHEN 'treatment' THEN 2 ELSE 3 END;

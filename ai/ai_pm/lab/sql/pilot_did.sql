-- 試點分析：差中差（difference-in-differences；Ch 27）
-- 注意：試點期（2027-01）是模擬的未來情境，不是實際發生的資料。
-- 每個指標算四格：treatment／control 各自的「基準期（2026-09～11，同一批租戶）」與「試點期」。
-- did_pp ＝（treatment 試點 − treatment 基準）−（control 試點 − control 基準），單位是百分點。
-- 只看 treatment 自己的前後差，會把季節、年初會議變多這類兩組都有的變化算成功能的效果；減掉 control 的前後差才扣得掉。
-- 信賴區間用常態近似、把每個 session／預約當獨立樣本；實際上是以租戶為單位分組（每組 10 家），
-- 真正的不確定性比這個區間還大。
WITH ev AS (
  SELECT 'pre' AS period, a.arm, e.user_id, e.ts, e.name, e.props
  FROM events AS e JOIN pilot_assignments AS a ON a.tenant_id = e.tenant_id
  UNION ALL
  SELECT 'pilot', a.arm, p.user_id, p.ts, p.name, p.props
  FROM pilot_events AS p JOIN pilot_assignments AS a ON a.tenant_id = p.tenant_id
),
sess AS (
  SELECT period, arm, json_extract(props, '$.session_id') AS session_id,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN ts END) AS viewed_ts,
         MIN(CASE WHEN name = 'booking_created' THEN ts END) AS created_ts
  FROM ev WHERE name IN ('booking_page_viewed', 'booking_created')
  GROUP BY period, arm, session_id
),
created AS (
  SELECT period, arm, user_id, ts, json_extract(props, '$.booking_id') AS booking_id,
         substr(json_extract(props, '$.start_ts'), 1, 10) AS start_day
  FROM ev WHERE name = 'booking_created'
),
cancelled AS (
  SELECT period, user_id, ts, json_extract(props, '$.booking_id') AS booking_id FROM ev WHERE name = 'booking_cancelled'
),
checked AS (
  SELECT DISTINCT period, json_extract(props, '$.booking_id') AS booking_id FROM ev WHERE name = 'checkin_recorded'
),
rebooked AS (
  SELECT DISTINCT x.period, x.booking_id
  FROM cancelled AS x
  JOIN created AS a ON a.period = x.period AND a.booking_id = x.booking_id
  JOIN created AS b ON b.period = x.period AND b.user_id = x.user_id AND b.booking_id <> x.booking_id
                   AND b.start_day = a.start_day AND b.ts >= x.ts AND unixepoch(b.ts) - unixepoch(x.ts) <= 600
),
m AS (
  SELECT 'MET-02 預約 2 分鐘完成率' AS metric, period, arm,
         1.0 * SUM(created_ts IS NOT NULL AND unixepoch(created_ts) - unixepoch(viewed_ts) <= 120) / COUNT(*) AS p, COUNT(*) AS n
  FROM sess WHERE viewed_ts IS NOT NULL GROUP BY period, arm
  UNION ALL
  SELECT 'MET-12 預約漏斗轉換率', period, arm, 1.0 * SUM(created_ts IS NOT NULL) / COUNT(*), COUNT(*)
  FROM sess WHERE viewed_ts IS NOT NULL GROUP BY period, arm
  UNION ALL
  SELECT 'MET-10 幽靈預約率', c.period, c.arm, 1.0 * SUM(k.booking_id IS NULL) / COUNT(*), COUNT(*)
  FROM created AS c
  LEFT JOIN cancelled AS x ON x.period = c.period AND x.booking_id = c.booking_id
  LEFT JOIN checked AS k ON k.period = c.period AND k.booking_id = c.booking_id
  WHERE x.booking_id IS NULL GROUP BY c.period, c.arm
  UNION ALL
  SELECT 'MET-11 訂錯房重訂率', c.period, c.arm, 1.0 * COUNT(r.booking_id) / COUNT(*), COUNT(*)
  FROM created AS c LEFT JOIN rebooked AS r ON r.period = c.period AND r.booking_id = c.booking_id
  GROUP BY c.period, c.arm
),
w AS (
  SELECT metric,
         MAX(CASE WHEN arm = 'treatment' AND period = 'pre' THEN p END) AS tp0,
         MAX(CASE WHEN arm = 'treatment' AND period = 'pre' THEN n END) AS tn0,
         MAX(CASE WHEN arm = 'treatment' AND period = 'pilot' THEN p END) AS tp1,
         MAX(CASE WHEN arm = 'treatment' AND period = 'pilot' THEN n END) AS tn1,
         MAX(CASE WHEN arm = 'control' AND period = 'pre' THEN p END) AS cp0,
         MAX(CASE WHEN arm = 'control' AND period = 'pre' THEN n END) AS cn0,
         MAX(CASE WHEN arm = 'control' AND period = 'pilot' THEN p END) AS cp1,
         MAX(CASE WHEN arm = 'control' AND period = 'pilot' THEN n END) AS cn1
  FROM m GROUP BY metric
)
SELECT metric,
       ROUND(100 * tp0, 1) AS treatment_pre,
       ROUND(100 * tp1, 1) AS treatment_pilot,
       ROUND(100 * cp0, 1) AS control_pre,
       ROUND(100 * cp1, 1) AS control_pilot,
       ROUND(100 * ((tp1 - tp0) - (cp1 - cp0)), 1) AS did_pp,
       ROUND(100 * ((tp1 - tp0) - (cp1 - cp0)
             - 1.96 * sqrt(tp0 * (1 - tp0) / tn0 + tp1 * (1 - tp1) / tn1 + cp0 * (1 - cp0) / cn0 + cp1 * (1 - cp1) / cn1)), 1) AS did_ci_low,
       ROUND(100 * ((tp1 - tp0) - (cp1 - cp0)
             + 1.96 * sqrt(tp0 * (1 - tp0) / tn0 + tp1 * (1 - tp1) / tn1 + cp0 * (1 - cp0) / cn0 + cp1 * (1 - cp1) / cn1)), 1) AS did_ci_high,
       tn1 AS n_treatment_pilot,
       cn1 AS n_control_pilot
FROM w
ORDER BY metric;

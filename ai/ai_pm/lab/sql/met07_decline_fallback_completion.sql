-- MET-07 婉拒後改用表單完成率（AI 品質訊號）
-- 分母：看到婉拒卡（nl_declined_shown）的請求
-- 分子：其中同一個 session 在婉拒之後，用表單建立了預約（created_via = 'form' 的 booking_created）
-- 婉拒不一定是失敗；婉拒之後使用者還走得下去，才是好的婉拒。value 是百分比。
WITH declined AS (
  SELECT period, arm, json_extract(props, '$.request_id') AS request_id,
         json_extract(props, '$.session_id') AS session_id, MIN(ts) AS declined_ts
  FROM metric_events
  WHERE name = 'nl_declined_shown'
  GROUP BY period, arm, request_id, session_id
),
form_booked AS (
  SELECT period, json_extract(props, '$.session_id') AS session_id, ts
  FROM metric_events
  WHERE name = 'booking_created' AND json_extract(props, '$.created_via') = 'form'
)
SELECT d.period, d.arm,
       SUM(EXISTS (SELECT 1 FROM form_booked AS f
                   WHERE f.period = d.period AND f.session_id = d.session_id AND f.ts >= d.declined_ts)) AS numerator,
       COUNT(*) AS denominator,
       ROUND(100.0 * SUM(EXISTS (SELECT 1 FROM form_booked AS f
                   WHERE f.period = d.period AND f.session_id = d.session_id AND f.ts >= d.declined_ts)) / COUNT(*), 1) AS value
FROM declined AS d
GROUP BY d.period, d.arm
ORDER BY d.period, d.arm;

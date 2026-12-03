-- MET-10 幽靈預約率（護欄：不得上升）
-- 分母：期間內建立、而且沒有被取消的預約（booking_created 扣掉有 booking_cancelled 的 booking_id）
-- 分子：其中沒有報到（沒有 checkin_recorded）的預約＝訂了沒來、也沒取消
-- 附欄 released：no_show_released 的筆數，應該等於分子（系統在開始後 15 分鐘釋放沒報到的預約）。
-- 用事件算，基準期和試點期才能用同一支查詢；bookings 表算出的數字應相同（見 sql/dq_bookings_vs_events.sql）。
WITH created AS (
  SELECT period, arm, json_extract(props, '$.booking_id') AS booking_id
  FROM metric_events WHERE name = 'booking_created'
),
cancelled AS (
  SELECT DISTINCT period, json_extract(props, '$.booking_id') AS booking_id
  FROM metric_events WHERE name = 'booking_cancelled'
),
checked AS (
  SELECT DISTINCT period, json_extract(props, '$.booking_id') AS booking_id
  FROM metric_events WHERE name = 'checkin_recorded'
),
released AS (
  SELECT DISTINCT period, json_extract(props, '$.booking_id') AS booking_id
  FROM metric_events WHERE name = 'no_show_released'
)
SELECT c.period, c.arm,
       SUM(k.booking_id IS NULL) AS numerator,
       COUNT(*) AS denominator,
       ROUND(100.0 * SUM(k.booking_id IS NULL) / COUNT(*), 1) AS value,
       SUM(r.booking_id IS NOT NULL) AS released
FROM created AS c
LEFT JOIN cancelled AS x ON x.period = c.period AND x.booking_id = c.booking_id
LEFT JOIN checked AS k ON k.period = c.period AND k.booking_id = c.booking_id
LEFT JOIN released AS r ON r.period = c.period AND r.booking_id = c.booking_id
WHERE x.booking_id IS NULL
GROUP BY c.period, c.arm
ORDER BY c.period, c.arm;

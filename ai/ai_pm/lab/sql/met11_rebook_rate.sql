-- MET-11 訂錯房重訂率（護欄）
-- 「重訂」：同一位使用者取消一筆預約後 10 分鐘內，又建立了一筆「開始日期相同」的預約（換房或換時段）。
-- 分母：期間內建立的預約數（booking_created）
-- 分子：其中被取消、而且 10 分鐘內被重訂的預約數
-- 附欄 value_strict：只算「建立後 30 分鐘內就取消」的重訂，排除提前訂好、後來改期的情況。
-- 兩者的差距就是這個定義會誤收的「改期」。value 是百分比（兩位小數，因為數字小）。
WITH created AS (
  SELECT period, arm, user_id, ts AS created_ts,
         json_extract(props, '$.booking_id') AS booking_id,
         substr(json_extract(props, '$.start_ts'), 1, 10) AS start_day
  FROM metric_events WHERE name = 'booking_created'
),
cancelled AS (
  SELECT period, user_id, ts AS cancelled_ts, json_extract(props, '$.booking_id') AS booking_id
  FROM metric_events WHERE name = 'booking_cancelled'
),
rebooked AS (
  SELECT DISTINCT x.period, x.booking_id,
         unixepoch(x.cancelled_ts) - unixepoch(a.created_ts) <= 1800 AS quick
  FROM cancelled AS x
  JOIN created AS a ON a.period = x.period AND a.booking_id = x.booking_id
  JOIN created AS b ON b.period = x.period AND b.user_id = x.user_id AND b.booking_id <> x.booking_id
                   AND b.start_day = a.start_day
                   AND b.created_ts >= x.cancelled_ts
                   AND unixepoch(b.created_ts) - unixepoch(x.cancelled_ts) <= 600
)
SELECT c.period, c.arm,
       COUNT(r.booking_id) AS numerator,
       COUNT(*) AS denominator,
       ROUND(100.0 * COUNT(r.booking_id) / COUNT(*), 2) AS value,
       ROUND(100.0 * SUM(r.quick) / COUNT(*), 2) AS value_strict
FROM created AS c
LEFT JOIN rebooked AS r ON r.period = c.period AND r.booking_id = c.booking_id
GROUP BY c.period, c.arm
ORDER BY c.period, c.arm;

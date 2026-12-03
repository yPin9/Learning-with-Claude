-- 訂錯重訂率依分群（基準期；Ch 12 洞察）
-- 重訂定義同 MET-11：取消後 10 分鐘內，同一位使用者建立開始日期相同的另一筆預約。
-- 分群：是否跨時區會議、建立時用的裝置、租戶的會議室是否用城市命名且有海外據點（房名和據點同名，最容易混淆）。
WITH created AS (
  SELECT e.user_id, e.tenant_id, e.ts AS created_ts,
         json_extract(e.props, '$.booking_id') AS booking_id,
         json_extract(e.props, '$.device') AS device,
         json_extract(e.props, '$.has_remote_tz') AS remote,
         substr(json_extract(e.props, '$.start_ts'), 1, 10) AS start_day
  FROM events AS e WHERE e.name = 'booking_created'
),
cancelled AS (
  SELECT user_id, ts AS cancelled_ts, json_extract(props, '$.booking_id') AS booking_id
  FROM events WHERE name = 'booking_cancelled'
),
rebooked AS (
  SELECT DISTINCT x.booking_id
  FROM cancelled AS x
  JOIN created AS a ON a.booking_id = x.booking_id
  JOIN created AS b ON b.user_id = x.user_id AND b.booking_id <> x.booking_id AND b.start_day = a.start_day
                   AND b.created_ts >= x.cancelled_ts
                   AND unixepoch(b.created_ts) - unixepoch(x.cancelled_ts) <= 600
),
city_tenants AS (
  SELECT t.tenant_id
  FROM tenants AS t
  WHERE EXISTS (SELECT 1 FROM json_each(t.offices) AS o, rooms AS r
                WHERE r.tenant_id = t.tenant_id AND r.room = o.value
                  AND o.value IN ('Tokyo', 'Seoul', 'London', 'New York'))
),
tagged AS (
  SELECT c.*, (r.booking_id IS NOT NULL) AS rebooked,
         (c.tenant_id IN (SELECT tenant_id FROM city_tenants)) AS city_named
  FROM created AS c LEFT JOIN rebooked AS r ON r.booking_id = c.booking_id
)
SELECT 'has_remote_tz' AS dimension, CASE remote WHEN 1 THEN '跨時區' ELSE '同時區' END AS segment,
       COUNT(*) AS bookings, SUM(rebooked) AS rebooks, ROUND(100.0 * SUM(rebooked) / COUNT(*), 2) AS rebook_pct
FROM tagged GROUP BY remote
UNION ALL
SELECT 'device', device, COUNT(*), SUM(rebooked), ROUND(100.0 * SUM(rebooked) / COUNT(*), 2)
FROM tagged GROUP BY device
UNION ALL
SELECT 'room_naming', CASE city_named WHEN 1 THEN '房名和海外據點同名' ELSE '其他' END,
       COUNT(*), SUM(rebooked), ROUND(100.0 * SUM(rebooked) / COUNT(*), 2)
FROM tagged GROUP BY city_named;

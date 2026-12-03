-- RICE 的 Reach：基準期（2026-09-01～11-30）每週平均有多少筆「預約」碰得到某一條需求（Ch 14）
-- 單位是「預約筆數／週」，不是使用者數（使用者數見 sql/reach_segments.sql）。
-- 每週＝基準期預約數 ÷ 基準期週數；週數由下面的 window 算（91 天 ÷ 7 = 13 週），不手填。
-- 這是「如果每一筆預約都走一句話」的上限：功能剛上線時只有一部分預約會用它。
-- 分群（都以 booking_created 事件為準；events 表只有基準期）：
--   all          全部預約
--   mobile       用手機建立的預約（device = mobile）
--   remote_tz    與會者有人在其他時區的預約（has_remote_tz = true，定義同 MET-16）
--   equip_filter 建立它的 session 用過「設備」篩選的預約（以 session 去重，不受 App 5.4.0 重複送出影響）；
--                當作「這筆預約在意設備」的代理指標：有在意卻沒用篩選的人不在裡面，所以偏低
--   city_named   租戶的會議室用城市命名、而且有同名海外據點（定義同 sql/rebook_by_segment.sql 的 room_naming）
--   city_named_remote  上一群裡又是跨時區會議的預約：「Tokyo」是房間還是東京時間最容易混淆的那一群
--   rebooked     被取消、而且取消後 10 分鐘內同一人建立了同一天另一筆預約（定義同 MET-11 的分子）
WITH window AS (
  SELECT '2026-09-01' AS d0, '2026-11-30' AS d1,
         (julianday('2026-11-30') - julianday('2026-09-01') + 1) / 7.0 AS weeks
),
created AS (
  SELECT e.user_id, e.tenant_id, e.ts AS created_ts,
         json_extract(e.props, '$.booking_id') AS booking_id,
         json_extract(e.props, '$.session_id') AS session_id,
         json_extract(e.props, '$.device') AS device,
         json_extract(e.props, '$.has_remote_tz') AS remote,
         substr(json_extract(e.props, '$.start_ts'), 1, 10) AS start_day
  FROM events AS e, window AS w
  WHERE e.name = 'booking_created' AND substr(e.ts, 1, 10) BETWEEN w.d0 AND w.d1
),
equip_sessions AS (
  SELECT DISTINCT json_extract(e.props, '$.session_id') AS session_id
  FROM events AS e, json_each(json_extract(e.props, '$.filters')) AS f
  WHERE e.name = 'room_filter_used' AND f.value = 'equipment'
),
city_tenants AS (
  SELECT t.tenant_id
  FROM tenants AS t
  WHERE EXISTS (SELECT 1 FROM json_each(t.offices) AS o, rooms AS r
                WHERE r.tenant_id = t.tenant_id AND r.room = o.value
                  AND o.value IN ('Tokyo', 'Seoul', 'London', 'New York'))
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
tagged AS (
  SELECT c.booking_id,
         c.device = 'mobile' AS is_mobile,
         c.remote = 1 AS is_remote,
         c.session_id IN (SELECT session_id FROM equip_sessions) AS is_equip,
         c.tenant_id IN (SELECT tenant_id FROM city_tenants) AS is_city,
         c.booking_id IN (SELECT booking_id FROM rebooked) AS is_rebooked
  FROM created AS c
),
seg AS (
  SELECT 1 AS ord, 'all' AS segment, COUNT(*) AS bookings FROM tagged
  UNION ALL SELECT 2, 'mobile', SUM(is_mobile) FROM tagged
  UNION ALL SELECT 3, 'remote_tz', SUM(is_remote) FROM tagged
  UNION ALL SELECT 4, 'equip_filter', SUM(is_equip) FROM tagged
  UNION ALL SELECT 5, 'city_named', SUM(is_city) FROM tagged
  UNION ALL SELECT 6, 'city_named_remote', SUM(is_city AND is_remote) FROM tagged
  UNION ALL SELECT 7, 'rebooked', SUM(is_rebooked) FROM tagged
)
SELECT segment, bookings, (SELECT weeks FROM window) AS weeks,
       ROUND(bookings / (SELECT weeks FROM window), 1) AS per_week
FROM seg
ORDER BY ord;

-- RICE 的 Reach：基準期（2026-09-01～11-30，三個月）每個問題碰到多少使用者（Ch 14）
-- 分母 active_users：三個月內至少開過一次預約頁的使用者。每一列都是「不重複使用者數」，不是次數。
-- 「訂錯重訂」「幽靈預約」用 bookings 表判斷（定義同 MET-11、MET-10）。
WITH active AS (SELECT DISTINCT user_id, tenant_id FROM events WHERE name = 'booking_page_viewed'),
mobile AS (SELECT DISTINCT user_id, tenant_id FROM events
           WHERE name = 'booking_page_viewed' AND json_extract(props, '$.device') = 'mobile'),
booker AS (SELECT DISTINCT user_id, tenant_id FROM bookings),
remote AS (SELECT DISTINCT user_id, tenant_id FROM bookings WHERE has_remote_tz = 1),
ghost AS (SELECT DISTINCT user_id, tenant_id FROM bookings WHERE checked_in = 0 AND cancelled_ts IS NULL),
rebook AS (
  SELECT DISTINCT a.user_id, a.tenant_id
  FROM bookings AS a
  JOIN bookings AS b ON b.user_id = a.user_id AND b.booking_id <> a.booking_id
                    AND date(b.start_ts) = date(a.start_ts)
                    AND b.created_ts >= a.cancelled_ts
                    AND unixepoch(b.created_ts) - unixepoch(a.cancelled_ts) <= 600
  WHERE a.cancelled_ts IS NOT NULL
),
seg AS (
  SELECT 1 AS ord, '開過預約頁的使用者' AS segment, COUNT(*) AS users, COUNT(DISTINCT tenant_id) AS tenants FROM active
  UNION ALL SELECT 2, '建立過預約的使用者', COUNT(*), COUNT(DISTINCT tenant_id) FROM booker
  UNION ALL SELECT 3, '用手機開過預約頁的使用者', COUNT(*), COUNT(DISTINCT tenant_id) FROM mobile
  UNION ALL SELECT 4, '訂過跨時區會議的使用者', COUNT(*), COUNT(DISTINCT tenant_id) FROM remote
  UNION ALL SELECT 5, '有過幽靈預約的使用者', COUNT(*), COUNT(DISTINCT tenant_id) FROM ghost
  UNION ALL SELECT 6, '有過訂錯重訂的使用者', COUNT(*), COUNT(DISTINCT tenant_id) FROM rebook
)
SELECT segment, users,
       ROUND(100.0 * users / (SELECT COUNT(*) FROM active), 1) AS pct_of_active_users,
       tenants
FROM seg
ORDER BY ord;

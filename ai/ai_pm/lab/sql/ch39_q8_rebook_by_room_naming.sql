-- Ch 39 Q8：訂錯重訂率，依「房名是否和該租戶的海外據點同名」分兩群（基準期，bookings 表；參考答案；PM 定稿）
-- 重訂（同 MET-11）：這筆預約被取消，而且取消後 0～600 秒內（含），同一位使用者建立了另一筆「開始日期相同」的預約。
-- 一筆被取消的預約，後面跟了兩筆重訂，也只算一筆（用 EXISTS；JOIN 之後 COUNT(*) 會把它算兩次）。
-- 同名：預約的 room 等於該租戶 offices 陣列裡的某個「海外據點」。offices 的第一個元素是放會議室的台灣辦公室，
--   不是海外據點（json_each 的 key = 0），要排除；否則 T01 這類租戶的「Taipei」會議室會被誤算成同名。
-- rebooked 用 CASE WHEN 包住 EXISTS（PM 審查時從 Claude 的寫法改來的）：審查前的版本 sql/ch39_q8_before_review.sql 寫成
--   (status = 'cancelled' AND EXISTS (...))，結果相同，但在作者機器上量到全量明顯較慢（只量了時間，沒有用 EXPLAIN 查原因）。
WITH b AS (
  SELECT b.*,
         EXISTS (SELECT 1 FROM tenants AS t, json_each(t.offices) AS o
                 WHERE t.tenant_id = b.tenant_id AND o.key > 0 AND o.value = b.room) AS same_name,
         CASE WHEN b.status = 'cancelled' AND EXISTS (
            SELECT 1 FROM bookings AS n
            WHERE n.user_id = b.user_id AND n.booking_id <> b.booking_id
              AND date(n.start_ts) = date(b.start_ts)
              AND unixepoch(n.created_ts) - unixepoch(b.cancelled_ts) BETWEEN 0 AND 600)
              THEN 1 ELSE 0 END AS rebooked
  FROM bookings AS b
)
SELECT CASE same_name WHEN 1 THEN '同名' ELSE '其他' END AS segment,
       COUNT(*) AS bookings,
       SUM(rebooked) AS rebooked,
       ROUND(100.0 * SUM(rebooked) / COUNT(*), 2) AS rebook_pct
FROM b
GROUP BY same_name
ORDER BY same_name DESC;

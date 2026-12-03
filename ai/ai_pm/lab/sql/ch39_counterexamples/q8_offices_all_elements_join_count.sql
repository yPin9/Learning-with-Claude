-- 作者寫的反例（示意）：不是 Claude 的輸出。用來證明 data/sql_samples/q8.csv 這 10 列抓得到常見錯誤。
-- 錯 1：offices 陣列的每個元素都當海外據點 —— 第一個元素是台灣辦公室，T01 的 Taipei 會議室被算成「同名」。
-- 錯 2：JOIN 重訂的那幾筆之後 COUNT(*) —— B000491 取消後跟了兩筆重訂，被算成兩筆。
WITH seg AS (
  SELECT b.*, EXISTS (SELECT 1 FROM tenants AS t, json_each(t.offices) AS o
                      WHERE t.tenant_id = b.tenant_id AND o.value = b.room) AS same_name
  FROM bookings AS b
),
rb AS (
  SELECT c.booking_id FROM bookings AS c JOIN bookings AS n
    ON n.user_id = c.user_id AND n.booking_id <> c.booking_id AND date(n.start_ts) = date(c.start_ts)
   AND unixepoch(n.created_ts) - unixepoch(c.cancelled_ts) BETWEEN 0 AND 600
  WHERE c.status = 'cancelled'
)
SELECT CASE same_name WHEN 1 THEN '同名' ELSE '其他' END AS segment, COUNT(DISTINCT seg.booking_id) AS bookings,
       (SELECT COUNT(*) FROM rb JOIN seg AS s2 ON s2.booking_id = rb.booking_id WHERE s2.same_name = seg.same_name) AS rebooked,
       ROUND(100.0 * (SELECT COUNT(*) FROM rb JOIN seg AS s2 ON s2.booking_id = rb.booking_id WHERE s2.same_name = seg.same_name)
             / COUNT(DISTINCT seg.booking_id), 2) AS rebook_pct
FROM seg GROUP BY same_name ORDER BY same_name DESC;

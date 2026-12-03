-- 作者寫的反例（示意）：不是 Claude 的輸出。用來證明 data/sql_samples/q4.csv 這 10 列抓得到常見錯誤。
-- 錯 1：created_ts BETWEEN '2026-11-01' AND '2026-11-30' —— 11-30 當天建立的預約被丟掉。
-- 錯 2：先用 room 一個欄位 JOIN rooms 再計數 —— 房名在不同租戶重複（T01 和 T21 都有 Seoul、Tokyo），預約數被乘上去。
-- 錯 3：RANK() 遇到同數會並列，每家不一定剛好 2 列。
WITH per_room AS (
  SELECT b.tenant_id, b.room, MAX(m.capacity) AS capacity, COUNT(*) AS bookings
  FROM bookings AS b JOIN rooms AS m ON m.room = b.room
  WHERE b.created_ts BETWEEN '2026-11-01' AND '2026-11-30'
  GROUP BY b.tenant_id, b.room
),
ranked AS (
  SELECT *, RANK() OVER (PARTITION BY tenant_id ORDER BY bookings DESC) AS rank,
         SUM(bookings) OVER (PARTITION BY tenant_id) AS tenant_total
  FROM per_room
)
SELECT tenant_id, rank, room, capacity, bookings, ROUND(100.0 * bookings / tenant_total, 1) AS pct_of_tenant
FROM ranked WHERE rank <= 2 ORDER BY tenant_id, rank, room;

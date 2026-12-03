-- Ch 39 Q4：每家租戶 2026 年 11 月建立的預約裡，預約數最多的前 2 間會議室（參考答案；PM 定稿；window function）
-- 期間看 created_ts：[2026-11-01 00:00:00, 2026-12-01 00:00:00)；含後來取消或被釋放的預約。
-- 名次用 ROW_NUMBER：預約數多的在前，同數依房名（room）由小到大，每家剛好取 2 列（只有 1 間房有預約的租戶就 1 列）。
-- 占比的分母＝該租戶 11 月全部預約（SUM(...) OVER (PARTITION BY tenant_id)），不是前 2 名的合計。
-- 容量要用 (tenant_id, room) 去對 rooms：房名在不同租戶之間會重複（Taipei、竹、梅…），只用 room 對會重複計數。
WITH per_room AS (
  SELECT tenant_id, room, COUNT(*) AS bookings
  FROM bookings
  WHERE created_ts >= '2026-11-01 00:00:00' AND created_ts < '2026-12-01 00:00:00'
  GROUP BY tenant_id, room
),
ranked AS (
  SELECT tenant_id, room, bookings,
         ROW_NUMBER() OVER (PARTITION BY tenant_id ORDER BY bookings DESC, room) AS rank,
         SUM(bookings) OVER (PARTITION BY tenant_id) AS tenant_total
  FROM per_room
)
SELECT r.tenant_id, r.rank, r.room, m.capacity, r.bookings,
       ROUND(100.0 * r.bookings / r.tenant_total, 1) AS pct_of_tenant
FROM ranked AS r
JOIN rooms AS m ON m.tenant_id = r.tenant_id AND m.room = r.room
WHERE r.rank <= 2
ORDER BY r.tenant_id, r.rank;

-- Ch 39 Q4 的逐列推演（給 artifacts/sql-practice.md 用）：把參考 SQL 的中間結果全部印出來，不取前 2 名。
-- 第一段：每一列是否落在 11 月；第二段：每家租戶、每間房的計數，以及 ROW_NUMBER 與 SUM OVER 在每一列算出的值。
SELECT 'row' AS stage, booking_id AS k1, tenant_id AS k2, room AS k3, created_ts AS k4, status AS k5,
       (created_ts >= '2026-11-01 00:00:00' AND created_ts < '2026-12-01 00:00:00') AS k6, NULL AS k7
FROM bookings
UNION ALL
SELECT 'ranked', tenant_id, room, bookings,
       ROW_NUMBER() OVER (PARTITION BY tenant_id ORDER BY bookings DESC, room),
       SUM(bookings) OVER (PARTITION BY tenant_id),
       ROUND(100.0 * bookings / SUM(bookings) OVER (PARTITION BY tenant_id), 1), NULL
FROM (SELECT tenant_id, room, COUNT(*) AS bookings FROM bookings
      WHERE created_ts >= '2026-11-01 00:00:00' AND created_ts < '2026-12-01 00:00:00'
      GROUP BY tenant_id, room);

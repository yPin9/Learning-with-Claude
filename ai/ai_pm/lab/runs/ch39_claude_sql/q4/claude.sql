WITH nov AS (
  SELECT tenant_id, room
  FROM bookings
  WHERE created_ts >= '2026-11-01 00:00:00'
    AND created_ts <  '2026-12-01 00:00:00'
),
room_cnt AS (
  SELECT tenant_id, room, COUNT(*) AS bookings
  FROM nov
  GROUP BY tenant_id, room
),
ranked AS (
  SELECT
    tenant_id,
    room,
    bookings,
    ROW_NUMBER() OVER (
      PARTITION BY tenant_id
      ORDER BY bookings DESC, room ASC
    ) AS rn,
    SUM(bookings) OVER (PARTITION BY tenant_id) AS tenant_total
  FROM room_cnt
)
SELECT
  r.tenant_id,
  r.rn                                            AS "rank",
  r.room,
  rm.capacity,
  r.bookings,
  ROUND(r.bookings * 100.0 / r.tenant_total, 1)   AS pct_of_tenant
FROM ranked AS r
LEFT JOIN rooms AS rm
  ON rm.tenant_id = r.tenant_id
 AND rm.room      = r.room
WHERE r.rn <= 2
ORDER BY r.tenant_id, r.rn;

```sql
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
```

- **11 月範圍**：schema 說 `created_ts` 是台北時間字串，格式 `YYYY-MM-DD HH:MM:SS`，所以不做時區轉換，直接用字串比較 `>= '2026-11-01 00:00:00' AND < '2026-12-01 00:00:00'`。這樣 11/30 整天都算到。
- **狀態不篩選**：按定義，`confirmed`、`cancelled`、`released` 都算。分子（單間會議室的預約數）和分母（租戶 11 月全部預約數）都包含這三種，口徑一致。
- **排名範圍**：只在 11 月有預約的會議室之間排名。0 筆的房間不會出現；11 月只有 1 間房有預約的租戶只會有 rank 1 一列；11 月沒有預約的租戶不會出現。
- **同數比房名**：用 `ROW_NUMBER` 搭配 `ORDER BY bookings DESC, room ASC`，房名用 SQLite 預設的 BINARY 排序（照位元組比較，大小寫有差）。因此每家租戶最多 2 列，第 2 名同數時不會多出第 3 列。
- **容量對應**：用 `(tenant_id, room)` 和 `rooms` 表對應，避免不同租戶的同名房間對錯，例如多家都有「Tokyo」。用 LEFT JOIN 是為了萬一某間房在 `rooms` 表裡找不到時，那一列仍會留著，只是 `capacity` 為 NULL。
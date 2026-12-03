```sql
WITH seg AS (
  SELECT
    b.booking_id,
    b.user_id,
    b.start_ts,
    b.status,
    b.cancelled_ts,
    CASE WHEN EXISTS (
           SELECT 1
           FROM tenants t, json_each(t.offices) o
           WHERE t.tenant_id = b.tenant_id
             AND o.key >= 1               -- 第 0 個是台灣辦公室，其餘才是海外據點
             AND o.value = b.room
         ) THEN '同名' ELSE '其他' END AS segment
  FROM bookings b
),
flagged AS (
  SELECT
    s.segment,
    CASE WHEN s.status = 'cancelled'
          AND s.cancelled_ts IS NOT NULL
          AND EXISTS (
            SELECT 1
            FROM bookings b2
            WHERE b2.user_id = s.user_id
              AND b2.booking_id <> s.booking_id
              AND date(b2.start_ts) = date(s.start_ts)
              AND unixepoch(b2.created_ts) - unixepoch(s.cancelled_ts) BETWEEN 0 AND 600
          )
         THEN 1 ELSE 0 END AS is_rebooked
  FROM seg s
),
labels(segment, ord) AS (
  VALUES ('同名', 1), ('其他', 2)
)
SELECT
  l.segment,
  COUNT(f.segment)                         AS bookings,
  COALESCE(SUM(f.is_rebooked), 0)          AS rebooked,
  ROUND(100.0 * COALESCE(SUM(f.is_rebooked), 0) / NULLIF(COUNT(f.segment), 0), 2) AS rebook_pct
FROM labels l
LEFT JOIN flagged f ON f.segment = l.segment
GROUP BY l.segment, l.ord
ORDER BY l.ord;
```

- **海外據點的判斷**：`tenants.offices` 這個 JSON 陣列裡，第一個元素（索引 0）是台灣辦公室，索引 1 以後才算海外據點。所以叫 `Taipei` 的會議室不會被算成「同名」。房名和城市名要完全一樣（大小寫也要一致）才算同名。
- **重訂的時間窗**：用另一筆預約的 `created_ts` 減掉原預約的 `cancelled_ts`，差值在 0 到 600 秒之間（含兩端）就算。秒數用 `unixepoch()` 算；兩個時間都是台北時間、不帶時區，所以相減結果不受時區影響。
- **重訂的對象**：另一筆預約可以是任何狀態（已確認、已取消或被釋放都算），也不限定要訂同一間房，只要使用者相同、開始日期（`date(start_ts)`）相同即可。
- **一筆只算一次**：用 `EXISTS` 判斷，所以就算同一筆取消之後跟著好幾筆新預約，也只記成 1 筆 rebooked。分群看的是「被取消的那一筆」的房名。
- **沒有取消時間的資料**：狀態是 `cancelled` 但 `cancelled_ts` 是 NULL 的預約，算進分母，但不可能被算成重訂。兩個分群一定都會輸出，就算某群是 0 筆也一樣，這時 `rebook_pct` 會是 NULL。
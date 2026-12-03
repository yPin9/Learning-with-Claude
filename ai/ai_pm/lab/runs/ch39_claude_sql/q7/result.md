```sql
WITH s AS (
  SELECT
    event_id,
    name,
    ts,
    json_extract(props, '$.session_id') AS sid,
    json_extract(props, '$.device')     AS device
  FROM events
  WHERE name IN ('booking_page_viewed', 'booking_created')
    AND json_extract(props, '$.session_id') IS NOT NULL
    AND ts >= '2026-09-01 00:00:00'
    AND ts <  '2026-12-01 00:00:00'
),
first_view AS (
  SELECT sid, ts, device
  FROM (
    SELECT sid, ts, device,
           ROW_NUMBER() OVER (PARTITION BY sid ORDER BY ts, event_id) AS rn
    FROM s
    WHERE name = 'booking_page_viewed'
  )
  WHERE rn = 1
),
first_created AS (
  SELECT sid, MIN(ts) AS ts
  FROM s
  WHERE name = 'booking_created'
  GROUP BY sid
),
dur AS (
  SELECT v.device,
         unixepoch(c.ts) - unixepoch(v.ts) AS secs
  FROM first_view v
  JOIN first_created c USING (sid)
),
d2 AS (
  SELECT device, secs FROM dur
  UNION ALL
  SELECT 'all', secs FROM dur
),
ranked AS (
  SELECT device, secs,
         ROW_NUMBER() OVER (PARTITION BY device ORDER BY secs) AS rn,
         COUNT(*)     OVER (PARTITION BY device)               AS n
  FROM d2
)
SELECT
  device,
  MAX(n)               AS sessions,
  ROUND(AVG(secs), 1)  AS median_seconds
FROM ranked
WHERE rn IN ((n + 1) / 2, (n + 2) / 2)
GROUP BY device
ORDER BY CASE device WHEN 'all' THEN 0 WHEN 'mobile' THEN 1 WHEN 'web' THEN 2 ELSE 3 END;
```

假設：
- `events` 表裡應該只有基準期的資料。我還是多加了 2026-09-01 到 2026-11-30 的時間條件，只是保險，不影響結果。
- 我假設 `session_id` 在整張表裡不會重複，所以只用它分組，沒有再加上 user 或 tenant。沒有 `session_id` 的事件不算。
- 一個 session 如果有好幾筆 `booking_page_viewed`，裝置取第一筆的 `props.device`；同一秒有兩筆時，取 `event_id` 比較小的那筆。
- 耗時照定義直接相減，沒有排除負數。如果某個 session 的第一筆 `booking_created` 比第一次進預約頁還早，它會照負值算進中位數。`ts` 是不帶時區的台北時間字串，所以用 `unixepoch()` 相減得到秒數，時區不影響結果。
- 中位數的作法：同一個裝置的筆數記為 n，取排序後第 (n+1)/2 和第 (n+2)/2 筆（整數除法）再平均。n 是奇數時兩個位置相同，就是正中間那筆；n 是偶數時是中間兩筆的平均。

我沒有在資料庫上執行過這支查詢，因為我只看得到 `schema.md`。目錄裡也找不到 `events.md`，所以 `props.device` 和 `session_id` 這兩個欄位名稱只是照題目和 schema 的寫法，沒辦法對照事件規格確認。
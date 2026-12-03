```sql
WITH b AS (
  SELECT
    status,
    CAST(julianday(date(start_ts)) - julianday(date(created_ts)) AS INTEGER) AS lead_days
  FROM bookings
),
bucketed AS (
  SELECT
    CASE
      WHEN lead_days = 0 THEN '0 當天'
      WHEN lead_days BETWEEN 1 AND 6 THEN '1-6 天'
      WHEN lead_days >= 7 THEN '7+ 天'
      ELSE '異常（負值或NULL）'
    END AS lead_bucket,
    status
  FROM b
)
SELECT
  lead_bucket,
  SUM(status <> 'cancelled')  AS not_cancelled,
  SUM(status = 'released')    AS released,
  ROUND(100.0 * SUM(status = 'released')
        / NULLIF(SUM(status <> 'cancelled'), 0), 1) AS ghost_pct
FROM bucketed
GROUP BY lead_bucket
ORDER BY lead_bucket;
```

**假設：**
- 用 `status` 判斷：`status = 'cancelled'` 算取消；`status = 'released'` 算幽靈預約（沒報到、開始後被系統釋放）。分母「沒有被取消」＝`confirmed` 加 `released`。我沒拿 `cancelled_ts` 或 `checked_in` 來交叉核對。
- 提前天數用 `date()` 只取兩個時間的日期再相減。兩個欄位都是台北時間字串，所以不做時區換算。
- 會議在建立之前開始（提前天數是負的），或時間欄位是 NULL 的列，理論上不該出現。我沒有直接丟掉這些列，而是歸到一個「異常」組。如果結果多出這一列，代表資料有問題，要先查清楚。
- 依 schema.md 的說明，`bookings` 只有基準期的資料，所以沒再加日期條件。
- 照你說的用字串排序：「0 當天」、「1-6 天」、「7+ 天」剛好是正確順序。如果出現異常組，它會排在最後。
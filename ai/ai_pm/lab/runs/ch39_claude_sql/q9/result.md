```sql
WITH RECURSIVE days(day) AS (
  SELECT '2026-11-01'
  UNION ALL
  SELECT date(day, '+1 day') FROM days WHERE day < '2026-11-07'
),
active AS (
  SELECT DISTINCT user_id, substr(ts, 1, 10) AS act_day
  FROM events
  WHERE name = 'booking_page_viewed'
    AND user_id IS NOT NULL
    AND ts >= '2026-10-26 00:00:00'
    AND ts <  '2026-11-08 00:00:00'
)
SELECT
  d.day,
  COUNT(DISTINCT a.user_id) AS l7_users
FROM days AS d
LEFT JOIN active AS a
  ON a.act_day BETWEEN date(d.day, '-6 days') AND d.day
GROUP BY d.day
ORDER BY d.day;
```

- 依 schema.md，`ts` 已經是台北時間、格式為 `YYYY-MM-DD HH:MM:SS`。所以日曆日直接取 `ts` 的前 10 碼，不做時區轉換。
- 使用者以 `user_id` 判別，不看 `tenant_id`。`user_id` 為 NULL 的列不算。
- 事件名稱預設資料裡就寫成 `booking_page_viewed`，全小寫、沒有前後空白。我看不到 events.md，沒辦法確認 EVT 編號和名稱怎麼對應。
- 日期序列用遞迴 CTE 產生，再用 LEFT JOIN 接活躍資料，所以沒有人活躍的那天也會出現，`COUNT` 的結果是 0。
- 只查 `events` 表（基準期），不含 `pilot_events`。11 月第一週也落在基準期裡。
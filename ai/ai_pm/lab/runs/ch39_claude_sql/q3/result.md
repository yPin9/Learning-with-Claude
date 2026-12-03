```sql
WITH cohort AS (
    SELECT user_id, date(signup_date) AS signup_day
    FROM users
    WHERE date(signup_date) BETWEEN '2026-10-01' AND '2026-10-31'
),
retained AS (
    SELECT c.user_id
    FROM cohort AS c
    WHERE EXISTS (
        SELECT 1
        FROM events AS e
        WHERE e.user_id = c.user_id
          AND e.name = 'booking_page_viewed'
          AND julianday(date(e.ts)) - julianday(c.signup_day) BETWEEN 7 AND 13
    )
)
SELECT
    (SELECT COUNT(*) FROM cohort)   AS cohort_users,
    (SELECT COUNT(*) FROM retained) AS retained_users,
    ROUND(
        100.0 * (SELECT COUNT(*) FROM retained)
              / NULLIF((SELECT COUNT(*) FROM cohort), 0),
        1
    ) AS retention_pct;
```

- **天數用日期算，以台北時間為準**：`ts` 和 `signup_date` 都是台北時間，我先用 `date(ts)` 取日期，再和註冊日相減。所以第 7 天和第 13 天整天都算進去。使用者的 `office_tz` 沒有拿來換算，海外員工也一樣用台北時間的日期。
- **事件名稱**：假設 `events.name` 裡的值就是 `'booking_page_viewed'`。我沒有讀 events.md，所以這點沒核對過。如果實際名稱不同，要改 `WHERE` 那一行。
- **只查 `events`，不查 `pilot_events` 或 `metric_events`**：10 月最晚註冊的人，第 13 天是 11/13，還在基準期（到 11/30）裡面，所以只用 `events` 就夠了，也不會混到模擬的試點資料。
- **分母包含沒有任何事件的人**：分母直接從 `users` 篩出來。我用 `EXISTS` 判斷有沒有回來，所以一個人在那一週看了很多次也只算一次，不會被重複計算。
- **怎麼處理型別和捨入**：`date(signup_date)` 是預防欄位裡萬一帶了時間。算比例時乘 `100.0`，避免整數相除。`NULLIF` 是預防分母為 0。SQLite 的 `ROUND` 遇到 .x5 會遠離 0 進位。
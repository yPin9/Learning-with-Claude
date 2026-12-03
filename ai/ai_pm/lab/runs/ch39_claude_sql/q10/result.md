```sql
WITH created AS (
  -- 每筆預約只取一次（防重複事件），取最早那筆 booking_created
  SELECT
    json_extract(e.props, '$.booking_id')                    AS booking_id,
    e.tenant_id,
    lower(trim(json_extract(e.props, '$.created_via')))      AS created_via,
    MIN(e.ts)                                                AS created_ts
  FROM pilot_events e
  WHERE e.name = 'booking_created'
  GROUP BY json_extract(e.props, '$.booking_id')
),
scoped AS (
  SELECT c.booking_id, c.created_via, pa.arm
  FROM created c
  JOIN pilot_assignments pa
    ON pa.tenant_id = c.tenant_id
  WHERE date(c.created_ts) BETWEEN pa.pilot_start AND pa.pilot_end
    AND c.created_via IN ('form', 'nl')
),
cancelled AS (
  SELECT DISTINCT json_extract(props, '$.booking_id') AS booking_id
  FROM pilot_events WHERE name = 'booking_cancelled'
),
checked_in AS (
  SELECT DISTINCT json_extract(props, '$.booking_id') AS booking_id
  FROM pilot_events WHERE name = 'checkin_recorded'
),
released AS (
  SELECT DISTINCT json_extract(props, '$.booking_id') AS booking_id
  FROM pilot_events WHERE name = 'no_show_released'
),
flags AS (
  SELECT
    s.arm,
    s.created_via,
    s.booking_id,
    CASE WHEN r.booking_id IS NOT NULL
          AND ci.booking_id IS NULL THEN 1 ELSE 0 END AS is_released
  FROM scoped s
  LEFT JOIN cancelled  c  ON c.booking_id  = s.booking_id
  LEFT JOIN checked_in ci ON ci.booking_id = s.booking_id
  LEFT JOIN released   r  ON r.booking_id  = s.booking_id
  WHERE c.booking_id IS NULL          -- 只留沒被取消的
)
SELECT
  arm,
  created_via,
  COUNT(*)                                        AS not_cancelled,
  SUM(is_released)                                AS released,
  ROUND(100.0 * SUM(is_released) / COUNT(*), 1)   AS ghost_pct
FROM flags
GROUP BY arm, created_via
ORDER BY arm, created_via;
```

- 範圍看的是預約「建立」的時間：`booking_created` 的日期落在該租戶的 `pilot_start`～`pilot_end` 之間（含頭尾）就算。會議本身排在哪天不管。租戶以 `pilot_assignments` 裡有的 20 家為準。
- 用 `booking_id` 去重。如果同一筆預約有好幾個 `booking_created` 事件，取最早那筆的時間和 `created_via`。`created_via` 先做 trim 和轉小寫，只留下 `form` 和 `nl`。
- 只要有任何一個 `booking_cancelled` 事件，就算取消，不管它發生在釋放之前還是之後。分母 `not_cancelled` 會排除這些預約。
- released 的條件是「有 `no_show_released`，而且沒有 `checkin_recorded`」。後面這個條件是防止資料有矛盾，正常情況下兩種事件不會同時出現。
- control 組只有表單，所以預期只有 `control / form` 一列。如果 control 組出現 `nl`，代表資料有問題，查詢不會把它濾掉，會照樣列出來。
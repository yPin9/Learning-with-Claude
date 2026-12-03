```sql
WITH base AS (
  SELECT
    u.office_tz,
    datetime(b.start_ts, '-8 hours')                    AS utc_ts,   -- 台北時間 → UTC
    strftime('%Y', datetime(b.start_ts, '-8 hours'))    AS yr
  FROM bookings b
  JOIN users u ON u.user_id = b.user_id
  WHERE u.office_tz <> 'Asia/Taipei'
),
with_offset AS (
  SELECT
    office_tz,
    utc_ts,
    CASE office_tz
      WHEN 'Asia/Tokyo' THEN 9
      WHEN 'Asia/Seoul' THEN 9
      -- 英國：3 月最後一個週日 01:00 UTC 起到 10 月最後一個週日 01:00 UTC 止為 BST(+1)
      WHEN 'Europe/London' THEN
        CASE WHEN utc_ts >= date(yr || '-03-25', 'weekday 0') || ' 01:00:00'
              AND utc_ts <  date(yr || '-10-25', 'weekday 0') || ' 01:00:00'
             THEN 1 ELSE 0 END
      -- 美東：3 月第二個週日 07:00 UTC 起到 11 月第一個週日 06:00 UTC 止為 EDT(-4)
      WHEN 'America/New_York' THEN
        CASE WHEN utc_ts >= date(yr || '-03-08', 'weekday 0') || ' 07:00:00'
              AND utc_ts <  date(yr || '-11-01', 'weekday 0') || ' 06:00:00'
             THEN -4 ELSE -5 END
    END AS utc_offset_h
  FROM base
),
local AS (
  SELECT
    office_tz,
    CASE WHEN utc_offset_h IS NOT NULL
         THEN time(datetime(utc_ts, printf('%+d hours', utc_offset_h)))
    END AS local_time
  FROM with_offset
)
SELECT
  office_tz,
  COUNT(*) AS bookings,
  CASE WHEN COUNT(local_time) = COUNT(*)
       THEN SUM(local_time < '09:00:00' OR local_time >= '18:00:00')
  END AS off_hours,
  CASE WHEN COUNT(local_time) = COUNT(*)
       THEN ROUND(100.0 * SUM(local_time < '09:00:00' OR local_time >= '18:00:00') / COUNT(*), 1)
  END AS off_hours_pct
FROM local
GROUP BY office_tz
ORDER BY office_tz;
```

- **我假設的海外時區：** 我看不到資料庫，所以照 schema.md 列出的海外據點，假設 office_tz 只有 `Asia/Tokyo`、`Asia/Seoul`、`Europe/London`、`America/New_York` 這四種。如果出現別的時區，該列的 `off_hours` 和 `off_hours_pct` 會是 NULL，提醒要補上那個時區的規則，不會悄悄算錯。建議先跑 `SELECT DISTINCT office_tz FROM users` 確認。
- **夏令時間規則：** SQLite 沒有時區資料庫，所以我把規則直接寫在查詢裡，並依年份算出切換日。英國在 3 月最後一個週日到 10 月最後一個週日的 01:00 UTC 之間是 UTC+1，其餘是 UTC+0。美東在 3 月第二個週日 07:00 UTC 到 11 月第一個週日 06:00 UTC 之間是 UTC−4，其餘是 UTC−5。東京、首爾全年都是 UTC+9。基準期內會碰到兩次切換：2026-10-25（英國）和 2026-11-01（美東）。
- **判斷依據：** 用「先換成 UTC，再看當下的偏移」來判斷。所以切換當天也是看會議開始那一刻的實際偏移，不是整天用同一個值。
- **資料範圍：** 按題目要求，所有狀態（confirmed、cancelled、released）都算進去，不篩 status。也不看 `has_remote_tz`，海外與否只看預約人自己的 `office_tz`。
- **office_tz 為 NULL：** 這種使用者不算海外使用者，`<> 'Asia/Taipei'` 這個條件會把他們排除掉。
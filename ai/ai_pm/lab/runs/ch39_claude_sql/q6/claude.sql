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

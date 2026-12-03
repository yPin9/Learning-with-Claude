-- 作者寫的反例（示意）：不是 Claude 的輸出。用來證明 data/sql_samples/q6.csv 這 10 列抓得到常見錯誤。
-- 錯：偏移量寫死成 12 月的值（倫敦 UTC+0、紐約 UTC−5），忽略 10-25、11-01 之前還在夏令時間。
WITH l AS (
  SELECT u.office_tz,
         CAST(strftime('%H', datetime(b.start_ts, CASE u.office_tz WHEN 'Asia/Tokyo' THEN '+1 hours' WHEN 'Asia/Seoul' THEN '+1 hours'
              WHEN 'Europe/London' THEN '-8 hours' WHEN 'America/New_York' THEN '-13 hours' END)) AS INTEGER) AS h
  FROM bookings AS b JOIN users AS u ON u.user_id = b.user_id WHERE u.office_tz <> 'Asia/Taipei'
)
SELECT office_tz, COUNT(*) AS bookings, SUM(NOT (h >= 9 AND h < 18)) AS off_hours,
       ROUND(100.0 * SUM(NOT (h >= 9 AND h < 18)) / COUNT(*), 1) AS off_hours_pct
FROM l GROUP BY office_tz ORDER BY office_tz;

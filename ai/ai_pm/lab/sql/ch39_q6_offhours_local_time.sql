-- Ch 39 Q6：海外使用者訂的會議，換成預約人當地時間後落在非上班時間的比例（參考答案；PM 定稿）
-- 海外使用者＝ users.office_tz 不是 'Asia/Taipei'。bookings 的 start_ts 是台北時間（UTC+8，台灣沒有夏令時間）。
-- 上班時間＝當地 09:00（含）到 18:00（不含）之間開始；其他都算非上班時間。含取消與被釋放的預約。
-- SQLite 沒有時區資料庫，偏移量只能寫死；2026 年基準期內有兩次切換（以台北時間表示）：
--   Europe/London   ：BST（UTC+1）在 2026-10-25 01:00 UTC 結束 = 台北 2026-10-25 09:00；之後 GMT（UTC+0）
--   America/New_York：EDT（UTC−4）在 2026-11-01 06:00 UTC 結束 = 台北 2026-11-01 14:00；之後 EST（UTC−5）
--   Asia/Tokyo、Asia/Seoul：UTC+9，沒有夏令時間
-- 寫死的切換時刻由 scripts/sql_practice.py tzcheck 用 Python zoneinfo 獨立核對。
WITH b AS (
  SELECT u.office_tz, b.start_ts,
         CASE u.office_tz
           WHEN 'Asia/Tokyo' THEN 1
           WHEN 'Asia/Seoul' THEN 1
           WHEN 'Europe/London' THEN CASE WHEN b.start_ts < '2026-10-25 09:00:00' THEN -7 ELSE -8 END
           WHEN 'America/New_York' THEN CASE WHEN b.start_ts < '2026-11-01 14:00:00' THEN -12 ELSE -13 END
         END AS diff_hours
  FROM bookings AS b JOIN users AS u ON u.user_id = b.user_id
  WHERE u.office_tz <> 'Asia/Taipei'
),
l AS (
  SELECT office_tz, CAST(strftime('%H', datetime(start_ts, diff_hours || ' hours')) AS INTEGER) AS local_hour FROM b
)
SELECT office_tz, COUNT(*) AS bookings,
       SUM(NOT (local_hour >= 9 AND local_hour < 18)) AS off_hours,
       ROUND(100.0 * SUM(NOT (local_hour >= 9 AND local_hour < 18)) / COUNT(*), 1) AS off_hours_pct
FROM l
GROUP BY office_tz
ORDER BY office_tz;

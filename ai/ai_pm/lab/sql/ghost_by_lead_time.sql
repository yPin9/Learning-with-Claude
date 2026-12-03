-- 幽靈預約率依「提前幾天訂」分組（基準期；Ch 12 洞察、Ch 14 排序）
-- 提前天數＝會議日期 − 建立預約的日期。分母是沒有取消的預約，分子是其中沒報到的（定義同 MET-10）。
SELECT CASE
         WHEN julianday(date(start_ts)) - julianday(date(created_ts)) = 0 THEN '0 當天'
         WHEN julianday(date(start_ts)) - julianday(date(created_ts)) = 1 THEN '1 前一天'
         WHEN julianday(date(start_ts)) - julianday(date(created_ts)) <= 6 THEN '2 提前 2–6 天'
         ELSE '3 提前 7 天以上'
       END AS lead_time,
       COUNT(*) AS live_bookings,
       SUM(checked_in = 0) AS ghosts,
       ROUND(100.0 * SUM(checked_in = 0) / COUNT(*), 1) AS ghost_pct
FROM bookings
WHERE cancelled_ts IS NULL
GROUP BY lead_time
ORDER BY lead_time;

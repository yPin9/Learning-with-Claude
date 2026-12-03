-- 作者寫的反例（示意）：不是 Claude 的輸出。用來證明 data/sql_samples/q2.csv 這 10 列抓得到常見錯誤。
-- 錯 1：提前天數用時間差（julianday(start_ts) − julianday(created_ts)）取整數，不是日期差 —— 晚上訂隔天早上的會算成 0 天。
-- 錯 2：分母用全部預約（含取消）。
WITH b AS (SELECT status, CAST(julianday(start_ts) - julianday(created_ts) AS INTEGER) AS lead_days FROM bookings)
SELECT CASE WHEN lead_days = 0 THEN '0 當天' WHEN lead_days <= 6 THEN '1-6 天' ELSE '7+ 天' END AS lead_bucket,
       COUNT(*) AS not_cancelled, SUM(status = 'released') AS released,
       ROUND(100.0 * SUM(status = 'released') / COUNT(*), 1) AS ghost_pct
FROM b GROUP BY lead_bucket ORDER BY lead_bucket;

-- Ch 39 Q2：幽靈預約率依提前天數（基準期，bookings 表；參考答案；PM 定稿）
-- 提前天數＝ start_ts 的日期 − created_ts 的日期（只看日期，不看時刻）：晚上 21:00 訂隔天 08:30 的會是 1 天，不是 0.48 天。
-- 幽靈預約率＝ status = 'released' 的預約 ÷ 沒有被取消（status <> 'cancelled'）的預約（同 MET-10 的定義）。
WITH b AS (
  SELECT status,
         CAST(julianday(date(start_ts)) - julianday(date(created_ts)) AS INTEGER) AS lead_days
  FROM bookings
)
SELECT CASE WHEN lead_days = 0 THEN '0 當天' WHEN lead_days <= 6 THEN '1-6 天' ELSE '7+ 天' END AS lead_bucket,
       SUM(status <> 'cancelled') AS not_cancelled,
       SUM(status = 'released') AS released,
       ROUND(100.0 * SUM(status = 'released') / SUM(status <> 'cancelled'), 1) AS ghost_pct
FROM b
GROUP BY lead_bucket
ORDER BY lead_bucket;

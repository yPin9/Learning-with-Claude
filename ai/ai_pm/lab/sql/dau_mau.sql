-- DAU、MAU 與黏著度（基準期；Ch 38、Ch 39）
-- 活躍的定義：當天（或當月）至少開過一次預約頁（booking_page_viewed）。換一個定義，數字就會變。
-- avg_dau_all_days：當月每一天都算進平均（沒人用的週末是 0，靠日曆補上，不是只平均「有資料的日子」）
-- avg_dau_weekdays：只平均週一到週五。B2B 產品週末幾乎沒人用，兩種算法的黏著度差很多。
WITH RECURSIVE cal(day) AS (
  SELECT '2026-09-01'
  UNION ALL
  SELECT date(day, '+1 day') FROM cal WHERE day < '2026-11-30'
),
daily AS (
  SELECT date(ts) AS day, COUNT(DISTINCT user_id) AS dau
  FROM events WHERE name = 'booking_page_viewed' GROUP BY date(ts)
),
d AS (
  SELECT cal.day, strftime('%Y-%m', cal.day) AS month,
         strftime('%w', cal.day) NOT IN ('0', '6') AS weekday,
         COALESCE(daily.dau, 0) AS dau
  FROM cal LEFT JOIN daily ON daily.day = cal.day
),
monthly AS (
  SELECT strftime('%Y-%m', ts) AS month, COUNT(DISTINCT user_id) AS mau
  FROM events WHERE name = 'booking_page_viewed' GROUP BY month
)
SELECT m.month, m.mau,
       ROUND(AVG(d.dau), 1) AS avg_dau_all_days,
       ROUND(AVG(CASE WHEN d.weekday THEN d.dau END), 1) AS avg_dau_weekdays,
       ROUND(AVG(d.dau) / m.mau, 3) AS dau_mau_all_days,
       ROUND(AVG(CASE WHEN d.weekday THEN d.dau END) / m.mau, 3) AS dau_mau_weekdays,
       (SELECT COUNT(*) FROM users u WHERE u.signup_date <= date(m.month || '-01', '+1 month', '-1 day')) AS registered_users
FROM monthly AS m JOIN d ON d.month = m.month
GROUP BY m.month
ORDER BY m.month;

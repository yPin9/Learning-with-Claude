-- 作者寫的反例（示意）：不是 Claude 的輸出。用來證明 data/sql_samples/q3.csv 這 10 列抓得到常見錯誤。
-- 錯：拿帶時刻的 ts 字串和日期字串比 —— 第 13 天下午的 '2026-11-05 17:20:00' 大於 '2026-11-05'，被漏掉。
WITH cohort AS (SELECT user_id, signup_date FROM users WHERE signup_date BETWEEN '2026-10-01' AND '2026-10-31'),
retained AS (
  SELECT DISTINCT c.user_id FROM cohort AS c JOIN events AS e ON e.user_id = c.user_id
  WHERE e.name = 'booking_page_viewed' AND e.ts BETWEEN date(c.signup_date, '+7 days') AND date(c.signup_date, '+13 days')
)
SELECT (SELECT COUNT(*) FROM cohort) AS cohort_users, (SELECT COUNT(*) FROM retained) AS retained_users,
       ROUND(100.0 * (SELECT COUNT(*) FROM retained) / (SELECT COUNT(*) FROM cohort), 1) AS retention_pct;

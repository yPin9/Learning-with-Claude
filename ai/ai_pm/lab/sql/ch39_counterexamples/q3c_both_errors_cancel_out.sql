-- 作者寫的反例（示意）：不是 Claude 的輸出。兩個錯同時犯，在 data/sql_samples/q3.csv 上剛好互相抵消（少一人、多一人），
-- 小樣本答案和手算一樣是 2/5；全量就不一樣了。這是小樣本的極限：一支 SQL 在樣本上對，不代表它對。
-- 拆開來的 q3a、q3b 各自都會在小樣本上被抓到。
-- 錯 1：拿帶時刻的 ts 字串和日期字串比 —— 第 13 天下午的 '2026-11-05 17:20:00' 大於 '2026-11-05'，被漏掉。
-- 錯 2：任何事件都算回來 —— 第 7 天的報到（checkin_recorded）不是使用者打開預約頁。
WITH cohort AS (SELECT user_id, signup_date FROM users WHERE signup_date BETWEEN '2026-10-01' AND '2026-10-31'),
retained AS (
  SELECT DISTINCT c.user_id FROM cohort AS c JOIN events AS e ON e.user_id = c.user_id
  WHERE e.ts BETWEEN date(c.signup_date, '+7 days') AND date(c.signup_date, '+13 days')
)
SELECT (SELECT COUNT(*) FROM cohort) AS cohort_users, (SELECT COUNT(*) FROM retained) AS retained_users,
       ROUND(100.0 * (SELECT COUNT(*) FROM retained) / (SELECT COUNT(*) FROM cohort), 1) AS retention_pct;

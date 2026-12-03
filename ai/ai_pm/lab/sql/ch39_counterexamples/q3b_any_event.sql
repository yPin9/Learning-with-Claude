-- 作者寫的反例（示意）：不是 Claude 的輸出。用來證明 data/sql_samples/q3.csv 這 10 列抓得到常見錯誤。
-- 錯：任何事件都算回來 —— 第 7 天的報到（checkin_recorded）不是使用者打開預約頁。
WITH cohort AS (SELECT user_id, signup_date FROM users WHERE signup_date BETWEEN '2026-10-01' AND '2026-10-31'),
retained AS (
  SELECT DISTINCT c.user_id FROM cohort AS c JOIN events AS e ON e.user_id = c.user_id
  WHERE julianday(date(e.ts)) - julianday(c.signup_date) BETWEEN 7 AND 13
)
SELECT (SELECT COUNT(*) FROM cohort) AS cohort_users, (SELECT COUNT(*) FROM retained) AS retained_users,
       ROUND(100.0 * (SELECT COUNT(*) FROM retained) / (SELECT COUNT(*) FROM cohort), 1) AS retention_pct;

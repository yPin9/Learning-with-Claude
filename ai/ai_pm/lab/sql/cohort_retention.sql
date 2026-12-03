-- 註冊週同期群的週留存（基準期；Ch 38、Ch 39）
-- 同期群：2026-09-01～11-30 註冊的使用者，依註冊日所在的週（週一開始）分組。
-- 第 k 週留存：註冊後第 7k 到 7k+6 天內至少開過一次預約頁（booking_page_viewed）的人 ÷ 同期群人數。
-- 資料只到 2026-11-30：整個同期群的第 k 週還沒走完，就輸出 NULL（觀察不到），不是 0。
-- 第一個同期群只有 9/1 之後註冊的人（9/1 是星期二），最後一個同期群只有 11/30 一天。
WITH cohort AS (
  SELECT user_id, signup_date, date(signup_date, '-6 days', 'weekday 1') AS cohort_week
  FROM users
  WHERE signup_date BETWEEN '2026-09-01' AND '2026-11-30'
),
active AS (
  SELECT DISTINCT user_id, date(ts) AS day FROM events WHERE name = 'booking_page_viewed'
),
hits AS (
  SELECT c.cohort_week, c.user_id,
         CAST((julianday(a.day) - julianday(c.signup_date)) / 7 AS INTEGER) AS wk
  FROM cohort AS c
  JOIN active AS a ON a.user_id = c.user_id AND a.day >= c.signup_date
),
sizes AS (
  SELECT cohort_week, COUNT(*) AS cohort_size, MAX(signup_date) AS last_signup
  FROM cohort GROUP BY cohort_week
)
SELECT s.cohort_week, s.cohort_size,
       CASE WHEN date(s.last_signup, '+6 days') <= '2026-11-30'
            THEN ROUND(100.0 * (SELECT COUNT(DISTINCT user_id) FROM hits h WHERE h.cohort_week = s.cohort_week AND h.wk = 0) / s.cohort_size, 1) END AS w0,
       CASE WHEN date(s.last_signup, '+13 days') <= '2026-11-30'
            THEN ROUND(100.0 * (SELECT COUNT(DISTINCT user_id) FROM hits h WHERE h.cohort_week = s.cohort_week AND h.wk = 1) / s.cohort_size, 1) END AS w1,
       CASE WHEN date(s.last_signup, '+20 days') <= '2026-11-30'
            THEN ROUND(100.0 * (SELECT COUNT(DISTINCT user_id) FROM hits h WHERE h.cohort_week = s.cohort_week AND h.wk = 2) / s.cohort_size, 1) END AS w2,
       CASE WHEN date(s.last_signup, '+34 days') <= '2026-11-30'
            THEN ROUND(100.0 * (SELECT COUNT(DISTINCT user_id) FROM hits h WHERE h.cohort_week = s.cohort_week AND h.wk = 4) / s.cohort_size, 1) END AS w4,
       CASE WHEN date(s.last_signup, '+62 days') <= '2026-11-30'
            THEN ROUND(100.0 * (SELECT COUNT(DISTINCT user_id) FROM hits h WHERE h.cohort_week = s.cohort_week AND h.wk = 8) / s.cohort_size, 1) END AS w8
FROM sizes AS s
ORDER BY s.cohort_week;

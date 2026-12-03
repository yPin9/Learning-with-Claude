-- Ch 39 Q3：2026-10 註冊者的第 2 週留存（參考答案；PM 定稿）
-- 同期群：signup_date 在 2026-10-01～2026-10-31 的使用者（不管他有沒有任何事件）。
-- 留存：註冊後第 7～13 天（以日期算，註冊當天是第 0 天）至少有一筆 booking_page_viewed。
-- 事件的 ts 帶時刻：先取 date(ts) 再和 signup_date 相減，不能直接拿 ts 字串和日期字串比大小
-- （'2026-11-05 17:20:00' > '2026-11-05'，第 13 天下午的進頁會被漏掉）。
WITH cohort AS (
  SELECT user_id, signup_date FROM users WHERE signup_date BETWEEN '2026-10-01' AND '2026-10-31'
),
retained AS (
  SELECT DISTINCT c.user_id
  FROM cohort AS c
  JOIN events AS e ON e.user_id = c.user_id AND e.name = 'booking_page_viewed'
  WHERE julianday(date(e.ts)) - julianday(c.signup_date) BETWEEN 7 AND 13
)
SELECT (SELECT COUNT(*) FROM cohort) AS cohort_users,
       (SELECT COUNT(*) FROM retained) AS retained_users,
       ROUND(100.0 * (SELECT COUNT(*) FROM retained) / (SELECT COUNT(*) FROM cohort), 1) AS retention_pct;

-- Ch 39 Q9：2026-11-01～11-07 每一天的「過去 7 天活躍使用者數」（L7；參考答案；PM 定稿）
-- 活躍＝至少一筆 booking_page_viewed（報到、釋放這類系統事件不算）。視窗＝ [d − 6 天, d]，以日期算，共 7 個日曆日；
-- 11-01 的視窗會回看到 10-26。同一個人在視窗內進頁幾次都只算一人。
-- 為什麼不用 window function：SQLite 的 COUNT(DISTINCT …) 不能當 window function 用
--   （COUNT(DISTINCT user_id) OVER (…) 會報錯），而且 ROWS 6 PRECEDING 數的是「列」不是「日曆日」，
--   沒有資料的日子會讓視窗往回多吃幾天。所以先列日曆，再對每一天用日期區間 JOIN。
WITH RECURSIVE cal(day) AS (
  SELECT '2026-11-01'
  UNION ALL
  SELECT date(day, '+1 day') FROM cal WHERE day < '2026-11-07'
),
active AS (
  SELECT DISTINCT user_id, date(ts) AS day FROM events WHERE name = 'booking_page_viewed'
)
SELECT c.day, COUNT(DISTINCT a.user_id) AS l7_users
FROM cal AS c
LEFT JOIN active AS a ON a.day BETWEEN date(c.day, '-6 days') AND c.day
GROUP BY c.day
ORDER BY c.day;

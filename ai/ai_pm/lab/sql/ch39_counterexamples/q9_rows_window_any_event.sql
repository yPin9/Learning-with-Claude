-- 作者寫的反例（示意）：不是 Claude 的輸出。用來證明 data/sql_samples/q9.csv 這 10 列抓得到常見錯誤。
-- 錯 1：任何事件都算活躍 —— 只有報到事件的 U01657 被算進來。
-- 錯 2：先算每天的活躍人數，再用 SUM(...) OVER (ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) 加總 ——
--       同一人在 7 天內出現好幾天會被重複計算；而且 ROWS 數的是「有資料的列」，週末沒資料時視窗會往回多吃幾天。
--       （直接寫 COUNT(DISTINCT user_id) OVER (...) 在 SQLite 會報錯：DISTINCT is not supported for window functions。）
WITH daily AS (SELECT date(ts) AS day, COUNT(DISTINCT user_id) AS dau FROM events GROUP BY date(ts)),
w AS (SELECT day, SUM(dau) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) AS l7_users FROM daily)
SELECT day, l7_users FROM w WHERE day BETWEEN '2026-11-01' AND '2026-11-07' ORDER BY day;

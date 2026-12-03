-- 資料品質：找重複送出的事件（Ch 19、Ch 39）
-- 重複的定義：同一位使用者、同一秒、同一個事件名、props 完全相同，卻有兩筆以上的列（event_id 不同）。
-- 依事件名 × 裝置 × App 版本彙總，看是哪一版開始重複。
WITH dup AS (
  SELECT user_id, ts, name, props, COUNT(*) AS copies
  FROM events
  GROUP BY user_id, ts, name, props
  HAVING COUNT(*) > 1
)
SELECT name,
       json_extract(props, '$.device') AS device,
       json_extract(props, '$.app_version') AS app_version,
       COUNT(*) AS duplicated_events,
       SUM(copies - 1) AS extra_rows,
       MIN(ts) AS first_seen,
       MAX(ts) AS last_seen
FROM dup
GROUP BY name, device, app_version
ORDER BY extra_rows DESC;

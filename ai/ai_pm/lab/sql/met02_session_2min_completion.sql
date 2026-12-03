-- MET-02 預約 2 分鐘完成率（以 session 計；北極星在產品層級的對照版，試點兩組比較用）
-- 分母：有 booking_page_viewed 的 session
-- 分子：其中第一次進頁後 120 秒內就有 booking_created 的 session（不分表單或一句話）
-- 基準期只有表單；試點期 treatment 有一句話、control 沒有，兩組都算得出來。value 是百分比。
WITH s AS (
  SELECT period, arm, json_extract(props, '$.session_id') AS session_id,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN ts END) AS viewed_ts,
         MIN(CASE WHEN name = 'booking_created' THEN ts END) AS created_ts
  FROM metric_events
  WHERE name IN ('booking_page_viewed', 'booking_created')
  GROUP BY period, arm, session_id
)
SELECT period, arm,
       SUM(created_ts IS NOT NULL AND unixepoch(created_ts) - unixepoch(viewed_ts) <= 120) AS numerator,
       COUNT(*) AS denominator,
       ROUND(100.0 * SUM(created_ts IS NOT NULL AND unixepoch(created_ts) - unixepoch(viewed_ts) <= 120) / COUNT(*), 1) AS value
FROM s
WHERE viewed_ts IS NOT NULL
GROUP BY period, arm
ORDER BY period, arm;

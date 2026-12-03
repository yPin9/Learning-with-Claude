-- MET-16 跨時區會議占比（診斷）
-- 分母：期間內建立的預約（booking_created）
-- 分子：其中 has_remote_tz = true（與會者有人在其他時區）的預約
-- value 是百分比。has_remote_tz 由邀請名單的時區推得，外部來賓沒有時區資料時會低估。
SELECT period, arm,
       SUM(json_extract(props, '$.has_remote_tz') = 1) AS numerator,
       COUNT(*) AS denominator,
       ROUND(100.0 * SUM(json_extract(props, '$.has_remote_tz') = 1) / COUNT(*), 1) AS value
FROM metric_events
WHERE name = 'booking_created'
GROUP BY period, arm
ORDER BY period, arm;

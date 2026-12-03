-- Ch 33 版本漂移：線上實際在跑的 prompt 版本、模型、App 版本組合（artifacts/monitoring-plan.md）
-- 任何一個新組合第一次出現（first_seen），就是「prompt／模型版本變動」觸發：上線前要先過一輪新的離線評測，
-- 上線後出現沒有評測紀錄的組合，代表發版流程有漏洞。
-- 拿模擬的試點期（2027-01，合成資料）示範；資料裡只有一種 prompt 版本與模型（booking_v2、claude-haiku-5-5），
-- 兩列是網頁版（2027.01）與手機 App（5.5.0）的差別，兩列都從試點第一天就出現，沒有觸發。
SELECT json_extract(props, '$.prompt_version') AS prompt_version,
       json_extract(props, '$.model') AS model,
       json_extract(props, '$.app_version') AS app_version,
       MIN(date(ts)) AS first_seen, MAX(date(ts)) AS last_seen,
       COUNT(*) AS responses
FROM pilot_events
WHERE name = 'nl_response_shown'
GROUP BY 1, 2, 3
ORDER BY first_seen;

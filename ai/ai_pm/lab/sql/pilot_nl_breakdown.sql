-- 一句話功能的細項（Ch 33 觀測、Ch 28 錯誤分析的線索；模擬的試點期）
-- edited_field：使用者在提案卡上改了哪個欄位（nl_proposal_edited 的 field）。end、attendees 多半是使用者微調
--   時長和人數；room、start 被改，才是提案本身可能錯了（房名和城市混淆、時區換算），值得抽原始輸出來看。
-- down_reason：倒讚時選的原因（nl_feedback 的 reason；沒選原因的記成 (未選)）。
SELECT 'edited_field' AS kind, json_extract(props, '$.field') AS value, COUNT(*) AS n,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM pilot_events WHERE name = 'nl_proposal_edited'
GROUP BY value
UNION ALL
SELECT 'down_reason', COALESCE(json_extract(props, '$.reason'), '(未選)'), COUNT(*),
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)
FROM pilot_events WHERE name = 'nl_feedback' AND json_extract(props, '$.rating') = 'down'
GROUP BY 2
ORDER BY kind, n DESC;

-- MET-04 提案修改率（AI 品質訊號）
-- 分母：被確認的提案（nl_proposal_confirmed）
-- 分子：確認之前，同一個 request_id、同一個 turn 至少有一筆 nl_proposal_edited 的提案
-- 附欄 numerator_by_flag：用 nl_proposal_confirmed 自己的 edited 屬性數的分子；兩欄不相等代表埋點不一致。
-- 哪個欄位最常被改，見 sql/pilot_nl_breakdown.sql。value 是百分比。
WITH confirmed AS (
  SELECT period, arm, json_extract(props, '$.request_id') AS request_id,
         json_extract(props, '$.turn') AS turn, json_extract(props, '$.edited') AS edited_flag, ts
  FROM metric_events
  WHERE name = 'nl_proposal_confirmed'
),
edits AS (
  SELECT period, json_extract(props, '$.request_id') AS request_id, json_extract(props, '$.turn') AS turn, MIN(ts) AS first_edit_ts
  FROM metric_events
  WHERE name = 'nl_proposal_edited'
  GROUP BY period, request_id, turn
)
SELECT c.period, c.arm,
       SUM(e.first_edit_ts IS NOT NULL AND e.first_edit_ts <= c.ts) AS numerator,
       COUNT(*) AS denominator,
       ROUND(100.0 * SUM(e.first_edit_ts IS NOT NULL AND e.first_edit_ts <= c.ts) / COUNT(*), 1) AS value,
       SUM(c.edited_flag) AS numerator_by_flag
FROM confirmed AS c
LEFT JOIN edits AS e ON e.period = c.period AND e.request_id = c.request_id AND e.turn = c.turn
GROUP BY c.period, c.arm
ORDER BY c.period, c.arm;

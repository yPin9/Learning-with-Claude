-- Ch 33 每週抽樣複評的抽樣框（artifacts/monitoring-plan.md 第 3 節）
-- 每週兩組樣本，加上一組不進估計的「必讀」：
--   random：所有回應裡抽 50 筆（估 CR-J3、CR-J5 的通過率）
--   clarify_decline：追問與婉拒的回應抽 30 筆（CR-J1 只適用這兩種；不夠 30 筆就全拿）
--   must_read：被倒讚的請求、提案被改了房間或開始時間的請求（不進通過率估計，避免把抽樣變成有偏的）
-- 「抽」用 request_id 排序：request_id 由系統隨機產生，和內容無關；正式環境要改用有固定 seed 的亂數。
-- 拿模擬的試點期（2027-01，合成資料）示範；事件不存原文與模型輸出（events.md 規則 6），實際複評要從另存的輸出紀錄取。
WITH r AS (
  SELECT CAST((julianday(date(ts)) - julianday('2027-01-04')) / 7 AS INTEGER) + 1 AS week,
         json_extract(props, '$.request_id') AS request_id, json_extract(props, '$.turn') AS turn,
         json_extract(props, '$.action') AS action
  FROM pilot_events WHERE name = 'nl_response_shown'
),
ranked AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY week ORDER BY request_id, turn) AS rn_all,
         ROW_NUMBER() OVER (PARTITION BY week, action IN ('clarify', 'decline') ORDER BY request_id, turn) AS rn_cd
  FROM r
),
must AS (
  SELECT CAST((julianday(date(ts)) - julianday('2027-01-04')) / 7 AS INTEGER) + 1 AS week,
         COUNT(DISTINCT json_extract(props, '$.request_id')) AS must_read
  FROM pilot_events
  WHERE (name = 'nl_feedback' AND json_extract(props, '$.rating') = 'down')
     OR (name = 'nl_proposal_edited' AND json_extract(props, '$.field') IN ('room', 'start'))
  GROUP BY week
)
SELECT k.week, COUNT(*) AS responses,
       SUM(k.rn_all <= 50) AS random,
       SUM(k.action IN ('clarify', 'decline')) AS clarify_decline_total,
       SUM(k.action IN ('clarify', 'decline') AND k.rn_cd <= 30) AS clarify_decline,
       SUM(k.rn_all <= 50 OR (k.action IN ('clarify', 'decline') AND k.rn_cd <= 30)) AS judge_calls,
       COALESCE(m.must_read, 0) AS must_read
FROM ranked AS k LEFT JOIN must AS m ON m.week = k.week
GROUP BY k.week
ORDER BY k.week;

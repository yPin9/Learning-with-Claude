-- Ch 33 每週的資料分布與品質訊號（artifacts/monitoring-plan.md 的漂移觸發）
-- 拿模擬的試點期（2027-01，合成資料）treatment 組示範；第 1 週從 2027-01-04（一）起算。
-- 每一欄都是「這週和上週比」：分布變了，離線測試集的組成就不再代表線上流量，要重新抽樣讀輸出。
--   decline_pct、clarify_pct：回應裡婉拒、追問的占比（百分比）
--   avg_in_tok：每次回應的平均輸入 token（情境長度：行事曆變密、空檔清單變長都會讓它上升）
--   avg_req_chars：使用者那句話的平均字數（nl_request_submitted 的 char_count）
--   down_pct：倒讚率（MET-06 的分母：顯示的回應）
--   room_start_edit_pct：提案被改了房間或開始時間的占比（pilot_nl_breakdown.sql 說明：這兩欄被改才可能是提案本身錯）
-- flags 的門檻是示範值（PM 的決定，不是從資料推出來的）：
--   和上週比，decline_pct 或 clarify_pct 相差 ≥ 10 個百分點、avg_in_tok 變化 ≥ 25%、down_pct ≥ 10%。
WITH wk AS (
  SELECT CAST((julianday(date(ts)) - julianday('2027-01-04')) / 7 AS INTEGER) + 1 AS week, name, props
  FROM pilot_events WHERE name LIKE 'nl_%'
),
w AS (
  SELECT week,
         SUM(name = 'nl_response_shown') AS responses,
         ROUND(100.0 * SUM(name = 'nl_response_shown' AND json_extract(props, '$.action') = 'decline') / SUM(name = 'nl_response_shown'), 1) AS decline_pct,
         ROUND(100.0 * SUM(name = 'nl_response_shown' AND json_extract(props, '$.action') = 'clarify') / SUM(name = 'nl_response_shown'), 1) AS clarify_pct,
         ROUND(AVG(CASE WHEN name = 'nl_response_shown' THEN json_extract(props, '$.input_tokens') END), 0) AS avg_in_tok,
         ROUND(AVG(CASE WHEN name = 'nl_request_submitted' THEN json_extract(props, '$.char_count') END), 1) AS avg_req_chars,
         ROUND(100.0 * SUM(name = 'nl_feedback' AND json_extract(props, '$.rating') = 'down') / SUM(name = 'nl_response_shown'), 1) AS down_pct,
         ROUND(100.0 * SUM(name = 'nl_proposal_edited' AND json_extract(props, '$.field') IN ('room', 'start'))
               / SUM(name = 'nl_response_shown' AND json_extract(props, '$.action') = 'propose'), 1) AS room_start_edit_pct
  FROM wk GROUP BY week
),
x AS (
  SELECT w.*, LAG(decline_pct) OVER (ORDER BY week) AS prev_decline, LAG(clarify_pct) OVER (ORDER BY week) AS prev_clarify,
         LAG(avg_in_tok) OVER (ORDER BY week) AS prev_in_tok
  FROM w
)
SELECT week, date('2027-01-04', '+' || (7 * (week - 1)) || ' days') AS week_start, responses, decline_pct, clarify_pct,
       avg_in_tok, avg_req_chars, down_pct, room_start_edit_pct,
       TRIM(
         CASE WHEN prev_decline IS NOT NULL AND ABS(decline_pct - prev_decline) >= 10 THEN '婉拒占比 ' ELSE '' END ||
         CASE WHEN prev_clarify IS NOT NULL AND ABS(clarify_pct - prev_clarify) >= 10 THEN '追問占比 ' ELSE '' END ||
         CASE WHEN prev_in_tok IS NOT NULL AND ABS(avg_in_tok - prev_in_tok) >= 0.25 * prev_in_tok THEN '輸入長度 ' ELSE '' END ||
         CASE WHEN down_pct >= 10 THEN '倒讚' ELSE '' END) AS flags
FROM x
ORDER BY week;

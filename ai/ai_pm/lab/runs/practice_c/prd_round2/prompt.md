請用專案裡的 pm-prd skill 修訂「AI 排會建議」AI 層的 PRD 草稿。

工作目錄裡有：

- `prd-draft.md`：上一輪（v0.1）的草稿，由另一次對話寫的，你沒有它的上下文
- `review-round1.md`：PM 對 v0.1 的審查意見與決定 D-1～D-13。**PM 的決定照做，不要重新討論或改回草稿的建議**；你覺得某個決定和輸入檔矛盾、或照做會出問題，寫在回覆裡，不要自己改決定
- `inputs/` 底下的上游產物（和上一輪相同；你的工具不能列目錄，需要時直接 Read 這些路徑）：`inputs/one-pager.md`、`inputs/themes.md`、`inputs/problem-statement.md`、`inputs/options.md`、`inputs/prioritization.md`、`inputs/prioritization.csv`、`inputs/poc-report.md`、`inputs/cost.md`、`inputs/data-classification.md`、`inputs/validation-plan.md`、`inputs/sch-rules.md`、`inputs/scheduler-data-README.md`、`inputs/scheduler.schema.json`、`inputs/scheduler_v0.md`、`inputs/nlb-prd-example.md`（另一個功能的 PRD，只當格式參考）

`scripts/trace.py` 在這個專案裡沒有，skill 第五節的檢查跳過，在回覆裡說你沒跑。

要你做的：

1. 先讀 `review-round1.md` 與 `prd-draft.md`，需要核對來源時再讀 inputs/。
2. 照審查意見修訂，寫成新檔 `prd-v0.2.md`（用 Write；不要改 `prd-draft.md`）。照收的段落保持原文；改寫的段落照決定改，並在第 10 節修訂紀錄寫清楚改了哪些節。
3. 每一條需求、規則、上限仍要標來源；PM 的決定標「PM 決定 D-n（2026-12-03）」。
4. 繁體中文（台灣），不用 emoji。

回覆裡寫：改了哪幾節（每節一行）、你認為哪個 PM 決定有風險或和輸入檔有出入（沒有就寫沒有）、還剩哪些待解問題。

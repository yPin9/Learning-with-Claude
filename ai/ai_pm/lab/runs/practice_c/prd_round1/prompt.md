請用專案裡的 pm-prd skill，替「AI 排會建議」的 AI 層起草一份 PRD。

## 背景與範圍（PM 已經決定的，不要改）

練習 B 的方案評分選了不用模型的 OPT-B（規則式共同空檔查詢）當第一版；AI 排會建議縮成疊在 OPT-B 上面的 AI 層（prioritization 的 REQ-09，目前是 Could，有條件 go）。這份 PRD 寫的就是這個 AI 層：

- 模型負責：把使用者的一句話轉成查詢條件（與會者、時長、日期範圍與時段、台北現場人數與需要的設備、使用者明說的工作時間例外），以及在後端算好的可行候選之間挑選 1–3 個並說明；該追問或婉拒時追問或婉拒。
- 後端負責（OPT-B 已經有的確定性計算）：共同空檔、工作時間、會議室容量與設備與預約、08:00–20:00；模型挑出來的候選在顯示前由後端重驗。
- 模型拿不到任何人的忙碌區段（data-classification.md 第 5 節的決定）。
- OPT-B 的 REQ-01～REQ-05 是這個 AI 層的前提，不在這份 PRD 重寫；第 2 節列的是 AI 層自己的需求（從 REQ-09 拆出來，編號由你提議），並寫明它們依賴哪幾條 OPT-B 的 REQ。AI 層的上線條件就是 poc-report.md 第 6 節的條件加上 options.md 的「表單是瓶頸」證據，請寫進 PRD。
- 行為規則用 sch-rules.md 的 S1–S8 為底，照新的分工改寫成「必須／不得」（規則編號沿用 S1–S8，需要時加 S9 以後）。

## 輸入檔（全部在 inputs/ 底下；你的工具不能列目錄，請直接用 Read 讀這些路徑）

- `inputs/one-pager.md`：練習 A 的一頁需求
- `inputs/themes.md`：練習 A 的主題表（TH、FB 編號）
- `inputs/problem-statement.md`：練習 B 的問題陳述 PRB-01
- `inputs/options.md`：練習 B 的三方案與決定（OPT-A～OPT-C）
- `inputs/prioritization.md`、`inputs/prioritization.csv`：練習 B 的需求排序（REQ-01～REQ-10，CSV 是需求文字的唯一來源）
- `inputs/poc-report.md`：練習 B 的文字型 PoC 報告（分工 D-1、有條件 go 的 8 個條件）
- `inputs/cost.md`：練習 B 的成本
- `inputs/data-classification.md`：練習 B 的資料分級（送模型的欄位表與決定）
- `inputs/validation-plan.md`：練習 B 的驗證計畫
- `inputs/sch-rules.md`：PM 的功能描述、規則草稿 S1–S8、還沒決定的規格缺口 1～7
- `inputs/scheduler-data-README.md`：合成名錄與忙碌資料的說明（時區、工作時間、交集表）
- `inputs/scheduler.schema.json`、`inputs/scheduler_v0.md`：PoC 用的輸出格式與陽春版 prompt
- `inputs/nlb-prd-example.md`：另一個功能「一句話訂會議室」的 PRD 第 1–9 節，**只當格式參考**，內容和排會無關，不要引用它的規則、數字或編號

skill 第五節的 `scripts/trace.py` 在這個專案裡沒有，跳過那些檢查，在回覆裡說你沒跑。

## 要你做的

1. 照 pm-prd skill 第一節的段落寫 PRD 第 1–10 節，用 Write 寫到 `prd-draft.md`（工作目錄根目錄）。這一輪只寫 PRD，不寫驗收情境、指標、事件。
2. 第 9 節「PRD 與 prompt 的對應表」：scheduler_v1 的 prompt 還沒寫，這一節寫成「prompt v1 每一段應該包含什麼」的規格表，不要寫逐字引用。
3. sch-rules.md 的規格缺口 1～7，每一個都要在 PRD 裡處理：你能從輸入檔找到依據的，寫成規則並標來源；需要 PM 決定的，列出選項、各自的代價與你的建議，放在第 8 節待解問題，標「需要 PM 決定」。不要替 PM 做取捨後當成定案寫。
4. 每一條需求、規則、上限都標來源（REQ／PRB／TH／FB／OPT 編號，或檔名與章節）；沒有來源的寫「（假設）」。數字只能引用輸入檔裡的數字。
5. 繁體中文（台灣），不用 emoji。

回覆裡寫：產出了哪個檔、你標了「（假設）」的地方、需要 PM 決定的清單（每項一行）。

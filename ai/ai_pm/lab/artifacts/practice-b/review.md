# 練習 B 參考解答：人改了什麼

> 這一包有兩次配方 P 的 PM 工作呼叫（claude-opus-5-5、Claude Code 2.1.333、2026-12-03，各一次，含 `--permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)"`），凍結在 `runs/practice_b/problem_statement` 與 `runs/practice_b/options`（每個目錄有 `prompt.md`、`command.sh`、`output.json`、`result.md`、草稿、`MANIFEST.json`；problem_statement 的草稿存成 `draft.txt`，因為它裡面指向工作目錄檔案的相對連結在 runs/ 底下不存在）。兩次都在 `/tmp` 的乾淨工作目錄跑，工作目錄裡只有複製進去的輸入；Claude 用 Write 把草稿寫進工作目錄，由 PM 原樣複製進 run 目錄。
> 沒有新增任何功能呼叫：PoC 與成本用的是既有的 `runs/sched_poc_v0`、`runs/sched_cost_sonnet`。
> 審查者：作者扮演 PM（寫這門課的 Claude，不是真人 PM）。

## 這一包的順序

| 時間（2026-12-03，台北） | 做了什麼 |
|---|---|
| 01:32:03–01:34:14 | 寫 [poc-gates.md](poc-gates.md)；01:34:17 記下 sha256 `b2a007ca2bde588b9f69ae6f99e8b15a61a73880d445e2394724b096e0f0135d`。這時還沒打開任何 `runs/sched_*` |
| 01:34–01:38 | 讀 SCH_SPEC §5 與四個 sched run，跑 `grade_scheduler.py`（含 `--validate-gold`）、`cost.py`，寫第一版 `scripts/sched_cost_model.py` |
| 01:38:52 | 第 1 次呼叫（問題陳述草稿）開始，約 73 秒 |
| 01:40 前後 | 寫 [poc-report.md](poc-report.md) |
| 01:41–01:43 | 定案 [problem-statement.md](problem-statement.md)（後來只改過檔頭的草稿檔名）；`sched_cost_model.py` 加上三種租戶規模 |
| 01:43:46 | 凍結方案評分標準 `runs/practice_b/options/rubric.md` |
| 01:44:05 | 第 2 次呼叫（三方案草稿）開始，約 193 秒；這段時間寫 [cost.md](cost.md)、[data-classification.md](data-classification.md) |
| 01:48–01:52 | 定案 [options.md](options.md)，再寫 [prioritization.csv](prioritization.csv)／[prioritization.md](prioritization.md)、[validation-plan.md](validation-plan.md)、這份 review |

## 一、問題陳述：`runs/practice_b/problem_statement/draft.txt` → 定案

草稿交出兩個問題（PRB-01 逐一來回與房間被訂走、PRB-02 跨時區）、每欄都有依據、張力寫得完整，「代價」兩格都誠實標了缺依據。PM 改的地方：

1. **兩個問題合成一個，三個阻礙分開寫。** 草稿自己在 PRB-02 的張力寫了「兩者的受影響人群並非互斥」（FB-31、36、47、48 同時支持 TH-01、TH-02）。同一個主辦人、同一個時刻（湊時間）、同一種代價（拖延、丟房間），拆成兩個問題，後面的三方案就得各評兩次。定案用 Ch 12 的做法：一個 PRB-01，阻礙欄拆成 (1)(2)(3)，評分標準按阻礙計分。
2. **代價不是完全沒有依據。** 草稿兩格代價都寫「（缺依據）」，漏了 FB-36「她說每週要花半天」與 FB-47「光是問誰哪天有空就要兩三天」「不然你們先開，我晚點看紀錄」。這些是自述，不是量測，但它們給了量級，也給了一種草稿沒寫的代價：關鍵的人缺席。定案寫進代價欄並標「自述」，張力段說明它們不能當基準。
3. **把 TH-04 的「視訊房」拉進範圍。** 練習 A 的一頁需求把 TH-04 整個列為不做，草稿照收。PoC 的主要失敗正是遠端與會者沒有給視訊房（兩個模型都在 SP03、SP07 錯），FB-52 的抱怨也是「唯一的時段，有視訊的房間被訂走」。定案把 TH-04 拆開：「有遠端與會者時房間要有視訊」併入阻礙 (3)；連結與線上人數仍另案。**這是用練習 B 的證據改了練習 A 的範圍**，練習 C 的 PRD 要照這個新範圍寫。
4. **FB-44 回原文核對。** 草稿說 FB-44 的原句不在 themes.md，照 one-pager 的引用寫、待核對。FB-44 在 TH-02 的支持清單裡；PM 回 `data/feedback/deid/batch2.csv` 核對，原文是「紐約比台北慢 13 小時，我們能開會的只有台北早上 8、9 點（紐約前一天晚上 7、8 點）或台北晚上」，定案直接引原文。定案引用的 13 句原句都用 `grep` 對過 batch2.csv，各出現一次。
5. **連結改成定案位置看得到的路徑。** 草稿連到工作目錄裡的 themes.md、one-pager.md；定案連到 `../practice-a/themes.md`，其餘寫路徑。
6. **照收的部分**：使用者、情境、替代做法的依據；張力段的大部分（則數、基準量的是預約、上班時間的定義、外部參加者、參加者沒有聲音、同步延遲、房間供給）；沒有成為問題的主題表（除了 TH-04 那一列）。

## 二、三方案：`runs/practice_b/options/draft.md` → 定案

順序：PM 先寫評分標準（每一級都有文字定義，修掉 Ch 13 的缺陷），凍結後才呼叫；Claude 依標準打分，選 OPT-B（19）、OPT-C 14、OPT-A 15 但被規則 1 排除。草稿的評分依據寫得細，反方論點也寫得好。PM 改的地方：

1. **OPT-B 的驗證難度 5 → 4。** 草稿自己寫了「結果頁與沒有可行時段的說明文案要人看」，又給 5 分；評分標準的 4 分定義正是「確定性為主，少量畫面或文案要人看」。總分 19 → 18，排序不變。
2. **「產品已有行事曆同步」改成未知。** 草稿的共同前提寫「產品目前已經有 Google 行事曆同步，而且會顯示有空」，依據是 FB-56 一則；而 FB-56 本身是壞消息（延遲半天）。定案改成「至少一家租戶在用；多少租戶有、讀得到起訖、延遲多久：未知」，並把它定為驗證計畫的最危險假設。
3. **「卡在誰」的說明不列別人的忙碌。** 草稿認為「誰在這段有忙碌」在 FB-51 的界線內。資料分級的決定是 reply 與說明只講哪一個條件擋住，不列誰在什麼時候忙（PoC 看到回覆會透露整天忙碌、看得出請假）；定案的嫁接表照資料分級改。
4. **OPT-C 的成本與資料風險維持 3，但寫出考慮過的理由。** PM 想過改 4（分工後違規候選都被後端擋下），沒有改：範圍讀錯時，後端會把錯的範圍當成正確的去算，仍要靠主辦人在確認畫面看出來。改成 4 也是 15 分，不改結論。
5. **PM 想改標準，沒有改，並寫下來。** 看到 AI 方案輸了，PM 的第一個反應是「使用者價值沒有衡量輸入負擔」。這個缺陷是真的，但它是看到結果才想到的；照規則選 OPT-B，把缺陷交給驗證計畫量。這是 Ch 13 那一課在練習裡的對應：Ch 13 的 PM 用一格判斷翻轉了結論，這裡的 PM 沒有翻。
6. **補一節「這對 AI 排會建議代表什麼」。** 草稿的反方論點已經指出 OPT-B 是 OPT-C 的前半；定案把它寫成路徑：第一版做 OPT-B（同時滿足 PoC 有條件 go 的分工條件），AI 層是疊在上面的有條件 go。
7. **篇幅**：草稿的逐格依據與人週明細很長，定案只保留 PM 確認或改動的部分，全文留在 `draft.md`。

## 三、沒有 Claude 草稿的產物

[poc-gates.md](poc-gates.md)、[poc-report.md](poc-report.md)、[cost.md](cost.md)、[data-classification.md](data-classification.md)、[prioritization.md](prioritization.md)、[validation-plan.md](validation-plan.md) 由 PM 直接寫；數字全部來自 `grade_scheduler.py`、`cost.py`、`sched_cost_model.py`、`rice.py`、`ci.py` 與 sqlite 查詢。各檔的審查紀錄寫在檔尾或檔頭。

## 四、這一包的結論

**AI 排會建議：有條件 go。**

- PoC（照事前門檻判）：「模型自己從 free/busy 算交集」這個設計 no-go（G-4：schema 沒有範圍欄位，後端驗證不了；靠的是 SP10 一格，敏感度寫在報告裡）。整個功能有條件 go：模型拿不掉的那一塊（理解那句話）證據是正面的，U 類只有一題。
- 分工（D-1）：**共同空檔與房間可行性由後端確定性計算；模型負責理解那句話，在後端算好的候選裡挑選與說明。** 理由不是模型不會算交集（純時間的交集兩個模型都算對），而是它會把視訊房、上班時間這類硬限制當成可以權衡的偏好，換成 Sonnet 也一樣；後端本來就要有同一套計算當安全網；送給模型的資料可以因此少掉每個人的忙碌區段。
- 方案：第一版做 OPT-B（後端規則式查詢），它就是 AI 層的地基；AI 層（REQ-09）要等 PoC 的 8 個條件與「表單是瓶頸」的證據。
- 驗證：最危險的假設是「讀得到、讀得準 free/busy」，一週的租戶盤點與 200 次新鮮度比對。

## 五、Claude 的呼叫紀錄

| run | 輪數 | 等值成本 | 權限拒絕 |
|---|---|---|---|
| `runs/practice_b/problem_statement` | 3 | $0.3015947 | 0 |
| `runs/practice_b/options` | 9 | $0.761492 | 1：Claude 先用 `ls -la && for f in …; do cat …` 讀輸入，被 `--allowedTools` 的窄規則擋下，改用 Read 工具讀，沒有影響結果 |

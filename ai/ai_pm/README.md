# AI PM 工作流學習筆記：用 Claude Skills 把回饋、PRD、原型與評測串成可驗證的產品流程

> 給已經讀過（或至少翻過）這個 repo 的 AI 應用、SDD 與 ai_bdd 的工程師，想學 PM 那一半：從使用者回饋一路做到上線決策，而且每一份產出都能被檢查。

這門課照 AI郵報「Skill Shot 28｜AI PM 即戰力」的章節順序（先修、01–10、選修 A／B），把一個 AI 功能從回饋做到上線決策：整理回饋、評估可行性、定義問題、寫 AI PRD、包成 Claude Skills、做原型與提案、建評測與校準 AI 評審，最後整理成一份有證據的產品案例。我們只讀得到那門課的課程頁，所有內容都是針對這個 repo 原創的。全課用同一個案例：替 [ai_bdd](../ai_bdd/README.md) 的會議室預約系統加上「一句話訂會議室」。

## 為什麼學這個？

- **AI 功能的 PM 工作有一半是驗證**：輸出每次都不同，「做好了」要靠驗收情境、測試集、校準過的 AI 評審與上線門檻來證明。這門課把這些做成可以重跑的腳本，而不是一句「看起來不錯」。
- **補上 repo 沒有的 PM 本業**：盤點 50 個單元後，repo 沒有一個單元被完整教過。repo 教了工程師怎麼讓 AI 做對事，沒教整理回饋、問題定義、需求排序、指標與埋點、商業提案、試點與產品案例。
- **每一步都有證據**：從回饋編號 FB-01 到證據索引 EV-01，每一環用編號串起來，用一支腳本檢查有沒有接上。拿去面試或交給主管時，每一句話都指得出出處。

## 先修知識

- **Claude Code 日常使用**（程度：會用 slash command、知道 skill 是什麼；不熟先讀 [AI 應用 Ch 5](../ai_applications/05-claude-code-basics.md)）
- **Python 與命令列**（程度：看得懂一支 100 行的腳本、會用 uv 建環境）
- **規格與驗收的概念**（程度：讀過 [SDD Ch 10](../spec_driven_development/10-acceptance-criteria-bdd.md)）
- 沒有也沒關係的：[harness 工程](../harness_engineering/README.md)、[pstack](../pstack/README.md)；用到時會連回對應章節

## 課程地圖

### Part 0 — 起點：環境、案例與資料安全（先修；Ch 0–3）
- [Ch 0 環境搭建：Claude Code、uv、sqlite3、Playwright 與 lab](./00-environment-setup.md)
- [Ch 1 全貌：AI PM 的分工、產物鏈與 50 單元對照表](./01-course-map.md)
- [Ch 2 貫穿案例與練習資料：一句話訂會議室](./02-case-and-data.md)
- [Ch 3 交給 AI 之前：資料安全與去識別化](./03-deidentify-before-ai.md)

### Part 1 — 先交出第一份需求（01；Ch 4–6）
- [Ch 4 用 Claude 整理使用者回饋](./04-feedback-synthesis.md)
- [Ch 5 回到原始資料核對 AI 的分析](./05-grounding-check.md)
- [Ch 6 專案起點卡與一頁需求](./06-starter-card-one-pager.md)
- [練習 A：30 則新回饋到一頁需求](./practice-a-first-requirements.md)

### Part 2 — AI 產品可行性評估（02；Ch 7–11）
- [Ch 7 AI 能做與不能做：把能力邊界換成產品風險](./07-ai-capability-boundaries.md)
- [Ch 8 文字型 PoC：畫面之前先問模型做不做得到](./08-text-poc.md)
- [Ch 9 每次成功任務成本](./09-cost-per-successful-task.md)
- [Ch 10 資料分級：這個功能能把什麼送給模型](./10-data-classification.md)
- [Ch 11 可行性 × 價值：go、有條件 go、no-go](./11-feasibility-value.md)

### Part 3 — 問題定義與需求分析（03；Ch 12–15）
- [Ch 12 洞察卡與問題陳述](./12-insights-problem-statement.md)
- [Ch 13 三個解法：擴散交給 Claude，收斂留給人](./13-three-solutions.md)
- [Ch 14 需求優先排序：RICE、MoSCoW、Kano 與它們的盲點](./14-prioritization.md)
- [Ch 15 最小驗證計畫](./15-validation-plan.md)
- [練習 B：可行性與問題定義包](./practice-b-feasibility-pack.md)

### Part 4 — AI PRD 實戰（04；Ch 16–20）
- [Ch 16 AI 功能的 PRD](./16-ai-prd.md)
- [Ch 17 AI 功能的驗收情境](./17-acceptance-scenarios.md)
- [Ch 18 指標字典](./18-metrics-dictionary.md)
- [Ch 19 事件規格](./19-event-spec.md)
- [Ch 20 冷讀：讓沒有上下文的讀者找缺口](./20-cold-read.md)

### Part 5 — 可重複使用的工作流與 Skill（05；Ch 21–22）
- [Ch 21 從工作流到 Skill](./21-workflow-to-skills.md)
- [Ch 22 執行紀錄與版本管理](./22-run-log-versioning.md)
- [練習 C：寫出 pm-prd skill](./practice-c-prd-skill.md)

### Part 6 — 原型、工程交付與商業提案（06、07；Ch 23–27）
- [Ch 23 可點擊原型](./23-clickable-prototype.md)
- [Ch 24 把原型交出去：分享權限與設計回饋](./24-share-and-design-feedback.md)
- [Ch 25 工程交付文件](./25-engineering-handoff.md)
- [Ch 26 一頁商業提案](./26-business-proposal.md)
- [Ch 27 試點計畫](./27-pilot-plan.md)
- [練習 D：從原型到提案](./practice-d-prototype-to-proposal.md)

### Part 7 — AI 產品評測與上線決策（08、09；Ch 28–33）
- [Ch 28 讀 100 筆真實輸出：錯誤分析](./28-error-analysis.md)
- [Ch 29 失敗分類表與通過／不通過標準](./29-failure-taxonomy-criteria.md)
- [Ch 30 建 50 題測試集](./30-test-set.md)
- [Ch 31 校準 AI 評審](./31-judge-calibration.md)
- [Ch 32 兩版本逐題比較](./32-version-comparison.md)
- [Ch 33 上線門檻表與上線後觀測計畫](./33-launch-gates-monitoring.md)
- [練習 E：一輪完整評測與 go/no-go](./practice-e-full-eval.md)

### Part 8 — 產品案例整理（10；Ch 34–35）
- [Ch 34 一頁產品案例與證據索引](./34-case-study-evidence.md)
- [Ch 35 展示稿與 30 天行動計畫](./35-demo-script-30-day-plan.md)

### Part 9 — 選修（選修 A、B；Ch 36–39）
- [Ch 36 選修 A：介面基本規則與四種介面狀態](./36-ui-basics-four-states.md)
- [Ch 37 選修 A：無障礙檢查與試用回饋](./37-accessibility-usability.md)
- [Ch 38 選修 B：讀懂產品數據](./38-product-data-basics.md)
- [Ch 39 選修 B：用 SQL 回答產品問題](./39-sql-product-questions.md)
- [Final Project：AI 排會建議：從回饋到 go/no-go](./final-project-meeting-scheduler.md)

## 學習方式建議

1. **先讀 Ch 1 的對照表**：每個單元都標了 repo 裡已有的章節與覆蓋程度。標「強」的單元先讀既有章節，本課的對應章只補缺口。
2. **跟著 lab 做，不要只讀**：`lab/` 裡有全部資料、腳本、凍結的模型輸出與作者的參考產物。自己重跑模型會得到不同的輸出，這是正常的；比的是方法與判斷，不是逐字相同。
3. **每一份產出都要說得出出處**：寫不出 FB 編號的洞察、找不到事件的指標、沒有測試題的判準，都還不能交。

## 精選資料庫

這裡列整門課最值得反覆參照的資源，每章的「延伸閱讀」會指向更具體的小節（全部收在 `lab/facts/reading-list.md`，連結與內容都已查證）。

### 必讀基礎

- **[Hamel Husain — Your AI Product Needs Evals](https://hamel.dev/blog/posts/evals/)** 與 **[A Field Guide to Rapidly Improving AI Products](https://hamel.dev/blog/posts/field-guide/)**
  - Part 7 的方法來源：先讀輸出、做錯誤分析，再決定要量什麼；Ch 28、29、31 直接引用它們
- **[Teresa Torres — Continuous Discovery Habits](https://www.producttalk.org/continuous-discovery-habits/)** 與 **[Opportunity Solution Trees](https://www.producttalk.org/opportunity-solution-trees/)**
  - Part 1、Part 3 的 PM 方法：機會和解法分開寫、每個解法都帶著要驗證的假設
- **[Anthropic — Extend Claude with skills](https://code.claude.com/docs/en/skills)** 與 **[Run Claude Code programmatically](https://code.claude.com/docs/en/headless)**
  - Part 5 的 skill 與全課的 `claude -p` 呼叫；遇到「這個旗標或欄位到底支不支援」時以這裡為準

### 推薦文章

- **[Rob Fitzpatrick — The Mom Test](https://www.momtestbook.com/)**：讚美與「我會用」不是需求證據；Ch 4、Ch 12、Ch 15 拆回饋時一直用到
- **[Braun & Clarke (2006) — Using thematic analysis in psychology](https://doi.org/10.1191/1478088706qp063oa)**：Ch 4 主題整理的方法來源，讀完會知道「主題」不是「出現最多次的關鍵字」
- **[Shankar et al. (2024) — Who Validates the Validators?](https://arxiv.org/abs/2404.12272)**：判準會在讀輸出的過程中改變（criteria drift），Ch 29、Ch 31 校準 AI 評審的理論背景
- **[Evan Miller (2024) — Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640)**：評測數字要附區間、同一批題目要做配對比較；Ch 30、Ch 32 的統計做法
- **[Rogan & Gladen (1978) — Estimating prevalence from the results of a screening test](https://doi.org/10.1093/oxfordjournals.aje.a112510)**：用不完美的評審估真實通過率的修正公式，Ch 31 用它
- **[Amershi et al. (2019) — Guidelines for Human-AI Interaction](https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/)** 與 **[Google PAIR — People + AI Guidebook](https://pair.withgoogle.com/guidebook/)**：AI 功能的介面要讓使用者知道它能做什麼、錯了怎麼改；Ch 7、Ch 16、Ch 36
- **[Google SRE Workbook — Canarying Releases](https://sre.google/workbook/canarying-releases/)**：試點與上線後觀測的工程版本，Ch 27、Ch 33

### 讀完本課之後

- **[ai/ai_bdd](../ai_bdd/README.md)**：會議室預約系統本身怎麼用 BDD 做出來；本課的驗收情境（Ch 17）接得上它的 Gherkin
- **[ai/ai_applications Ch 20 評測](../ai_applications/20-eval.md)** 與 **[harness 工程 Ch 34 評測](../harness_engineering/34-eval.md)**：從工程端看同一件事，本課 Part 7 是 PM 端的版本
- **[Colin Bryar & Bill Carr — Working Backwards PR/FAQ](https://workingbackwards.com/resources/working-backwards-pr-faq/)**：另一種寫需求的方式，從新聞稿往回寫；和 Ch 16 的 AI PRD 對照著讀

完整清單（共 16 個主題、每條附查證日期與讀哪裡）在 [lab/facts/reading-list.md](./lab/facts/reading-list.md)。

## 給 AI 協作者的備註

本課的固定節奏是「先講直覺 → 跑 lab 的腳本或凍結輸出 → 讀產物 → 踩雷 → 延伸閱讀」，繁體中文、口吻直接有觀點。版本釘定：Claude Code 2.1.333、uv 0.13.1、Python 3.12.15、macOS；功能用 `claude-haiku-5-5`、評審用 `claude-sonnet-5-5`、PM 工作用 `claude-opus-5-5`（詳見 [lab/README.md](./lab/README.md)）。章節裡的模型輸出一律來自 `lab/runs/` 的凍結檔，數字一律來自 `lab/KEY_NUMBERS.md`；修訂章節時不要重跑模型覆寫凍結目錄，要重跑就用新的 `--out`。全課三個判定（主案例只到試點等級、練習 E 與 Final 都不上線）是照事前凍結的門檻機械判出來的，改章節時不要為了好看去動門檻或判定。

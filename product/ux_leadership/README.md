# UX 決策力學習筆記：從 PM 走向 PO 或 CTO 需要的使用者體驗判斷

> 給有工程底子、做過幾年 PM，接下來想往 PO 或 CTO 發展的人。目標是能判斷、能質疑、能做決定，不是成為專職設計師。

這門課從使用者研究、設計判斷和評估量測打底，再分兩條路：PO 學怎麼把體驗變成優先順序與商業理由，CTO 學架構、設計系統、效能、無障礙與組織怎麼決定使用者拿到什麼。全課跟著同一個虛構產品走：一套埋了 18 個 UX 問題的會議室預約系統。每個問題都能用腳本重現，每次改善都能前後量測。

## 為什麼學這個？

- **位置越高，UX 決定越隱形**：把 API 訂成只回傳錯誤代碼、把加購預先勾選、讓一位設計師服務三個小隊，做決定的人通常不覺得自己在做設計。這門課訓練你認出這些時刻。
- **「我覺得」撐不過預算會議**：你會學到怎麼用小樣本說對的話、怎麼發現一個成功率的分母被動過手腳，以及什麼時候證據不夠、該承認還不知道。
- **補上 [ai_pm](../../ai/ai_pm/README.md) 沒有涵蓋的部分**：那門課教一個 AI 功能從回饋到上線；這門課處理整個產品的體驗，以及 PM 之後的職責。

## 先修知識

- 做過產品工作（程度：寫過需求、和設計師與工程師合作過）
- 看得懂 JavaScript 與 Python 短腳本（程度：能改參數再執行）
- 沒有也沒關係的：設計工具經驗、統計學。用到的統計會從頭說明
- 建議先翻過：[ai_pm](../../ai/ai_pm/README.md) 的 Ch 4、12、15、18、23、24、36、37；本課會連回去，不重講

## 課程地圖

Part 0 到 Part 3 是共同基礎。走 PO 的人優先讀 Part 4，走 CTO 的人優先讀 Part 5 和 Part 6。

### Part 0 — 全貌與現況（Ch 0–2）
- [Ch 0 環境搭建：Node、Playwright、Lighthouse 與預約系統 lab](./00-environment-setup.md)
- [Ch 1 UX 能力地圖：PO 與 CTO 各自要會什麼](./01-ux-capability-map.md)
- [Ch 2 貫穿案例與現況：一個每天都在流失信任的預約系統](./02-case-and-baseline.md)

### Part 1 — 使用者研究（Ch 3–7）
- [Ch 3 選研究方法：先問要做什麼決定](./03-choosing-research-methods.md)
- [Ch 4 訪談：問過去發生的事，不問會不會用](./04-interviewing.md)
- [Ch 5 Persona、JTBD 與旅程圖：三種模型各回答什麼](./05-personas-jtbd-journeys.md)
- [Ch 6 證據強度與偏誤：這份研究撐得起這個決定嗎](./06-evidence-strength-bias.md)
- [Ch 7 持續探索與研究庫：讓研究不只用一次](./07-continuous-discovery-repository.md)
- [練習 A：研究計畫與判讀：主管說要做 AI 訂房](./practice-a-research-plan.md)

### Part 2 — 設計判斷（Ch 8–15）
- [Ch 8 認知心理學：記憶、注意力與選擇的限制](./08-cognitive-psychology.md)
- [Ch 9 Nielsen 十大原則：一套共同的批評語言](./09-nielsen-heuristics.md)
- [Ch 10 資訊架構與導覽：使用者的詞，不是組織的詞](./10-information-architecture.md)
- [Ch 11 使用者流程與 wireframe：先畫出會走錯的路](./11-user-flows-wireframes.md)
- [Ch 12 表單與防錯：每一欄都要付出代價](./12-forms-error-prevention.md)
- [Ch 13 微文案：錯誤訊息要說怎麼辦](./13-microcopy.md)
- [Ch 14 視覺層級、排版與色彩：不是設計師也能判斷的部分](./14-visual-hierarchy.md)
- [Ch 15 AI 產品的信任與人工接手](./15-ai-product-trust.md)
- [練習 B：重新設計訂房流程](./practice-b-redesign-booking-flow.md)

### Part 3 — 評估與量測（Ch 16–20）
- [Ch 16 啟發式評估與嚴重度](./16-heuristic-evaluation.md)
- [Ch 17 執行易用性測試](./17-running-usability-tests.md)
- [Ch 18 UX 指標：任務成功率、SUS 與 HEART](./18-ux-metrics.md)
- [Ch 19 A/B 測試：贏了主指標，還不能上線](./19-ab-testing.md)
- [Ch 20 黑暗模式與倫理](./20-dark-patterns-ethics.md)
- [練習 C：UX 稽核報告](./practice-c-ux-audit-report.md)

### Part 4 — PO：把體驗變成產品決策（Ch 21–26）
- [Ch 21 Product Goal 與體驗目標](./21-product-goal-experience-outcomes.md)
- [Ch 22 Story mapping 與切版](./22-story-mapping-slicing.md)
- [Ch 23 UX 債排進 backlog](./23-ux-debt-backlog.md)
- [Ch 24 雙軌探索與設計協作](./24-dual-track-design-collaboration.md)
- [Ch 25 UX 的商業價值](./25-business-value-of-ux.md)
- [Ch 26 設計評審、利害關係人與說不](./26-design-review-stakeholders.md)
- [練習 D：有證據的 backlog 與切版提案](./practice-d-evidence-backlog.md)

### Part 5 — CTO：技術決定體驗（Ch 27–33）
- [Ch 27 前端架構如何限制 UX](./27-frontend-architecture-ux.md)
- [Ch 28 設計系統：從 token 到元件](./28-design-tokens-components.md)
- [Ch 29 設計系統治理：自建、採用或混合](./29-design-system-governance.md)
- [Ch 30 Core Web Vitals：效能就是體驗](./30-core-web-vitals.md)
- [Ch 31 延遲、離線、樂觀更新與體驗 SLO](./31-latency-offline-slo.md)
- [Ch 32 無障礙工程化與法規](./32-accessibility-engineering.md)
- [Ch 33 Feature flag、實驗平台與體驗監測](./33-flags-experimentation-monitoring.md)
- [練習 E：體驗品質關卡](./practice-e-experience-quality-gate.md)

### Part 6 — CTO：組織與策略（Ch 34–38）
- [Ch 34 UX 成熟度：先知道組織站在哪裡](./34-ux-maturity.md)
- [Ch 35 團隊結構與 Conway 定律](./35-team-structure-conway.md)
- [Ch 36 招募與評估設計人才](./36-hiring-design-talent.md)
- [Ch 37 AI 生成 UI 時代的品質管理](./37-ai-generated-ui-quality.md)
- [Ch 38 UX 策略與 90 天計畫](./38-ux-strategy-90-days.md)
- [Final Project：產品體驗策略包](./final-project-experience-strategy.md)

## 學習方式建議

1. **先當使用者，再當評審**：Ch 0 會請你在看任何答案之前先訂一次會議室，並寫下卡住的地方。第一次使用的感覺只有一次。
2. **先預測，再執行腳本**：猜錯的地方最值得停下來。
3. **找真人做兩次**：Ch 4 的訪談和 Ch 17 的易用性測試，`lab/` 裡的合成資料只能教方法。真正的判斷力來自看著一個人在你做的畫面前面沉默三十秒。
4. **答案表留到練習 C 之後**：`lab/answers/` 列出全部 18 個問題，先看就無法知道自己找不找得到。`lab/data/backlog.csv` 的標題也會洩漏大半，做練習 C 的前幾步時先別打開。

## 資料與限制

- 案例公司、人物、訪談與所有數字都是虛構或合成的，用來示範方法，不能當成真實世界的證據。
- PO 與 CTO 各需要哪些 UX 能力，是本課作者的判斷，不是業界標準。
- 法規與案件的內容附有查證日期，不是法律意見。

## 精選資料庫

- **[Nielsen Norman Group — Articles](https://www.nngroup.com/articles/)**
  - 研究方法、啟發式評估、UX 成熟度的主要參考；Part 1、Part 3、Ch 34 會指到具體文章
- **[The Scrum Guide 2020](https://scrumguides.org/scrum-guide.html)**
  - Product Owner 與 Product Goal 的定義以這份為準；Ch 1、Ch 21 使用
- **[WCAG 2.2](https://www.w3.org/TR/WCAG22/)**（W3C）
  - 對比、鍵盤、目標大小的最終依據；Ch 14、Ch 32 使用
- **[web.dev — Web Vitals](https://web.dev/articles/vitals)**（Google）
  - LCP、INP、CLS 的定義與門檻；Ch 30 使用
- **[SVPG — Articles](https://www.svpg.com/articles/)**（Marty Cagan 等）
  - 產品角色、產品風險與團隊運作；立場鮮明，適合拿來對照自己公司的做法

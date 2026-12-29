# 工程領導學習筆記：在訊號不完整時做決定，並承擔後果

> 給有工程底子、做過 PM，接下來想往 PO 或 CTO 發展的人。目標是能判斷、能質疑、能做決定，也知道決定錯了誰會先受傷。

這門課跟著一家虛構的冷鏈調度公司走一年。你從接手一個八人團隊開始，中途升任工程總監，最後接任 CTO。每一步都有資料、逐字稿和還沒有答案的決定：誰該升、誰該被支援、要不要補人、為什麼變慢、錢還能撐多久。課裡的資料故意不完整，有些數字還會騙人，因為真實的資料就是這樣。

## 為什麼學這個？

- **當主管以後，壞消息會先被修飾過才到你這裡**：這門課訓練你找出沒說出口的訊號，並且在還不確定的時候做一個可以檢討的決定。
- **管理建議很多，證據很少**：回饋平均有效，但一項統合分析裡有超過三分之一的情況讓表現變差。這裡會標出哪些有研究、研究的條件是什麼、哪些只是經驗。
- **決定會落在真人身上**：考績、薪水、裁減都有程序與法律邊界。涉及台灣勞動法規的地方附條文與查證日期。

## 先修知識

- 在軟體團隊工作過（程度：知道變更審查、部署、待辦清單是什麼）
- 看得懂 Python 短腳本（程度：能改參數再執行）
- 沒有也沒關係的：帶人的經驗、統計、財務。用到的地方會說明
- 相關課程：[UX 決策力](../../product/ux_leadership/README.md) 的 Ch 34–38 教過設計組織、Conway 定律與策略的骨架，本課會連回去，不重講

## 課程地圖

### Part 0 — 全貌（Ch 0–2）
- [Ch 0 課程用法與案例：渡口科技，以及你會坐的三個位子](./00-how-to-use-and-case.md)
- [Ch 1 全貌：在訊號不完整時做決定，並承擔後果](./01-deciding-with-incomplete-signals.md)
- [Ch 2 決策日誌與校準：讓判斷可以被檢討](./02-decision-journal-calibration.md)

### Part 1 — 帶人：你的第一個團隊（Ch 3–9）
- [Ch 3 從工程師或 PM 變成主管：頭 90 天](./03-from-ic-or-pm-to-manager.md)
- [Ch 4 一對一：你最便宜也最容易浪費的訊號來源](./04-one-on-ones.md)
- [Ch 5 回饋：說出行為、後果與下一步](./05-feedback.md)
- [Ch 6 困難對話：先說結論，再聽對方](./06-difficult-conversations.md)
- [Ch 7 授權：交出去的是決定，不只是工作](./07-delegation.md)
- [Ch 8 主管自己的時間與倦怠](./08-manager-time-burnout.md)
- [Ch 9 團隊健康的訊號：心理安全、問卷與沉默](./09-team-health-signals.md)
- [練習 A：接手派車隊的頭 90 天](./practice-a-first-90-days.md)

### Part 2 — 績效、成長與公平（Ch 10–16）
- [Ch 10 績效評量：分數裡有多少是評分的人](./10-performance-evidence.md)
- [Ch 11 校準會議：讓標準一致，不是讓分布好看](./11-calibration.md)
- [Ch 12 低績效處理：支援、期限與法律邊界](./12-underperformance.md)
- [Ch 13 職涯階梯與升遷：範圍變大，不是年資變長](./13-career-ladder-promotion.md)
- [Ch 14 薪酬原則：說得出口的差距](./14-compensation.md)
- [Ch 15 留才與離職：哪些人走了代價最大](./15-retention-attrition.md)
- [Ch 16 多元與偏誤：從流程下手，不靠自覺](./16-bias-inclusion.md)
- [練習 B：一個考績季：校準五個隊，處理一件低績效](./practice-b-review-season.md)

### Part 3 — 招募與上手（Ch 17–21）
- [Ch 17 要不要開這個缺：先排除加人以外的解法](./17-headcount-decision.md)
- [Ch 18 招募工程師：結構化面試與效度研究](./18-structured-interviews.md)
- [Ch 19 作業題與實作題：在 AI 時代還測得到什麼](./19-work-samples-ai-era.md)
- [Ch 20 錄取決定：漏斗、說服與拒絕](./20-offers-and-funnel.md)
- [Ch 21 新人上手：縮短到第一個獨立決定的時間](./21-onboarding.md)
- [練習 C：重做一次後端招募](./practice-c-hiring-loop.md)

### Part 4 — 團隊怎麼交付（Ch 22–29）
- [Ch 22 團隊拓撲與規模：一隊能扛多少](./22-team-topology-size.md)
- [Ch 23 在製品與流動：大家都很忙，為什麼還是慢](./23-wip-and-flow.md)
- [Ch 24 估算與承諾：把機率說給要日期的人聽](./24-estimates-commitments.md)
- [Ch 25 交付指標：DORA 量得到什麼、量不到什麼](./25-delivery-metrics-dora.md)
- [Ch 26 SPACE 與被操弄的指標](./26-space-and-gaming.md)
- [Ch 27 會議與文件文化：用寫的換回時間](./27-meetings-and-writing.md)
- [Ch 28 遠端與混合：看不見的人會吃什麼虧](./28-remote-hybrid.md)
- [Ch 29 AI 編碼工具對團隊與指標的影響](./29-ai-tools-teams-metrics.md)
- [練習 D：查出交付為什麼變慢，並提出一個可以停損的改變](./practice-d-why-slower.md)

### Part 5 — 方向與錢（Ch 30–36）
- [Ch 30 技術策略文件：寫下你不做什麼](./30-technical-strategy.md)
- [Ch 31 決策權與技術治理：誰可以決定，誰只能給意見](./31-decision-rights.md)
- [Ch 32 技術債的預算談法](./32-tech-debt-budget.md)
- [Ch 33 平台團隊：什麼時候該有，怎麼知道有用](./33-platform-teams.md)
- [Ch 34 預算與人力計畫：把組織換算成現金](./34-budget-headcount-plan.md)
- [Ch 35 自建、外購與外包：人力面的帳](./35-outsourcing-people-side.md)
- [Ch 36 與產品、業務的關係：誰替承諾負責](./36-product-and-business.md)
- [練習 E：一頁技術策略與一份年度人力預算](./practice-e-strategy-and-budget.md)

### Part 6 — 變革與高位（Ch 37–42）
- [Ch 37 變革與重組：改組織圖之前先改什麼](./37-change-and-reorg.md)
- [Ch 38 裁減：最後的選項，以及怎麼把它做對](./38-layoffs.md)
- [Ch 39 事故中的領導者：站在哪裡、說什麼、什麼時候閉嘴](./39-leading-in-incidents.md)
- [Ch 40 對執行長與董事會溝通](./40-exec-and-board.md)
- [Ch 41 CTO 角色：同一個職稱，在不同規模是不同工作](./41-cto-role-by-stage.md)
- [Ch 42 接班與下一步：讓組織不需要你](./42-succession-and-next-role.md)
- [Final Project：接任 CTO：工程組織方案包](./final-project-first-180-days.md)

## 學習方式建議

1. **先寫下你的決定，再看後面的發展**：每次看到「你會怎麼做」就停下來寫一筆決策紀錄，附機率與回看日。讀完一個 Part 回頭對答案。
2. **逐字稿要唸出來**：對話那幾章用眼睛讀會覺得理所當然，找人對練才知道哪一句說不出口。
3. **走 PO 的人**優先讀 Part 0、1、4、5，再挑 Ch 16、20、40；**走 CTO 的人**照順序讀，Part 2 不要跳過，那是最多人沒準備好的部分。
4. **把方法搬回自己的團隊時先問隱私**：考績、薪資、問卷的原始資料不要放進個人電腦或外部服務。

## 資料與限制

- 公司、人物、逐字稿與所有數字都是虛構或合成的，用來示範方法，不能證明真實世界的主張。`lab/answers/` 列出埋好的訊號，做完練習 E 再看。
- PO 與 CTO 各需要哪些能力，是本課作者的判斷，不是業界標準。
- 台灣法規內容附查證日期，不是法律意見。遇到真的解僱、裁減或申訴，請找法務與主管機關。

## 精選資料庫

- **[DORA — Software delivery performance metrics](https://dora.dev/guides/dora-metrics/)**
  - 五個交付指標的現行定義與七個常見誤用；Ch 25、26 使用
- **[Will Larson — Irrational Exuberance](https://lethain.com/sizing-engineering-teams/)**
  - 團隊規模、技術策略、工程主管工作的實務文章；經驗法則居多，適合拿來對照自己的處境；Ch 22、30、41
- **[Understand team effectiveness](https://rework.withgoogle.com/intl/en/guides/understand-team-effectiveness)**（Google re:Work）
  - 180 個團隊的內部研究，連哪些因素沒有關聯都寫出來；Ch 9、22
- **[勞動基準法](https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=N0030001)**（全國法規資料庫）
  - Ch 12、14、15、37、38 的條文以這裡為準；修法很頻繁，用之前重新查一次
- **[The Engineer/Manager Pendulum](https://charity.wtf/2017/05/11/the-engineer-manager-pendulum/)** — Charity Majors
  - 主張管理是換職業而不是升遷，立場鮮明；Ch 3、42

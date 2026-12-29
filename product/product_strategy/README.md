# 產品策略與商業模式學習筆記：證據不完整時，選一條路並說得出放棄什麼

> 給有工程底子、做過幾年 PM，接下來想往 PO、產品主管或 CTO 走的人。

這門課跟著一家虛構的排班 SaaS「晴班」走完一次年度策略：現金能撐 15 個月，六位主管手上各有一個真的數字，指向六條不同的路。你會用 Python 重算市場規模、定價、留存、單位經濟、投資組合與現金情境，最後交出一份董事會看得懂、一年後推得翻的策略包。

## 為什麼學這個？

- **真的數字也會把你帶錯路**：全公司的 LTV/CAC 是 3.7，看起來健康；拆開之後，一群客戶剛好打平，另一群撐起了平均。這門課的資料裡埋了 19 個這種地方。
- **策略是放棄的紀錄**：每一條路單獨看幾乎都划得來，全部加起來最少也要預算的 2.7 倍。學會寫下不做什麼，以及什麼情況會回來。
- **往上走之後，對話換了語言**：和財務主管談回收期，和業務談折扣與承諾，和董事會談現金與風險。這些語言有口徑，也有常見的騙局。

## 先修知識

- 做過產品工作（程度：寫過需求、排過優先順序）
- 看得懂 Python 短腳本（程度：能改參數再執行）
- 沒有也沒關係的：會計、統計、投資經驗；用到時會從頭說明
- 建議先翻過：[ai_pm](../../ai/ai_pm/README.md) 的 Ch 9、14、18、26、38，與 [ux_leadership](../ux_leadership/README.md) 的 Ch 21、25、26、38。本課會連回去，不重講

## 課程地圖

### Part 0 — 全貌與現況（Ch 0–2）
- [Ch 0 環境搭建：晴班的資料與一個不存在的平均客戶](./00-environment-setup.md)
- [Ch 1 全貌：六個真的數字，六條不同的路](./01-strategy-overview.md)
- [Ch 2 案例現況：晴班的一張現況表](./02-case-and-baseline.md)

### Part 1 — 診斷與選擇（Ch 3–8）
- [Ch 3 策略診斷與方針：先說出困難在哪裡](./03-diagnosis-guiding-policy.md)
- [Ch 4 市場規模：TAM、SAM、SOM 與它的騙局](./04-market-sizing.md)
- [Ch 5 區隔與理想客戶：平均值裡住著四種人](./05-segmentation-icp.md)
- [Ch 6 競爭與替代方案：最強的對手是不換](./06-competition-alternatives.md)
- [Ch 7 定位：選一個自己會贏的比較](./07-positioning.md)
- [Ch 8 價值主張：把好處換算到客戶的帳上](./08-value-proposition.md)
- [練習 A：選一個區隔：寫出診斷、對手與放棄的人](./practice-a-choose-segment.md)

### Part 2 — 定價與包裝（Ch 9–14）
- [Ch 9 定價的邏輯：成本、競爭與價值](./09-pricing-logic.md)
- [Ch 10 價格敏感度研究：四個問題能說什麼](./10-price-sensitivity-research.md)
- [Ch 11 聯合分析：讓客戶做取捨，再打折看答案](./11-conjoint-analysis.md)
- [Ch 12 包裝與計價單位：按店、按人還是按用量](./12-packaging-value-metric.md)
- [Ch 13 折扣與報價紀律：季末那一成去了哪裡](./13-discounting.md)
- [Ch 14 調價：舊客戶怎麼辦](./14-price-changes.md)
- [練習 B：定價提案：一份問卷、一份報價紀錄與一個要漲價的主管](./practice-b-pricing-proposal.md)

### Part 3 — 單位經濟與成長（Ch 15–22）
- [Ch 15 單位經濟：一個客戶到底賺不賺](./15-unit-economics.md)
- [Ch 16 留存與世代分析：流失率下降不一定是好消息](./16-retention-cohorts.md)
- [Ch 17 LTV/CAC 的誤用：3:1 從哪裡來](./17-ltv-cac-misuse.md)
- [Ch 18 產品市場契合：36% 代表什麼](./18-product-market-fit.md)
- [Ch 19 成長迴圈：漏斗看不到的那一段](./19-growth-loops.md)
- [Ch 20 產品帶動與業務帶動：一家公司兩套動作](./20-plg-vs-sales-led.md)
- [Ch 21 擴張與淨留存：118% 是怎麼算出來的](./21-expansion-nrr.md)
- [Ch 22 AI 產品的成本結構：每用一次都要付錢](./22-ai-cost-pricing.md)
- [練習 C：單位經濟體檢：拆開一張漂亮的投資人簡報](./practice-c-unit-economics-audit.md)

### Part 4 — 組合、路線與生態（Ch 23–27）
- [Ch 23 產品組合與投資分配：600 萬放在哪裡](./23-portfolio-allocation.md)
- [Ch 24 北極星與目標：一個指標能帶多少人](./24-north-star-goals.md)
- [Ch 25 Roadmap 與承諾：已經答應出去的七成](./25-roadmap-commitments.md)
- [Ch 26 平台與生態：夥伴什麼時候變成對手](./26-platform-ecosystem.md)
- [Ch 27 國際化：14 家試行客戶證明了什麼](./27-internationalization.md)
- [練習 D：組合與 roadmap：承諾、預算與人都不夠](./practice-d-portfolio-roadmap.md)

### Part 5 — 上市、財務與情境（Ch 28–35）
- [Ch 28 上市：不是按下發布的那一天](./28-go-to-market-launch.md)
- [Ch 29 上線後判讀：使用店數沒掉，問題在哪裡](./29-post-launch-reading.md)
- [Ch 30 競爭回應：對手降價了，要不要跟](./30-competitive-response.md)
- [Ch 31 停損與下架產品：徵才該不該收](./31-stop-loss-sunset.md)
- [Ch 32 財務報表：產品主管要看懂的三件事](./32-financial-statements.md)
- [Ch 33 產品損益：換一種分攤，賺錢變賠錢](./33-product-pnl.md)
- [Ch 34 情境與敏感度分析：哪個假設最要緊](./34-scenarios-sensitivity.md)
- [Ch 35 投資案：分段下注與要相信什麼](./35-investment-case.md)
- [練習 E：一條產品線的去留：財務、情境與下架計畫](./practice-e-launch-or-sunset.md)

### Part 6 — 說服與角色（Ch 36–40）
- [Ch 36 談判：先知道談不成怎麼辦](./36-negotiation.md)
- [Ch 37 跨部門決策：每個人都對，還是要選](./37-cross-functional-decisions.md)
- [Ch 38 董事會與高層簡報：先說要對方決定什麼](./38-executive-board-communication.md)
- [Ch 39 從 PO 到產品主管：工作換了什麼](./39-po-to-product-leader.md)
- [Ch 40 策略的節奏：什麼時候該改變主意](./40-strategy-cadence.md)
- [Final Project：晴班 2027 年策略包：選一條路，寫下放棄什麼](./final-project-strategy-package.md)

## 學習方式建議

1. **先猜，再執行**：每支腳本跑之前寫下你預期的數字。猜錯的地方最值得停下來。
2. **每一章都寫一句放棄**：讀完用一句話寫「照這章的結論，晴班該放棄什麼」。寫不出來就再讀一次。
3. **換成自己的公司**：把每章最小的那張表拿去填你手上的產品。填不出來的格子，就是下一次該去問人的問題。
4. **答案留到練習 E 之後**：`lab/answers/` 與 `lab/tools/check_traps.py` 會列出資料裡全部的陷阱，先看就少了自己發現的機會。

## 資料與限制

- 晴班的公司、人物、客戶與所有數字都是虛構或合成的，只能示範方法，不能證明真實世界會怎樣。
- 引用真實公司時只用公開的一手文件，並附查證日期。
- 財務、法規與稅務的內容不是專業意見。PO 與 CTO 各該會什麼，是本課作者的判斷，不是業界標準。
- 本課不教單一 AI 功能的 PRD 與評測（[ai_pm](../../ai/ai_pm/README.md)）、體驗的商業價值（[ux_leadership](../ux_leadership/README.md)）、從投資人角度看產業（[industry_analysis](../../soft_skills/industry_analysis/README.md)）。

## 精選資料庫

- **《Good Strategy/Bad Strategy》** — Richard Rumelt（2011）
  - 診斷、方針、連貫的行動；Ch 1、Ch 3 的骨架
- **[SaaS Metrics 2.0](https://www.forentrepreneurs.com/saas-metrics-2/)** — David Skok
  - 訂閱生意的單位經濟怎麼算、為什麼要分區隔看；Ch 15–17、21 使用
- **[How to Project Customer Retention](https://brucehardie.com/papers/021)** — Fader 與 Hardie（2007）
  - 為什麼一群客戶的流失率會自己下降；Ch 16 的底層機制
- **[How Superhuman Built an Engine to Find Product/Market Fit](https://review.firstround.com/how-superhuman-built-an-engine-to-find-product-market-fit/)** — Rahul Vohra
  - 把契合變成可以追蹤的數字，也能看到換了母體之後數字怎麼變；Ch 18 使用
- **[2016 Letter to Shareholders](https://www.aboutamazon.com/news/company-news/2016-letter-to-shareholders)** — Jeff Bezos
  - 資訊不完整時怎麼決定、什麼決定可以反悔；Ch 1、Ch 37 使用

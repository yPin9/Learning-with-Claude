# 系統設計與技術決策學習筆記：怎麼選、怎麼說明取捨、怎麼知道選錯了

> 給有工程底子、做過 PM，接下來想往 PO 或 CTO 發展的人。目標是能判斷、能質疑、能做決定，並且動手驗證。

這門課不是元件百科。快取、佇列、分割、微服務都會講，但每一個都從一個要做的決定開始：現在需要嗎、還有哪些選法、各付出什麼、怎麼知道選錯了。全課跟著同一個虛構產品走：包裹追蹤平台「到哪了」，平日很閒，檔期會塞，手上還有一張不知道該不該接的大合約。

## 為什麼學這個？

- **多數架構爭論缺的是數字**：「要不要加快取」吵一小時，不如先算五分鐘。Ch 1 的例子裡，最直覺的答案在客戶變多之後第一個失效。
- **決定會活得比做決定的人久**：七年前合理的選擇，今天可能是最大的瓶頸。這門課教你把理由、假設和回頭的條件一起留下來。
- **往上走之後，你要替技術決定負責，也要講得清楚**：對工程師講取捨，對執行長講後果，對候選人出題。三種都會練。

## 先修知識

- 看得懂 Python 短腳本與基本 SQL（程度：能改參數再執行、寫得出 `JOIN`）
- 知道網站大致怎麼運作（程度：瀏覽器、應用主機、資料庫各做什麼）
- 沒有也沒關係的：分散式系統理論、雲端證照、大流量經驗
- 想看底層機制時：[distributed_systems](../distributed_systems/README.md)（一致性、共識、分片機制）、[database_internals](../../databases/database_internals/README.md)（索引、交易、儲存引擎）、[spec_driven_development](../../ai/spec_driven_development/README.md)（需求與領域邊界）。本課會連過去，不重講

## 課程地圖

### Part 0 — 全貌與現況（Ch 0–2）
- [Ch 0 環境搭建：uv、SQLite 與一個先被懷疑過的模擬器](./00-environment-setup.md)
- [Ch 1 系統設計全貌：五個問題，走到一個可以反悔的決定](./01-decision-map.md)
- [Ch 2 貫穿案例與現況：平日很閒、檔期會塞的包裹追蹤平台](./02-case-and-baseline.md)

### Part 1 — 把需求變成數字（Ch 3–8）
- [Ch 3 品質屬性情境：把「要快、要穩、要即時」寫成可以驗收的句子](./03-quality-attribute-scenarios.md)
- [Ch 4 粗估：先算出量級，再說誤差有多大](./04-estimation.md)
- [Ch 5 延遲與吞吐：平均值把最慘的那一群人藏起來](./05-latency-and-percentiles.md)
- [Ch 6 排隊的直覺：為什麼八成滿之後會突然變慢](./06-queueing-intuition.md)
- [Ch 7 一台機器能走多遠：找到瓶頸，再談分散](./07-single-machine-headroom.md)
- [Ch 8 一致性需求從業務問出來：哪些晚一點沒關係，哪些錯一塊都不行](./08-consistency-from-business.md)
- [練習 A：把一份合約附件變成設計輸入](./practice-a-contract-to-design-inputs.md)

### Part 2 — 資料與狀態（Ch 9–17）
- [Ch 9 資料模型：先列查詢，再畫表](./09-data-modeling-access-patterns.md)
- [Ch 10 儲存選擇：關聯式資料庫夠用到哪裡](./10-choosing-storage.md)
- [Ch 11 快取值不值得：命中率由流量決定](./11-caching-worth-it.md)
- [Ch 12 快取失效與驚群：舊資料要舊多久、過期那一秒誰去算](./12-cache-invalidation-stampede.md)
- [Ch 13 佇列與非同步：把「現在做完」換成「保證會做」](./13-queues-async.md)
- [Ch 14 資料會不會掉：outbox、順序、去重與對帳](./14-outbox-reconciliation.md)
- [Ch 15 分割與熱點：切哪一個鍵，決定誰會塞住](./15-partitioning-hotspots.md)
- [Ch 16 多租戶：共用到什麼程度，怎麼證明彼此碰不到](./16-multi-tenancy.md)
- [Ch 17 資料生命週期：保留、封存與真的刪掉](./17-data-lifecycle.md)
- [練習 B：替包裹事件設計儲存、快取與佇列](./practice-b-shipment-data-design.md)

### Part 3 — 邊界與演進（Ch 18–26）
- [Ch 18 API 契約：錯誤、分頁、冪等與限流都是產品決定](./18-api-contract.md)
- [Ch 19 API 相容與演進：改了一個字，誰會壞掉](./19-api-evolution.md)
- [Ch 20 單體、模組化單體與服務切分：先看什麼東西一起改](./20-monolith-and-services.md)
- [Ch 21 同步呼叫、事件與流程協調：一件事跨過三個服務怎麼做完](./21-sync-events-coordination.md)
- [Ch 22 外部依賴：別人慢的時候，不要一起陪葬](./22-external-dependencies.md)
- [Ch 23 可用性與故障域：99.9% 要付多少錢](./23-availability-failure-domains.md)
- [Ch 24 不停機改資料結構：擴張、遷移、收縮](./24-schema-change-zero-downtime.md)
- [Ch 25 漸進替換舊系統：每一步都能停下來，也能退回去](./25-strangler-replacement.md)
- [Ch 26 雙寫、回填與切換：兩份資料怎麼證明一樣](./26-dual-write-backfill.md)
- [練習 C：替換七年的匯入器](./practice-c-legacy-importer-migration.md)

### Part 4 — 錢、風險與選擇（Ch 27–31）
- [Ch 27 自建、外購與開源：把離開的成本也算進去](./27-build-buy-open-source.md)
- [Ch 28 雲端帳單：找出是什麼讓它長大](./28-cloud-bill.md)
- [Ch 29 單位成本：每件包裹賺多少，誰在賠錢](./29-unit-cost.md)
- [Ch 30 安全與隱私的設計輸入：在畫圖的時候就問](./30-security-privacy-inputs.md)
- [Ch 31 技術選型：評分表怎麼騙人，可逆性怎麼救你](./31-technology-selection.md)
- [練習 D：通知服務：自建、外購，還是先不要動](./practice-d-notification-build-or-buy.md)

### Part 5 — 讓決定留得下來（Ch 32–37）
- [Ch 32 ADR：寫給兩年後不在場的人](./32-adr.md)
- [Ch 33 架構圖：一張圖回答一個問題](./33-architecture-diagrams.md)
- [Ch 34 設計文件與架構評審：在便宜的時候找到貴的錯](./34-design-docs-architecture-review.md)
- [Ch 35 架構的適應度檢查：讓規則自己會叫](./35-fitness-functions.md)
- [Ch 36 技術雷達與標準化：哪些要統一，哪些放手](./36-tech-radar-standardization.md)
- [Ch 37 怎麼知道選錯了：假設、觸發條件與回頭](./37-knowing-you-were-wrong.md)
- [練習 E：一份經得起評審的設計文件](./practice-e-reviewable-design-doc.md)

### Part 6 — 說服與面試（Ch 38–41）
- [Ch 38 向非技術主管說明技術決定：講後果、選項和時限](./38-explaining-to-executives.md)
- [Ch 39 系統設計面試（應試）：45 分鐘怎麼走](./39-interview-candidate.md)
- [Ch 40 兩題走一遍：搶票與短網址，同一套問法](./40-interview-two-problems.md)
- [Ch 41 系統設計面試（出題與評分）：題目要能分辨人](./41-interview-interviewer.md)
- [練習 F：模擬面試：同一題，坐兩邊](./practice-f-mock-interview.md)
- [Final Project：架構決策包：接不接這張合約，接了怎麼活過第一個檔期](./final-project-architecture-decision-package.md)

## 學習方式建議

1. **先猜，再執行**：每章的腳本跑之前，把你預期的數字寫下來。差最多的那一個最值得停下來想。
2. **改假設，不要只看結論**：腳本開頭的常數都能改。把「剩四成」改成「剩六成」，看答案什麼時候翻盤。
3. **帶自己的系統來**：每章的動手練習都有一題要用你工作中的系統。算不出來的那一格，就是下週要去量的東西。
4. **趕時間的讀法**：想做決定的先讀 Ch 1、3、4、8、27、31、37、38；準備面試的讀 Ch 1、4–6、9–15、39–41。

## 資料與限制

- 公司、人物、物流商、價格與流量全部是虛構或合成的，用來示範方法，不能當成真實世界的證據。模擬器用來比較選項，不能預測正式環境的毫秒數。
- 法規內容附查證日期，不是法律意見。監測、值班與事故處理、組織管理、產品定價不在這門課的範圍。

## 精選資料庫

- **[《Designing Data-Intensive Applications》第二版](https://martin.kleppmann.com/2026/03/24/designing-data-intensive-applications-2e.html)** — Martin Kleppmann、Chris Riccomini（O'Reilly，2026）
  - Part 2 與 Part 3 的主要參考書；連結是作者的介紹頁
- **[The Amazon Builders' Library：Caching challenges and strategies](https://aws.amazon.com/builders-library/caching-challenges-and-strategies/)**
  - 從營運經驗談快取什麼時候會害人；同一系列還有佇列積壓與租戶隔離，Ch 12、13、16 會指到
- **[Google SRE Workbook：Non-Abstract Large System Design](https://sre.google/workbook/non-abstract-design/)**
  - 示範怎麼邊算邊設計；Ch 4、Ch 39 使用
- **[Documenting Architecture Decisions](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions)** — Michael Nygard（2011）
  - ADR 的原始文章，本身就用 ADR 的格式寫成；Ch 32 使用
- **[Choose Boring Technology](https://mcfunley.com/choose-boring-technology)** — Dan McKinley
  - 為什麼「大家都會、已經知道怎麼壞」是很大的優點；Ch 31、36 使用
- **[In defense of simple architectures](https://danluu.com/simple-architectures/)** — Dan Luu
  - 一家公司用單體撐到很大規模的第一手說明，也誠實寫出後來在哪裡付出代價；Ch 7、20 使用

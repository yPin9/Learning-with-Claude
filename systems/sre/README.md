# 維運與可靠性（SRE）學習筆記：多可靠才夠、壞掉怎麼處理、怎麼不再壞同一次

> 給有工程底子、做過 PM，接下來想往 PO 或 CTO 發展的人。目標是能判斷可靠性該投資到哪裡、能在事故中下決定，也能動手驗證團隊的說法。

全課跟著一家虛構的票務公司「開演票務」走。它一年出了 26 起事故，其中一場開賣停擺 47 分鐘，而月報寫著可用率 99.88%。每個主張都有可以在自己電腦上重跑的程式：虛擬時間的事故模擬器、可以注入故障的小服務、壓測器，以及 Part 6 的本機 Kubernetes 叢集。

## 為什麼學這個？

- **可靠性是一個可以談判的數字**：「要更穩」沒有人反對，也沒有人知道做到哪裡該停。這門課教你把它變成目標、預算和一條寫下來的規則。
- **事故裡最自然的反應常常是錯的**：加機器、多重試、重啟，都可能讓事情更糟。先在模擬裡看過，正式環境發生時才不會照直覺做。
- **從 PM 走向 PO 或 CTO，事故會變成你的責任**：誰指揮、怎麼對外說、檢討之後誰真的去做，都是管理決定，不能只交給值班的工程師。

## 先修知識

- 看得懂 Python 短腳本（程度：能改參數再執行）
- 知道 HTTP 狀態碼、資料庫、快取各是什麼。不會 Kubernetes、Prometheus 或統計都沒關係
- 可以搭配：[distributed_systems](../distributed_systems/README.md)（一致性與共識）、[system_design](../system_design/README.md)（架構選擇與估算）、[engineering_leadership](../../soft_skills/engineering_leadership/README.md)（團隊與領導）

## 課程地圖

走 PO 的人優先讀 Part 1、Part 3 與 Ch 27、30、43、44；走 CTO 的人建議全部讀，Part 6 可以先略過實作。

### Part 0 — 全貌與現況（Ch 0–2）
- [Ch 0 環境搭建：Python、小服務、壓測器與選配的叢集](./00-environment-setup.md)
- [Ch 1 SRE 全貌：可靠到什麼程度才夠](./01-sre-overview.md)
- [Ch 2 貫穿案例與可靠性現況：開演票務的二十六起事故](./02-case-and-baseline.md)

### Part 1 — 多可靠才夠（Ch 3–7）
- [Ch 3 可靠性與成本：多一個九要付多少](./03-reliability-and-cost.md)
- [Ch 4 選 SLI：從使用者的旅程找量測點](./04-choosing-slis.md)
- [Ch 5 訂 SLO：目標、時間窗與開賣日](./05-setting-slos.md)
- [Ch 6 錯誤預算政策：超支的時候誰停下來](./06-error-budget-policy.md)
- [Ch 7 依賴與單點：可用率怎麼相乘](./07-dependencies-spof.md)
- [練習 A：SLO 與錯誤預算政策：說服三個意見不同的人](./practice-a-slo-and-policy.md)

### Part 2 — 看見：量測與告警（Ch 8–13）
- [Ch 8 指標：counter、histogram 與百分位的陷阱](./08-metrics-and-percentiles.md)
- [Ch 9 基數與可觀測性成本：一個標籤弄垮監控](./09-cardinality-cost.md)
- [Ch 10 日誌與追蹤：從一張告警走到一個請求](./10-logs-and-traces.md)
- [Ch 11 儀表板：三十秒內回答哪裡壞了](./11-dashboards.md)
- [Ch 12 燃燒率告警：多窗口怎麼兼顧快與準](./12-burn-rate-alerts.md)
- [Ch 13 告警疲勞：每一次叫醒人都要值得](./13-alert-fatigue.md)
- [練習 B：告警改版：重放八週的呼叫](./practice-b-alert-redesign.md)

### Part 3 — 壞掉時怎麼處理（Ch 14–20）
- [Ch 14 值班制度：人撐得住嗎](./14-on-call.md)
- [Ch 15 事故指揮：角色、節奏與交接](./15-incident-command.md)
- [Ch 16 診斷與止血：先恢復，再找原因](./16-triage-and-mitigation.md)
- [Ch 17 對外溝通：狀態頁與每十五分鐘的更新](./17-incident-communication.md)
- [Ch 18 事故檢討：無責的用途與限制](./18-postmortems.md)
- [Ch 19 行動項與事故資料：為什麼同一種事故又來了](./19-action-items-and-incident-data.md)
- [Ch 20 執行手冊：半夜三點也能照做](./20-runbooks.md)
- [練習 C：事故桌上演練：指揮、更新與檢討](./practice-c-incident-tabletop.md)

### Part 4 — 過載與故障隔離（Ch 21–28）
- [Ch 21 排隊與過載：為什麼不能把機器用滿](./21-queueing-and-overload.md)
- [Ch 22 逾時與期限：等多久才放棄](./22-timeouts-and-deadlines.md)
- [Ch 23 重試風暴與亞穩態：觸發因素走了，事故還在](./23-retries-and-metastability.md)
- [Ch 24 斷路器與隔艙：讓壞掉的只壞一塊](./24-breakers-and-bulkheads.md)
- [Ch 25 限流、卸載與降級：選擇要辜負誰](./25-rate-limiting-and-shedding.md)
- [Ch 26 壓測：協調遺漏與說謊的百分位](./26-load-testing.md)
- [Ch 27 容量規劃與成本：開賣要幾台，平常付多少](./27-capacity-and-cost.md)
- [Ch 28 混沌演練：在上班時間把它弄壞](./28-chaos-engineering.md)
- [練習 D：撐過開賣：把一次連鎖故障救回來](./practice-d-survive-the-onsale.md)

### Part 5 — 變更與復原（Ch 29–35）
- [Ch 29 發布策略與回滾：讓壞版本只碰到少數人](./29-release-strategies.md)
- [Ch 30 設定變更與功能開關：沒有經過部署的部署](./30-config-and-flags.md)
- [Ch 31 資料庫變更：先加、再搬、最後刪](./31-database-changes.md)
- [Ch 32 到期類事故：憑證、金鑰、網域與額度](./32-expiry-incidents.md)
- [Ch 33 備份與還原演練：沒有還原過就不算有備份](./33-backup-and-restore.md)
- [Ch 34 災難復原目標：RTO、RPO 與要付的錢](./34-disaster-recovery.md)
- [Ch 35 多區域取捨：備援本身也會壞](./35-multi-region.md)
- [練習 E：變更與復原演練：刪錯資料的那個下午](./practice-e-change-and-recovery.md)

### Part 6 — 在 Kubernetes 上維運（Ch 36–41，需要本機叢集）
- [Ch 36 調和迴圈：Kubernetes 怎麼讓現況靠近期望](./36-reconciliation-loops.md)
- [Ch 37 資源請求與限制：排程、節流與記憶體不足](./37-requests-limits-scheduling.md)
- [Ch 38 探針與優雅關閉：什麼時候算活著、什麼時候能接客](./38-probes-and-shutdown.md)
- [Ch 39 滾動更新與回滾：壞版本推到一半會怎樣](./39-rolling-updates.md)
- [Ch 40 節點排空、PDB 與驅逐：自願的中斷和不自願的中斷](./40-drain-pdb-eviction.md)
- [Ch 41 叢集升級：版本差距、淘汰的 API 與升級順序](./41-cluster-upgrades.md)
- [練習 F：在叢集上守住 SLO：發布、排空與故障各來一次](./practice-f-slo-on-a-cluster.md)

### Part 7 — 組織與決策（Ch 42–45）
- [Ch 42 Toil 與自動化：哪些雜務值得消滅](./42-toil-and-automation.md)
- [Ch 43 生產就緒審查：上線前要回答的問題](./43-production-readiness.md)
- [Ch 44 AI 功能的可靠性：回了 200，答案是錯的](./44-ai-feature-reliability.md)
- [Ch 45 SRE 組織模式：誰寫、誰值班、誰有權喊停](./45-sre-org-models.md)
- [Final Project：可靠性計畫：跨年開賣季之前的九十天](./final-project-reliability-plan.md)

## 學習方式建議

1. **先預測，再執行，再弄壞**：先寫下你猜的數字，猜錯的地方最值得停下來。會變紅的檢查才算檢查。
2. **讀公開的事故報告**：每章都引用至少一份原始報告。先遮住「我們做了什麼改善」，自己寫三個行動項再對照。
3. **帶回自己的系統**：最後一題一定是你公司的系統。沒有這一步，學到的是開演的故事，不是能力。

## 資料與限制
- 公司、人物與所有數字都是虛構或合成的，用來示範方法，不能當成真實世界的證據。模擬用的是假設的參數，說明機制，不預測你的系統在哪個流量會倒。PO 與 CTO 各該會什麼，是本課作者的判斷。版本與規範附查證日期，沒有實測的指令會標明「未實測」。

## 精選資料庫

- **[Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/)**（Google，2016，免費線上版）
  - 觀念的出處；第 3、4、6、14、15、21、22 章和本課關係最近。書中的規模與編制不要照抄
- **[The Site Reliability Workbook](https://sre.google/workbook/table-of-contents/)**（Google，2018，免費線上版）
  - 實作與範例文件；燃燒率告警、錯誤預算政策、SRE 團隊的發展階段以這本為準
- **[Amazon Builders' Library](https://aws.amazon.com/builders-library/)**
  - 逾時、重試、卸載、靜態穩定的實務文章；Part 4、Part 5 使用
- **[Kubernetes 官方文件](https://kubernetes.io/docs/concepts/)** 與 **[Prometheus 官方文件](https://prometheus.io/docs/introduction/overview/)**
  - 行為與預設值以這兩份為最終依據；Part 2、Part 6 使用

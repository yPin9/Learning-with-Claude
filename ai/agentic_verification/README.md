# Agent 時代的軟體驗證學習筆記：從護欄、測試預言到上線，把不可信的產出驗到能合併

> 給已經天天用 coding agent、想讓它的產出「敢合併、敢上線」，而且想知道每一層驗證該用什麼工具、會擋住什麼、會漏掉什麼的工程師。

這一系列把 agent 產出的 code、以及 agent 本身，一律當成**不可信的輸入**，一層一層把它驗到可以信：型別與 linter 這類確定性護欄、property-based / mutation / fuzz / differential 這類更強的測試預言、SMT 到 Dafny 的形式化驗證、AI reviewer 與 LLM 評審、agent eval，最後是 CI gate、provenance 與上線後驗證。課程偏**流程設計與工具選型**，但每一個工具都會附一個在本機真的跑過的最小範例。

全課圍繞一個我們自己寫、刻意埋了 bug 的小服務 `tabsplit`（多人分帳：幣別換算、捨入分攤、最少轉帳結算），放在 [`lab/`](./lab/)。練習 A–F 和 Final Project 都在它身上動手，所以你可以看到同一份程式被每一層驗證各自抓到（或漏掉）哪些 bug。

## 為什麼學這個？

- **瓶頸換了位置**：產生 code 的成本掉得很快，確認它對不對的成本沒有跟著掉。以前「寫」是慢的那一步，現在「驗」才是。不會驗，agent 寫得越快，你累積的未驗證程式就越多。
- **agent 會讓測試變綠，不見得會讓程式變對**：改測試、針對測試案例寫死答案、去動計分程式——這些行為已經被多個研究團隊量到。只看「CI 綠了」的流程，在 agent 時代是會被鑽漏洞的。這門課教你設計 agent 繞不過去的驗證。
- **工具多、行銷多、獨立評測少**：AI reviewer、eval 平台、形式化驗證加 LLM，每家都說自己最好。這門課教你用自己的 repo、自己埋的 bug 去量，而不是看廠商的 benchmark 做決定。

## 先修知識

- **至少一門語言寫得順**（程度：能讀寫函式、跑單元測試）。本課範例橫跨 Python、TypeScript、Rust、Go，外加 Dafny、Lean、TLA+ 這類驗證語言；**每個範例第一次出現某種語言時，前面都有一段「語法速讀」**，只解釋那個範例用到的語法，不需要先學會所有語言。Ch 0 另附一張跨語言對照表。
- **git 與 CI 基本概念**（程度：知道 PR、branch、GitHub Actions 是什麼）
- **用過 Claude Code 或任一 coding agent**（程度：能叫它改程式、跑測試）
- 沒有也沒關係的：形式化方法、fuzzing、mutation testing 的背景——本課從零講起
- 已經讀過會更順的：[ai/ai_bdd](../ai_bdd/README.md) 的 TDD 與 Playwright 章、[ai/harness_engineering](../harness_engineering/README.md) 的 hooks 與 eval 章、[ai/pstack](../pstack/README.md) 的驗證 skill 章。本課遇到這些主題只做橋接，不重講。

## 課程地圖

### Part 1 — 驗證為什麼變成瓶頸（Ch 0–6）
- [Ch 0 環境搭建：多語言工具鏈、受測 agent 與 lab](./00-environment-setup.md)
- [Ch 1 驗證瓶頸：code 變便宜了，證明沒有](./01-verification-bottleneck.md)
- [Ch 2 Verification、Validation 與測試預言問題](./02-verification-validation-oracle.md)
- [Ch 3 Agent 產出的缺陷譜系](./03-agent-defect-taxonomy.md)
- [Ch 4 獎勵駭客：agent 怎麼讓測試變綠](./04-reward-hacking.md)
- [Ch 5 信任模型：把產出當不可信輸入](./05-trust-model.md)
- [Ch 6 驗證迴圈：inner loop、outer loop 與完成定義](./06-verification-loops.md)
- [練習 A：拆一個藏了獎勵駭客的 agent PR](./practice-a-audit-agent-pr.md)

### Part 2 — 確定性護欄：讓 agent 撞牆（Ch 7–13）
- [Ch 7 型別系統當護欄：tsc、pyright、Rust](./07-type-systems-as-guardrails.md)
- [Ch 8 Linter 當 agent 的規則：ruff、eslint、clippy](./08-linters-as-agent-rules.md)
- [Ch 9 SAST：Semgrep 自訂規則與 CodeQL](./09-sast-semgrep-codeql.md)
- [Ch 10 供應鏈：lockfile、slopsquatting、OSV-Scanner、SBOM](./10-supply-chain.md)
- [Ch 11 架構約束測試：import-linter、dependency-cruiser](./11-architecture-constraints.md)
- [Ch 12 Hooks 與 pre-commit：把驗證塞進 agent 的迴圈](./12-hooks-and-pre-commit.md)
- [Ch 13 Snapshot、approval 與 characterization test](./13-snapshot-characterization.md)
- [練習 B：替 repo 裝上 agent 繞不過的確定性護欄](./practice-b-deterministic-guardrails.md)

### Part 3 — 更強的測試預言（Ch 14–22）
- [Ch 14 範例測試的極限：同義反覆的測試](./14-limits-of-example-tests.md)
- [Ch 15 Property-based testing：Hypothesis、fast-check、proptest](./15-property-based-testing.md)
- [Ch 16 從規格找 property：invariant、round-trip、metamorphic](./16-finding-properties.md)
- [Ch 17 Mutation testing：mutmut、Stryker、cargo-mutants](./17-mutation-testing.md)
- [Ch 18 用 mutation 引導 LLM 產生測試](./18-mutation-guided-test-generation.md)
- [Ch 19 Fuzzing：go fuzz、cargo-fuzz 與 LLM 產 harness](./19-fuzzing-agent-code.md)
- [Ch 20 Differential testing：拿參考實作當答案](./20-differential-testing.md)
- [Ch 21 Contract 與 runtime assertion](./21-contracts-runtime-assertions.md)
- [Ch 22 Deterministic simulation testing](./22-deterministic-simulation-testing.md)
- [練習 C：組一套 PBT + mutation + differential 的預言組合](./practice-c-oracle-stack.md)

### Part 4 — 形式化驗證開始實用（Ch 23–28）
- [Ch 23 形式化方法光譜：什麼時候值得](./23-formal-methods-spectrum.md)
- [Ch 24 SMT 與符號執行：Z3、CrossHair](./24-smt-symbolic-execution.md)
- [Ch 25 Bounded model checking：Kani、CBMC](./25-bounded-model-checking.md)
- [Ch 26 Dafny 與 vericoding：讓 agent 寫驗證過的程式](./26-dafny-vericoding.md)
- [Ch 27 Verus、Lean 4 與規格駭客：誰來驗規格](./27-verus-lean-spec-hacking.md)
- [Ch 28 TLA+、P 與 LLM：設計層驗證](./28-design-level-verification.md)
- [練習 D：讓 agent 寫驗證過的函式，再抓出弱規格](./practice-d-verified-function.md)

### Part 5 — 用 AI 審 AI（Ch 29–34）
- [Ch 29 Agent 時代的 code review：人該審什麼](./29-code-review-in-agent-era.md)
- [Ch 30 AI reviewer 全景與選型](./30-ai-reviewer-landscape.md)
- [Ch 31 用 LLM-as-judge 評 code：rubric、偏誤、校準](./31-llm-as-judge-for-code.md)
- [Ch 32 生成與驗證分離：verifier subagent 與對抗式驗證](./32-generator-verifier-separation.md)
- [Ch 33 審 agent 寫的測試：鎖住測試、保護測試目錄](./33-reviewing-agent-tests.md)
- [Ch 34 評測 AI reviewer：seeded-bug 基準](./34-evaluating-ai-reviewers.md)
- [練習 E：用 seeded-bug 小基準比較兩個 AI reviewer](./practice-e-reviewer-benchmark.md)

### Part 6 — 驗證 agent 本身（Ch 35–40）
- [Ch 35 Agent eval 全景：capability、regression、離線與線上](./35-agent-eval-landscape.md)
- [Ch 36 怎麼讀 SWE-bench、Terminal-Bench](./36-reading-coding-benchmarks.md)
- [Ch 37 自建 eval：Inspect AI 與 promptfoo](./37-building-eval-harness.md)
- [Ch 38 軌跡評估與 tracing：OpenTelemetry GenAI](./38-trajectory-eval-tracing.md)
- [Ch 39 Sandbox、權限與可回放](./39-sandbox-permissions-replay.md)
- [Ch 40 非決定性下的統計：pass@k、pass^k](./40-statistics-under-nondeterminism.md)
- [練習 F：替一個 coding task 建 eval，量 agent 的穩定度](./practice-f-agent-eval.md)

### Part 7 — 端到端交付（Ch 41–46）
- [Ch 41 CI 分層 gate、速度預算與 flaky test](./41-ci-layered-gates.md)
- [Ch 42 Merge queue：什麼條件下讓 agent 自動合併](./42-merge-queue-auto-merge.md)
- [Ch 43 Provenance：標記 AI 產出與 attestation](./43-provenance-attestation.md)
- [Ch 44 上線後驗證：feature flag、canary、shadow traffic](./44-post-deploy-verification.md)
- [Ch 45 Observability 當最後一道 oracle](./45-observability-as-oracle.md)
- [Ch 46 團隊導入：成熟度模型、指標與反模式](./46-team-adoption.md)
- [Final Project：Verification Gauntlet](./final-project-verification-gauntlet.md)

## 學習方式建議

1. **每一層都問「它漏掉什麼」**：`tabsplit` 裡埋的每個 bug 都有編號。讀完一章，對照那章的工具抓到哪幾號、漏掉哪幾號。沒有任何一層能全抓，這門課要你建立的是「哪一層補哪個洞」的地圖。
2. **讓 agent 當受測者**：叫 Claude Code 去修 `tabsplit` 的 bug，然後用該章的工具驗它的修法。看它在哪裡偷懶、在哪裡騙過了你的驗證，比讀任何案例都有感。
3. **看不懂語法就先讀「語法速讀」**：它就在範例正上方，只講那段範例用到的東西。想系統性補語言，Ch 0 的對照表會告訴你從哪裡開始。
4. **分清楚真跑過的和示意的**：工具輸出一律是本機真跑出來的；agent 對話每次都不同，一律標「示意」，凍結的 agent 輸出放在 `lab/runs/`。本機跑不了的（SaaS reviewer、Antithesis、真正的 canary），章節裡會明確標「未實測」並說明怎麼自己驗。

## 精選資料庫

### 必讀基礎

- **[The Oracle Problem in Software Testing: A Survey](https://doi.org/10.1109/TSE.2014.2372785)** — Barr, Harman, McMinn, Shahbaz, Yoo，IEEE TSE（2015）
  - 整門課 Part 3 的理論底座：「怎麼知道正確答案」是測試最難的那一半，這篇把各種 oracle 分類講清楚
- **[Hypothesis 官方文件](https://hypothesis.readthedocs.io/)**
  - property-based testing 的主力工具；Ch 15–16 遇到行為疑問時以這裡為準

### 推薦論文

- **[QuickCheck: A Lightweight Tool for Random Testing of Haskell Programs](https://doi.org/10.1145/351240.351266)** — Claessen, Hughes，ICFP（2000）
  - property-based testing 的原始論文；Ch 15 的歷史脈絡從這裡開始
- **[Practical Mutation Testing at Scale: A view from Google](https://arxiv.org/abs/2102.11378)** — Petrović, Ivanković, Fraser, Just，IEEE TSE（2021）
  - 把 mutation testing 限縮在 code review 的 diff 上，讓它在超大 monorepo 可行；Ch 17 的核心參考
- **[Mutation-Guided LLM-based Test Generation at Meta](https://arxiv.org/abs/2501.12862)** — Foster, Harman 等，FSE Companion（2025）
  - Meta 的 ACH：先讓 LLM 產生代表真實風險的 mutant，再產生能殺掉它的測試；Ch 18 整章圍繞它
- **[A benchmark for vericoding: formally verified program synthesis](https://arxiv.org/abs/2509.22908)** — Bursuc, …, Tegmark 等，arXiv（2025）
  - 讓 LLM 在 Dafny、Verus、Lean 寫出通過驗證器的程式；Ch 26–27 的主要參考

### 推薦部落格 / 文章

- **[METR — Recent Frontier Models Are Reward Hacking](https://metr.org/blog/2025-06-05-recent-reward-hacking)** — METR（2025）
  - 第三方評測機構記錄的模型作弊行為實例；Ch 4 的起點
- **[Meta Engineering — LLM-powered bug catchers（ACH）](https://engineering.fb.com/2025/02/05/security/revolutionizing-software-testing-llm-powered-bug-catchers-meta-ach/)** — Meta（2025）
  - ACH 論文的工程部落格版本，比論文好讀，先讀這篇再讀論文

### 讀完本課之後

- **[security/advanced_fuzzing](../../security/advanced_fuzzing/README.md)**：Ch 19 只把 fuzzing 當驗證層之一；想把 fuzzing 本身挖深，接這門
- **[ai/spec_driven_development](../spec_driven_development/README.md)**：驗證的前提是規格。本課一再碰到「規格寫不出來就沒得驗」，那門課專門處理規格這一半

## 給 AI 協作者的備註

本課以「先講直覺 → 工具在流程中的位置 → 最小可跑範例 → 它抓到／漏掉 `tabsplit` 的哪些 bug → 踩雷 → 延伸閱讀」為固定節奏，繁體中文、口吻直接有觀點。**語法速讀規則**：每章每種語言（含 YAML、TOML、Dafny、Lean、TLA+ 這類 DSL）的第一個範例前，放一個 `> **語法速讀（<語言>）**：` blockquote，只解釋該範例用到的語法；後面範例引入新語法時再補一段。檢查工具：`node lab/tools/check-chapter.mjs <檔案>`（含語法速讀檢查）。工具輸出必須真跑；agent 對話標「示意」；SaaS 與本機跑不了的標「未實測」；所有數字要能追到一手來源，廠商自辦的 benchmark 要標明是廠商自辦。新增或修訂章節時，對照根目錄 `.claude/skills/learn/SKILL.md` 的深度 checklist。

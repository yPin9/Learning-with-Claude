# 瀏覽器 / V8 引擎利用參考書：從「寫 JIT 最佳化」到「打 JIT 最佳化」

> 給懂 C/C++、會基本 x86-64、知道 heap overflow / UAF / type confusion 是什麼，想把 V8（Chrome 的 JavaScript 引擎）利用從零系統性打穿的人。假設你**不需要**精通 JS 語言細節；也**不需要**讀過 V8 原始碼，Part 1 會從物件模型教起。如果你讀過本 repo 的 `advanced_optimization`（編譯器最佳化進階課：TurboFan / sea-of-nodes / e-graph / JIT）與 [`kernel_pwn`](../kernel_pwn/README.md)（利用心法），這門課正好把那兩條線接起來；沒讀過也能跟，相關的 SSA/最佳化基礎可先看 [`ssa_optimizations`](../../compilers/ssa_optimizations/README.md)。

這不是一份「速成題解」，而是一本**當今 V8 renderer-side 利用的參考書**。主線全程 V8/Chrome，從「d8 怎麼 build 出來、怎麼用 `%DebugPrint` 看物件」開始，一路走過 V8 物件模型與記憶體（Map / hidden class / elements kinds / pointer compression）、JS 引擎的漏洞類型學、**JIT（TurboFan / Maglev）從最佳化錯誤變成 OOB 的核心**、從 bug 到 `addrof`/`fakeobj`/任意讀寫的原語工程、再到前沿最硬的一塊 ——**V8 heap sandbox（ubercage）與逃逸**，最後落到對照引擎（JavaScriptCore / SpiderMonkey）、fuzzing（Fuzzilli）、patch-gapping 找 n-day、防禦偵測視角。從「寫一個 JIT 最佳化 pass」跨到「用 JIT 最佳化 pass 的錯誤打穿瀏覽器」，是這門課的主軸。

> **範圍邊界**：本課聚焦 **renderer 行程內**的利用——type confusion / JIT bug → RCE in renderer → 突破 V8 sandbox。renderer sandbox 逃逸到 OS（Mojo IPC / GPU process → broker → kernel）只在 Ch 39 當 bridge 章給路標，深入部分指回 [`kernel_pwn`](../kernel_pwn/README.md)。

> **章節深度安排**：Part 0–3（物件模型、漏洞類型學、JIT 機制、CVE 成因拆解）與 Part 6–7（對照引擎、Fuzzilli、patch-gapping、防禦、研究流程）是**完整教學章**。Part 4（原語工程 Ch 23–27）、Part 5 的逃逸章（Ch 29–33）、以及 Final Project 採**導讀頁**形式——建立概念定位、說清「是什麼／為什麼／在整條鏈的哪裡」，並把**可直接運行的利用實作**導向 saelo / Project Zero / abiondo 等權威公開 writeup 去學。這是刻意的設計：本 repo 定位於**理解與防禦研究**，把判斷力與機制理解建立在站內，武器化的實作步驟交給既有的公開研究，在你自有的受控環境對照學習。練習 D/E 與 Final 因此是**規劃與分析型**產出（研究報告、鏈路規劃、writeup 判讀），而非可散布的 exploit。

## 為什麼學這個？

- **JS 引擎是瀏覽器利用的王道攻擊面**。一個 renderer RCE 是幾乎所有 Pwn2Own 瀏覽器鏈的第一環，而且大多落在 JS 引擎（尤其 JIT）。理解 V8，你才理解現代用戶端軟體最大的那塊攻擊面。
- **這是「寫最佳化」的鏡像**。你在 `advanced_optimization` 學過 typer、range analysis、redundancy elimination 怎麼讓程式更快——這門課教你當 typer 推錯值域、bounds check 被錯誤消除時，怎麼變成一個 OOB 讀寫。同一套 IR，換一個視角。
- **威脅模型已經演進到 sandbox 之後**。現代 V8 直接假設「攻擊者已經有任意讀寫」，用 heap sandbox 把你關進 cage。光理解 external pointer table、trusted space、code pointer table 這套新防線與繞法，就是半門課，本書用整個 Part 5 拆。
- **和真實世界零距離**。這裡練到的，拿去讀 Project Zero、saelo、Theori、STAR Labs、DEVCORE 的 writeup 看得懂；patch-gapping 那套就是 1-day 研究的日常。
- **藍隊 / 防禦也需要**。要評估一個 V8 CVE 的真實可利用性、要理解 Chrome 的 mitigation roadmap 擋住了什麼，你得先知道攻擊者怎麼把一個 typer bug 變成 shellcode。

## 先修知識

- **C/C++**：會讀會寫，懂 pointer、struct、vtable、union。V8 是 C++ 大專案。
- **基本 x86-64 assembly**：會讀 `gdb disas`，知道 register / stack / call-ret。
- **基本 pwn 概念**：知道 OOB、UAF、type confusion、info leak、任意讀寫是什麼（不要求精通 glibc heap）。
- **JS 會寫一點**：知道 array、object、closure、`Function`、`ArrayBuffer`/`TypedArray` 大致是什麼。語言死角本書會補。
- **強烈建議但非必須**：讀過 `advanced_optimization` 或 [`ssa_optimizations`](../../compilers/ssa_optimizations/README.md)（懂 SSA / sea-of-nodes / typer）與 [`kernel_pwn`](../kernel_pwn/README.md)（懂 heap grooming / 利用心法）。沒讀過也能跟，本課會在需要處給路標。

## 課程地圖

### Part 0 — 起點：先把 d8 跑起來、看得見物件（Ch 0–1）
- [Ch 0 環境搭建：build d8、debug 工具、版本釘定](./00-environment-setup.md)
- [Ch 1 瀏覽器利用全貌：攻擊面地圖與本課邊界](./01-attack-surface-overview.md)

### Part 1 — V8 物件模型與記憶體：內功（Ch 2–8）
- [Ch 2 V8 四層執行引擎與 GC 總覽](./02-v8-execution-tiers.md)
- [Ch 3 值的表示：Smi、HeapObject、pointer tagging 與 pointer compression](./03-value-representation.md)
- [Ch 4 物件佈局：Map（hidden class）與 property 儲存](./04-object-layout-maps.md)
- [Ch 5 Map 轉移與 hidden class 深入](./05-map-transitions.md)
- [Ch 6 Elements kinds：packed/holey 與型別轉移](./06-elements-kinds.md)
- [Ch 7 ArrayBuffer / TypedArray / DataView：利用主角](./07-arraybuffer-typedarray.md)
- [Ch 8 GC 對利用的影響](./08-gc-and-exploitation.md)
- [練習 A：V8 物件 introspection](./practice-a-object-introspection.md)

### Part 2 — 漏洞類型學（Ch 9–14）
- [Ch 9 Type confusion 總論](./09-type-confusion-intro.md)
- [Ch 10 OOB in elements：length 與 backing store 不同步](./10-oob-elements.md)
- [Ch 11 UAF：detached ArrayBuffer 與 GC 相關](./11-uaf-arraybuffer.md)
- [Ch 12 整數與邊界漏洞](./12-integer-boundary.md)
- [Ch 13 .valueOf / callback 副作用類漏洞](./13-callback-side-effects.md)
- [Ch 14 CVE 拆解一：elements-kind / TheHole confusion](./14-cve-teardown-elements-kind.md)
- [練習 B：bug class 判讀與最小觸發](./practice-b-bug-class-triage.md)

### Part 3 — JIT：打最佳化（核心，回扣 advanced_optimization）（Ch 15–22）
- [Ch 15 TurboFan pipeline：sea-of-nodes、reducer、typer](./15-turbofan-pipeline.md)
- [Ch 16 Type system 與 Range types](./16-typer-range-types.md)
- [Ch 17 推測性最佳化與 deopt](./17-speculative-opt-deopt.md)
- [Ch 18 redundancy 與 CheckBounds elimination](./18-bounds-check-elimination.md)
- [Ch 19 JIT bug 一：typer bug](./19-jit-bug-typer.md)
- [Ch 20 JIT bug 二：escape analysis / redundancy](./20-jit-bug-escape-analysis.md)
- [Ch 21 JIT bug 三：Maglev 新攻擊面](./21-maglev-attack-surface.md)
- [Ch 22 CVE 拆解二：真實 TurboFan type confusion](./22-cve-teardown-turbofan.md)
- [練習 C：從 typer bug 推導 OOB](./practice-c-typer-bug-oob.md)

### Part 4 — 從 bug 到 primitive：原語工程（Ch 23–27）
- [Ch 23 addrof / fakeobj：兩大基礎原語](./23-addrof-fakeobj.md)
- [Ch 24 從 OOB array 建 addrof/fakeobj](./24-oob-to-primitives.md)
- [Ch 25 任意讀寫：corrupt TypedArray backing store](./25-arbitrary-rw.md)
- [Ch 26 穩定性與 V8 heap grooming](./26-stability-heap-grooming.md)
- [Ch 27 pointer compression 對利用的影響](./27-pointer-compression-exploit.md)
- [練習 D：串 addrof + fakeobj + 任意讀寫](./practice-d-primitive-chaining.md)

### Part 5 — V8 heap sandbox（ubercage）與逃逸：前沿核心（Ch 28–33）
- [Ch 28 V8 heap sandbox 設計與威脅模型](./28-v8-sandbox-design.md)
- [Ch 29 有了 cage 內 AARW 還能做什麼](./29-living-in-the-cage.md)
- [Ch 30 external pointer / trusted space / code pointer table](./30-external-pointer-tables.md)
- [Ch 31 sandbox 逃逸技術](./31-sandbox-escape-techniques.md)
- [Ch 32 透過 JIT/WASM 拿 code execution](./32-code-execution-wasm-jit.md)
- [Ch 33 writeup 拆解三：真實 sandbox escape](./33-writeup-teardown-sandbox-escape.md)
- [練習 E：sandbox 逃逸路徑規劃](./practice-e-sandbox-escape-planning.md)

### Part 6 — 對照、工具、方法學（Ch 34–39）
- [Ch 34 對照 JavaScriptCore（WebKit/Safari）](./34-compare-javascriptcore.md)
- [Ch 35 對照 SpiderMonkey（Firefox）](./35-compare-spidermonkey.md)
- [Ch 36 fuzzing JS 引擎：Fuzzilli](./36-fuzzing-fuzzilli.md)
- [Ch 37 patch-gapping / n-day：從 commit 反推 bug](./37-patch-gapping-nday.md)
- [Ch 38 緩解與偵測（防禦視角）](./38-mitigations-defense.md)
- [Ch 39 bridge：renderer sandbox → broker → OS](./39-bridge-renderer-sandbox-os.md)
- [練習 F：patch-diff 反推 n-day](./practice-f-patch-diff-nday.md)

### Part 7 — 收尾（Ch 40）
- [Ch 40 研究工作流與資源地圖](./40-research-workflow-resources.md)

### Final Project
- [Final Project：在 vulnerable d8 上串完整 renderer-side exploit](./final-project-d8-full-exploit.md)

## 學習方式建議

1. **讀完一章就動手**：每章都配 d8 可跑的片段。打開 `d8 --allow-natives-syntax`，把 `%DebugPrint` 的輸出對著章節看——看得見物件，利用才不是背公式。
2. **故意把它弄壞**：改掉一個長度、detach 一個 buffer、觸發一次 deopt，看 V8 怎麼反應。這門課的核心手法是「先看崩，再理解為什麼」。
3. **一律在自有 / 授權環境**：所有實驗只在你自己 build 的 d8 或自架 lab 上。涉及真實 CVE 的部分講原理與 PoC 等級概念，跑不動的標「未實測」。
4. **讀原始碼與 writeup**：V8 的 `src/objects/`、`src/compiler/` 是最終仲裁。每章延伸閱讀會指到具體檔案與 Project Zero / saelo / Theori 的對應文章。

## 精選資料庫

這裡列整門課最值得反覆參照的資源，各章「延伸閱讀」會指向更具體的小節。

### 必讀基礎

- **[V8 原始碼](https://chromium.googlesource.com/v8/v8/)** — `src/objects/`（物件模型）、`src/compiler/`（TurboFan）、`src/maglev/`、`src/sandbox/`
  - 整門課的最終仲裁；行為不符預期時，讀對應的 `.h` / `.cc`。
- **[V8 官方部落格](https://v8.dev/blog)**
  - 核心開發者寫的設計說明：pointer compression、Maglev、sandbox 都有專文。

### 推薦部落格 / 研究團隊

- **[Google Project Zero](https://googleprojectzero.blogspot.com/)** — V8 標籤下的 JavaScript 利用與 in-the-wild 0-day 分析，領域標竿。
- **[saelo（Samuel Groß）](https://saelo.github.io/)** — V8 與 JavaScriptCore 利用的經典長文；Fuzzilli 的作者。
- **[Theori BLOG](https://theori.io/blog/)** — V8 type confusion 系列與 in-the-wild sandbox escape 拆解。
- **[STAR Labs](https://starlabs.sg/blog/)** / **[DEVCORE](https://devco.re/en/blog/)** — Pwn2Own 等級的瀏覽器與完整鏈 writeup、patch-gapping 實務。

### 讀完本課之後

- **[`kernel_pwn`](../kernel_pwn/README.md)** — renderer sandbox 逃逸到 OS 的下一段（Ch 39 的延伸）。
- **Fuzzilli 原始碼與論文** — 把「讀 bug」升級成「自動找 bug」。

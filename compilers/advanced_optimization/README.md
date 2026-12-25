# 編譯器最佳化進階：從看懂 -O2 到寫出最佳化 JIT

> 給會寫 C、但還沒碰過編譯器最佳化，想一路走到能寫 LLVM pass、看懂 JIT 漏洞的工程師。

這門課從「編譯器到底對我的程式做了什麼」開始，用 Part 1 補齊 IR、SSA 與資料流分析，接著進到迴圈轉換、執行回饋、e-graph、JIT 投機最佳化，以及最佳化出錯時的資安後果。最後你會替一個小語言寫出有投機、有 deopt、經過差分 fuzzing 的最佳化 JIT。

## 為什麼學這個？

- **寫出更快的程式**：知道編譯器被什麼擋住，才知道該改哪一行，而不是亂加 `inline` 和 `restrict`。
- **能動手改編譯器**：讀得懂 LLVM pass，就能寫自己的分析與轉換。
- **看懂一整類漏洞**：JIT 範圍分析錯誤、miscompile、被刪掉的 `memset`，根源都是「最佳化器相信了一件不成立的事」。
- **原理可以帶走**：格、不動點、等價類、投機與回退，在資料庫、靜態分析與 ML 編譯器裡都會再遇到。

## 先修知識

- C 語言（能讀指標與記憶體操作；可先看 [c_sysprog](../../programming/c_sysprog/README.md)）
- 看過一點 x86-64 組語（不用會寫）
- 能讀 Python；部分章節會用到 C++ 與少量 Rust、JavaScript
- 沒有也沒關係的：LLVM、SSA、編譯器理論

## 和其他課的關係

| 課程 | 關係 |
|---|---|
| [ssa_optimizations](../ssa_optimizations/README.md) | SSA 建構與經典 pass 的細部推導。本課 Part 1 只取必要部分，**不必先讀完它** |
| [compiler_backend](../compiler_backend/README.md) | 指令選擇、暫存器分配、排程。本課不涵蓋這一段 |
| [perf_bench](../../systems/perf_bench/README.md) | 效能量測方法。本課的量測章節會連過去 |
| [sat_smt](../../programming/sat_smt/README.md) | Ch 26、36 用到的 SMT 求解器原理 |

## 課程地圖

### Part 0 — 起步

- [Ch 0 環境搭建：LLVM 23、Node 與量測工具](./00-environment-setup.md)
- [Ch 1 最佳化全貌：編譯器能做和不能做的事](./01-optimization-overview.md)
- [Ch 2 讀懂編譯器輸出：組語與 optimization remarks](./02-reading-compiler-output.md)

### Part 1 — 基礎橋樑

- [Ch 3 LLVM IR 讀寫](./03-llvm-ir.md)
- [Ch 4 CFG、支配關係與 SSA](./04-cfg-dominance-ssa.md)
- [Ch 5 資料流分析：格與不動點](./05-dataflow-analysis.md)
- [Ch 6 純量最佳化：SCCP、GVN、DCE](./06-scalar-optimizations.md)
- [Ch 7 別名分析：最佳化最常卡住的地方](./07-alias-analysis.md)
- [Ch 8 UB、poison 與 freeze](./08-ub-poison-freeze.md)
- [Ch 9 第一個 LLVM pass](./09-first-llvm-pass.md)
- [練習 A：寫一個會改 IR 的 pass](./practice-a-llvm-pass.md)

### Part 2 — 迴圈與記憶體

- [Ch 10 迴圈正規化與 SCEV](./10-loop-canonical-scev.md)
- [Ch 11 相依性分析：距離與方向向量](./11-dependence-analysis.md)
- [Ch 12 Interchange、tiling、fusion](./12-loop-transformations.md)
- [Ch 13 Polyhedral（上）：用整數集合表示迴圈](./13-polyhedral-model.md)
- [Ch 14 Polyhedral（下）：排程、Pluto 與 Polly](./14-polyhedral-scheduling.md)
- [Ch 15 迴圈向量化與 VPlan](./15-loop-vectorization-vplan.md)
- [Ch 16 SLP 向量化](./16-slp-vectorization.md)
- [Ch 17 Cache、資料佈局與 prefetch](./17-cache-data-layout.md)
- [練習 B：把矩陣乘法從 naive 一路優化](./practice-b-matmul.md)

### Part 3 — 全域決策與執行回饋

- [Ch 18 Inlining 的啟發式與 cost model](./18-inlining-cost-model.md)
- [Ch 19 部分冗餘消除（PRE）與 Lazy Code Motion](./19-pre-lazy-code-motion.md)
- [Ch 20 PGO：用執行數據指導最佳化](./20-pgo.md)
- [Ch 21 BOLT 與連結後最佳化](./21-bolt-post-link.md)
- [Ch 22 LTO、去虛擬化與函式特化](./22-lto-devirtualization.md)

### Part 4 — 搜尋式最佳化

- [Ch 23 Phase ordering：pass 順序為什麼難](./23-phase-ordering.md)
- [Ch 24 E-graph 資料結構](./24-egraph.md)
- [Ch 25 Equality saturation 與 egg](./25-equality-saturation.md)
- [Ch 26 Superoptimization：STOKE 與 Souper](./26-superoptimization.md)
- [Ch 27 用機器學習做最佳化決策：MLGO](./27-mlgo.md)
- [練習 C：mini e-graph 化簡器](./practice-c-mini-egraph.md)

### Part 5 — JIT 與投機最佳化

- [Ch 28 JIT 與分層編譯](./28-jit-tiered-compilation.md)
- [Ch 29 Hidden class 與 inline cache](./29-hidden-class-inline-cache.md)
- [Ch 30 投機最佳化、guard 與 deopt](./30-speculation-deopt.md)
- [Ch 31 Sea of Nodes 與 CFG 式 IR](./31-sea-of-nodes.md)
- [Ch 32 逃逸分析與 scalar replacement](./32-escape-analysis.md)
- [Ch 33 範圍分析與邊界檢查消除](./33-range-analysis-bce.md)
- [練習 D：有 guard 與 deopt 的 mini JIT](./practice-d-mini-jit.md)

### Part 6 — 正確性與資安

- [Ch 34 Miscompile 解剖與最小化](./34-miscompile-anatomy.md)
- [Ch 35 編譯器 fuzzing：Csmith、YARPGen、EMI](./35-compiler-fuzzing.md)
- [Ch 36 Translation validation 與 Alive2](./36-translation-validation.md)
- [Ch 37 JIT 漏洞：範圍分析錯誤如何變成越界存取](./37-jit-vulnerabilities.md)
- [Ch 38 最佳化破壞安全性：消失的 memset、constant-time、Spectre](./38-optimization-vs-security.md)
- [Ch 39 逆向最佳化過的 binary](./39-reversing-optimized-binaries.md)
- [練習 E：在埋錯的 optimizer 裡找出 miscompile](./practice-e-find-miscompile.md)

### Part 7 — MLIR 與領域專用編譯器

- [Ch 40 MLIR 與 dialect](./40-mlir-dialects.md)
- [Ch 41 逐層 lowering：從 linalg 到 LLVM](./41-progressive-lowering.md)
- [Ch 42 演算法與排程分離：Halide](./42-halide-scheduling.md)

### Final Project

- [Final Project：小語言的最佳化 JIT](./final-project-optimizing-jit.md)

## 學習方式建議

1. **先猜再跑**：每個範例先猜編譯器會輸出什麼，再執行。猜錯的地方就是你該學的地方。
2. **故意把前提弄壞**：拿掉 `restrict`、讓迴圈多一個相依、讓 JIT 看到新型別，觀察最佳化怎麼消失。
3. **想先碰 JIT 與資安**：可以走 Part 0 → 1 → 5 → 6，再回頭讀 Part 2–4。
4. **數字以你的機器為準**：書中的時間在 WSL2 上量測，用來看相對趨勢，不是絕對效能。

## 環境

全課釘定 LLVM 23.1.8 與 Node 26.15.1，跑在 WSL2 的 Ubuntu 22.04（x86-64）。安裝方式見 [Ch 0](./00-environment-setup.md)，全部裝在家目錄，不需要 root。

## 精選資料庫

### 必讀基礎

- **《Engineering a Compiler》** — Cooper、Torczon（Morgan Kaufmann）
  - 資料流分析、SSA 與純量最佳化的主要參考書，對應 Part 1
- **《Optimizing Compilers for Modern Architectures》** — Allen、Kennedy（Morgan Kaufmann，2001）
  - 相依性分析與迴圈轉換的標準教科書，對應 Part 2。硬體例子舊了，理論仍適用
- **[LLVM Language Reference](https://llvm.org/docs/LangRef.html)**
  - IR 語意的最終仲裁；對 poison、`nsw` 有疑問時查這裡

### 推薦論文

- **[egg: Fast and Extensible Equality Saturation](https://arxiv.org/abs/2004.03082)** — Willsey 等，POPL（2021）
  - 讓 equality saturation 變得實用的論文，對應 Ch 24–25
- **[Alive2: Bounded Translation Validation for LLVM](https://users.cs.utah.edu/~regehr/alive2-pldi21.pdf)** — Lopes 等，PLDI（2021）
  - 自動檢查 LLVM 最佳化是否保持語意，對應 Ch 36

### 推薦部落格 / 文章

- **[Embedded in Academia](https://blog.regehr.org/)** — John Regehr
  - UB、編譯器測試與 superoptimization 的第一手經驗
- **[V8 Blog](https://v8.dev/blog)** — V8 團隊
  - JIT 分層、投機最佳化與 IR 設計，對應 Part 5

### 讀完本課之後

- **《SSA-based Compiler Design》** — Rastello、Bouchez Tichadou 編（Springer，2022）
  - 把 SSA 上的演算法推得更深

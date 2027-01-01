# Ch 21 — Maglev 攻擊面

> **目標**：搞懂 V8 的中階最佳化編譯器 **Maglev**（2023 年隨 Chrome M117 上線，介於 Sparkplug 和 TurboFan 之間）——它的設計取向（CFG IR、投機但較保守、自己的 deopt）、它和 TurboFan 的異同，以及為什麼一個**較新、較少被研究透**的最佳化層本身就是一塊值得盯的攻擊面。

> **環境**：V8 13.x、x86-64。Maglev 仍在快速演進，本章描述其設計取向與攻擊面類型，具體 pass/行為以你目標 build 為準。

## 為什麼需要這個？

Ch 15 的分層裡，Maglev 是後來插進來的一層。在它之前，V8 的最佳化只有「baseline 的 Sparkplug（幾乎不優化）」和「頂階的 TurboFan（激進投機）」，中間有個大斷層：一個函式熱到值得優化、但還沒熱到值得花 TurboFan 的昂貴編譯成本時，沒有好選擇。Maglev 填這個洞——**用遠低於 TurboFan 的編譯成本，做適度的投機最佳化**，讓「中等熱度」的程式也能快起來。

對利用者，Maglev 的意義有三層。第一，它是**新**的（2023），新程式碼意味著還沒被幾百個研究者翻過，bug 密度相對高——這本身就是機會。第二，它做**投機最佳化**（型別假設、deopt），所以 Part 3 那套「假設被背叛」的 bug 形狀在 Maglev 也成立，只是實作不同。第三，它用 **CFG IR**（不是 TurboFan 經典的 sea-of-nodes），這既讓某些 sea-of-nodes 特有的 bug 不適用，也引入它自己的一套分析與對應的新 bug 面。隨著 V8 把更多最佳化從 TurboFan 往 Maglev（與 Turboshaft）搬，Maglev 的攻擊面只會越來越重要。

## 先建立直覺

把 V8 的最佳化階層想成**三檔變速**：

```
   冷（剛開始跑）      Ignition 直譯          每步查型別，慢但穩
        │ 熱一點
   溫                 Sparkplug baseline     快速編成機器碼，但不投機、仍查
        │ 更熱
   熱                 Maglev 中階            投機但較保守，編譯便宜，CFG IR   ← 新面
        │ 非常熱
   燙                 TurboFan 頂階          激進投機，編譯昂貴，sea-of-nodes/Turboshaft
```

一句話直覺：**Maglev 是「夠快又夠便宜」的中間檔——它也賭型別、也有 deopt，但設計上比 TurboFan 保守、用 CFG 不用 sea-of-nodes。它的攻擊面 = 投機 bug 的老形狀 + 新實作的新縫 + 新程式碼的未探索紅利。**

> 回看 [Ch 15](./15-turbofan-pipeline.md) 的分層表。Maglev 和 Sparkplug 的關鍵差別是：Sparkplug **不投機**（不賭型別、不省檢查，所以幾乎沒 bug 面）；Maglev **投機**（賭、省、留 deopt），所以回到了「假設可被背叛」的世界。

## Maglev 的設計取向

幾個決定它攻擊面性格的設計選擇：

**(1) CFG IR，不是 sea-of-nodes**：Maglev 用傳統的控制流圖 + SSA 值，而非 TurboFan 的「節點漂浮在海裡」。後果：節點位置相對固定、副作用順序較明確——這讓「保護節點被浮動到錯位置」（Ch 17 的 sea-of-nodes 特有形狀）較不容易發生，但 CFG 上有它自己的 phi 節點、別名分析、值編號等可能出錯的地方。

**(2) 投機 + 自己的 deopt**：Maglev 一樣讀 feedback、做型別假設、插保護、賭錯 deopt。它的 deopt 可能 deopt 到 Ignition（或在某些設計下和 TurboFan 協作）。Ch 17 的「保護被不當消除 → 該 deopt 沒 deopt」形狀在 Maglev 同樣適用，只是你要看的是 Maglev 的 pass。

**(3) 編譯便宜 = 分析較淺**：Maglev 刻意不做 TurboFan 那麼深的分析（否則就不便宜了）。較淺的分析在兩個方向都可能出 bug：少做某個安全分析（漏了該有的保護）、或某個簡化的假設在邊界不成立。

**(4) 與 TurboFan 共享很多基礎設施**：Map、feedback、deopt 資訊、runtime 都共用。有些 bug 是「共享的某個假設在 Maglev 的新使用情境下不成立」。

## 底層機制：Maglev 的投機 bug 長什麼樣

既然 Maglev 也投機，Part 3 的 bug 分類在這裡重演，但有 Maglev 自己的味道：

```
  型別假設被背叛（Ch 17 形狀）：
    Maglev 假設某值是某 Map / 某型別 → 插保護 → 若保護被 Maglev 的某 pass
    不當消除，或 Maglev 的 side-effect 建模和 TurboFan 不一致（漏了某 callback 入口）
    → 該 deopt 沒 deopt → 型別混淆

  range / 數值假設（Ch 16 形狀）：
    Maglev 若也做範圍相關的檢查消除，range 推斷的 bug 同樣兌現成 OOB
    （Maglev 的 typing 較 TurboFan 簡化，簡化處是候選）

  Maglev 特有：
    - phi 節點型別合併的錯誤（CFG 合流點的型別推斷）
    - Maglev↔TurboFan↔Ignition 之間 deopt/on-stack-replacement 轉換的狀態重建 bug
    - 新加的 fast path 少了 TurboFan 已有的某個保護（兩個編譯器對同一操作的保護不一致）
```

最後一類——**「兩個編譯器對同一操作的處理不一致」**——是 Maglev 時代特別值得盯的：一個操作在 TurboFan 被正確加了保護（可能是為修某個 CVE 補的），但 Maglev 的對應路徑忘了補同樣的保護。這種「修補沒同步到所有層」的縫，是 patch-gapping（Ch 37）在多編譯器時代的新形態。

## 具體範例：讓函式走 Maglev

d8 可以觀察/強制 Maglev（**未實測，示意**；旗標名與行為版本敏感）：

```bash
# 啟用/觀察 Maglev（視版本，旗標可能是 --maglev / --trace-maglev 等）
d8 --allow-natives-syntax --maglev --trace-opt poc.js
```

控制 tier 的概念骨架（示意）：

```js
// maglev.js
function f(a) { return a[0] + a[1]; }
let arr = [1.1, 2.2];
%PrepareFunctionForOptimization(f);
// 中等 warm-up：讓它進 Maglev 而非直接衝 TurboFan
for (let i = 0; i < 2000; i++) f(arr);
// 視版本可用 natives 觀察它現在被哪一層編譯（Maglev / TurboFan）
%GetOptimizationStatus(f);   // 回傳的 bit 可判斷 tier
```

重點是建立「**同一段程式會被不同層編譯，行為/保護可能不同**」的意識。研究 Maglev bug 的一個手法就是：拿一個已知在 TurboFan 被修掉的 bug PoC，想辦法讓它只走 Maglev，看 Maglev 有沒有補上同樣的保護。

> 動手方向：找一個你能觀察 tier 的 d8，用不同 warm-up 次數把同一函式分別送進 Sparkplug / Maglev / TurboFan（靠 `%GetOptimizationStatus` 的 bit 判斷），體會「熱度 → 哪一層編譯」的對應。這是 Maglev 研究的基本控制手段。

## 對比與取捨

| | Sparkplug | Maglev | TurboFan |
|---|---|---|---|
| 投機/賭型別 | 否 | 是（較保守） | 是（激進） |
| IR | 直出機器碼 | CFG + SSA | sea-of-nodes / Turboshaft |
| 編譯成本 | 極低 | 低—中 | 高 |
| deopt | 不需要 | 有 | 有 |
| 攻擊面 | 幾乎無 | 投機 bug + 新程式碼 + 跨層不一致 | 最成熟也最多被研究 |
| 研究成熟度 | — | **低（新）** | 高 |

本質取捨：Maglev 用「適度投機 + 便宜編譯」補上效能斷層，代價是**再次引入投機的不安全面**（Sparkplug 本來沒有），而且因為新、因為分析淺、因為要和 TurboFan 保持一致，它有一組獨特的新縫。

## 踩雷集錦

1. **以為 Maglev 像 Sparkplug 一樣沒 bug 面**：錯。Sparkplug 不投機所以安全；Maglev **投機**，回到了「假設可被背叛」的世界。別把兩個中間層混為一談。
2. **把 TurboFan 的 bug 直接套到 Maglev**：IR 不同（CFG vs sea-of-nodes）。sea-of-nodes 特有的「保護浮動錯位」在 Maglev 較不適用；但 Maglev 有自己的 phi/別名/簡化分析的縫。要重新定位。
3. **假設修補會自動同步到所有層**：不一定。一個在 TurboFan 修掉的 bug，Maglev 的對應路徑可能漏修。「跨層保護不一致」是 Maglev 時代的重要新面。
4. **忽略 tier 控制**：Maglev bug 只在程式被 Maglev 編譯時觸發。warm-up 太少走 Sparkplug、太多直衝 TurboFan——要把熱度精確控制在 Maglev 檔，PoC 才觸發。
5. **以為 Maglev 的 typing 和 TurboFan 一樣完整**：Maglev 刻意簡化分析求便宜。簡化處（少做的某個推斷、某個保守近似）既可能更安全，也可能是漏了保護的縫——兩個方向都要查。

## 進階：再往深一層

- **`src/maglev/`**：Maglev 的 IR（`maglev-ir.h`）、graph building、regalloc。想找 Maglev bug，從這裡對照 TurboFan 的對應保護看「有沒有漏」。
- **tier-up / OSR（on-stack replacement）**：函式在執行中從低階 tier 換到高階（甚至在迴圈中途 OSR 進 Maglev/TurboFan）時的狀態重建，是跨層狀態 bug 的溫床。
- **feedback 的共享與解讀差異**：Maglev 和 TurboFan 讀同一份 feedback vector，但解讀/信任程度可能不同。「同一 feedback，兩層做出不同假設」是微妙 bug 的來源。
- **Turboshaft 與 Maglev 的關係**：V8 有把 Maglev 的 frontend 接到 Turboshaft 的方向（文件裡出現過 "Turbolev" 之類命名）。管線正在重組，打新版前先確認你的 build 的 tier 結構。

## 本章重點整理

- Maglev 是 V8 的中階最佳化（M117, 2023），填 Sparkplug 與 TurboFan 間的效能斷層：**投機但較保守、編譯便宜、用 CFG IR**。
- 和 Sparkplug 的關鍵差別是 Maglev **投機**（賭型別、省檢查、留 deopt），所以 Part 3 的「假設被背叛」bug 形狀在它身上重演。
- 它的攻擊面 = 投機 bug 老形狀（Ch 16/17）+ CFG/phi/簡化分析的新縫 + **新程式碼未探索紅利** + **跨層保護不一致**（TurboFan 修了但 Maglev 漏修）。
- 研究手法：控制 warm-up 把函式精確送進 Maglev tier，拿 TurboFan 已修的 PoC 試 Maglev 有沒有同步補洞。

## 自我檢核

- [ ] 能說出 Maglev 在 V8 tier 階層的位置、它為什麼存在、和 Sparkplug 的關鍵差別。
- [ ] 不看筆記，能解釋為什麼 Maglev 有攻擊面而 Sparkplug 幾乎沒有。
- [ ] 能說出 Maglev 相對 TurboFan 的三類攻擊面特性（新程式碼、CFG 新縫、跨層不一致）。
- [ ] 能描述「如何把一個函式精確送進 Maglev tier」以及為什麼這對觸發 Maglev bug 必要。

## 延伸閱讀

### 官方 / 部落格

- **[Maglev — V8's Fastest Optimizing JIT](https://v8.dev/blog/maglev)** — v8.dev
  - **讀哪裡**：整篇；Maglev 的定位、CFG 選擇、與 Sparkplug/TurboFan 的分工。
  - **和本章關聯**：Maglev 設計取向的官方第一手。
  - **前提**：Ch 15。

- **[Land ahoy: leaving the Sea of Nodes](https://v8.dev/blog/leaving-the-sea-of-nodes)** — v8.dev
  - **讀哪裡**：Maglev 用 CFG、以及 Turboshaft 與 Maglev frontend 的關係那段。
  - **學到什麼**：為何 Maglev 不用 sea-of-nodes，以及管線重組方向——本章進階段的出處。
  - **前提**：本章 + Ch 15。

### 技術文章 / 原始碼

- **[`src/maglev/`（Maglev IR 與 pass）](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/src/maglev/)**
  - **讀哪裡**：`maglev-ir.h` 的節點種類；對照 TurboFan 的保護看 Maglev 有沒有對應。
  - **學到什麼**：找「跨層保護不一致」bug 的第一手。
  - **前提**：會讀 C++；本章 + Ch 17。

- **[近年 Maglev 相關的 bug 分析 / Pwn2Own writeup（搜尋 "V8 Maglev CVE"）](https://googleprojectzero.blogspot.com/)**
  - **這篇說什麼**：隨 Maglev 成熟，公開的 Maglev bug 拆解逐漸出現。
  - **讀哪裡**：涉及 Maglev tier 與保護缺失的段落。
  - **為什麼值得讀**：Maglev 是新面，追最新 writeup 比讀舊資料更重要。
  - **前提**：本章 + Part 3。

Part 3 的 JIT 世界到此完整：管線、typer、投機/deopt、bounds-check 消除、兩類實戰 bug、CVE 拆解、以及 Maglev 新面。累積到這裡，你手上已經能從 bug 走到一個 **OOB 原語**。Part 4 要把這個狹窄原語**放大**成穩定的任意讀寫——從兩個最基本的原語 addrof 和 fakeobj 開始。

→ [Ch 23 addrof 與 fakeobj：兩個基本原語](./23-addrof-fakeobj.md)

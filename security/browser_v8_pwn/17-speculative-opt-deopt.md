# Ch 17 — 投機最佳化與 deopt：假設、保護與回退

> **目標**：搞懂 TurboFan 的投機最佳化（speculative optimization）核心機制——**假設（型別/Map/狀態）→ 保護節點（CheckMaps 等 guard）→ 賭錯時 deopt 回退到 Ignition**。理解 deopt 怎麼把「樂觀假設」變安全、哪些 bug 是「保護被不當消除/移動」、以及為什麼「該 deopt 卻沒 deopt」是一整類 JIT bug 的共同形狀。

> **環境**：V8 13.x、x86-64。概念適用 sea-of-nodes 與 Turboshaft。

## 為什麼需要這個？

Ch 15 說 TurboFan 樂觀、留逃生門；Ch 16 說 typer 的 range bug **沒有**逃生門。這章要把「逃生門」本身講清楚——因為大多數投機最佳化（除了 typer 的範圍證明）**是**靠逃生門兜底的，而這類 bug 的形狀不是「假設錯」，是「**逃生門壞了**」。

考慮 `o.x`：TurboFan 看 feedback 說 `o` 一直是 Map M，就樂觀地生成「直接讀 M 佈局裡 x 的 offset」的機器碼——省掉查 Map、查 descriptor。但 `o` 下次可能不是 M（形狀變了，Ch 5）。怎麼辦？TurboFan 在存取前插一個**保護節點 CheckMaps(o, M)**：執行時若 `o` 的 Map 不是 M，就 **deopt**——放棄這份機器碼、把狀態轉回 Ignition 從那個點繼續跑。這樣「假設 Map=M」就安全了：賭對飛快，賭錯回退。

bug 在哪？在於**保護節點必須在正確的位置、不被錯誤地消除或移動**。如果某個優化 pass 認為「這個 CheckMaps 多餘」而刪掉它、或把它移到副作用之後，那麼「假設被背叛」時就沒有保護觸發 deopt——機器碼直接用錯誤的 offset 讀寫 = 型別混淆 OOB。「該 deopt 卻沒 deopt」是 V8 JIT bug 的半壁江山，另一半是 typer bug（Ch 16）。

## 先建立直覺

把投機最佳化想成**走鋼索但掛了安全網**。TurboFan 大膽地走最快的路（省檢查），但在每個危險點下方掛一張網（保護節點）：只要偏離假設（踩空），網（deopt）就接住他、安全地送回地面（Ignition）。

```
   樂觀機器碼（走鋼索，超快）
   ┌─ CheckMaps(o, M)  ← 安全網：o 的 Map 還是 M 嗎？
   │     不是 ──────────▶ deopt：丟棄機器碼，轉回 Ignition 從此處繼續
   │     是
   ▼
   直接讀 o 的 x（用 M 佈局算好的 offset，省掉查找）
```

一句話直覺：**投機 = 樂觀走捷徑 + 保護節點當安全網 + deopt 當落地機制。這類 bug 不是「假設錯了」（假設錯本來就該被網接住），是「安全網被拆了或掛錯位置」——假設被背叛時沒人接。**

## deopt 到底做什麼

deopt（deoptimization）比「回去重跑」複雜。TurboFan 編譯時為每個可能 deopt 的點記錄一份 **deopt 資訊**：此刻各個值在機器碼世界裡放在哪（哪個暫存器/堆疊槽），對應到 Ignition 世界的哪個 bytecode 位置與暫存器。deopt 發生時，V8 用這份資訊**重建 Ignition 的執行狀態**（把機器碼世界的值搬回直譯器的 frame），然後從對應 bytecode 繼續。

```
  機器碼世界（TurboFan）           直譯器世界（Ignition）
  rax = o, rbx = i, xmm0 = sum  ──deopt 重建──▶ bytecode 暫存器 r0=o, r1=i, acc=sum
                                                 從 bytecode offset N 繼續跑
```

對利用者，deopt 機制本身也可能有 bug（重建狀態時的細節），但更常見、更好用的是**保護節點的缺失/錯位**——你不攻擊 deopt 機制，你讓它根本不觸發。

### 保護節點有哪些

常見的投機保護（名稱為 V8 慣稱）：

```
  CheckMaps(o, M)        保證 o 的 Map 是 M（型別假設）；不是則 deopt
  CheckBounds(i, len)    保證 i < len（但 typer 證明安全時會被消除，見 Ch 16/18）
  CheckSmi / CheckNumber 保證值是 Smi / Number
  CheckHeapObject        保證不是 Smi
  CheckString, ...       各種型別守衛
```

這些節點是 TurboFan 的「正確性支柱」。優化 pass 可以**合法地**消除多餘的保護（例如同一個 Map 已被前面的 CheckMaps 保證，後面重複的可省）——這是正當優化。bug 是**不合法地**消除：pass 的分析認為「這個保護多餘」但其實不是（因為中間有個它沒算到的 side effect 能改變被保護的東西）。

## 底層機制：保護怎麼被「不當消除」

最經典的形狀和 Ch 13（callback side effects）直接相扣：

```
  1. CheckMaps(o, M)       保證 o 是 Map M
  2. ... 一些運算 ...
  3. 某操作呼叫使用者 callback（valueOf / getter / ...）
        ← callback 裡把 o 的 Map 改掉（加 property，Ch 5）
  4. 讀 o.x（用 M 的 offset）  ← o 已不是 M 了！但這裡沒有再 CheckMaps

  若優化 pass 錯誤地認為「步驟 3 不影響 o 的 Map」，
  它會把步驟 4 需要的保護當成「步驟 1 已經保證過」而省略
  → callback 背叛假設，步驟 4 用錯 offset → 型別混淆
```

核心是 **side-effect 建模**（Ch 15 的 effect edge）：優化 pass 靠 effect edge 判斷「步驟 3 的 callback 會不會影響步驟 1 建立的 Map 保證」。如果某個 operator 被錯誤標成「無副作用 / 不改 Map」，pass 就會跨過它消除保護——安全網被拆。這類 bug 的 patch 往往就是「把某 operator 正確標為有副作用」或「在 callback 後補一個 CheckMaps」。

### 另一個形狀：保護被移到副作用之後

sea-of-nodes 讓節點能自由移動（Ch 15）。若一個保護節點被某 pass 移動到它本該保護的存取**之後**，或移到一個會改變被保護物件的副作用之後，就形成「保護在，但位置錯了，接不住」。這也是「該 deopt 卻沒 deopt」的變體。

## 具體範例：觀察 deopt 與保護

d8 旗標觀察（**未實測，示意**）：

```js
// deopt.js  —  d8 --allow-natives-syntax --trace-deopt --trace-opt deopt.js
function f(o) { return o.x; }           // 投機：假設 o 的 Map 固定
let a = { x: 1 };
%PrepareFunctionForOptimization(f);
for (let i = 0; i < 100000; i++) f(a);  // warm-up：feedback 說 o 是 a 的 Map
%OptimizeFunctionOnNextCall(f);
f(a);                                   // 用機器碼，CheckMaps 通過
let b = { x: 1, y: 2 };                 // 不同 Map（多了 y）
f(b);                                   // ← CheckMaps(b, M) 失敗 → deopt！--trace-deopt 會印
```

這是**正常**的投機 + deopt：`f` 對 `b` deopt 了，安全。`--trace-deopt` 會印出 deopt 原因（wrong map）。親眼看一次「保護正確觸發 deopt」，你才看得出 bug 版本——某個 pass 把那個 CheckMaps 消掉後，`f(b)` 不 deopt 而是用 `a` 的 offset 讀 `b`，型別混淆。真實 bug 構造在 Ch 19、Ch 20。

> 動手方向：用 `--trace-deopt` 確認上面 `f(b)` 印出 deopt（原因類似 "wrong map"）。再試把迴圈 warm-up 的物件換成多種 Map（polymorphic），觀察 TurboFan 改為生成能接受多個 Map 的保護、或乾脆不那麼激進——體會 feedback 形狀如何改變投機策略。

## 對比與取捨

| 機制 | 作用 | 賭錯時 | bug 形狀 |
|---|---|---|---|
| CheckMaps 等保護 + deopt | 型別/狀態假設的安全網 | deopt 回 Ignition | 保護被不當消除/移位 → 無人接 |
| typer range 證明（Ch 16） | 數值範圍的編譯期證明 | **無 deopt**（已「證明」） | 範圍算窄 → 直接 OOB |
| 一般冗餘消除 | 刪重複運算 | — | 把「有副作用」當「無」而跨越消除 |

本質取捨：投機最佳化用「樂觀 + 安全網」把激進優化變安全——**只要安全網完整**。speed 來自激進，safety 來自保護的正確性。bug 幾乎都在「某 pass 為了多優化一點，錯誤地判定某保護多餘」——優化激進度和安全網完整性的張力。

## 踩雷集錦

1. **以為「假設錯 = bug」**：假設錯是**正常**的，deopt 本來就是為此設計。bug 是「假設錯時**沒有** deopt」——保護缺失或錯位。盯保護，不是盯假設。
2. **把 deopt 當壞事**：deopt 是安全機制。頻繁 deopt 是**效能**問題（反覆優化回退，叫 deopt loop），不是安全漏洞。分清效能 deopt 和安全性的保護缺失。
3. **忽略 side-effect 建模**：保護被不當消除，九成是因為某 operator 的副作用被錯誤建模（被當成不改被保護的東西）。看這類 bug 先查「中間那個操作真的無副作用嗎」（Ch 13）。
4. **以為所有投機都有 deopt 兜底**：typer 的 range 證明沒有（Ch 16）。「有沒有留 deopt」決定 bug 性質——有 deopt 的靠「拆網」，沒 deopt 的靠「算錯」。
5. **沒 warm-up 就說沒 bug**：投機機器碼只在優化後存在。保護缺失的 bug 只在 TurboFan 編過之後觸發——必須先 warm-up + `%OptimizeFunctionOnNextCall`。

## 進階：再往深一層

- **deopt 的種類**：eager（執行到保護點立刻 deopt）vs lazy（因外部事件，如某個依賴的假設被全域性廢止而標記待 deopt）。還有 `Deoptimizer` 怎麼重建 frame。細節見 `src/deoptimizer/`。
- **dependency / code invalidation**：有些假設不是用 inline 的 CheckMaps 保護，而是登記一個**依賴**——例如「假設這個 prototype 沒被改」，一旦有人改了 prototype，V8 主動廢止所有依賴它的優化碼（不等執行到）。這套 `DependentCode` 機制的缺漏也是 bug 來源。
- **CheckMaps 的 stability**：若一個 Map 被標為 stable（Ch 5 的 transition 相關），TurboFan 可用依賴而非 inline check。stability 假設被破壞的時機是進階攻擊面。
- **effect/control chain 的完整性**：sea-of-nodes 下保護節點掛在 effect/control chain 上，位置由 scheduling 決定。保護被「浮動」到錯位置是這類 bug 的機制根；Turboshaft 的 CFG 讓位置更固定，是其設計動機之一。

## 本章重點整理

- 投機最佳化 = 依 feedback 做型別/Map/狀態假設 + 插保護節點（CheckMaps 等）當安全網 + 賭錯時 **deopt** 回 Ignition。
- deopt 用編譯期記錄的 deopt 資訊重建直譯器狀態；它讓「假設錯」變安全——**前提是保護存在且位置正確**。
- 這類 JIT bug 的形狀是「**該 deopt 卻沒 deopt**」：保護被某 pass 不當消除（多因 side-effect 建模錯誤，Ch 13）或移到錯位置 → 假設被背叛時無人接 → 型別混淆/OOB。
- 和 typer bug（Ch 16，無 deopt）互補：一個靠「拆掉安全網」、一個靠「證明本身算錯」。

## 自我檢核

- [ ] 能解釋「保護節點 + deopt」如何讓一個樂觀假設變安全，並畫出 CheckMaps→deopt 的流程。
- [ ] 不看筆記，能說清楚「assumption 錯」和「保護缺失」的差別，以及為什麼只有後者是漏洞。
- [ ] 能描述「保護被不當消除」最經典的形狀，並說出它和 side-effect 建模（Ch 13）的關係。
- [ ] 能說出哪類投機有 deopt 兜底、哪類沒有（typer range），以及這如何決定 bug 的攻法。

## 延伸閱讀

### 技術文章 / writeup

- **[Introduction to TurboFan](https://doar-e.github.io/blog/2019/01/28/introduction-to-turbofan/)** — Jeremy Fetiveau
  - **這篇說什麼**：CheckMaps、保護、deopt 與 Turbolizer 實作，從利用者視角。
  - **讀哪裡**：speculative optimization 與 CheckMaps 那幾節。
  - **為什麼值得讀**：把本章機制落到可觀察的 IR 圖。
  - **前提**：本章 + Ch 15。

- **[A deep dive into V8 deoptimization / TurboFan guard 消除類 writeup](https://googleprojectzero.blogspot.com/)** — Project Zero（相關系列）
  - **這篇說什麼**：真實「保護被消除 / side-effect 建模錯誤」bug 的拆解。
  - **讀哪裡**：涉及 CheckMaps 消除與 effect chain 的段落。
  - **為什麼值得讀**：把「該 deopt 沒 deopt」落到真實 CVE，Ch 19/20 前導。
  - **前提**：本章 + Ch 13。

### 官方 / 原始碼

- **[`src/deoptimizer/` 與 `src/compiler/` 的 CheckMaps / effect 相關 pass](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/src/compiler/)**
  - **讀哪裡**：Deoptimizer 的 frame 重建；redundancy-elimination / load-elimination 怎麼依 effect chain 消保護。
  - **學到什麼**：保護合法 vs 不合法消除的判準——找這類 bug 的第一手。
  - **前提**：會讀 C++；本章 + Ch 15。

保護講完，回到 typer 範圍最直接的下游消費者——**bounds-check elimination**。下一章看它怎麼依據 typer 的範圍刪掉陣列邊界檢查，以及這條「範圍 → 刪檢查 → OOB」的鏈在實作裡的確切樣子。

→ [Ch 18 bounds-check 消除：範圍如何變成越界](./18-bounds-check-elimination.md)

# Ch 15 — TurboFan 管線：從 bytecode 到機器碼

> **目標**：搞懂 V8 的最佳化編譯器 **TurboFan** 的整條管線——它吃什麼（bytecode + feedback）、經過哪些階段、吐出什麼（機器碼），以及它用的 IR（經典的 **sea-of-nodes**，與 V8 正在遷移的 **Turboshaft**）。這章是 Part 3 的地基：你要先看懂「JIT 怎麼把 JS 編成機器碼、在哪裡嵌入型別假設」，才懂後面的 typer bug、bounds-check 消除、deopt 為何是 bug 的溫床。

> **環境**：V8 13.x、x86-64。**認識論提醒**：V8 的最佳化管線正在從 sea-of-nodes 遷移到 Turboshaft（見下方專框）。絕大多數公開的 V8 JIT 利用文獻寫於 sea-of-nodes 時代，本章以它為教學主體，並標清楚現況差異。

## 為什麼需要這個？

前面 Part 1/2 你看的是「V8 怎麼表示資料、bug 怎麼破壞型別假設」。但有一個關鍵認知還沒建立：**同一段 JS，在直譯器（Ignition）裡跑和在 JIT（TurboFan）編出來的機器碼裡跑，是兩個世界。** 直譯器每一步都查型別、查邊界，相對安全但慢。TurboFan 為了快，會做一件危險的事：**根據「至今觀察到的型別」做假設，把這些假設烘焙進機器碼，省掉檢查。**

這就是 V8 利用的皇冠為什麼是 JIT。一個型別混淆（Ch 9）在直譯器裡可能每次都被型別檢查擋下；但如果能讓 TurboFan 在優化時做出一個「物件永遠是這個型別/這個長度」的假設、然後在執行時背叛這個假設，那段省了檢查的機器碼就會直接做出 OOB 讀寫——又快又穩。要利用這點，你得先懂 TurboFan 怎麼編譯、假設在哪個階段生成、靠什麼保護（deopt）、保護在哪裡會漏。這章把管線鋪開，後面幾章逐一鑽進去。

## 先建立直覺

把 TurboFan 想成一個**過度樂觀的翻譯官**。它看你這段程式跑了幾千次、每次 `a` 都是整數陣列，就說：「我賭 `a` 永遠是整數陣列，所以我把『檢查 a 是不是整數陣列』『檢查 index 有沒有越界』這些囉嗦步驟全拿掉，直接生成最快的機器碼。」——前提是他留了一個**逃生門**：萬一賭錯（`a` 突然變了），就「deopt」丟回直譯器重來。

```
   熱程式碼（跑了很多次）
        │  Ignition 收集 feedback：「a 一直是 SMI 陣列、len 一直 100」
        ▼
   TurboFan 樂觀編譯：
     「假設 a 是 SMI 陣列、len=100」→ 省掉型別檢查、省掉 bounds check
     + 插入保護：if (a 的 Map 變了) deopt
        ▼
   超快機器碼（賭對時）  ───賭錯───▶ deopt 回 Ignition 重跑
```

一句話直覺：**TurboFan 用「賭型別不變 + 逃生門 deopt」換速度。bug 幾乎都在「賭的假設」和「逃生門的完整性」之間的縫隙——假設被背叛、但逃生門沒觸發。**

> 如果你讀過本 repo 的 `advanced_optimization` 課（寫最佳化編譯器），TurboFan 就是那些概念（SSA、型別推斷、冗餘消除、投機最佳化）在一個真實 JS 引擎裡的化身。差別是：那門課教你**寫**最佳化，這門課教你**打**最佳化——找出最佳化做的假設在哪裡可以被背叛。

## TurboFan 的管線階段

概念上的流水線（階段名與順序隨版本演進，抓大骨架）：

```
  1. bytecode + feedback   ← Ignition 產的 bytecode，與執行時收集的型別 feedback
        │
  2. graph building         建出 IR 圖（sea-of-nodes）；feedback 變成「型別假設 + 保護節點」
        │
  3. typing / typer         為每個節點推斷型別與數值範圍（Ch 16）
        │
  4. optimization phases     一堆 pass：inlining、escape analysis（Ch 20）、
        │                    redundancy elimination、bounds-check elimination（Ch 18）、
        │                    representation selection、constant folding...
        │
  5. scheduling + lowering   把圖排成有順序的基本區塊、lower 成接近機器的操作
        │
  6. instruction selection / register allocation / code gen
        ▼
  7. 機器碼（裝回該函式，之後直接跑這份）
```

對利用者最關鍵的是 **2–4**：feedback 在這裡變成假設、typer 在這裡推斷範圍、優化 pass 在這裡**依據那些假設刪掉檢查**。bug 的因果鏈幾乎都是「某個假設被推得太寬 / 某個保護被優化掉 → 某個檢查被不當消除 → OOB」。

### feedback：樂觀的依據

TurboFan 不是憑空樂觀，它的依據是 Ignition 執行期收集的 **feedback vector**：每個 `a[i]`、`o.x`、`a + b` 站點都記錄「至今看到的型別」（這個站點一直是 SMI 陣列存取、這個加法一直是整數加）。TurboFan 讀這些 feedback 決定賭什麼。**所以利用的第一步常是「warm-up」**——先用特定型別跑這段程式幾千次，餵給 feedback「它永遠是這個型別」，誘導 TurboFan 做出你要的假設，然後才背叛它。Ch 0 的 `jitify()` 迴圈就是在做這件事。

## 底層機制：sea-of-nodes 是什麼

TurboFan 經典的 IR 是 **sea-of-nodes**：把程式表示成一張圖，節點是運算（加法、載入、CheckMaps…），邊分三種：

```
  value edge（值依賴）：這個運算的輸入來自哪個節點的輸出
  control edge（控制流）：分支、迴圈、哪個先執行
  effect edge（副作用序）：有副作用的運算（記憶體讀寫、可能呼叫使用者碼）之間的順序
```

為什麼叫「node 的海」？因為沒副作用、沒控制依賴的純運算**不綁死在特定位置**，像漂在海裡，編譯器可以自由移動、合併、重排它們來優化。這個自由度是 TurboFan 強大的來源，但也讓某些分析（尤其**副作用建模**，Ch 13 提過）變複雜——而副作用建模錯誤正是一類 JIT bug（某運算被當成「無副作用」而被自由移動或讓保護失效）。

effect edge 尤其關鍵：它決定「這個 CheckMaps 保護」和「這個記憶體存取」的先後。如果一個優化 pass 錯誤地認為某個 side-effect 不影響某個保護，而把保護移走或刪掉，背叛假設的那條路徑就暢通了。

### 認識論誠實：sea-of-nodes 正在退場（Turboshaft）

> **重要版本說明**：V8 團隊已著手**離開 sea-of-nodes**，改用更傳統的控制流圖（CFG）IR，稱為 **Turboshaft**。據 V8 官方部落格，TurboFan 的 JavaScript backend 已改用 Turboshaft，WebAssembly 管線全程用 Turboshaft；中階的 **Maglev**（Ch 21）本來就用 CFG 而非 sea-of-nodes。
>
> 這對你學習的意義：
> - **概念完全可遷移**：不論 sea-of-nodes 還是 Turboshaft，核心都是「依 feedback 做型別假設、用保護節點 + deopt 兜底、靠 pass 消除冗餘檢查」。bug 的形狀（假設被背叛、保護被漏）不變。
> - **絕大多數公開 writeup 是 sea-of-nodes 時代的**（2018–2023 的經典 typer bug 都是）。你要讀懂它們、在舊版 V8 上重現，就必須懂 sea-of-nodes——這是本章以它為主體的原因。
> - **打新版 V8** 時，要對照 Turboshaft 的 IR 與 pass 重新定位對應概念。遇到和舊 writeup 對不上的地方，先確認目標 build 的管線是哪套。

## 具體範例：看 TurboFan 的輸出

在你 build 的 d8 上，有幾個旗標可以觀察 TurboFan（**未實測，示意用法**；實際輸出龐大）：

```bash
# 印出被優化/deopt 的函式
d8 --allow-natives-syntax --trace-opt --trace-deopt poc.js

# 印出 TurboFan 的 IR 圖與各 pass（非常冗長）
d8 --allow-natives-syntax --trace-turbo poc.js   # 產出可用 Turbolizer 視覺化的檔

# 配合 natives 強制/觀察優化狀態
%PrepareFunctionForOptimization(f);
%OptimizeFunctionOnNextCall(f);
%GetOptimizationStatus(f);
```

典型 warm-up + 觀察的骨架（示意）：

```js
// pipeline.js
function f(a) { return a[0] + a[1]; }   // 想讓它被優化的熱函式
let arr = [1.1, 2.2];
%PrepareFunctionForOptimization(f);
for (let i = 0; i < 100000; i++) f(arr);  // warm-up：餵 feedback「a 是 DOUBLE 陣列」
%OptimizeFunctionOnNextCall(f);
f(arr);                                    // 這次用 TurboFan 編出的機器碼
// 此時 f 裡對 a 的型別/長度假設已烘焙；若之後背叛它而 deopt 沒觸發 → bug
```

重點不是輸出細節，是建立「**先 warm-up 誘導假設，再看它優化後的行為**」這個工作節奏——Part 3 之後所有 PoC 都長這樣。

## 對比與取捨

| 層級 | 速度 | 型別檢查 | 安全性 | 利用相關 |
|---|---|---|---|---|
| Ignition（直譯） | 慢 | 每步都查 | 相對穩 | 假設難持久 |
| Sparkplug（baseline） | 中 | 仍查（非投機） | 穩 | 幾乎無 bug 面 |
| Maglev（中階，CFG） | 快 | 投機、較保守 | 中 | 新興攻擊面（Ch 21） |
| TurboFan（頂階，sea-of-nodes/Turboshaft） | 最快 | **投機、烘焙假設** | 假設可被背叛 | **JIT bug 主場** |

本質取捨：階層越高、投機越激進、省的檢查越多、速度越快，但「假設 vs 現實」的縫隙也越大。TurboFan 把型別/範圍假設推到極致，於是成為最肥沃的 bug 來源——bug 密度與投機激進度正相關。

## 踩雷集錦

1. **以為 JS bug 在直譯器和 JIT 裡一樣**：很多 bug **只在 TurboFan 編出的機器碼裡**成立（省了檢查）。沒 warm-up 逼優化，PoC 根本不觸發——別以為「跑一次沒 crash」就是沒 bug。
2. **把 sea-of-nodes 當成 V8 永恆的 IR**：它正被 Turboshaft 取代。打新版、讀新 source 前先確認管線；舊 writeup 的 IR 圖未必對應你的 build。
3. **忽略 feedback 的角色**：TurboFan 的假設來自 feedback vector。你能透過 warm-up 的型別**操控**它賭什麼——這是利用的主動槓桿，不是被動現象。
4. **以為 deopt 是 bug**：deopt 是**正常**的逃生機制（賭錯就回退）。bug 是「該 deopt 卻沒 deopt」——假設被背叛但保護沒觸發。分清「deopt 發生」和「deopt 該發生卻沒發生」。
5. **把 effect edge 當細節**：sea-of-nodes 裡 effect edge 決定保護和存取的先後；副作用建模錯誤（某運算其實有副作用卻被當無）是一整類 bug（Ch 13、Ch 20）的根。不是細節，是要害。

## 進階：再往深一層

- **Turbolizer**：V8 附的 IR 視覺化工具（`--trace-turbo` 產檔後載入），能一個 pass 一個 pass 地看圖怎麼變。想真懂某個優化怎麼刪掉某個檢查，用它逐 pass 觀察，比讀 code 直觀。
- **各 pass 的原始碼位置**：`src/compiler/` 下，typer（`typer.cc`）、simplified-lowering、escape-analysis、redundancy-elimination、load-elimination 等。要追一個 bug 是哪個 pass 犯的，從這裡定位。
- **Turboshaft 的設計文件**：`src/compiler/turboshaft/` 與 V8 部落格「Land ahoy: leaving the Sea of Nodes」。打新版 V8 必讀，理解新 IR 的 pass 與舊概念的對應。
- **投機與 feedback 的 polymorphism**：feedback 可以是 mono/poly/megamorphic（Ch 5）。TurboFan 對不同 feedback 狀態的處理不同——megamorphic 站點往往不優化或走通用路徑，這影響哪些站點可被利用。

## 本章重點整理

- TurboFan 是 V8 頂階 JIT：讀 bytecode + feedback，經 graph building → typer → 優化 pass → lowering → code gen，吐出機器碼。
- 它**依 feedback 做型別/範圍假設、把假設烘焙進機器碼、省掉檢查**，靠 deopt 當逃生門。JIT bug 幾乎都在「假設被背叛但 deopt 沒觸發」的縫隙。
- 經典 IR 是 **sea-of-nodes**（value/control/effect 三種邊，純運算自由漂浮）；**V8 正遷移到 Turboshaft（CFG）**，Maglev 也用 CFG。概念可遷移，但公開文獻多為 sea-of-nodes 時代，打新版要重新對照。
- 利用節奏：**warm-up 誘導假設 → 背叛假設**；沒 warm-up 逼優化，JIT bug 不觸發。

## 自我檢核

- [ ] 能解釋「同一段 JS 在 Ignition 和 TurboFan 裡為什麼是兩個安全世界」。
- [ ] 不看筆記，能說出 TurboFan 管線的大階段，以及「型別假設」在哪個階段生成、靠什麼保護。
- [ ] 能解釋 sea-of-nodes 的三種邊，特別是 effect edge 為什麼和 bug 相關；並知道 Turboshaft 是什麼、現況如何。
- [ ] 能說出「warm-up」在利用裡扮演什麼角色，以及「該 deopt 卻沒 deopt」為什麼是 bug 而 deopt 本身不是。

## 延伸閱讀

### 官方 / 部落格

- **[Digging into the TurboFan JIT](https://v8.dev/blog/turbofan-jit)** 與 **[TurboFan docs](https://v8.dev/docs/turbofan)** — v8.dev
  - **讀哪裡**：管線階段與 sea-of-nodes 的設計動機。
  - **和本章關聯**：本章管線與 IR 的官方第一手。
  - **前提**：Ch 2（執行層）。

- **[Land ahoy: leaving the Sea of Nodes](https://v8.dev/blog/leaving-the-sea-of-nodes)** 與 **[Maglev — V8's Fastest Optimizing JIT](https://v8.dev/blog/maglev)** — v8.dev
  - **讀哪裡**：sea-of-nodes 的痛點與 Turboshaft 的 CFG 取向；Maglev 為何用 CFG。
  - **學到什麼**：本章認識論誠實框的權威出處——遷移現況。
  - **前提**：本章管線段。

### 技術文章

- **[Introduction to TurboFan](https://doar-e.github.io/blog/2019/01/28/introduction-to-turbofan/)** — Jeremy Fetiveau（doar-e）
  - **這篇說什麼**：從利用者角度走一遍 TurboFan 管線、sea-of-nodes、typer、怎麼用 Turbolizer 讀圖。
  - **讀哪裡**：整篇；sea-of-nodes 與 typer 那幾節對 Part 3 最關鍵。
  - **為什麼值得讀**：目前把 TurboFan 講給「要打它的人」聽最清楚的一篇，Part 3 的事實共同基礎。
  - **前提**：本章；配合 Turbolizer 實作。

管線鋪開了。下一章鑽進最關鍵的一個階段——**typer**：TurboFan 怎麼推斷每個值的型別與**數值範圍**，以及這個範圍推斷為什麼是消除檢查（與製造 OOB）的核心。

→ [Ch 16 typer 與 range types：TurboFan 怎麼推斷範圍](./16-typer-range-types.md)

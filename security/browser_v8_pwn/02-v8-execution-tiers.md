# Ch 2 — V8 四層執行引擎與 GC 總覽

> **目標**：建立 V8 怎麼「跑」一段 JavaScript 的全景——從 bytecode 直譯到四層逐步最佳化（Ignition → Sparkplug → Maglev → TurboFan）、feedback 如何驅動 tiering、deopt 何時發生，以及 GC 怎麼管理記憶體。這是後面每一章的座標系：講漏洞時你要知道它落在哪一層。

> **環境**：V8 13.x、x86-64。tier-up 的門檻數字是**近似值且版本敏感**，本章會明講哪些是概數。

## 為什麼需要這個？

你學利用，為什麼要先懂執行引擎的四層架構？因為**V8 絕大多數高價值漏洞就長在「最佳化」這件事上**。

想一下矛盾在哪：JavaScript 是動態型別語言，`a + b` 在執行前你不知道 `a`、`b` 是數字、字串還是物件。最保守的做法是每次都查型別、每次都走完整的慢路徑——但那樣慢到不能用。於是 V8 做了一個賭注：**先觀察這段程式實際都餵進什麼型別，然後賭它接下來也是同樣的型別，據此產生一份「假設型別固定」的快速機器碼**。

這個賭注就是漏洞的溫床。賭對了，飛快；賭錯了，要有一條安全的退路（deopt）把你拉回慢路徑。而「怎麼判斷賭錯了」「退路夠不夠嚴謹」「最佳化器推論型別時有沒有推錯」——這三件事的任何一個出 bug，就是 Part 3 整個 Part 在打的 JIT 漏洞。

所以在碰任何漏洞之前，你得先有一張圖：**哪一層在做什麼賭注、賭注寫在哪、賭錯了怎麼退**。

## 先建立直覺

把 V8 執行一個 function 想成一條「隨用越熱、編譯越兇」的輸送帶：

```
   冷 ─────────────────────────────────────────────► 熱
   │                                                   │
 Ignition          Sparkplug         Maglev        TurboFan
 (直譯 bytecode)   (無最佳化         (中階          (頂級最佳化
  邊跑邊記型別      baseline 機器碼)  最佳化)        aggressive)
                        ▲                ▲               ▲
                        │                │               │
                   呼叫夠多次       feedback 夠      feedback 夠
                   (約 8 次)        (約數百次)       (約數千次)
                                         │               │
                                         └──── 賭錯型別 ──┘
                                                 ▼
                                         deopt：丟掉最佳化碼，
                                         退回 Ignition 重新觀察
```

核心直覺三條，先記住：

1. **越熱的程式碼，V8 越捨得花時間把它編得更快**。沒人想為只跑一次的函式做昂貴的最佳化。
2. **最佳化的燃料是 feedback**——執行時觀察到的型別資訊。沒有 feedback，最佳化器無從賭起。
3. **最佳化永遠是「有條件的賭注」**，條件寫成 code 裡的檢查（guard）。賭注失效就 deopt。

> 如果你讀過 `ssa_optimizations` 或 `advanced_optimization`，這裡的 Maglev/TurboFan 就是你學過的那種 SSA-based 最佳化器，只是多了「基於 runtime feedback 做投機最佳化」這一層——這正是靜態編譯器沒有、而本課要打的東西。

## 四層，各做什麼

### Ignition：直譯器，也是 feedback 的採集器

Ignition 把原始碼編成**bytecode**（一種精簡的堆疊式指令集），然後直譯執行。它的另一個關鍵角色是**邊跑邊填 feedback vector**：每個會因型別而異的操作（`+`、property load、function call……）在 feedback vector 裡有一格，記下「這個位置到目前為止都看到什麼」——物件的形狀（Map）、值是 Smi 還是 double、呼叫的是哪個 function。

```js
function add(a, b) { return a + b; }
add(1, 2);        // feedback: 這個 + 看到的是 Smi + Smi
add(3, 4);        // 還是 Smi + Smi，feedback 更有信心
```

這份 feedback 就是上層最佳化器的賭本。**沒有 Ignition 先跑過、先採集，上面三層無從最佳化。**

### Sparkplug：baseline，不賭型別只求快出碼

Sparkplug（2021 導入）是一個**不做最佳化**的 baseline 編譯器。它幾乎是「把 bytecode 一條一條翻成機器碼」，不做型別投機、不需要 feedback。好處是編得極快、產出的機器碼又比直譯快。它填補了「Ignition 太慢、但還不值得花大錢上 Maglev」的中間地帶。

因為它不賭型別，**Sparkplug 本身幾乎不是 JIT 漏洞的來源**——它沒有「推論型別」這個會出錯的環節。記住這點：漏洞密度和「投機程度」正相關。

### Maglev：中階最佳化器，投機但克制

Maglev（約 2023–2024 成熟）是一個**中階**最佳化器：它建一個較簡化的 SSA 圖，用 feedback 做型別投機（例如賭某個 property 一直是同一個 Map，就用固定 offset 直接 load），但最佳化沒有 TurboFan 那麼激進。它的定位是「編譯速度約比 TurboFan 快一個數量級，產出的碼約比 Sparkplug 快一倍」（概數，來源見延伸閱讀）。

Maglev 的出現擴大了「投機最佳化」的攻擊面——它是比 TurboFan 新的程式碼，本課 Ch 21 專門看它帶來的新 bug 類型。

### TurboFan：頂級最佳化器，最兇也最多洞

TurboFan 是最上層，用 **sea-of-nodes** IR，做激進的最佳化：型別推論（typer）、範圍分析、冗餘消除（包含消掉它「證明」不會越界的 bounds check）、escape analysis、inlining……。賭得越兇，一旦哪個推論錯了，產出的機器碼就可能做出「用一個被錯誤證明在範圍內的 index 去存取」這種事——那就是 OOB。

Part 3（Ch 15–22）整個在拆 TurboFan，Ch 15 會把這張 pipeline 攤開。現在只要記住：**它是漏洞最密集的一層，因為它賭得最兇。**

## 底層機制：tiering up 與 deopt

### 怎麼決定往上爬一層

V8 用「執行熱度」決定 tier-up。傳統上是計數器（invocation + loop back-edge），達到門檻就往上編。近似門檻（**概數、版本會變**）：

| 轉換 | 近似門檻 | 需要 feedback？ |
|---|---|---|
| Ignition → Sparkplug | 約 8 次呼叫 | 否 |
| Sparkplug → Maglev | 約數百次（常見引用 ~500） | **是** |
| Maglev → TurboFan | 約數千次（常見引用 ~6000） | **是** |

> 認識論誠實：這些數字在不同來源有出入（例如 Maglev 門檻有人寫 400、有人寫 500），而且新版 V8 已改用**profile-guided tiering**——不是死計數，而是用 profiling 決定要不要、何時 tier-up，甚至跨執行階段記住上次的 profile。所以**別把數字當常數背**；要精確值去讀你版本的 `src/execution/tiering-manager.cc`。重點是相對關係：越上層門檻越高、越依賴 feedback。

一個關鍵細節：**如果觀察期間 feedback 變了**（例如原本都是 Smi，突然來一個 double），計數器會重置——因為賭本變了，得重新累積信心。利用時我們反過來用這點：先用固定型別「餵熟」一個函式讓它上 TurboFan，再用一個意外型別觸發我們要的錯誤路徑。

### deopt：賭錯了怎麼退

最佳化碼裡埋著 guard（例如 `CheckMaps`：確認物件還是我當初賭的那個 Map）。guard 失敗就 **deoptimize**：丟棄這份最佳化機器碼，把執行狀態「翻譯」回 Ignition 的 bytecode 狀態，從直譯器繼續跑，彷彿最佳化從沒發生過。

```js
function f(o) { return o.x; }   // TurboFan 賭 o 一直是某個 Map
// ...餵很多次同形狀的 o，上了 TurboFan...
f({x: 1, y: 2});                // 換一個形狀 → CheckMaps 失敗 → deopt
```

> 你可以用 `--trace-deopt` 看每次 deopt 發生的時機與原因，Ch 17 會大量用到。deopt 機制本身也可能是攻擊面：如果「最佳化碼對世界的假設」和「deopt 時實際的狀態」對不齊，就有空子（Ch 20）。

## GC 總覽：為什麼利用者要在乎垃圾回收

V8 的 GC（代號 **Orinoco**）是**分代式（generational）**的，基於一個經驗法則：「大多數物件很年輕就死」。

```
         V8 JavaScript heap
 ┌──────────────────────────────────────────┐
 │  Young generation (nursery)               │
 │   ├ 新物件都先生在這                        │
 │   └ Scavenger：半空間複製收集，又快又頻繁    │  ← 物件會被「搬家」
 │  Old generation                           │
 │   ├ 活過幾輪 young GC 的物件晉升到這         │
 │   └ Mark-Compact：標記—整理，較慢較少       │  ← 也會搬、會壓實
 └──────────────────────────────────────────┘
```

對利用者，GC 有兩個直接影響，現在先建立意識，Ch 8 深講：

1. **物件會移動**。young GC（Scavenger）用複製式收集，活下來的物件被搬到另一個半空間；old GC（Mark-Compact）會壓實。這代表「你記下的某個物件位址，可能在一次 GC 後失效」——利用要嘛避免觸發 GC，要嘛用 GC 不會搬的東西（例如 ArrayBuffer 的 backing store 在 heap 外）當立足點。
2. **GC 可能在你不想要的時候清掉或改寫東西**。堆風水（heap grooming，Ch 26）就是在和 GC 的行為博弈。

> **別混淆**：V8 還有一個叫 **Oilpan** 的 GC，但那是給 **Blink（Chrome 的 DOM/C++ 物件）** 用的 C++ 垃圾回收器，**不是**管 JavaScript heap 的那個。本課講 JS 物件生命週期時指的是 Orinoco（Scavenger + Mark-Compact），不是 Oilpan。看 writeup 時這兩個名字別搞混。

## Isolate 與 Context：物件住在哪

兩個容器概念，後面會一直出現：

- **Isolate**：一個獨立的 V8 執行個體，有自己的 heap、自己的 GC。多數嵌入情境一條執行緒一個 Isolate。你的所有物件都活在某個 Isolate 的 heap 裡。pointer compression 的 cage（Ch 3）就是以 Isolate/heap 為單位。
- **Context**：Isolate 裡的一個獨立全域環境（一組 global object 與內建物件）。一個 Isolate 可以有多個 Context（例如不同 iframe）。

利用時你幾乎都在「單一 Isolate、單一 Context」內工作，先知道這兩個詞指什麼即可。

## 對比與取捨：為什麼要四層而不是一層

| 設計 | 優點 | 缺點 |
|---|---|---|
| 只有直譯器 | 啟動快、省記憶體 | 熱程式碼太慢 |
| 只有頂級 JIT | 熱程式碼極快 | 冷啟動慢、編譯成本高、佔記憶體 |
| **四層漸進** | 冷的省成本、熱的才花大錢最佳化 | 複雜；tiering/deopt 的狀態同步是 bug 溫床 |

為什麼不是兩層（直譯 + TurboFan）就好？因為中間地帶太大：有大量「不夠冷到該直譯、又不夠熱到值得 TurboFan」的程式碼。Sparkplug 和 Maglev 就是來填這段的——這也是近年 V8 新增的兩層，攻擊面跟著長出來。

## 踩雷集錦

1. **以為「JIT = TurboFan」**：現在有四層，Sparkplug（baseline）和 Maglev（中階）都會產機器碼。講 JIT 漏洞時要分清是哪一層——Sparkplug 幾乎不投機所以少洞，Maglev 和 TurboFan 才是重點。
2. **把 tier-up 門檻當精確常數背**：那些數字是概數且版本會變，新版還改用 profile-guided tiering。要準去讀 `tiering-manager.cc`。
3. **把 Oilpan 當成 JS heap 的 GC**：Oilpan 是 Blink C++ 物件的 GC；JS 物件生命週期是 Orinoco（Scavenger + Mark-Compact）。
4. **忘了 feedback 改變會重置計數**：想讓函式穩定上 TurboFan，餵的型別要一致；混型別會讓它一直卡在低層或反覆 deopt。
5. **以為 deopt 只是「變慢」**：deopt 是「最佳化碼的世界觀」和「直譯器的真實狀態」之間的一次翻譯，翻譯的假設若和攻擊者造成的狀態對不齊，就是漏洞（Ch 20）。

## 進階：再往深一層

- **OSR（On-Stack Replacement）**：一個正在跑的長迴圈可以在**執行到一半**被換成最佳化版本，不必等下次呼叫。`--trace-osr` 可看。利用上常用長迴圈逼某段碼即時上 TurboFan。
- **`%OptimizeFunctionOnNextCall(f)` / `%PrepareFunctionForOptimization(f)`**：在 `--allow-natives-syntax` 下手動強制某函式下次呼叫就上最佳化，省去餵幾千次的麻煩。這是本課寫 JIT PoC 的標準手法，Ch 17 開始大量用。
- **`--trace-opt` / `--trace-deopt` / `--print-opt-code`**：分別看「何時最佳化」「何時 deopt、為什麼」「產出的機器碼」。Part 3 的三件套。
- **sea-of-nodes**：TurboFan 的 IR，把控制流和資料流放進同一張圖。Ch 15 專講；若讀過 `advanced_optimization` 的對應章可直接銜接。

## 本章重點整理

- V8 四層：Ignition（直譯 + 採 feedback）→ Sparkplug（baseline 不投機）→ Maglev（中階投機）→ TurboFan（頂級激進投機）。
- 最佳化是「基於 feedback 的有條件賭注」，用 guard 守著，賭錯就 deopt 退回 Ignition。
- 漏洞密度和「投機程度」正相關：Maglev/TurboFan 是 JIT 漏洞主場，Sparkplug 幾乎沒有。
- GC 是 Orinoco（分代：Scavenger + Mark-Compact），**物件會移動**；Oilpan 是 Blink C++ 的，別混淆。

## 自我檢核

- [ ] 不看筆記，能用自己的話說出「為什麼最佳化是漏洞溫床」——投機、賭注、guard、deopt 四個詞串成一句。
- [ ] 能解釋 feedback vector 是誰填的、給誰用的。
- [ ] 有人問你「V8 的 JIT 是不是就是 TurboFan」，你能說出哪裡不精確。
- [ ] 能說出 GC 會移動物件這件事對「記下一個物件位址」的利用意味著什麼。

## 延伸閱讀

### 官方部落格

- **[Sparkplug — a non-optimizing JavaScript compiler](https://v8.dev/blog/sparkplug)** — V8 team
  - **讀哪裡**：整篇；重點是「為什麼需要一個不最佳化的 baseline 編譯器」。
  - **和本章的關聯**：解釋 Sparkplug 填的那段中間地帶，以及它為何幾乎不投機（所以少洞）。
  - **前提**：本章讀完即可。

- **[Maglev — V8's Fastest Optimizing JIT](https://v8.dev/blog/maglev)** — V8 team
  - **讀哪裡**：架構概覽與「Maglev vs TurboFan/Sparkplug 的定位」那幾段。
  - **學到什麼**：Maglev 的 SSA 圖與投機程度，本章概數（10x 編譯速度 / 2x 執行速度）的出處。
  - **和本章關聯**：Ch 21 打 Maglev 前的背景。

### 技術文章

- **[Profile-Guided Tiering in the V8 JavaScript Engine](https://community.intel.com/t5/Blogs/Tech-Innovation/Client/Profile-Guided-Tiering-in-the-V8-JavaScript-Engine/post/1679340)** — Intel（與 V8 team 合作）
  - **這篇說什麼**：V8 如何從固定計數門檻演進到 profile-guided tiering，附各轉換的近似 invocation 數。
  - **讀哪裡**：門檻表格與「feedback 改變導致計數重置」那段——本章那張表與「別背常數」告誡的依據。
  - **為什麼值得讀**：直接解釋了 tier-up 決策的現況，而非過時的死計數說法。

- **[An Introduction to Chrome Exploitation — Maglev Edition](https://www.matteomalvica.com/blog/2024/06/05/intro-v8-exploitation-maglev/)** — Matteo Malvica
  - **這篇說什麼**：從利用者視角看 Maglev，把「tier、feedback、deopt」接到實際漏洞。
  - **讀哪裡**：前半的 tier/feedback 背景；後半利用細節到 Part 3 再回來。
  - **前提**：本章 + 基本 x86-64。

### 原始碼

- **[`src/execution/tiering-manager.cc`](https://chromium.googlesource.com/v8/v8/+/refs/heads/main/src/execution/tiering-manager.cc)**
  - **讀哪裡**：tier-up 決策邏輯；想知道你版本的「真正門檻/策略」就看這裡，而不是任何教學裡的數字。
  - **前提**：會讀 C++；對照本章的四層模型看。

搞懂了「程式怎麼被一層層編得更快」，下一章往下鑽一層：這些被操作的「值」在記憶體裡到底長什麼樣——Smi、HeapObject、tag、以及會貫穿全課的 pointer compression。

→ [Ch 3 值的表示：Smi、HeapObject、pointer tagging 與 pointer compression](./03-value-representation.md)

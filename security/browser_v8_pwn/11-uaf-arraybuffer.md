# Ch 11 — UAF 與 ArrayBuffer：懸空的 backing store

> **目標**：搞懂 V8 裡「釋放後使用（use-after-free, UAF）」最經典的形狀——指向一塊**已被釋放或 detach 的 backing store**的懸空引用。理解 detach、GC 回收、以及「操作中途釋放」三種觸發，UAF 的 free/reclaim/use 三步在 V8 的具體對應，以及它為什麼天生就是強原語（直接跨進堆外）。

> **環境**：V8 13.x、x86-64、pointer compression 開啟。

## 為什麼需要這個？

Ch 10 的 OOB 是「指標對、走太遠」；UAF 是另一種——「走的距離對，但指的東西已經不在了」。在 V8，UAF 特別致命，因為很多引用指向的是**堆外的 backing store**（Ch 7）：一旦那塊堆外記憶體被釋放、又被別的東西重用，你手上那個懸空的 TypedArray 就成了「對一塊別人正在用的記憶體的讀寫窗口」——而且是堆外、完整 64-bit、跳出 cage。

這和 OOB 的「相對界外」比起來，UAF 常常**更接近任意讀寫**：你不需要先踩相鄰物件、再放大；一個指向已釋放堆外記憶體的 TypedArray，只要那塊記憶體被你控制的東西重用，你立刻就有「對受控內容的結構化讀寫」。這就是為什麼 detach 相關的 UAF 是 V8/瀏覽器史上反覆出現的高價值 bug。

Ch 7 已經埋了線：detach 的危險在「視窗還指著一塊即將失效的緩衝區」的時間差。這章把那條線拉成完整的 bug class。

## 先建立直覺

把 backing store 想成一間**旅館房間**，TypedArray 是你手上的**房卡**。正常流程：退房（detach/釋放）時房卡作廢、進不去。UAF 是：**你退房了，但房卡沒作廢**；旅館把房間租給新客人（重用），而你的舊房卡還能開門——你就進得去別人的房間，看他/改他的東西。

```
  正常：
    有房卡 → 退房 → 房卡作廢 → 開不了門 ✔

  UAF：
    有房卡(TA) ─ detach/free ─▶ 房間被釋放
                                     │ 新客人入住（reclaim：你控制的物件佔用這塊記憶體）
    舊房卡還能開 ────────────────────▶ 你讀/寫到新客人的內容（use）
```

一句話直覺：**UAF = 釋放了但引用沒失效；那塊記憶體被重用後，舊引用就成了對「別人內容」的讀寫窗口。** 關鍵三步：free（釋放）、reclaim（重用，最好是你控制的內容）、use（用舊引用讀寫）。

> 回看 [Ch 8](./08-gc-and-exploitation.md)：GC 的「回收 + 按 size class 重用」正是 free 和 reclaim 的機制來源；[Ch 7](./07-arraybuffer-typedarray.md)：detach 是另一種 free。UAF 把這兩章接起來。

## 三種「free」從哪來

V8 的 ArrayBuffer UAF 的「釋放」通常來自這三處：

**(1) detach（最經典）**：`structuredClone` transfer、`postMessage`、WASM memory grow 都會 detach buffer——backing store 的所有權被轉移/釋放，buffer 的 `byte_length` 應歸零、view 應失效。bug 是：某條路徑在 detach 前**快取了** view 的指標/長度，detach 後那塊記憶體釋放/重用，而快取的指標仍被用。

**(2) GC 回收**：backing store 的生命週期由一個 `BackingStore` C++ 物件（Ch 7 進階）管理 refcount。若某處少算了一次引用、或在物件變不可達後仍留著裸指標，GC 回收後裸指標懸空。

**(3) 操作中途釋放（callback）**：這是和 Ch 13 交織的核心形狀。許多 V8 內建（`Array.prototype` 方法、`TypedArray` 的 `sort`/`fill`/`set`、JSON、正則……）在執行中會呼叫**使用者可控的 callback**（`valueOf`、`toString`、`Symbol.toPrimitive`、Proxy trap、比較函式）。如果 V8 在 callback 之前拿了 backing store 指標/長度，callback 裡 detach 或縮小了 buffer，callback 回來 V8 卻**用舊指標/舊長度**繼續操作——UAF 或 OOB。

```
  TA.sort(cmp)：
    1. V8 取得 backing store 指標 ptr、長度 len
    2. 呼叫 cmp(a, b)  ← 使用者程式！這裡 detach(TA) 或 resize
    3. V8 用步驟 1 的舊 ptr/len 繼續排序 ← 懸空！
```

## 底層機制：為什麼 UAF 直通堆外任意讀寫

把三步落到 V8：

```
  free:    detach / GC 回收 → backing store 那塊「堆外記憶體」被釋放回配置器
  reclaim: 你配置一個新的、大小相近的物件（另一個 ArrayBuffer、字串、陣列...），
           配置器很可能把剛釋放的那塊給它 → 你「控制了」那塊記憶體的內容
  use:     用懸空的舊 TypedArray 讀/寫那塊記憶體 → 讀出/改寫新物件的內容
```

威力為什麼大：懸空的是一個 **TypedArray 視窗**，它對那塊記憶體提供**結構化、可重複**的讀寫（`ta[i] = ...`），不是一次性。如果 reclaim 進去的是另一個物件的敏感結構（例如另一個 ArrayBuffer 的 metadata、或含指標的物件），你就能讀出指標（洩漏）、改寫指標（偽造）——幾乎直接是任意讀寫的半成品。而且 backing store 在堆外、是完整 64-bit，一開始就跳出 cage。

> 對比 OOB（Ch 10）：OOB 要先踩相鄰物件、改 length、再改 backing_store 才升級；UAF 的懸空 TypedArray 常常**一步到位**成為受控記憶體的窗口。這是 detach UAF 歷來高價值的原因。

## 具體範例：detach-in-callback 的形狀

下面展示「callback 中途 detach」的 bug 形狀（**概念示意，非特定可觸發 CVE**；真案例在 Ch 14/進階 writeup）：

```js
// 概念示意：某個「取長度 → 呼叫 callback → 用舊長度操作」的內建
let ab = new ArrayBuffer(0x1000);
let ta = new Float64Array(ab);

let evil = {
  valueOf() {
    // 操作進行到一半，V8 已快取了 ta 的 ptr/len，此時我們把它抽掉：
    structuredClone(ab, { transfer: [ab] });   // detach → backing store 釋放
    // 立刻配置同大小物件填回那塊記憶體（reclaim）
    let reclaim = new ArrayBuffer(0x1000);      // 很可能拿到剛釋放的那塊
    // ...在 reclaim 裡擺好我們要的位元...
    return 0x800;                                // 回傳一個「index/length」給 V8 繼續用
  }
};

// 假想的脆弱 API：它在取得 ta 的指標後才對 evil 做數值轉換，然後用舊指標寫
vulnerable_fill(ta, evil);   // ← callback 回來後 V8 用懸空指標寫 → 寫進 reclaim 的記憶體
```

形狀要記住：**在 V8「取指標」和「用指標」之間，塞一個 callback 把那塊記憶體抽換掉。** 真 bug 的差別只在「哪個內建有這個 TOCTOU（檢查到使用之間）窗口、以及它信任舊指標/舊長度到什麼程度」。

正常對照（可在 node 跑，建立「detach 後該失效」的基準）：

```js
let ab = new ArrayBuffer(8);
let ta = new Uint8Array(ab);
ta[0] = 0x41;
structuredClone(ab, { transfer: [ab] });   // detach
console.log(ta.length);   // 0 —— 正常：view 失效了
console.log(ta[0]);       // undefined —— 正常
// UAF bug 就是「某條路徑沒遵守上面這個失效語意」
```

## 對比與取捨

| 來源 | free 怎麼發生 | reclaim 怎麼控 | 典型產物 |
|---|---|---|---|
| detach（transfer/postMessage/WASM grow） | backing store 所有權轉移/釋放 | 配置同大小 ArrayBuffer/物件 | 懸空 TypedArray → 受控堆外讀寫 |
| GC 回收 | 物件不可達、refcount 歸零 | 按 size class 配置同型物件 | 懸空指標 → 型別混淆 |
| callback 中途釋放 | callback 裡 detach/resize | callback 裡立刻 reclaim | TOCTOU，一步到受控記憶體 |

本質取捨：V8 為效能在「取指標」後快取它、並允許內建呼叫使用者 callback（為了語言語意正確），這兩件事交會處就是 UAF 窗口。要嘛每次重取指標/重驗長度（慢且繁瑣），要嘛冒 TOCTOU 風險——歷史上 V8 多次在這條線上出血。

## 踩雷集錦

1. **以為 detach 後 view 一定安全**：語意上該失效，但 bug 正是「某路徑在 detach 前快取指標、detach 後仍用」。評估一個操作時，問「它有沒有在呼叫 callback 前就拿了指標/長度」。
2. **忽略不起眼的 callback 來源**：`valueOf`/`toString`/`Symbol.toPrimitive`/Proxy trap/比較函式/getter 都是使用者程式進入點。一個「看起來只是轉型成數字」的參數，可能就是 detach 的時機（Ch 13 專講）。
3. **把 UAF 和 OOB 混為一談**：OOB 是指標對、走太遠；UAF 是指標指向已釋放記憶體。放大路徑不同——UAF 重在「控制 reclaim 的內容」，OOB 重在「控制相鄰是什麼」。
4. **以為 reclaim 很難**：V8/配置器按大小重用，剛釋放的塊很可能立刻給同大小的下一個配置。grooming（Ch 26）讓 reclaim 高度可靠，不是碰運氣。
5. **忽略 SharedArrayBuffer 不能 detach**：shared buffer 無 detach 語意，這條 UAF 路徑不適用；但它有自己的跨 thread 競態面。別把一般 buffer 的 detach UAF 套到 shared 上。

## 進階：再往深一層

- **BackingStore 的 refcount 與釋放路徑**：精確的 free 時機看 `src/objects/backing-store.cc` 的 refcount 增減。resizable ArrayBuffer、WASM memory 共享同一套，釋放路徑更複雜，是較新的攻擊面。
- **detach 的「標記 vs 實際釋放」**：detach 先把 buffer 標記為 detached、再（可能稍後）釋放 backing store。中間的時間差、以及 view 是否重讀 detached flag，決定了是乾淨失敗還是 UAF。
- **TOCTOU 的系統性檢測**：Fuzzilli（Ch 36）等 fuzzer 專門生成「操作中穿插 side-effect callback」的程式來撞這類 bug。理解 UAF 的 TOCTOU 形狀，才讀得懂 fuzzer 為何那樣構造語料。
- **UAF → 型別混淆**：GC 型 UAF 裡，懸空指標指向的 slot 被配置成**不同型別**的物件後，舊指標按舊型別解讀 → 回到 Ch 9 的型別混淆。UAF 和混淆常是同一枚硬幣。

## 本章重點整理

- UAF = 釋放了但引用沒失效；那塊記憶體被 reclaim 後，舊引用成為對「別人內容」的讀寫窗口。三步：free、reclaim、use。
- V8 的 free 來自三處：detach（transfer/postMessage/WASM grow）、GC 回收、**callback 中途釋放**（TOCTOU，和 Ch 13 交織）。
- 懸空的是 **TypedArray 視窗 + 堆外 backing store**，提供結構化、可重複、堆外、完整 64-bit 的讀寫——常常一步接近任意讀寫，比 OOB 更直達。
- reclaim 可靠是因為配置器按 size class 重用（grooming，Ch 26）；UAF 與型別混淆常是同一形狀的兩面。

## 自我檢核

- [ ] 能用房卡比喻解釋 free/reclaim/use 三步，並對應到 V8 的 detach 與 GC。
- [ ] 不看筆記，能說出三種 free 來源，以及為什麼 callback 是最常見的觸發。
- [ ] 能解釋「為什麼 UAF 常比 OOB 更接近任意讀寫」——和堆外 backing store、結構化窗口有關。
- [ ] 能說出 reclaim 為什麼不是碰運氣，以及 UAF 怎麼退化成型別混淆。

## 延伸閱讀

### 技術文章 / writeup

- **[Virtually Unlimited Memory: Escaping the Chrome Sandbox (或 detach-UAF 系列 writeup)](https://securitylab.github.com/research/)** — GitHub Security Lab
  - **這篇說什麼**：真實 ArrayBuffer/TypedArray UAF 從 detach 到受控讀寫的鏈。
  - **讀哪裡**：涉及 backing store 釋放與 reclaim 的段落。
  - **為什麼值得讀**：把本章三步落到真實案例與 grooming。
  - **前提**：本章 + Ch 7、Ch 8。

- **[Attacking JavaScript Engines (Phrack 70:9)](http://www.phrack.org/papers/attacking_javascript_engines.html)** — saelo
  - **這篇說什麼**：UAF 與型別混淆的通用心法、reclaim 的思路。
  - **讀哪裡**：UAF 與 heap spray/grooming 那幾節。
  - **為什麼值得讀**：UAF→原語的共同語言來源。
  - **前提**：本章 + Ch 9。

### 官方 / 原始碼

- **[`src/objects/backing-store.cc`](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/src/objects/backing-store.h)** 與 **[ECMAScript DetachArrayBuffer](https://tc39.es/ecma262/#sec-detacharraybuffer)**
  - **讀哪裡**：backing-store 的 refcount/free；spec 的 detach 抽象操作與「每次存取要重檢 detached」的規範。
  - **學到什麼**：規範要求 vs 實作快取之間的縫隙——UAF 的理論出處。
  - **前提**：本章；code 需會 C++。

OOB 和 UAF 都講了。下一章補上常被低估的一類——**整數邊界**：Smi 範圍、長度計算的溢位/截斷，它們很少是終點，但常是 OOB/UAF 的起點。

→ [Ch 12 整數邊界：Smi、範圍與截斷](./12-integer-boundary.md)

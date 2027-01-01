# Ch 7 — ArrayBuffer 與 TypedArray：堆外的 backing store

> **目標**：搞懂 `ArrayBuffer` 的原始位元組緩衝區（backing store）為什麼配在 **V8 heap 之外**、由一個 external pointer 指向，`TypedArray`／`DataView` 如何當成這塊緩衝區的「視窗」，detach（分離）的語意，以及為什麼「控制 backing store 指標」是通往任意讀寫（Ch 25）與 sandbox 逃逸（Ch 30）的一條主幹道。

> **環境**：V8 13.x、x86-64、pointer compression 開啟、V8 sandbox 的 external pointer table 概念在 Ch 28/30 深講，本章先鋪。

## 為什麼需要這個？

前面講的一般陣列（Ch 6）元素存在 V8 heap 裡、受 GC 管理、受 pointer compression 的 4GB cage 限制。但有一類需求不吃這套：**和外界交換原始位元組**——WebGL 的頂點資料、`fetch` 回來的二進位、WASM 的線性記憶體、音訊樣本。這些資料往往很大（上百 MB）、生命週期和 JS 物件不同、而且要能直接餵給 C++/GPU/系統呼叫，不能每個 byte 都包成 tagged 值。

於是 ECMAScript 給了 `ArrayBuffer`：一塊**固定長度的原始位元組**。V8 的實作把這塊位元組配在 **heap 之外**（用 C++ 的配置器，不是 JS heap 的 cage），JS heap 裡只留一個小小的 `JSArrayBuffer` 物件，裡面存一個**指向堆外緩衝區的 external pointer** 和 `byte_length`。`TypedArray`（`Uint8Array`、`Float64Array`…）和 `DataView` 則是「如何解讀這塊位元組」的視窗。

對利用者，這章是分水嶺。一般陣列的 OOB 被關在 cage 內（Ch 3 的壓縮指標只能碰 4GB）；但 **ArrayBuffer 的 backing store 指標是一個指向 cage 外、完整 64-bit 的位址**。如果你能偽造或改寫一個 TypedArray 的 backing store 指標，你的讀寫就**跳出了 cage，變成對整個進程位址空間的任意讀寫**。這正是 Ch 25 任意讀寫原語最常見的收尾形狀，也是為什麼 V8 sandbox（Ch 28）要用 external pointer table 把這個指標「關起來」。

## 先建立直覺

把 `ArrayBuffer` 想成一塊**倉庫裡的空白膠捲**（純位元組，沒有格式）。`TypedArray` 是一台**投影機**：它不自己存資料，而是指著那塊膠捲，說「從第 N 格開始，每 8 byte 當一個 double 放給我看」。同一塊膠捲可以被好幾台投影機（不同 TypedArray）用不同格式、不同起點投影。

```
   JS heap（cage 內）                    heap 外（C++ 配置）
   ┌────────────────────┐
   │ JSArrayBuffer       │
   │   byte_length = 16  │               ┌──────────────────────────┐
   │   backing_store ───────────────────▶│ 16 原始 bytes（無 tag）   │
   └────────────────────┘               │ 00 00 80 3f  00 00 00 40  │
   ┌────────────────────┐               │ ...                        │
   │ Float64Array (view) │               └──────────────────────────┘
   │   buffer ─▶ 上面那個 │                        ▲
   │   byte_offset = 0   │                        │
   │   length = 2        │  「從 offset 0 起，每 8 byte 當 double」
   └────────────────────┘────────────────────────┘
```

一句話直覺：**ArrayBuffer 是一塊堆外的裸位元組，TypedArray/DataView 是解讀它的視窗；關鍵資料（那塊位元組）不在 cage 裡，指向它的是完整 64-bit external pointer。**

> 回看 [Ch 3](./03-value-representation.md) 進階段提到的「external pointer：指向 cage 外的東西」——backing store 就是最重要的那個 external pointer。本章把它展開。

## JSArrayBuffer 與 TypedArray 的欄位

概念佈局（欄位名用 V8 慣稱，offset 隨版本變）：

```
  JSArrayBuffer
  ┌────────────────────────────────┐
  offset 0:  Map
  +?:        byte_length             緩衝區長度
  +?:        backing_store           ▶ 堆外緩衝區的位址（external pointer）
  +?:        flags                   is_detachable / was_detached / is_shared ...
  └────────────────────────────────┘

  JSTypedArray / JSDataView（視窗）
  ┌────────────────────────────────┐
  offset 0:  Map                      （elements kind 記錄是 Uint8/Float64...）
  +?:        buffer                   ▶ 指向 JSArrayBuffer
  +?:        byte_offset              從緩衝區第幾 byte 起算
  +?:        length                   這個視窗有幾個元素
  +?:        base_pointer / external_pointer  V8 算好的實際資料起點
  └────────────────────────────────┘
```

利用者盯三個欄位：

1. **backing_store（在 buffer 上）/ external_pointer（在 view 上）**：資料真正在哪。改寫它 = 讓讀寫落到任意位址。
2. **byte_length / length**：視窗多大。改大它 = OOB。
3. **byte_offset**：起點偏移。配合前兩者微調讀寫位置。

> V8 為了加速，TypedArray view 自己快取了一個算好的 `external_pointer`（= backing_store + byte_offset），存取 `ta[i]` 時直接用它，不必每次回 buffer 重算。這個「view 上快取了一份資料指標」是 Ch 25 常見的改寫目標——改 view 的 external_pointer 比改 buffer 更直接。

## detach：把視窗和膠捲拆開

`ArrayBuffer` 可以被 **detach（分離）**：`structuredClone` 轉移、`postMessage` transfer，或 WASM `grow` 都可能觸發。detach 後，buffer 的 backing_store 概念上被置空、`byte_length` 歸零，所有指著它的 TypedArray 視窗變成「長度 0、存取都回 undefined / 拋錯」。

```js
let ab = new ArrayBuffer(8);
let ta = new Uint8Array(ab);
ta[0] = 0x41;                 // OK
// ...transfer / detach...
structuredClone(ab, { transfer: [ab] });  // ab 被 detach
ta[0];                        // undefined（視窗已失效，length 變 0）
ab.byteLength;                // 0
```

為什麼 detach 是安全熱點？因為 detach 牽涉**「視窗還指著一塊即將失效的緩衝區」**這個時間差。如果某段程式在 detach 前拿到了 view 的指標 / 長度，detach 後那塊堆外記憶體被釋放或重用，而 view 仍指著它——就是 **use-after-free on the backing store**（Ch 11 整章在講這條）。許多 TypedArray 相關 CVE 的核心就是「callback 在操作中途 detach 了 buffer，但 V8 用的是操作開始時快取的指標/長度」。

> 這裡先埋 Ch 13（callback side effects）的線：很多 V8 API 在中途會呼叫使用者可控的 callback（valueOf、toString、Symbol.toPrimitive、Proxy trap），而 callback 裡可以 detach buffer 或改 length——如果 V8 沒在 callback 後重新驗證，就中招。

## 底層機制：為什麼放堆外

把 backing store 放 heap 外、而非當成一般 elements（Ch 6）放 cage 內，有幾個硬理由：

1. **大小與生命週期**：backing store 可能數百 MB，塞進 cage 會擠爆 4GB；而且它常要在 JS 之外（GPU、C++、syscall）長期存活，不適合被 GC 搬來搬去。
2. **零拷貝互通**：GPU/網路/檔案要的是一塊穩定、連續、可直接 `memcpy` 或 DMA 的位元組——必須是 raw、位址固定（GC 不搬）的區塊。
3. **對齊與 SIMD**：數值運算要特定對齊，堆外配置好控制。

代價就是：**backing store 是一個指向 cage 外的完整 64-bit 指標**，它天生跳出 pointer compression 的保護範圍。這正是 V8 sandbox（Ch 28）面對的根本難題——sandbox 想保證「renderer 內的腐敗只能碰 cage 內」，但 external pointer 天生指向 cage 外。V8 的答案是 **external pointer table（Ch 30）**：不直接在物件裡存裸指標，而是存一個 index，真正的指標放在一張受保護的表裡，解引用要過表。本章先知道「有這麼一個指標、它跳出 cage、sandbox 要特別處理它」。

## 具體範例：視窗與緩衝區的關係

```js
// view.js
let ab = new ArrayBuffer(16);
let f64 = new Float64Array(ab);     // 2 個 double 的視窗
let u8  = new Uint8Array(ab);       // 同一塊，16 個 byte 的視窗
let dv  = new DataView(ab);

f64[0] = 1.5;                        // 寫 double
console.log(u8[0], u8[1], u8[2], u8[3],
            u8[4], u8[5], u8[6], u8[7]);
// 期望：0 0 0 0 0 0 248 63  —— 1.5 的 IEEE-754 小端位元組
console.log(dv.getFloat64(0, true)); // 1.5（小端讀回）
```

重點：**三個視窗共享同一塊膠捲**，寫進去的 double，用 byte 視窗看就是它的原始位元組。這正是 Ch 3 `d2u`/`u2d` 的機制——只是那裡用一個小 ArrayBuffer 當轉換器。利用時這個「同塊記憶體、多種解讀」就是把「受控位元組」重新詮釋成「指標」的管道。

第二個範例，detach 的失效：

```js
let ab = new ArrayBuffer(8);
let ta = new Float64Array(ab);
ta[0] = 3.14;
let moved = structuredClone(ab, { transfer: [ab] });  // detach ab
console.log(ab.byteLength);   // 0
console.log(ta.length);       // 0（視窗跟著失效）
console.log(ta[0]);           // undefined
```

跑一遍，建立「detach 後視窗立刻作廢」的正常語意——這樣你才看得出 Ch 11 的 bug 是「這個語意在某條路徑上沒被遵守」。

## 對比與取捨

| | 一般 Array elements（Ch 6） | ArrayBuffer backing store |
|---|---|---|
| 配置位置 | V8 heap（cage 內） | heap 外（C++ 配置器） |
| 指標寬度 | 壓縮 32-bit，限 cage 內 | 完整 64-bit external pointer |
| GC | 受管、會搬移 | 不搬（raw，位址穩定） |
| 元素型別 | elements kind 晶格 | 純位元組，由 view 解讀 |
| OOB 可達範圍 | 限 4GB cage 內 | **整個進程位址空間** |
| sandbox 處理 | 天生在 cage 內 | 要過 external pointer table（Ch 30） |

取捨本質：backing store 用「堆外 + 裸 64-bit 指標」換「大緩衝、零拷貝、穩定位址」，代價是它**天生在 sandbox 保護範圍外**——既是 TypedArray 高速的原因，也是逃逸的目標。

## 踩雷集錦

1. **以為 TypedArray 自己存資料**：不。view 只存「指向哪個 buffer、從哪開始、多長」，資料在堆外 backing store。改 view 的 length / external_pointer 不改資料本身，是改「怎麼看資料」。
2. **以為 backing store 在 cage 內**：它在堆外、是完整 64-bit 指標。這就是為什麼控制它能做**跨整個進程**的任意讀寫，而一般陣列 OOB 只能碰 cage。
3. **忽略 view 快取的 external_pointer**：V8 在 view 上快取了算好的資料起點。利用時改這個欄位往往比改 buffer 的 backing_store 更直接；debug 時也要知道存取走的是哪個指標。
4. **以為 detach 後的 view 無害**：若有程式在 detach 前已快取了指標/長度且 detach 後沒重新驗證，view 就指向已釋放記憶體——UAF（Ch 11）。detach 的危險全在這個時間差。
5. **搞混 ArrayBuffer 和 SharedArrayBuffer**：shared 版可跨 thread 共享、不能 detach，語意與安全模型不同（也牽涉 Spectre 緩解的 COOP/COEP）。別把 shared 的行為套到一般 buffer。

## 進階：再往深一層

- **external pointer table（EPT）**：開啟 V8 sandbox 後，backing store 不以裸指標存在物件裡，而是存一個 **handle（index + tag）**，真正的指標放在進程層級的 EPT。解引用時用 index 查表、驗 tag。這把「改寫物件內指標就能亂指」變成「只能改 index、還受 tag 型別檢查」——Ch 30 的主題。本章知道「sandbox 下 backing store 多了一層表」即可。
- **on-heap vs off-heap TypedArray**：小的 TypedArray 可能用 on-heap 儲存（`base_pointer` 指 heap 物件、`external_pointer` 是 offset），大的才純 off-heap。`base_pointer` 為 0 與否區分兩種模式，解讀 view 欄位時要判斷。
- **resizable ArrayBuffer**：較新的 `ArrayBuffer({maxByteLength})` 可 `resize`，引入「長度會變」的新狀態機，也引入新的「length 快取與真實長度不同步」攻擊面。
- **backing store 的所有權（BackingStore 物件）**：V8 用一個 `BackingStore` C++ 物件管理生命週期與 free，detach/transfer 牽動它的 refcount。UAF 的精確時機要看這個物件的釋放路徑，見 `src/objects/backing-store.cc`。

## 本章重點整理

- `ArrayBuffer` 是一塊**堆外**的原始位元組，JS heap 裡只留 `JSArrayBuffer`（存 byte_length 和指向堆外的 **external pointer**）。
- `TypedArray`/`DataView` 是**視窗**：不存資料，只存「指哪個 buffer、byte_offset、length」，並快取一個算好的 external_pointer。
- backing store 指標是**完整 64-bit、指向 cage 外**——控制它 = 跳出 cage 的任意讀寫（Ch 25），也是 sandbox（Ch 28/30）要用 external pointer table 關起來的對象。
- **detach** 把 view 與 buffer 拆開；若有路徑在 detach 前快取指標/長度而事後不重驗，就是 UAF（Ch 11）。callback 中途 detach 是經典觸發（Ch 13）。

## 自我檢核

- [ ] 能解釋「為什麼 backing store 放堆外」，並說出這對 OOB 可達範圍的根本影響。
- [ ] 不看筆記，能說出 JSArrayBuffer 與 TypedArray view 各存什麼、資料真正在哪。
- [ ] 能解釋 detach 的語意，以及它為什麼是 UAF 的溫床。
- [ ] 能說出「控制 TypedArray 的 backing store / external_pointer」如何通往跨進程任意讀寫，以及 sandbox 用什麼機制擋它。

## 延伸閱讀

### 官方文件 / Spec / 原始碼

- **[ECMAScript spec — ArrayBuffer / TypedArray](https://tc39.es/ecma262/#sec-arraybuffer-objects)** 與 **[`src/objects/backing-store.cc`](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/src/objects/backing-store.h)**
  - **讀哪裡**：spec 的 DetachArrayBuffer 抽象操作；backing-store.h 看 `BackingStore` 的生命週期與 free。
  - **和本章關聯**：detach 語意的規範出處，與 V8 實際釋放路徑（UAF 時機）。
  - **前提**：本章；讀 code 需會 C++。

- **[V8 Sandbox — External Pointer Table 設計](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/docs/sandbox.md)**（Ch 28/30 會再讀）
  - **讀哪裡**：external pointer 與 EPT 那節的動機段落。
  - **學到什麼**：為什麼 backing store 指標非管起來不可——本章「跳出 cage」的對策。
  - **前提**：本章 + Ch 3 cage 概念。

### 技術文章

- **[browser-pwn: ArrayBuffer / TypedArray](https://daniellimws.github.io/notes/browser-pwn/)** — Daniel Lim
  - **這篇說什麼**：從利用者角度拆 JSArrayBuffer 與 view 欄位，並示範改 backing store 達成任意讀寫的想法。
  - **讀哪裡**：ArrayBuffer/TypedArray 欄位與 AAR/AAW 構造那段。
  - **為什麼值得讀**：把本章欄位直接接到 Ch 25 的原語。
  - **前提**：本章 + Ch 3。

- **[The Chromium security architecture / V8 heap sandbox 介紹文（saelo, Project Zero）](https://googleprojectzero.blogspot.com/2021/01/in-wild-series-chrome-exploits.html)** — Project Zero
  - **這篇說什麼**：真實野外鏈裡「控制 backing store → 任意讀寫 → 逃逸」的角色定位。
  - **讀哪裡**：涉及 TypedArray/ArrayBuffer 當作任意讀寫載體的段落。
  - **為什麼值得讀**：把本章放進完整利用鏈的大圖，理解它為何是主幹道。
  - **前提**：本章 + Ch 1 的兩道牆模型。

資料結構的世界到這裡齊了（值、物件、形狀、元素、堆外緩衝）。Part 1 最後一章把 **GC** 補上——物件會被 GC 搬移、回收、重用，這件事既影響你算的每個位址，也直接製造 UAF 的機會。

→ [Ch 8 GC 與利用：物件會移動這件事](./08-gc-and-exploitation.md)

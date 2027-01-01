# Ch 10 — OOB elements：越界讀寫陣列

> **目標**：搞懂 V8 裡「陣列越界（out-of-bounds, OOB）」的真正根源——不是沒做 bounds check，而是 **`length` 和 backing store 實際容量（capacity）不同步**，讓一個通過檢查的「合法」index 落到界外。理解 OOB on double array vs object array 的威力差異，以及 OOB 為什麼是通往任意讀寫最短的一條路。

> **環境**：V8 13.x、x86-64、pointer compression 開啟。

## 為什麼需要這個？

傳統觀念裡 OOB 是「忘了檢查索引」。但 V8 到處都有 bounds check——`arr[i]` 在直譯器裡會檢查 `i < length`。那 OOB 從哪來？答案是：**V8 檢查的 `length` 和你實際能碰到的記憶體範圍（backing store capacity）是兩個數字**，而 bug 讓它們對不上。

回想 Ch 6：陣列的 `length`（JS 可見的長度）和 backing store 的 capacity（實際配了幾格）本就分離——grow 時 V8 預留額外 capacity。再想 Ch 9：JIT 會烘焙「這個陣列 length 是 N」的假設進機器碼。如果某條路徑能讓「V8 用來檢查的 length」比「backing store 真正的大小」還大（或 JIT 快取了過時的 length），那麼一個「看起來合法」的 `arr[i]` 就會讀寫到 backing store 之外——OOB。

對利用者，OOB 是**最乾淨的起點之一**：它直接給你「相對於某個 heap 物件、一段連續的界外讀寫」。而 V8 的物件在 heap 上是緊密排列的——界外一點點，往往就踩到隔壁物件的 metadata（Map、length、backing store 指標）。改掉隔壁物件的 length，就有更大的 OOB；改掉隔壁 TypedArray 的 backing store 指標，就有任意讀寫（Ch 25）。OOB 是放大能力的第一塊骨牌。

## 先建立直覺

把 backing store 想成一排**實際存在的格子**（capacity 格），而 `length` 是一塊**告示牌**寫著「這排有幾格可用」。正常時告示牌 ≤ 實際格數。bug 把告示牌改大（或讓檢查用的是另一塊過期的告示牌）：

```
  實際 backing store（capacity = 4 格）
  ┌────┬────┬────┬────┐  ──隔壁物件的記憶體──▶
  │ [0]│ [1]│ [2]│ [3]│ [Map][len][...隔壁...]
  └────┴────┴────┴────┘
         告示牌 length 被改成 100
  → arr[7] 通過「7 < 100」檢查，但其實落在隔壁物件身上 → OOB 讀寫
```

一句話直覺：**OOB 不是沒檢查，是檢查用的長度被騙大了；合法的 index 於是走出 backing store，踩進緊鄰的物件。** 下一步的藝術是「安排緊鄰的是什麼物件」（heap grooming，Ch 26）。

## OOB 的兩種威力：看你界外踩到什麼眼鏡

OOB 的強弱完全取決於**你用哪種 elements kind 的眼鏡做界外存取**（Ch 6 的落差再次登場）：

**(a) OOB on double array（最愛）**：backing store 是 `FixedDoubleArray`，每格 8-byte 裸 double。界外讀 → 把隔壁記憶體的 8 byte 當 double 讀出來（配 `d2u` 還原成位元）；界外寫 → 把你算好的 8-byte 位元寫進隔壁。因為是裸 64-bit、無 tag，你能**精準讀出/寫入完整指標**。這是為什麼利用拼命想要「double array 的 OOB」。

**(b) OOB on object array**：backing store 是 `FixedArray`，每格 tagged（壓縮）指標。界外讀 → 讀到的被當成 tagged 值（可能被 V8 當指標去 deref，風險/用途不同）；界外寫 → 受 tag 限制。威力和用法都和 double array 不同。

```
  OOB on double array ：界外格子 = 8-byte 裸值，能讀寫「位元級」任意 64-bit
  OOB on object array ：界外格子 = tagged 指標，受 tag 規則，常用來偽造/洩漏物件引用
```

> 一個經典的放大手法：讓一個 **double array** 和一個 **TypedArray（或另一個 array）** 在 heap 上相鄰，用 double array 的 OOB 去**改寫 TypedArray 的 length 或 backing_store 指標**。前者把小 OOB 變大 OOB，後者直接升級成任意讀寫（Ch 25）。這就是 Part 4 的主旋律。

## 底層機制：length 和 capacity 怎麼分家

正常的 grow 路徑（讓你看清兩個數字的關係）：

```
  let a = [1,2,3];     length=3, backing store capacity=3（或略多）
  a.push(4);           length=4；若 capacity 不夠，配一塊更大的（例如 capacity=7，預留）
                       → 此時 length=4 < capacity=7，中間 3 格是「已配置但 length 外」
```

正常時 `a[5]`（5 ≥ length=4）會被擋。bug 的本質是讓某條路徑**在不同步兩者的情況下動其中一個**：

- **length 被改大、backing store 沒跟著長**：合法 index 走出 backing store。
- **JIT 快取了舊 length**：優化時以為 length=100、省了檢查；執行時陣列被縮短到 10，但機器碼仍用 100 當界 → OOB。這類「JIT 的 length 假設被 callback 偷改」是 Part 3 的核心 bug（Ch 13、Ch 19）。
- **capacity 計算整數溢位**：grow 時算新 capacity 的算術溢位，配出比預期小的 backing store，而 length 記成大的（Ch 12 的整數邊界）。

### 為什麼界外剛好踩到有用的東西

V8 的 heap 物件按 size class 緊密排列（Ch 8）。一個 array 的 backing store 後面，很可能緊跟著另一個同期配置的物件的 header。界外一格、兩格，踩到的常是：

```
  [你的 array backing store ...][隔壁物件: Map | length | elements ptr | ...]
                                 ↑ 界外存取最先碰到這些高價值欄位
```

改 Map → 型別混淆（Ch 9）；改 length → 更大 OOB；改 elements/backing_store 指標 → 任意讀寫。grooming（Ch 26）就是「精確安排界外會踩到哪個物件的哪個欄位」。

## 具體範例：OOB 的形狀（概念示意）

下面不是真 bug，是展示「length 被騙大之後」會發生什麼（**概念示意，非可直接觸發**）：

```js
// 假設某 bug 讓 oob 這個 double array 的 length 被改成遠大於其 capacity
let oob = [1.1, 2.2, 3.3, 4.4];     // capacity ~4
// ...bug 把 oob 的 length 欄位改成 0x1000...
// 現在界外讀：
for (let i = 4; i < 20; i++) {
  print(i, '=', d2u(oob[i]).toString(16));  // 讀出 backing store 之後的 heap 位元組
}
// 界外寫（例如覆蓋相鄰物件某欄位）：
oob[idx_to_victim_length] = u2d(0xffffffffn);  // 把受害物件的 length 寫成巨大值
```

形狀要記住：**OOB = 用某種 elements 眼鏡，對 backing store 之外的連續記憶體做讀/寫。** 真 bug（Ch 14）負責「怎麼把 length 騙大」；這裡先建立「騙大之後能幹嘛」的畫面。

第二個範例，正常觀察 length vs capacity 的分離（可在 node 跑，不涉及 bug）：

```js
let a = [1.1, 2.2, 3.3];
a.length;              // 3
a.push(4.4);           // 觸發可能的 grow，capacity 可能變大於 length
// length 是 JS 可見的 4；capacity 要到 gdb 看 FixedDoubleArray 的實際大小（Ch 6）
a.length = 2;          // 縮短 length，但 backing store 通常不立刻縮 → length<capacity
```

跑一跑、再去 Ch 6 的 gdb 技巧看 backing store 大小，你會對「兩個數字是分開的」有實感——這正是 OOB 的縫隙所在。

## 對比與取捨

| OOB 載體 | 界外每格 | 讀能力 | 寫能力 | 最常拿來做 |
|---|---|---|---|---|
| double array | 8-byte 裸值 | 精準讀完整 64-bit | 精準寫完整 64-bit | 改隔壁 length / backing_store → 升級 |
| object array | tagged 指標 | 讀到 tagged 引用 | 受 tag 限制 | 偽造/洩漏物件引用 |
| TypedArray（堆外） | 依元素型別 | 讀堆外記憶體 | 寫堆外記憶體 | 一旦能改其 backing_store = 任意讀寫 |

本質取捨：V8 用「length/capacity 分離 + 預留」換 grow 的攤還效能，代價是**兩個數字可能被 bug 拉開**，而緊密的 heap 佈局讓「拉開一點點」就踩到高價值欄位。

## 踩雷集錦

1. **以為 OOB = 沒做 bounds check**：V8 幾乎都有檢查。OOB 的根子是「檢查用的 length 被騙大」或「JIT 快取了過期 length」。盯**哪個 length 被誰改了**，不是「有沒有檢查」。
2. **以為任何 OOB 威力一樣**：差很多。double array 的 OOB 能位元級讀寫完整 64-bit；object array 的受 tag 限制。想要強原語，先把 OOB 弄到 double array 上。
3. **忽略 length 和 capacity 的分離**：`a.length = 2` 不會縮 backing store；`push` 可能預配比 length 大的 capacity。這兩個數字的縫隙是很多 OOB 的立足點。
4. **以為界外讀到的是隨機垃圾**：不隨機。heap 按 size class 緊排，界外常精準踩到相鄰物件的 Map/length/指標——grooming 就是控制這件事。
5. **只想到讀、忘了寫**：OOB 讀給你洩漏，OOB **寫**才是放大關鍵（改隔壁 length/指標）。評估一個 OOB bug 時，先問「能不能寫、寫的粒度多大」。

## 進階：再往深一層

- **OOB 的「相對」本質 → 「絕對」**：OOB 給的是「相對於某 backing store 的界外」。利用要把它轉成「絕對位址的任意讀寫」——通常靠「OOB 改掉相鄰 TypedArray 的 backing_store 指標」這一跳（Ch 25）。理解這個「相對→絕對」的轉換是 Part 4 的核心。
- **length 當 Smi 存**：陣列 length 在物件裡以 Smi 存。改它時要符合 Smi 編碼（Ch 3），否則 V8 讀 length 會錯亂。OOB 寫 length 時這個編碼細節要對。
- **ElementsAccessor 的 grow/copy 邊界**：`src/objects/elements.cc` 裡每種 kind 的 grow、`CopyElements`、`MoveElements` 的邊界條件是 OOB bug 的富礦——歷史上多個 CVE 出在這裡的 off-by-one 或 kind 轉換時的長度計算。
- **TypedArray 的 OOB 直達堆外**：一般 array 的 OOB 限 cage 內（Ch 3）；但若能改 TypedArray 的 length/backing_store，OOB 直接延伸到**堆外整個位址空間**（Ch 7）——這是為什麼 TypedArray 是最終的任意讀寫載體。

## 本章重點整理

- OOB 的根源是 **length（檢查用）和 backing store capacity（實際）不同步**，讓合法 index 走出 backing store，不是「沒檢查」。
- 威力看 elements 眼鏡：double array OOB 能位元級讀寫完整 64-bit（最愛），object array OOB 受 tag 限制。
- heap 緊密排列讓界外剛好踩到相鄰物件的 Map/length/指標——改它們就能放大（更大 OOB / 型別混淆 / 任意讀寫）。
- OOB 是「相對讀寫」，利用的關鍵是把它轉成「絕對任意讀寫」，經典一跳是改相鄰 TypedArray 的 backing_store（Ch 25）。

## 自我檢核

- [ ] 能解釋「V8 有 bounds check，為什麼還會 OOB」——說出 length vs capacity、JIT 快取 length 兩種縫隙。
- [ ] 不看筆記，能說出 double array OOB 和 object array OOB 的威力差異與各自用途。
- [ ] 能描述「OOB 寫改掉相鄰物件哪個欄位」分別造成什麼後果（更大 OOB / 混淆 / 任意讀寫）。
- [ ] 能解釋「相對 OOB → 絕對任意讀寫」為什麼需要再一跳，那一跳通常改什麼。

## 延伸閱讀

### 技術文章 / writeup

- **[Exploiting the Math.expm1 typing bug in V8](https://abiondo.me/2019/01/02/exploiting-math-expm1-v8/)** — Andrea Biondo
  - **這篇說什麼**：JIT 型別 bug 造出 OOB array、再用 OOB 改相鄰 TypedArray 達成任意讀寫的完整示範。
  - **讀哪裡**：「OOB array → addrof/arbitrary RW」那段，正是本章「相對→絕對」的落地。
  - **為什麼值得讀**：把本章概念接到真實原語構造，Part 4 前最好的橋。
  - **前提**：本章 + Ch 6、Ch 7。

- **[browser-pwn 系列：OOB 與原語](https://daniellimws.github.io/notes/browser-pwn/)** — Daniel Lim
  - **這篇說什麼**：實地示範 OOB array 在 gdb 裡踩到相鄰物件、改 length 放大。
  - **讀哪裡**：OOB 與 addrof 構造那幾節。
  - **為什麼值得讀**：把 heap 緊排與界外踩到什麼落到真實 dump。
  - **前提**：本章 + Ch 0 環境。

### 官方 / 原始碼

- **[`src/objects/elements.cc`（ElementsAccessor 的 grow/copy）](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/src/objects/elements.cc)**
  - **讀哪裡**：各 kind 的 `GrowCapacity`、`CopyElements`、邊界計算。
  - **學到什麼**：歷史 OOB CVE 出在哪種長度計算——Ch 14 拆解的前置。
  - **前提**：會讀 C++；對照本章 length/capacity 段。

OOB 給你「相對界外」。下一章看另一條來源——**UAF on ArrayBuffer**：不是走出邊界，而是指向一塊已經被釋放、可能被重用的 backing store。

→ [Ch 11 UAF 與 ArrayBuffer：懸空的 backing store](./11-uaf-arraybuffer.md)

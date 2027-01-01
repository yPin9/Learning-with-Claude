# Ch 3 — 值的表示：Smi、HeapObject、pointer tagging 與 pointer compression

> **目標**：搞懂 V8 把一個「JavaScript 值」在記憶體裡表示成什麼——哪些值是「立即值」直接塞進一個字、哪些是指向 heap 的指標、低位元的 tag 怎麼區分兩者，以及 pointer compression 如何把 64-bit 指標壓成 32-bit。這章是後面所有「讀記憶體、算 offset、建原語」的地基。

> **環境**：V8 13.x、x86-64、**pointer compression 預設開啟**。本章給的位元佈局以此為準；關掉 pointer compression 的佈局不同，會特別標注。

## 為什麼需要這個？

你在 Ch 0 用 `%DebugPrint` 看到一個 JSArray 在 `0x1f2c00049c1d`。先問一個看似無聊、其實是整個利用基礎的問題：**為什麼結尾是 `d`（二進位 `...1101`），不是對齊的 `...1000`？** 一個指標不是應該 8-byte 對齊、低 3 位是 0 嗎？

因為那個 `1` 不是位址的一部分，是 **tag**。V8 用指標的最低位元夾帶「這是立即整數還是 heap 指標」的資訊。你以後在 gdb 裡看到的每一個 V8 值都帶著 tag，**不先把 tag 的規則內化，你算出來的每一個 offset 都會差 1**，而且差得莫名其妙。

更進一步：當你到 Part 4 要建「任意讀寫」原語時，核心動作是「把一個我控制的 64-bit 數字，讓 V8 當成一個指標去 dereference」。能不能做到、怎麼做到、要繞過哪些 tag 與壓縮規則——全都取決於本章講的表示法。**值的表示法就是 V8 利用的棋盤**。

## 先建立直覺

V8 要在一個固定寬度的「槽」裡，既能放小整數、又能放指向複雜物件的指標。它的解法是**偷最低位元當標籤**：

```
  一個 tagged 值（pointer compression 下是 32-bit）

   bit:  31                     1   0
        ┌───────────────────────┬───┐
  Smi:  │   31-bit 有號整數      │ 0 │   ← 最低位 0 = 立即小整數
        └───────────────────────┴───┘

   bit:  31                     1   0
        ┌───────────────────────┬───┐
  Ptr:  │   31-bit cage 內偏移   │ 1 │   ← 最低位 1 = 指向 heap 物件
        └───────────────────────┴───┘
```

一句話直覺：**看最低位元。0 就把整個值右移當整數讀；1 就把它（去掉那個 1）當成「在 cage 裡的位移」去找物件。**

為什麼這招可行？因為 heap 物件至少對齊到偶數位址，低位本來就是 0，V8 就借來放 tag=1；而小整數用不到全部 32 位，犧牲 1 位還有 31 位夠用。這是一個用「對齊省下來的位元」換「免費型別標籤」的經典手法。

> 如果你在 `kernel_pwn` 或 glibc heap 看過「低位元當 flag」（例如 chunk 的 prev_inuse），這是同一個精神：對齊保證低位是 0，於是低位可以免費夾帶 metadata。

## Smi：小整數，不進 heap

**Smi**（Small Integer）是 V8 對小整數的立即表示——值直接編在那個字裡，不配置 heap 物件、不需要 dereference、GC 也不管它。

在 pointer compression 下（32-bit tagged），Smi 是 **31-bit 有號整數**，放在高 31 位，最低位是 tag 0：

```
  JS 的 3   →  tagged 值 = (3 << 1) | 0 = 6 = 0x6
  JS 的 100 →  (100 << 1) = 200 = 0xC8
  JS 的 -1  →  以 31-bit 有號數編碼（高位延伸）
```

所以你在 gdb 看一個存著整數 `3` 的槽，看到的是 `0x6` 而不是 `0x3`。要還原：`smi_value = tagged >> 1`（有號右移）。

> 範圍提醒：31-bit 有號 Smi 的範圍約是 ±2³⁰（約 ±10.7 億）。超過這個範圍的整數，V8 就**不用 Smi**，改用 heap 上的 **HeapNumber**（一個裝 double 的 heap 物件）。這個「Smi ↔ HeapNumber 的邊界」在 Ch 12（整數邊界）會變成攻擊面。
>
> **對照**：關掉 pointer compression 的 64-bit 模式下，Smi 是 **32-bit** 值放在**高 32 位**（低 32 位全 0）。本課維持壓縮開啟，用 31-bit 版本。

## HeapObject：指向 heap 的 tagged 指標

不是 Smi 的東西（物件、陣列、字串、HeapNumber、function……）都是 **HeapObject**，用一個**最低位是 1** 的 tagged 指標指向 heap 上的物件。

要從 tagged 指標拿到「真正的物件起始位址」，**清掉最低位**（等於減 1）：

```
  tagged ptr = 0x...9c1d   (最低位 1)
  real addr  = 0x...9c1c   (減 1，才是物件第一個 byte)
```

這就是 Ch 0 那個「結尾 d」的真相：`0x...d = 0x...c | 1`，物件其實從 `0x...c` 開始。

> 這也解釋了 Ch 0 的 gdb 用法：`job 0x...9c1d` 吃帶 tag 的指標（它自己會處理 tag），而 `x/8gx 0x...9c1c` 看原始記憶體要你**自己先減 1**。差這個 1，看到的欄位全錯位。

### HeapObject 的開頭：Map 指標

每個 HeapObject 的**第一個欄位（offset 0）永遠是它的 Map 指標**（在壓縮下是一個 4-byte compressed pointer）。Map 決定「這個物件是什麼型別、多大、欄位怎麼排」——這是 Ch 4 的主題。現在只要記住這個不變式：

```
  HeapObject @ real_addr
  ┌────────────────────────────────┐
  offset 0:  Map 指標 (compressed)   ← 每個 heap 物件都從這裡開始
  offset 4:  ... 型別相關欄位 ...
  └────────────────────────────────┘
```

「把一個物件的 Map 換成另一個型別的 Map」＝讓 V8 用錯誤的型別眼鏡看這塊記憶體＝**type confusion**（Ch 9）。整個利用的半壁江山建立在「offset 0 是 Map」這一條上。

## 底層機制：pointer compression 怎麼運作

64-bit 系統上指標是 8 bytes，但 V8 的 heap 幾乎不可能大到需要完整 64-bit 定址。於是 V8 做 **pointer compression**：把所有 heap 指標壓成 **32-bit**，省一半記憶體、對 cache 也友善。

機制是「**4GB 的 cage（籠子）+ 基底**」：

```
  整個 heap 塞進一塊 4GB 對齊的虛擬位址區間（cage）
  cage base = 某個 4GB 對齊的 64-bit 位址（例如 0x1f2c_0000_0000）

  壓縮：  compressed = full_addr & 0xFFFFFFFF   （只留低 32 位）
  解壓：  full_addr  = cage_base + zero_extend(compressed)

  因為 cage 是 4GB 對齊、大小 4GB，低 32 位就足以定位 cage 內任何一點。
```

所以你 `%DebugPrint` 看到的 `0x1f2c00049c1d`——高位 `0x1f2c` 那段是 cage base、低 32 位 `0x00049c1d` 才是壓縮指標（含 tag）。同一個 cage 裡所有物件共享同一個高位。

幾個會影響利用的關鍵後果：

1. **cage base 在 JIT code 裡常駐一個暫存器**，解壓不需要讀記憶體——快，但也代表「只要你能寫 cage 內某個 compressed 指標欄位，就能讓它指向 cage 內任何地方」。你的讀寫「免費」被限制在 4GB cage 內。
2. **你的 addrof 原語（Ch 23）回傳的是壓縮後的 32-bit 值**，不是完整 64-bit 位址。要在 cage 內思考。
3. **這就是 V8 heap sandbox 的雛形**：把可達範圍限制在 cage 內，正是 Part 5 「ubercage」要你突破的牆。pointer compression 的 cage 和 sandbox 高度相關（Ch 27、Ch 28 深講）。

### Smi 在壓縮下的一個陷阱

解壓時，V8 有時會「無條件把 cage base 加上去」——即使那個值其實是 Smi。因為 Smi 的語意只看低位、而程式邏輯通常已知道某個槽是不是 Smi，所以在某些路徑上「把 base 加到 Smi 上」不影響正確性（反正會以 Smi 方式只取用該取的位元）。這個「Smi 的高位會被 cage base 污染」的細節，在手工解讀 gdb dump 和設計某些原語時要留意；需要精確時以 `src/common/ptr-compr-inl.h` 的解壓程式為準。

## 利用者最愛的事實：double array 是「無 tag 的 64-bit」

這是本章最該記住、會貫穿 Part 4 的一條。

一般的 tagged 槽受 tag 規則限制，你不能隨便塞一個任意 64-bit 數字進去當值（低位被 tag 綁住，而且壓縮只有 32 位）。**但 `PACKED_DOUBLE_ELEMENTS` 陣列的元素是以原始 IEEE-754 bit pattern 存的 double，沒有 tag、而且是完整 64-bit。**

```js
let f = [1.1, 2.2, 3.3];   // PACKED_DOUBLE_ELEMENTS：每個元素是 8-byte raw double
```

意思是：你可以用一個 double 的位元來**承載任意 64-bit 值**。配一組轉換工具：

```js
// 把 double 和它的 64-bit 位元互轉（本課之後天天用）
let buf = new ArrayBuffer(8);
let f64 = new Float64Array(buf);
let u64 = new BigUint64Array(buf);

function d2u(d) { f64[0] = d; return u64[0]; }   // double  → 64-bit 整數
function u2d(u) { u64[0] = u; return f64[0]; }   // 64-bit  → double
```

為什麼這很重要？因為一旦我們（在 Part 4）能把一個 fake 物件或指標「以 double 的身分」寫進 double array，就等於把**任意 64-bit 值**送進了 V8 的物件世界——這是 `fakeobj` 與任意讀寫的基石。現在先把這個工具和「double array = 無 tag 的 64-bit 容器」記住。

> 對照：`PACKED_SMI_ELEMENTS`（整數陣列）存的是 tagged Smi，受 31-bit 限制，不能當任意 64-bit 容器。這就是為什麼利用範例清一色用 `[1.1, 2.2]` 這種 **double** 陣列開場（Ch 0 動手題你已經看過兩者 Map 標籤不同）——不是美觀，是因為 double array 能裝任意位元。Ch 6 會把 elements kinds 講透。

## 實地對照：在 gdb 裡驗證（未實測，示意）

以下示意在你自己 build 的 debug d8 上該看到什麼（位址每次不同，**本寫作環境未實跑**）：

```js
// poc.js
let s = 3;                 // Smi
let f = [1.1, 2.2];        // double array
%DebugPrint(f);
%SystemBreak();
```

```
(gdb) job 0x1f2c00049c1d            # f：JSArray，job 自動處理 tag
... elements: 0x1f2c00049c0d <FixedDoubleArray[2]> ...
(gdb) x/4gx 0x1f2c00049c0c           # elements 真實位址（0x...0d - 1）
0x...0c:  0x00000002...  0x3ff199999999999a   # len 標頭，然後是 1.1 的 raw bits
0x...14:  0x400199999999999a                  # 2.2 的 raw bits
```

`0x3ff199999999999a` 就是 `1.1` 的 IEEE-754 位元——沒有 tag、完整 64-bit。把它記下來和 `d2u(1.1)` 對一下，你會對「double array 存的是原始位元」這件事徹底相信。

> 動手題：在你的 d8 上對 `[1.1]` 做上面的 dump，把你讀到的 raw bits 丟進 `u2d()`（或 Python `struct.unpack('<d', ...)`）還原成 double，確認等於 1.1。再對 `[1,2]`（Smi 陣列）做一次，看元素變成 tagged `0x2`、`0x4`（即 `1<<1`、`2<<1`）——親眼確認兩種 elements 的存法天差地別。

## 對比與取捨

| 表示 | 存哪 | 寬度（壓縮下） | 能裝任意 64-bit？ | GC 管嗎 |
|---|---|---|---|---|
| Smi | 立即值 | 31-bit 有號 | 否 | 否 |
| HeapNumber | heap 物件 | 指標 4-byte，物件內 8-byte double | 是（但要配物件） | 是 |
| HeapObject 指標 | 立即值（tagged ptr） | 4-byte compressed | 否（受 cage + tag 限制） | 是（指向的物件） |
| double array 元素 | heap（FixedDoubleArray 內） | **8-byte 無 tag** | **是** | array 本身被管，元素是裸 bits |

取捨的本質：**tag 讓型別判斷免費，但也讓「值」受限**；double array 的元素跳出 tag 體系，於是成為利用者搬運任意位元的管道。

## 踩雷集錦

1. **算 offset 忘了減 tag**：`%DebugPrint` 給的是帶 tag 指標，`x` 看原始記憶體前要先減 1（HeapObject）。差這個 1，欄位全錯位——這是初學最常見的 bug。
2. **把 Smi 的 gdb 值當成真值**：看到 `0x6` 以為是 6，其實是 Smi 的 `3`（`6 >> 1`）。壓縮下 Smi 在高 31 位、低位是 tag。
3. **以為 addrof 給你 64-bit 位址**：壓縮下你拿到的是 32-bit compressed 值；要在 cage 內思考，別直接當完整指標。
4. **用 Smi 陣列想裝任意 64-bit**：Smi 元素是 tagged、31-bit，裝不下。要任意位元用 **double** 陣列。
5. **混淆「關壓縮」與「開壓縮」的佈局**：網路上舊 writeup 很多是 64-bit 無壓縮（Smi 在高 32 位）。對不上先確認對方的 build 有沒有開 pointer compression。

## 進階：再往深一層

- **weak references 的 tag**：除了 Smi/Strong 之外，V8 用另一個低位元區分 weak reference（`kWeakHeapObjectTag`）。遍歷物件圖、解讀某些欄位時會碰到；精確規則見 `include/v8-internal.h` 的 tag 常數。
- **compressed vs full 在 code 的轉換點**：`src/common/ptr-compr-inl.h` 的 `V8HeapCompressionScheme` 定義壓/解壓；想精確知道「什麼時候 Smi 的高位被 base 污染」就讀這裡。
- **MemoryChunk / 物件在 page 裡的位置**：cage 內再切成 page，物件的 page metadata 在固定位置——Ch 8（GC）與 Ch 30（sandbox 目標）會用到。
- **external pointers**：指向 cage **外**（heap 外）的東西（例如 ArrayBuffer 的 backing store）不能用 32-bit compressed 表示，V8 用 **external pointer table** 間接管理——這正是 Part 5 sandbox 逃逸的核心目標之一（Ch 30）。本章先知道「cage 外的指標要特別處理」。

## 本章重點整理

- 最低位 tag：0 = Smi（高位是 31-bit 有號整數立即值），1 = HeapObject 指標（減 1 得真實位址）。
- 每個 HeapObject 的 offset 0 是 Map 指標——type confusion 的著力點。
- pointer compression：heap 塞進 4GB cage，指標壓成 32-bit，解壓 = cage_base + 零延伸；你的 addrof/讀寫預設被關在 cage 內。
- **double array 的元素是無 tag 的完整 64-bit**，是搬運任意位元的管道（`d2u`/`u2d` 工具要背起來）。

## 自我檢核

- [ ] 看到 gdb 裡一個 tagged 值，你能立刻判斷它是 Smi 還是指標，並說出怎麼還原真值 / 真實位址。
- [ ] 能解釋為什麼 `%DebugPrint` 的位址結尾常是奇數，而物件其實從偶數位址開始。
- [ ] 能說出 pointer compression 的 cage 機制，以及它為什麼讓你的原語預設被限制在 4GB 內。
- [ ] 不看筆記，能說出「為什麼利用範例都用 double array 開場」——和 tag、64-bit 承載能力有關。

## 延伸閱讀

### 官方文件 / 原始碼

- **[Pointer Compression in V8（docs）](https://chromium.googlesource.com/v8/v8/+/refs/heads/main/docs/heap/pointer-compression.md)** 與 **[v8.dev 部落格版](https://v8.dev/blog/pointer-compression)**
  - **讀哪裡**：cage/base 的壓縮—解壓機制，以及「Smi 解壓時高位處理」那段。
  - **和本章關聯**：本章 pointer compression 機制與 Smi 污染細節的權威出處。
  - **前提**：本章讀完即可；想看 code 再往下一條。

- **[`src/common/ptr-compr-inl.h`](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/master/src/common/ptr-compr-inl.h)** 與 **[`include/v8-internal.h`](https://chromium.googlesource.com/v8/v8/+/refs/heads/main/include/v8-internal.h)**
  - **讀哪裡**：`V8HeapCompressionScheme` 的 `CompressObject`/`DecompressTagged`；`v8-internal.h` 裡 `kSmiTag`、`kHeapObjectTag`、`kWeakHeapObjectTag` 常數。
  - **學到什麼**：tag 常數與壓/解壓的確切程式，是「差 1」和「Smi 高位污染」的最終仲裁。
  - **前提**：會讀 C++ 模板；對照本章位元圖看。

### 技術文章

- **[Chrome Browser Exploitation, Part 1（物件表示）](https://jhalon.github.io/chrome-browser-exploitation-1/)** — Jack Halon
  - **這篇說什麼**：用大量 gdb 實作演示 Smi/HeapObject/Map 的記憶體佈局。
  - **讀哪裡**：Smi 與 HeapObject tag 那幾節，跟著在自己 d8 上對一遍。
  - **為什麼值得讀**：把本章的位元圖落到真實 gdb 輸出，補上「怎麼親手驗證」。
  - **前提**：本章 + Ch 0 的 gdb 環境。

- **[Getting started with V8 exploitation](https://varik.dev/blog/v8/getting-started-with-v8-exploitation)** — var77
  - **這篇說什麼**：`d2u`/`u2d` 這組 double↔bits 工具的由來與用途。
  - **讀哪裡**：float/double 轉換那段；後續原語到 Part 4 再回來對照。
  - **為什麼值得讀**：直接對應本章「double array = 任意 64-bit 容器」的實作慣例。

有了「值長什麼樣」，下一章進到「物件長什麼樣」——V8 怎麼用 Map（hidden class）描述一個物件的形狀，以及 property 存在哪。這是 type confusion 的正面戰場。

→ [Ch 4 物件佈局：Map（hidden class）與 property 儲存](./04-object-layout-maps.md)

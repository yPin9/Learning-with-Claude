# Ch 12 — 整數邊界：Smi、範圍與截斷

> **目標**：搞懂 V8 裡和整數有關的三類邊界問題——Smi ↔ HeapNumber 的邊界、長度/容量計算的溢位與截斷、以及 32-bit 與 64-bit 之間的隱式轉換。理解它們為什麼很少是「終點」，卻常是 OOB（Ch 10）與型別混淆（Ch 9）的**起點**，以及利用者怎麼把一個算錯的整數放大成記憶體讀寫。

> **環境**：V8 13.x、x86-64、pointer compression 開啟。

## 為什麼需要這個？

整數 bug 聽起來很「古典」（像 90 年代的 C 漏洞），但在 V8 它以新形式重生。原因是 V8 內部同時用好幾種整數表示：JS 的 `Number`（IEEE-754 double）、Smi（31-bit 有號，Ch 3）、HeapNumber（堆上的 double）、以及 C++ 層的 `int`/`uint32_t`/`intptr_t`/`size_t`。一個長度、一個索引、一個 capacity，在這些表示之間來回轉換時，**每個轉換點都是一次可能算錯的機會**：範圍截斷、符號誤判、溢位。

而這些算錯的整數**幾乎都流向記憶體操作**——它是某個陣列的 length、某次配置的大小、某個 index、某個 offset。算錯一個 length，就回到 Ch 10 的 OOB；算錯一個型別邊界，就回到 Ch 9 的混淆。所以整數邊界本身很少讓你直接 RCE，但它是**上游**：控制了算錯的整數，就控制了下游的讀寫範圍。評估 V8 bug 時，「哪個整數會被餵進記憶體操作、它能不能被弄到非預期的值」是核心問題。

## 先建立直覺

把 V8 內部想成一條**流水線**，一個數字在上面流動時，每經過一個工站就被「翻譯」成另一種表示：

```
   JS Number (double)
        │  超過 ±2^30？ → 不再是 Smi
        ▼
   Smi (31-bit) ──┐
        │          │ 長度/索引計算
        ▼          ▼
   C++ int32 ── uint32 ── size_t(64)   ← 每個箭頭都可能截斷/改符號/溢位
        │
        ▼
   配置大小 / 陣列 length / backing store index  ← 算錯這裡 = OOB
```

一句話直覺：**一個數字在 V8 裡要換好幾次「身分證」（double→Smi→int32→size_t…），任何一次換證時範圍對不上，下游就拿到一個它不該有的值——而下游常是記憶體操作。** 利用者的工作是找到「換證算錯」的那一站，並把數字推到讓它算錯的邊界。

## 三類整數邊界

**(1) Smi ↔ HeapNumber 邊界**：Ch 3 說過，超過 ±2³⁰ 的整數不再是 Smi，變 HeapNumber（double）。問題出在：有些快路徑**假設某個值是 Smi**（省去 double 處理），若能讓它意外變成 HeapNumber（或反之），型別假設就破了。例如陣列 length 內部以 Smi 存，若某計算讓 length「看起來還是 Smi 但實際超範圍」，解讀就亂。這條邊界也和 elements kind 相關——`-0`、超範圍整數會把 Smi 陣列升級（Ch 6）。

**(2) 長度/容量計算的溢位截斷**：grow 一個陣列、配置一個 backing store、算 `byteLength = length * elementSize` 時，若中間用了會溢位的整數型別（如 32-bit），`length * 8` 可能 wrap-around，算出一個**比預期小**的配置大小，但 length 卻記成大的 → 配小、用大 → OOB。這是最直接通往 OOB 的整數 bug。

**(3) 符號與截斷**：一個本該是無號的 index 被當有號處理（負數繞成巨大正數，或反之），或 64-bit 值被截成 32-bit 丟掉高位。`ta[-1]`、`ta[0x100000000]`（2³²，截斷成 0）這類邊界輸入專門撞這種 bug。

```
  邊界種類          算錯的點                   下游後果
  Smi/HeapNumber    型別假設（以為是 Smi）      型別混淆（Ch 9）
  溢位/截斷         size = len*elem 溢位        配小用大 → OOB（Ch 10）
  符號/截斷         index 符號誤判、高位丟失      界外 index → OOB
```

## 底層機制：一個溢位怎麼變成 OOB

走一遍「整數算錯 → OOB」的典型鏈（概念骨架）：

```
  1. 某配置/grow 計算：new_capacity = f(requested_length)
  2. f 內部用了會溢位的型別，或少驗了上界
        requested_length 被推到邊界（例如接近 2^32 / 2^31）
  3. 算出的 new_capacity 比 requested_length 該有的小（wrap 或截斷）
  4. V8 配置了 new_capacity 大小的 backing store，卻把 length 記成 requested_length
  5. 之後對 arr[i]（i < length）的「合法」存取走出 backing store → OOB
```

關鍵：**length（記錄用）和實際配置大小（capacity）在步驟 4 分家**——這正是 Ch 10 OOB 的縫隙，只是這裡的成因是「上游整數算錯」而非「有人改了 length」。整數 bug 是製造這個縫隙的一種上游手段。

### 為什麼 double 讓整數邊界更微妙

JS 沒有真正的整數型別，所有 `Number` 都是 double。double 能精確表示的整數只到 2⁵³（`Number.MAX_SAFE_INTEGER`）；超過就開始「跳號」（相鄰可表示整數間隔 >1）。而 V8 內部要把 double 轉成 int32/uint32 當 index/length 時，用的是特定的截斷規則（`ToUint32`、`ToInt32`、`ToLength` 等 ECMAScript 抽象操作）。這些轉換的邊界行為（例如 `ToUint32(2**32) === 0`、`ToLength(-1) === 0`、`ToInteger(NaN) === 0`）是精確定義的，但**呼叫方有沒有在轉換後重新驗範圍**才是 bug 所在。利用者熟記這些轉換的邊界輸出，就能預測「餵什麼數字能讓某個 index 繞到 0 或巨大值」。

## 具體範例：邊界轉換的可觀察行為

這些是**可在 node 跑的真實語言行為**（不是 bug，是建立「轉換邊界」的手感）：

```js
// boundary.js  —  node boundary.js
// ToUint32 的 wrap（陣列 index 的轉換基礎）
console.log([].length = 0xFFFFFFFF);   // 4294967295：合法的最大陣列 length
// console.log([].length = 0x100000000); // RangeError：超過 2^32-1

// double 的整數精度邊界
console.log(2**53);          // 9007199254740992
console.log(2**53 + 1);      // 9007199254740992 —— 跳號！+1 沒進去
console.log(Number.MAX_SAFE_INTEGER); // 2^53 - 1

// TypedArray index 的轉換
let ta = new Uint8Array(4);
ta[-1] = 1;                  // 不寫入、不報錯（非法 index 被忽略，不是 OOB）
ta[2**32] = 1;              // 同上：2^32 不是有效 index
console.log(ta[0], ta.length); // 0 4 —— 上面兩個都沒碰到 buffer

// Smi 邊界（連到 Ch 3、Ch 6）
let a = [1, 2, 3];           // PACKED_SMI
a.push(2**30);               // 仍在 Smi 範圍邊緣
a.push(2**31);               // 超 Smi → 這些值要 double 表示
```

重點：**ECMAScript 把這些邊界的「安全行為」定義得很死**（非法 index 被忽略而非 OOB、length 上限 2³²−1）。真正的 bug 是 V8 的某條 C++ 內部路徑**沒遵守這個安全網**——例如在轉換後直接拿值當 offset、或用了比 spec 窄的整數型別。你要找的是「spec 說安全、但實作少驗一步」的縫。

第二個範例，看 Smi 假設被打破的形狀（概念示意）：

```js
// 概念示意：假設某快路徑以為 len 一定是 Smi
// 若能讓 len 超過 Smi 範圍、又讓該路徑不重新判型，
// 它可能把 HeapNumber 的指標位元當 Smi 整數讀 → 算出荒謬的 index/size
```

## 對比與取捨

| 整數邊界 | 誰算錯 | 下游 | 單獨能 RCE？ |
|---|---|---|---|
| Smi/HeapNumber | 型別假設 | 型別混淆 | 否，需放大 |
| 溢位/截斷（size 計算） | 配置大小 | 配小用大 → OOB | 否，接 OOB 放大 |
| 符號/截斷（index） | 存取位置 | 界外 index | 否，接 OOB |

本質取捨：V8 用「double 當唯一數字型別 + 內部多種整數表示 + 快路徑假設 Smi」換效能與 ECMAScript 語意，代價是**大量轉換點**，每個都是潛在算錯處。安全網（spec 的 ToUint32/ToLength）在語言層很完整，漏洞幾乎都在「實作沒照安全網走」的 C++ 內部。

## 踩雷集錦

1. **以為非法 index 會造成 OOB**：在**合規**的 V8 路徑上，`ta[-1]`、`ta[2**32]` 是被忽略的（spec 的安全網）。OOB 來自某條**沒照安全網**的內部路徑，不是普通的 `ta[i]`。
2. **以為 JS 有整數**：全是 double。超過 2⁵³ 會跳號，`x+1===x` 可能成立。做大數 index/length 的推理前先確認值還精確。
3. **把整數 bug 當終點**：它幾乎永遠是上游。評估時要追「這個算錯的數字流到哪個記憶體操作」——流不到就不可利用。
4. **忽略 Smi 範圍的 31-bit（壓縮下）**：很多人記成 32-bit。壓縮開啟時 Smi 是 **31-bit 有號**（±2³⁰），邊界在這；關壓縮才是 32-bit。推理 Smi/HeapNumber 邊界先確認 build。
5. **混淆 length 上限與 Smi 範圍**：陣列 length 上限是 2³²−1（spec），但 length 內部以 Smi 存——這兩個數字不同，`length` 可以超過 Smi 範圍嗎？這類細節要以實際欄位型別為準，別想當然。

## 進階：再往深一層

- **ECMAScript 的轉換抽象操作**：`ToLength`、`ToIndex`、`ToUint32`、`ToInteger`/`ToIntegerOrInfinity` 的精確邊界定義在 spec。熟記它們的邊界輸出（尤其 clamp 到 0、wrap 到 2³² 的點）是預測 index 行為的基礎。
- **CheckBounds 與 typer（連到 Part 3）**：TurboFan 用 range type（Ch 16）推斷「這個 index 的範圍」來消除 bounds check（Ch 18）。若 typer 把範圍推得比實際寬（整數推斷 bug），它會消掉本該有的檢查 → OOB。這是整數邊界和 JIT 的交會，也是最高價值的一類。
- **C++ 層的整數型別審計**：看 `src/objects/` 配置/grow 路徑用 `int` 還是 `size_t`、有沒有 `base::CheckedNumeric` 保護。沒保護的乘法/加法是溢位候選。
- **BigInt 的獨立世界**：`BigInt` 是任意精度、獨立型別，有自己的記憶體表示與轉換面，和 Number 的整數邊界不同，別混。

## 本章重點整理

- V8 內部一個數字要在 double / Smi / int32 / size_t 間多次轉換；每個轉換點都可能範圍截斷、符號誤判、溢位。
- 三類：Smi↔HeapNumber 邊界（→型別混淆）、size 計算溢位截斷（→配小用大 OOB）、符號/高位截斷（→界外 index）。
- 整數 bug 幾乎永遠是**上游**：追「算錯的數字流到哪個記憶體操作」，流不到就不可利用。
- ECMAScript 的轉換安全網（ToUint32/ToLength）在語言層很完整；漏洞在「實作沒照安全網走」的 C++ 內部，尤其和 JIT typer（Ch 16/18）交會處最致命。

## 自我檢核

- [ ] 能說出一個數字從 JS Number 流到「某陣列 length」中間會經過哪些表示、哪裡可能算錯。
- [ ] 不看筆記，能解釋「為什麼 `ta[-1]=1` 在合規路徑上不是 OOB」——spec 安全網的角色。
- [ ] 能描述「size 計算溢位」怎麼製造出 Ch 10 的 length/capacity 縫隙。
- [ ] 能說出整數邊界和 JIT typer（range type、bounds-check 消除）在哪裡交會，為什麼那是高價值 bug。

## 延伸閱讀

### 官方 / Spec

- **[ECMAScript — ToLength / ToIndex / ToUint32](https://tc39.es/ecma262/#sec-tolength)**
  - **讀哪裡**：這幾個抽象操作的定義與邊界（clamp、wrap 的確切點）。
  - **和本章關聯**：本章「安全網」的規範出處；預測 index/length 轉換行為的依據。
  - **前提**：本章；對照「邊界可觀察行為」範例看。

- **[Chromium `base::CheckedNumeric` / safe math](https://chromium.googlesource.com/chromium/src/+/main/base/numerics/README.md)**
  - **讀哪裡**：checked/clamped 算術的動機與用法。
  - **學到什麼**：V8/Chromium 怎麼在 C++ 防整數溢位——沒用它的地方就是候選。
  - **前提**：會讀 C++。

### 技術文章

- **[Exploiting the Math.expm1 typing bug in V8](https://abiondo.me/2019/01/02/exploiting-math-expm1-v8/)** — Andrea Biondo
  - **這篇說什麼**：typer 對整數範圍的錯誤推斷怎麼消掉 bounds check → OOB，是整數邊界 × JIT 的經典。
  - **讀哪裡**：range/typer 推斷與 CheckBounds 消除那段。
  - **為什麼值得讀**：把本章進階段的「typer × 整數」落到真實 bug。
  - **前提**：本章 + Ch 10；JIT 細節讀 Part 3 後更清楚。

整數邊界常靠一個「中途改狀態」的時機來觸發。下一章就專講那個時機的總來源——**callback side effects**：V8 在操作中途回呼使用者程式碼，而使用者趁機改變了世界。

→ [Ch 13 callback 副作用：操作中途被掉包的世界](./13-callback-side-effects.md)

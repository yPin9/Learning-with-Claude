# Ch 6 — elements kinds：陣列的型別晶格

> **目標**：搞懂 V8 怎麼用 **elements kind** 描述一個陣列的元素型別（Smi / double / tagged、packed / holey），這個分類為什麼是**單向的晶格**（只能從特殊變一般、回不去），`FixedArray` 與 `FixedDoubleArray` 兩種 backing store 的記憶體差異，以及為什麼這一切會在 Ch 10 直接變成 OOB 讀寫原語。

> **環境**：V8 13.x、x86-64、pointer compression 開啟。

## 為什麼需要這個？

JS 的陣列理論上什麼都能裝：`[1, 2.5, "x", {}]`。最天真的實作是每個 slot 都存一個 tagged 值（Smi 或指標），統一處理。但這樣有巨大浪費：如果一個陣列**全是小整數** `[1,2,3,...]`，每個 slot 存 tagged Smi 其實只用到一半位元；如果**全是浮點數**，用 tagged 就得每個 double 都配一個 HeapNumber 物件、slot 存指標——存取一個數字要多一次 dereference，數值計算慢到不行。

V8 的解法：**觀察陣列實際裝了什麼，用最緊湊的表示**。全整數就用 Smi 陣列、全浮點就用「裸 double」陣列、混雜才退回 tagged。這個「陣列目前是哪種表示」就是 **elements kind**，存在 Map 的 bit field 裡（Ch 4）。

對利用者，這章是**核心中的核心**。Ch 3 已經劇透：`PACKED_DOUBLE_ELEMENTS` 的元素是無 tag 的完整 64-bit，是搬運任意位元的管道。而 elements kind 的**單向轉移**特性、以及不同 kind 的 backing store 佈局差異，正是 Ch 10「OOB elements」原語的機械基礎。這章把劇透全部展開。

## 先建立直覺

把 elements kind 想成一個**只能往下滑、不能往上爬的滑梯**。陣列一開始站在最「精確省空間」的頂端（全是小整數）；一旦你塞進一個更一般的值（浮點、物件、或戳出一個洞），它就往下滑到更一般的表示，而且**永遠滑不回去**——即使你把那個值刪掉。

```
   精確、省空間
        │   PACKED_SMI_ELEMENTS      [1, 2, 3]        全小整數、無洞
        │        │
        │        ▼
        │   HOLEY_SMI_ELEMENTS       [1, , 3]         小整數、有洞
        │        │
        │        ▼
        │   PACKED_DOUBLE_ELEMENTS   [1.5, 2.5]       全 double、無洞
        │        │
        │        ▼
        │   HOLEY_DOUBLE_ELEMENTS    [1.5, , 2.5]     double、有洞
        │        │
        │        ▼
        │   PACKED_ELEMENTS          [1, "x", {}]     任意 tagged、無洞
        │        │
        ▼        ▼
   一般   HOLEY_ELEMENTS             [1, , {}]        任意 tagged、有洞
```

一句話直覺：**兩個維度——元素型別（Smi → double → tagged，越來越一般）和 packedness（packed 無洞 → holey 有洞）——合起來組成一條只准往下的晶格。** 往下滑的觸發：塞進更寬型別的值，或製造一個洞。

> 「洞（hole）」= 陣列裡沒被賦值的索引。`let a = [1,2,3]; a[5] = 6;` 之後 index 3、4 是洞。holey 陣列每次讀都要先檢查「這格是不是洞」，比 packed 慢——這也是為什麼 packedness 是晶格的一個維度。

## 兩種 backing store：FixedArray vs FixedDoubleArray

elements kind 不只是個標籤，它決定 `elements` 指向的 backing store **物理上長什麼樣**：

```
  PACKED_SMI_ELEMENTS / PACKED_ELEMENTS → FixedArray（存 tagged 值）
  ┌──────────┬──────────┬──────────┬──────────┐
  │ map      │ length   │ [0]tagged│ [1]tagged│ ...   每格 4 byte（壓縮下）tagged
  └──────────┴──────────┴──────────┴──────────┘

  PACKED_DOUBLE_ELEMENTS → FixedDoubleArray（存裸 double）
  ┌──────────┬──────────┬────────────────┬────────────────┐
  │ map      │ length   │ [0] raw 8-byte │ [1] raw 8-byte │ ...  每格 8 byte 無 tag
  └──────────┴──────────┴────────────────┴────────────────┘
```

差異的要害：

- **Smi/tagged 陣列**的 slot 是 tagged（4-byte 壓縮指標或 Smi）——受 tag 規則限制，塞不進任意 64-bit。
- **double 陣列**的 slot 是裸 IEEE-754 8-byte——**沒有 tag、完整 64-bit**，正是 Ch 3 的「任意位元容器」。

這個物理差異是為什麼 Ch 10 的 OOB 原語分兩種威力：對 double array OOB 能讀寫完整 64-bit，對 Smi array OOB 只能碰 tagged 值。**利用幾乎一律想辦法把目標做成 double array 來讀寫。**

> 還有一類是 **TypedArray**（`Float64Array` 等）的 elements，那是另一種 kind（如 `FLOAT64_ELEMENTS`），backing store 在堆外、由 ArrayBuffer 管——Ch 7 專講，別和這裡的 JS 一般陣列 kind 混淆。

## 底層機制：為什麼晶格是單向的

為什麼 V8 不讓陣列「滑回去」？例如 `[1.5, 2.5]` 全被改成整數後，為何不收回成 Smi 陣列？

因為**降級回去不安全也不划算**：
1. **正確性**：JIT code 可能已經假設「這個陣列是 double kind、每格 8 byte」而生成了直接算 offset 的機器碼。若 V8 偷偷把它變回 Smi kind（每格 4 byte、tagged），那些機器碼就會錯位讀寫。單向保證了「kind 只會更一般」，JIT 的假設只會「變寬」不會「變窄」，比較好處理 deopt。
2. **成本**：降級要重新掃全陣列確認「真的全是 Smi 了」，還要搬 backing store（8-byte double 格 → 4-byte Smi 格），不值得。

所以規則是：**升級（往下滑）在塞進更寬的值時自動發生；降級不發生。** 這個單向性本身就是攻擊面：

```js
let a = [1, 2, 3, 4];        // PACKED_SMI_ELEMENTS，FixedArray，每格 4 byte
a[0] = 1.5;                  // 塞 double → 升級到 PACKED_DOUBLE_ELEMENTS
                             // backing store 重新配置成 FixedDoubleArray，每格 8 byte
```

這一步「backing store 從 4-byte 格換成 8-byte 格、kind 標籤換掉」如果和 JIT 對長度/kind 的快取假設之間出現縫隙，就是 Ch 14、Ch 19 的 bug 類型。

### SMI→DOUBLE 的實際觸發，比你想的容易

一個著名的細節：把一個 `-0`（負零）加進 Smi 陣列就足以升級到 DOUBLE，因為 `-0` 不是 Smi（它需要 double 才能表示「負零」這個區別）。

```js
let a = [1, 2, 3];   // PACKED_SMI_ELEMENTS
a.push(-0);          // 升級到 PACKED_DOUBLE_ELEMENTS（-0 無法用 Smi 表示）
// 或 a.push(1.1)、a.push(NaN) 同樣升級
```

這類「不起眼的操作悄悄改了 elements kind」是 V8 效能 bug 與安全 bug 的常客——程式員以為陣列還是整數陣列，其實早就升級了。

## 具體範例：觀察 kind 轉移

`node --allow-natives-syntax`，用 `%DebugPrint` 看 elements kind（輸出示意，**本寫作環境未實跑 d8**；node 上可見 kind 字串）：

```js
// elements.js
let a = [1, 2, 3];
%DebugPrint(a);        // 期望 elements kind: PACKED_SMI_ELEMENTS

a[1] = 2.5;
%DebugPrint(a);        // 期望：PACKED_DOUBLE_ELEMENTS（塞 double → 升級）

a[10] = 7;
%DebugPrint(a);        // 期望：HOLEY_DOUBLE_ELEMENTS（index 3..9 變洞 → 加 holey）

a[2] = {};
%DebugPrint(a);        // 期望：HOLEY_ELEMENTS（塞物件 → 升到最一般）

a[2] = 1;              // 把物件改回整數
%DebugPrint(a);        // 期望：仍是 HOLEY_ELEMENTS —— 單向，滑不回去！
```

最後一行是本章的靈魂：**把值改回整數，kind 不會降回去。** 親手跑一遍，你會對「單向晶格」徹底相信。

第二個範例，看兩種 backing store 的 slot 大小差異（在 d8 + gdb，**未實測，示意**）：

```
(gdb) job <PACKED_SMI array 的 elements>      # FixedArray，每格 4 byte tagged
(gdb) job <PACKED_DOUBLE array 的 elements>   # FixedDoubleArray，每格 8 byte raw double
```

## 對比與取捨

| elements kind | backing store | slot 寬度 | 能裝任意 64-bit | 存取成本 |
|---|---|---|---|---|
| PACKED_SMI | FixedArray | 4B tagged | 否 | 最快（無洞檢查、無 dereference） |
| PACKED_DOUBLE | FixedDoubleArray | 8B raw | **是** | 快（無洞檢查） |
| HOLEY_* | 同上 | 同上 | 視型別 | 多一次洞檢查 |
| PACKED/HOLEY_ELEMENTS | FixedArray | 4B tagged | 否 | 慢（tagged，可能 dereference） |
| dictionary elements | NumberDictionary | — | 否 | 最慢（稀疏陣列退化成 hash） |

取捨本質：V8 用「觀察實際型別 + 單向晶格」換「數值密集陣列的極致緊湊與速度」，代價是**悄悄升級的語意陷阱**和**回不去的降級**——兩者都被利用者當槓桿。

## 踩雷集錦

1. **以為 elements kind 會隨值回退**：不會。一旦升到 DOUBLE 或 ELEMENTS，把值改回整數也回不去。效能上這叫「陣列被污染了」，要重建新陣列才能回到 Smi kind。
2. **以為 `[1,2,3]` 一定是 Smi 陣列**：只要字面量裡有一個 double（`[1, 2.5]`）或塞過 `-0`/`NaN`，整個就是 DOUBLE kind。「看起來是整數」不等於 Smi kind。
3. **把一般陣列 kind 和 TypedArray kind 搞混**：`Float64Array` 的 `FLOAT64_ELEMENTS` backing store 在堆外、語意完全不同（Ch 7）。本章講的是 JS 一般 `Array` 的 kind。
4. **以為 holey 和 packed 只差有沒有洞、無所謂**：holey 每次讀要檢查洞、還會觸發沿 prototype chain 找（因為洞的語意是 `undefined`，要確認 prototype 上有沒有該 index）——效能與行為都不同，也是某些 bug 的觸發點。
5. **忽略「混型別字面量」的升級**：`[1, {}]` 直接就是 PACKED_ELEMENTS（最一般），不會從 Smi 開始。字面量的 kind 在解析時就按內容定了。

## 進階：再往深一層

- **ElementsAccessor**：每種 elements kind 有一組專屬的存取器（讀/寫/grow/delete），V8 用 `ElementsKind` 當索引分派到對應的 `ElementsAccessor`。想知道某個 kind 的存取確切怎麼做，讀 `src/objects/elements.cc`——這裡的邊界條件（grow、copy-on-transition）是 OOB bug 的富礦。
- **COW（copy-on-write）elements**：字面量陣列初期的 elements 可能是共享、唯讀的 COW array，第一次寫才複製。解讀 dump 看到 COW map 別驚訝。
- **length 與 capacity 分離**：陣列的 `length`（JS 可見）和 backing store 的 capacity（實際配了幾格）是兩回事；grow 時 V8 預留額外 capacity。很多 OOB bug 來自「length 和 capacity / backing store 大小不同步」——Ch 10、Ch 19 的核心。
- **TurboFan 的 elements-kind 專門化**：JIT 會針對特定 kind 生成省去檢查的機器碼，並插入「如果 kind 變了就 deopt」的保護。這個保護的完整性是 Ch 18（bounds-check elimination）與 Ch 19 的主題。

## 本章重點整理

- elements kind 用兩個維度（型別 Smi→double→tagged、packedness packed→holey）組成一條**單向晶格**：只能往更一般滑，回不去。
- backing store 隨 kind 變：Smi/tagged 用 `FixedArray`（4B tagged slot），double 用 `FixedDoubleArray`（**8B 裸 double slot**，無 tag、能裝任意 64-bit）。
- 升級由「塞進更寬的值 / 製造洞」自動觸發，連 `-0`、`NaN` 都會把 Smi 陣列升成 double。
- 這條晶格、兩種 backing store 的佈局差異、length/capacity 分離，就是 Ch 10 OOB 原語與 Ch 19 JIT bug 的機械基礎。

## 自我檢核

- [ ] 能畫出 elements kind 晶格，說出兩個維度各是什麼、升級的觸發條件。
- [ ] 不看筆記，能解釋「為什麼降級（滑回去）不發生」——和 JIT 假設與成本的關係。
- [ ] 能說出 FixedArray 和 FixedDoubleArray 的 slot 寬度與 tag 差異，以及為什麼利用偏愛 double array。
- [ ] 能說出至少兩個「不起眼卻會悄悄升級 elements kind」的操作。

## 延伸閱讀

### 官方文件 / 原始碼

- **[Elements kinds in V8](https://v8.dev/blog/elements-kinds)** — Mathias Bynens（v8.dev）
  - **讀哪裡**：整篇；特別是晶格圖、packed/holey、「加 -0 就升級」那段。
  - **和本章關聯**：本章晶格與單向性的權威第一手，幾乎一一對應。
  - **前提**：Ch 4。

- **[fields-and-elements.md](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/docs/objects/fields-and-elements.md)** 與 **[`src/objects/elements-kind.h`](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/src/objects/elements-kind.h)**
  - **讀哪裡**：elements kind 枚舉與轉移順序；elements-kind.h 看完整 kind 清單與 `IsMoreGeneralElementsKindTransition`。
  - **學到什麼**：晶格的確切線性順序與判斷函式——Ch 10、Ch 19 的硬參考。
  - **前提**：會讀 C++。

### 技術文章

- **[browser-pwn: Elements Kinds](https://daniellimws.github.io/notes/browser-pwn/elements-kinds)** — Daniel Lim
  - **這篇說什麼**：從利用者角度實地看 kind 轉移與 backing store 佈局。
  - **讀哪裡**：kind 轉移與 FixedDoubleArray 佈局那段，跟著 `%DebugPrint` 對一遍。
  - **為什麼值得讀**：把本章落到真實 gdb 輸出，直通 OOB 原語的視角。
  - **前提**：本章 + Ch 0 環境。

- **[V8 array optimizations（v8.dev elements-kinds 延伸）](https://v8.dev/blog/fast-properties)**
  - **這篇說什麼**：property 與 element 的快慢路徑如何互相影響。
  - **讀哪裡**：元素與 property 交互那段。
  - **為什麼值得讀**：補足「length/capacity 分離」與 grow 行為的背景。
  - **前提**：本章 + Ch 4。

一般陣列的元素世界講完了。下一章進到 **ArrayBuffer / TypedArray**——它的 backing store 在**堆外**、由一個 external pointer 指向，這個「堆外指標」既是 TypedArray 高速的原因，也是 Part 5 sandbox 逃逸要攻擊的目標。

→ [Ch 7 ArrayBuffer 與 TypedArray：堆外的 backing store](./07-arraybuffer-typedarray.md)

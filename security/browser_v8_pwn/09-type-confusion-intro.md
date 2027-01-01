# Ch 9 — 型別混淆入門：當 V8 戴錯眼鏡

> **目標**：把 Part 1 的物件模型接上 Part 2 的 bug 世界——理解「型別混淆（type confusion）」的本質：讓 V8 用**錯誤的型別佈局**去解讀一塊記憶體。搞懂它為什麼是 V8 利用的核心 bug class、它和 Map/elements kind 的直接關係、以及一個混淆怎麼就變成 OOB 或任意讀寫的起點。

> **環境**：V8 13.x、x86-64、pointer compression 開啟。

## 為什麼需要這個？

前八章你建立了一個關鍵認知：V8 完全**信任**物件的型別 metadata——offset 0 的 Map 說它是什麼、elements kind 說元素怎麼存、length 說有多長。這份信任是效能的基礎（JIT 才能省掉檢查、直接算 offset），但也是最大的弱點。

**型別混淆**就是打破這份信任：想辦法讓一塊記憶體的「實際內容」和「V8 以為的型別」對不上。一旦對不上，V8 會用錯誤的佈局去讀寫——把一個整數當指標 dereference、把一個小物件當大陣列 index、把一個 tagged 值當裸 double。這些「用錯眼鏡看記憶體」的瞬間，就是把一個邏輯 bug 轉成記憶體讀寫能力的轉捩點。

為什麼它是 V8 的**核心** bug class（而不是像傳統 C 程式那樣以 buffer overflow 為主）？因為 V8 的記憶體幾乎全是「結構化的受管物件」，很難直接溢出一個 C buffer；但它到處都是「依賴型別假設的快路徑」，而假設可以被語言層面的操作（改 elements kind、換 Map、detach buffer）悄悄打破。V8 利用的藝術，八成是「製造並放大一個型別混淆」。

## 先建立直覺

想像兩種不同規格的表格印在**同一張紙**上：一種說「第 8–15 格是一個 64-bit 浮點數」，另一種說「第 8–15 格是一個指向別處的指標」。如果你能讓系統「以為」這張紙是規格 B、但紙上其實填的是你用規格 A 寫進去的數字——那你就能把**任意一個數字**當成指標讓它去讀。

```
   你用「double 陣列」的規格寫進去一個數字：
   ┌────────────────────────────┐
   │  0x0000000012345678 (raw)  │   ← 你完全控制這 8 byte
   └────────────────────────────┘
            同一塊記憶體
   V8 卻用「物件」的規格讀它：
   ┌────────────────────────────┐
   │  這是一個指向 0x12345678 的   │   ← V8 把你的數字當指標去 deref！
   │  物件指標                    │
   └────────────────────────────┘
```

一句話直覺：**型別混淆 = 寫入時用一種型別、讀取時用另一種型別，中間你控制了位元。** 兩種型別對「同一塊位元」的解讀差越大，你能做的事越強——最強的落差就是「裸數字 ↔ 指標」。

> 回看 [Ch 3](./03-value-representation.md)：double array 存裸 64-bit、物件指標存 tagged 壓縮值。「把 double 當指標」正是利用這兩種解讀的落差——這也是為什麼 addrof/fakeobj（Ch 23）清一色繞著 double array 和物件陣列打轉。

## 型別混淆的三種常見形狀

V8 裡的型別混淆不是只有一種，依「哪個型別 metadata 被打破」分：

**(1) Map 混淆**：讓一個物件掛上錯誤的 Map。V8 用 Map 判斷 instance_type、instance_size、欄位佈局。掛錯 Map → V8 用錯誤的欄位 offset 讀寫、用錯誤的大小算邊界。最經典的形狀是「讓 V8 以為物件 A 是型別 B」，於是 A 的某個欄位被當成 B 的指標欄位解讀。

**(2) elements kind 混淆**：讓 V8 對同一塊 elements backing store 用錯 kind。例如 V8 以為是 `PACKED_DOUBLE_ELEMENTS`（每格 8-byte 裸 double）但實際是物件陣列（每格 tagged 指標），或反過來。前者讓你「把指標當 double 讀出來」（洩漏位址），後者讓你「把 double 當指標寫進去」（偽造物件）。這是 Ch 6 單向晶格 + Ch 14 CVE 的主場。

**(3) length / 邊界混淆**：型別對、但 V8 以為的長度和實際 backing store 大小不符，於是合法的 index 落到界外。嚴格說這偏 OOB（Ch 10），但根子常是「JIT 快取了舊 length，而某條路徑偷偷改了它」——本質還是「假設 vs 現實」的落差。

```
  混淆種類        被打破的 metadata     最直接的後果
  Map 混淆        offset 0 的 Map       欄位錯位讀寫、大小算錯
  elements 混淆   Map 的 elements kind  double↔指標 互相解讀
  length 混淆     length / capacity     合法 index 變界外存取
```

## 底層機制：一個混淆怎麼變成讀寫

抽象地走一遍「混淆 → 原語」的邏輯鏈（具體構造在 Part 4，這裡建立骨架）：

```
  1. bug 製造混淆：某操作後，一塊記憶體的「實際型別」≠「V8 記錄的型別」
        例：V8 記成 double array，實際內容是你用物件陣列寫進去的指標
  2. 用「V8 記錄的型別」的存取方式去讀/寫這塊記憶體
        例：以 double array 身分讀 → 把指標的位元當 double 拿出來 → 位址洩漏（addrof）
        例：以 double array 身分寫 → 把你算好的 double 位元寫進去，而它其實是物件的某欄位
  3. 放大：用步驟 2 拿到的能力去製造更強的能力
        洩漏位址 + 偽造物件 → 任意讀寫（Ch 25）
```

關鍵洞見：**混淆本身通常只給你一個「狹窄、一次性」的錯誤解讀**；利用的功夫在「把這個狹窄能力放大成穩定、可重複的任意讀寫」。整個 Part 4 都在講這個放大過程。Part 2 先讓你認得「混淆長什麼樣、從哪來」。

### 為什麼 JIT 讓混淆更致命

Ignition（直譯）執行時每步都查型別，混淆較難持久。但 **TurboFan/Maglev 優化後的機器碼會「烘焙」型別假設進去**——它假設「這裡一定是 double array」就直接生成「讀 8-byte at base+index*8」的機器碼，連 kind 檢查都省了（靠 deopt 保護）。如果 bug 能讓「優化時的假設」和「執行時的現實」分岔，那段機器碼就會直接做出 OOB 讀寫，而且很快、很穩。這就是為什麼 Part 3（JIT bug）是 V8 利用的皇冠——JIT 把型別假設變成可被背叛的硬編碼。Ch 15 之後詳談。

## 具體範例：一個「假想」的混淆骨架

下面不是真 bug，是用來讓你**看懂混淆的形狀**的最小示意（真 bug 的觸發在 Ch 14）。假設有一個（虛構的）漏洞，讓我們能在不改 Map 的情況下，把一個 double array 的 elements 指標指到一個物件陣列的 backing store：

```js
// 概念示意，非真實可觸發的 bug
let doubles = [1.1, 2.2, 3.3];      // V8 記錄：PACKED_DOUBLE_ELEMENTS
let objects = [{}, {}, {}];          // 物件陣列：每格是 tagged 物件指標

// 假設 bug 讓 doubles.elements 現在指向 objects 的 backing store
// 現在用 double 的眼鏡去讀「其實是物件指標」的記憶體：
let leaked = doubles[0];             // V8 以 8-byte double 讀出 objects[0] 的指標位元
print(d2u(leaked).toString(16));     // → 洩漏出 objects[0] 的（壓縮）位址 = addrof 雛形

// 反過來用 double 的眼鏡寫，就能把任意位元塞進「其實會被當指標」的格子 = fakeobj 雛形
```

重點不是這段能跑（不能），是**形狀**：同一塊記憶體，寫時一種型別、讀時另一種型別，落差 = 能力。把這個形狀記住，你在 Ch 14 看真 bug、在 Part 4 造原語時，就知道大家在追求什麼。

## 對比與取捨

| bug class | 在 V8 的地位 | 典型根因 | 直接產物 |
|---|---|---|---|
| 型別混淆 | **核心、最常見** | 型別假設被語言操作打破 | double↔指標 解讀落差 |
| OOB（Ch 10） | 常見 | length/capacity 不同步 | 界外讀寫（常是混淆的一種） |
| UAF（Ch 11） | 常見 | 釋放後指標仍被用（GC/detach） | 懸空指標 |
| 整數問題（Ch 12） | 中 | Smi/範圍/截斷 | 間接造成上面三者 |

本質：這四類在 V8 裡高度交織——OOB 常是 length 混淆、UAF 的懸空指標被重用後也變成型別混淆。**型別混淆是它們最終匯流的形狀**，因為「用錯型別解讀記憶體」是把各種 bug 轉成讀寫的共同出口。

## 踩雷集錦

1. **把型別混淆想成 C 的 type punning**：C 的 union / reinterpret_cast 是你**主動**合法做的；這裡是讓引擎**違背自己的型別記錄**去解讀，後果是引擎用錯誤 offset/size 讀寫，差別在「誰被騙」。
2. **以為混淆一定要改 Map**：不一定。elements kind 混淆、length 混淆都不改 Map 也能造成錯誤解讀。盯「哪個型別 metadata 和現實分岔」，不要只盯 Map。
3. **以為拿到一次錯誤解讀就贏了**：通常只是狹窄、脆弱的一步。真正的功夫在**放大成穩定任意讀寫**（Part 4），而且過程中要避開 GC（Ch 8）把你的佈局打亂。
4. **忽略 JIT 的角色**：同一個型別假設，在直譯器裡可能每次都查、在 JIT 機器碼裡被烘焙成硬編碼。很多混淆**只在 JIT 過的程式碼裡**才致命——所以 PoC 常要先 `jitify()` 逼它優化（Ch 0 的 warm-up 迴圈）。
5. **把 double 和 Smi 陣列當可互換的洩漏管道**：只有 double array 存裸 64-bit、能精準承載/讀出完整指標位元；Smi array 受 tag 與 31-bit 限制。要洩漏/偽造完整值，走 double。

## 進階：再往深一層

- **confusion 的「方向」決定原語**：把「指標當 double 讀」→ 洩漏（addrof）；把「double 當指標用」→ 偽造（fakeobj）。兩個方向合起來才是任意讀寫。Ch 23 會把這對偶講透。
- **instance_type 的語意檢查點**：V8 很多 C++ 快路徑用 `IsJSArray()` 之類的型別守衛。混淆能不能穿過，取決於目標函式信任 Map 到什麼程度；讀 `src/objects/` 下的型別守衛能預判哪些路徑「信了就不再查」。
- **confusion 與 sandbox**：V8 heap sandbox（Part 5）的設計假設之一就是「cage 內的型別混淆難以避免」——所以它不試圖消滅混淆，而是限制混淆的後果只能停在 cage 內。理解這點才懂 Part 5 為何那樣設計。
- **跨型別的 size 混淆**：讓 V8 以小 instance_size 的 Map 配置、卻以大 size 的 Map 存取，可造成 in-object 欄位的 OOB。這是 Map 混淆的一種精緻變體。

## 本章重點整理

- 型別混淆 = 讓 V8 用**錯誤型別的佈局**解讀一塊記憶體；寫時一種型別、讀時另一種，中間你控位元，落差就是能力。
- 三種形狀：Map 混淆（欄位/大小錯位）、elements kind 混淆（double↔指標 互讀）、length 混淆（合法 index 變界外）。
- 它是 V8 的**核心 bug class**，因為 OOB/UAF/整數問題最終都匯流成「用錯型別解讀」這個出口。
- JIT 把型別假設烘焙成硬編碼機器碼，讓混淆更快更穩更致命——Part 3 的主題。

## 自我檢核

- [ ] 能用自己的話解釋「型別混淆」而不只是背定義——說出「寫一種型別、讀另一種型別」的核心。
- [ ] 不看筆記，能說出三種混淆形狀各打破哪個 metadata、直接後果是什麼。
- [ ] 能解釋為什麼 double array 是洩漏/偽造的偏愛管道（連到 Ch 3 的 tag）。
- [ ] 能說出「拿到一次錯誤解讀」之後還缺什麼才算有任意讀寫（連到 Part 4）。

## 延伸閱讀

### 技術文章 / writeup

- **[Exploiting the Math.expm1 typing bug in V8 (CVE-2018-17463 等系列的前身文)](https://abiondo.me/2019/01/02/exploiting-math-expm1-v8/)** — Andrea Biondo
  - **這篇說什麼**：一個真實 JIT 型別 bug 怎麼從「型別推斷錯誤」一路變成 OOB 與任意讀寫，是「混淆→原語」鏈的經典完整示範。
  - **讀哪裡**：前半的 bug 成因與「怎麼把它變成 OOB」那段；後半原語構造可留到 Part 4 再回來。
  - **為什麼值得讀**：把本章抽象的「落差=能力」落到一個真實、文件完整的案例。
  - **前提**：本章 + Ch 6；JIT 細節讀 Part 3 後更有感。

- **[Attacking JavaScript Engines (Phrack 70:9)](http://www.phrack.org/papers/attacking_javascript_engines.html)** — saelo
  - **這篇說什麼**：JS 引擎利用的奠基文，系統性講 addrof/fakeobj 與型別混淆的通用心法（以 JSC 為例，概念通用於 V8）。
  - **讀哪裡**：型別混淆與 addrof/fakeobj 原語那幾節。
  - **為什麼值得讀**：這是整個領域的共同語言來源，Part 4 的詞彙幾乎都出自這裡。
  - **前提**：本章 + Ch 3、Ch 4。

### 官方 / 原始碼

- **[V8 `src/objects/js-array.h` 與 elements.cc 的型別守衛](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/src/objects/)**
  - **讀哪裡**：陣列相關快路徑裡 `Is...()` 守衛與它們之後「信任 Map 就不再查」的程式。
  - **學到什麼**：哪些路徑一旦被混淆穿過就不再驗型別——預判混淆目標。
  - **前提**：會讀 C++；對照本章三種混淆形狀看。

認得了混淆的形狀，接下來三章逐一拆它最常見的來源。先從最直接的 **OOB elements**——length 與 backing store 不同步，讓合法的 `arr[i]` 落到界外。

→ [Ch 10 OOB elements：越界讀寫陣列](./10-oob-elements.md)

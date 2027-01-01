# Ch 13 — callback 副作用：操作中途被掉包的世界

> **目標**：搞懂 V8 bug 的頭號觸發機制——**在一個內建操作執行到一半時，V8 回呼了使用者可控的程式碼（callback），而使用者趁機改變了被操作的物件**（detach、改 length、換 elements kind、改 prototype）。理解所有隱藏的 callback 入口（valueOf / toString / Symbol.toPrimitive / Proxy trap / getter / 比較函式），以及「取值—使用」之間的 TOCTOU 窗口為什麼是 OOB/UAF/混淆的共同引信。

> **環境**：V8 13.x、x86-64、pointer compression 開啟。

## 為什麼需要這個？

前幾章的 bug（OOB、UAF、整數邊界）都有一個共同問題：V8 在某操作中「先取得了某個狀態」（指標、長度、elements kind、型別），然後**基於這個快取的狀態**繼續做事。只要中間沒有東西能改變世界，這很安全。問題是——**JavaScript 到處都能在你意想不到的地方執行使用者程式碼**。

一個「把參數轉成數字」的動作，可能呼叫使用者定義的 `valueOf`；一個「讀取物件某屬性」的動作，可能觸發使用者定義的 getter；一個「遍歷物件」的動作，可能走進 Proxy 的 trap。這些使用者程式碼在內建操作**中途**執行，可以 detach buffer、縮短陣列、改 elements kind、換 prototype——把 V8 剛剛快取的狀態變成謊言。

這就是 V8 bug 的**頭號引信**。Ch 11 的 detach-UAF、Ch 10 的 length 被改、Ch 9 的混淆，絕大多數的「怎麼在對的時機改變狀態」答案都是「在某個 callback 裡」。讀懂這章，前面幾章的 bug 才從「假設有個 bug 改了 length」變成「我知道怎麼在正確時機改 length」。

## 先建立直覺

把一個 V8 內建操作想成一個**照著清單辦事的員工**：他先記下「倉庫有 100 箱貨、在 A 區」（快取狀態），然後開始搬。搬到一半，他打了通電話問你「這箱要幾個？」（callback）——而你趁他講電話，偷偷把倉庫燒了、或把貨搬去 B 區。他掛電話，繼續照「100 箱、A 區」的舊筆記搬——搬了空氣，或搬到別人家。

```
  員工（內建操作）          你（callback）
  記下：len=100, ptr=A
  搬 [0..k]
  ──打電話問你── valueOf() ─▶ 你：detach / len=5 / 換區
  掛電話，繼續用舊筆記
  搬 [k..100] 到 ptr=A  ← 但 A 已經沒了 / 只剩 5 箱 → UAF / OOB
```

一句話直覺：**bug 的本質是「取得狀態」和「使用狀態」之間隔著一次 callback，而 callback 能把狀態改掉。你的工作是找到這個縫、並在縫裡動手。** 這類 bug 統稱 **TOCTOU**（time-of-check to time-of-use）。

## 所有隱藏的 callback 入口

要利用這類 bug，你得先認得「哪些看似無害的操作其實會執行你的程式碼」。這是一份必背清單：

**(1) 型別轉換**：任何「把物件當成數字/字串/primitive」的地方。
- `valueOf()`：物件被當數字用時（算術、index、length 賦值）。
- `toString()`：物件被當字串用時。
- `Symbol.toPrimitive`：最高優先的轉換 hook，兩者都攔。

**(2) 屬性存取**：
- getter（`Object.defineProperty` 定義的 `get`，或 class 的 `get x()`）：讀某屬性時執行。
- Proxy trap：`get`/`set`/`has`/`ownKeys`/`getOwnPropertyDescriptor`… 幾乎每個物件操作都能被 Proxy 攔截並注入程式碼。

**(3) 迭代與回呼式 API**：
- 比較函式：`Array.prototype.sort(cmp)` 的 `cmp`。
- callback：`map`/`filter`/`forEach`/`reduce`/`find`… 的回呼。
- 迭代器協定：`Symbol.iterator`、`next()`（展開運算子、`for...of`、解構都走這）。

**(4) 其他**：
- `Symbol.species`：決定衍生物件的 constructor，可注入自訂 constructor。
- 正則的 `Symbol.replace`/`Symbol.match`、`JSON.stringify` 的 `toJSON`/replacer。

```
  無害外觀                實際執行你的程式碼
  +obj / obj|0 / obj*1    obj.valueOf / [Symbol.toPrimitive]
  `${obj}` / ''+obj       obj.toString
  arr[obj]                obj.valueOf（index 轉數字）
  ta.length = obj         obj.valueOf
  arr.sort(f)             f（中途、多次）
  proxy 上任何操作         對應 trap
  [...obj] / for(x of obj) obj[Symbol.iterator]().next
```

## 底層機制：V8 在哪裡「取了就不再查」

有 callback 入口還不夠，bug 要成立還需要 V8 **在 callback 之後沒有重新驗證**它之前快取的狀態。哪些路徑會「取了就信」？通常是為效能寫的 C++ 快路徑：

```
  典型脆弱形狀（C++ 內建）：
  1. Handle<JSArrayBuffer> ab = ...;
  2. void* data = ab->backing_store();   // 快取裸指標
  3. double n = Object::ToNumber(arg);   // ← 可能呼叫 valueOf！
  4. memcpy(data, ..., n);               // 用步驟 2 的舊 data → 若 3 detach 了就 UAF
```

安全的寫法會在步驟 3 之後**重新檢查** `ab->was_detached()`、重讀 `backing_store()`、重讀 `length`。bug 就是漏了這個重檢。利用者的工作兩步：

1. **找到有 callback 入口、且 callback 後用舊狀態的內建**（讀 source、或 fuzzer 撞，Ch 36）。
2. **在 callback 裡做破壞**：detach（→ UAF，Ch 11）、改 length（→ OOB，Ch 10）、改 elements kind（→ 混淆，Ch 9）、改 prototype/species（→ 走不同路徑）。

### 為什麼 JIT 讓這更複雜也更有料

TurboFan/Maglev 在優化時會分析「這段期間有沒有 side effect」。如果它**錯判**某個操作「無副作用」而據此省略了重檢或 deopt（例如假設某個轉換不會呼叫使用者程式碼，但其實會），那 callback 就能在 JIT 過的、省了檢查的機器碼裡動手——又快又狠。Part 3 的很多 bug（Ch 19、Ch 20）本質是「JIT 對副作用的建模和現實不符」。所以 callback side effect 不只是直譯器的問題，它在 JIT 層有更深的版本。

## 具體範例：callback 入口的形狀

這些是**可在 node 跑的真實語言行為**，展示「無害操作執行你的程式碼」（不是 bug，是認入口）：

```js
// callback_entry.js  —  node callback_entry.js
// (1) valueOf 在 index / length 轉換時執行
let arr = [1, 2, 3];
let evil = { valueOf() { console.log('valueOf 被呼叫了！此刻可改 arr'); return 1; } };
arr[evil];              // 印出訊息 —— index 轉數字觸發 valueOf
arr.length = evil;      // 又印一次 —— length 賦值轉數字

// (2) sort 的比較函式在中途、多次執行
[3, 1, 2].sort((a, b) => { console.log('cmp', a, b); return a - b; });

// (3) Proxy 攔截幾乎一切
let p = new Proxy([1,2,3], {
  get(t, k) { console.log('get', String(k)); return t[k]; }
});
p.length;               // 印 'get length' —— 連讀 length 都被攔

// (4) Symbol.toPrimitive 最高優先
let t = { [Symbol.toPrimitive](hint) { console.log('toPrimitive', hint); return 42; } };
`${t}`; +t;             // 各觸發一次
```

跑一遍，親眼看到「這些地方真的會跳進我的程式碼」。這種「我能在這裡插入程式碼」的意識，是看 bug 的眼睛。

第二個範例，TOCTOU 的 bug 形狀（概念示意，非特定 CVE）：

```js
// 概念示意：某內建「取長度 → 轉型參數（callback）→ 用舊長度寫」
let ta = new Float64Array(0x100);
let evil = {
  valueOf() {
    ta.buffer.transfer?.();         // 或 structuredClone transfer：detach
    // 立刻 reclaim（Ch 11）...
    return 0x200;                   // 回傳一個被當成長度/索引的大值
  }
};
some_builtin(ta, evil);             // callback 後用舊 ptr/新大值 → UAF + OOB
```

## 對比與取捨

| callback 入口 | 觸發時機 | 能做的破壞 | 連到 |
|---|---|---|---|
| valueOf / toPrimitive | 物件轉數字/primitive | detach、改 length、reclaim | Ch 11、Ch 10 |
| getter | 讀屬性 | 同上，且更隱蔽 | Ch 9 |
| Proxy trap | 幾乎任何物件操作 | 最通用的注入點 | 全部 |
| 比較函式 / callback | 遍歷中途、多次 | 多次介入、改結構 | Ch 10、Ch 11 |
| Symbol.species | 衍生物件構造 | 塞自訂 constructor/型別 | Ch 9 |

本質取捨：JavaScript 的動態語意**要求**這些 hook 存在（`valueOf`、Proxy 是語言特性，不是 bug）。V8 為效能快取狀態，兩者衝突處就是 TOCTOU。消除它要麼放棄快取（慢）、要麼在每個 callback 後重檢（繁瑣易漏）——漏一個就是一個 CVE。

## 踩雷集錦

1. **以為只有明顯的 callback（sort 的比較函式）才危險**：最危險的是**隱藏**的——`arr[obj]` 的 index 轉換、`ta.length = obj`、讀一個有 getter 的屬性。看 bug 要問「這一步有沒有碰到可能是物件的東西、它會不會被轉型/讀取」。
2. **忽略 Proxy 的覆蓋面**：Proxy 幾乎能攔截物件上的一切操作，是最通用的注入點。只要目標會把你的 Proxy 當普通物件用，你就有一堆 trap 可下手。
3. **以為 callback 只執行一次**：`sort` 的比較函式執行 O(n log n) 次、迭代器每步呼叫——多次介入讓你能在「操作進行的不同階段」分別動手。
4. **只想到 detach**：callback 裡能做的破壞很多——改 length（OOB）、塞 double 升 elements kind（混淆）、改 `__proto__`/species（走不同路徑）、觸發 GC（Ch 8）。選哪種看下游信任什麼舊狀態。
5. **忽略 JIT 層的版本**：同一個「副作用」在直譯器可能被正確處理，但 JIT 若錯判「無副作用」而省了 deopt，bug 只在 JIT 過的程式碼裡出現——PoC 要先 warm-up 逼優化（Ch 0）。

## 進階：再往深一層

- **V8 的 side-effect 建模**：TurboFan 用 effect edge 和 `NoWrite`/`NoThrow` 之類的 operator 屬性建模副作用（Ch 15）。bug 常是某 operator 被標成「無副作用」但實際能回呼使用者程式碼。讀 `src/compiler/` 的 operator 屬性定義能預判。
- **`SideEffectState` 與 debug-evaluate**：V8 有一套判斷「某函式能否無副作用執行」的機制（給 devtools 用），它的分類也反映 V8 自己對哪些操作有副作用的認知——和安全假設相關。
- **fast path / slow path 的分岔**：很多內建有「參數是純 Smi/無 Proxy」的 fast path 和「有物件/Proxy」的 slow path。利用常要**故意走 slow path**（傳物件）來獲得 callback 入口，或反過來騙它走 fast path 跳過檢查。
- **iterator protocol 的深度**：展開、解構、`for...of` 都走可被覆寫的迭代器協定；`Array.from`、`Promise.all` 等也是。這些是比 valueOf 更隱蔽的注入點。

## 本章重點整理

- V8 bug 的頭號引信：內建操作「取得狀態」與「使用狀態」之間隔著一次 **callback**，callback 改掉狀態（detach/改 length/改 kind/改 proto）→ TOCTOU。
- callback 入口到處都是：valueOf / toString / Symbol.toPrimitive（轉型）、getter / Proxy trap（屬性存取）、比較函式 / 迭代器（遍歷），多半**隱藏**在看似無害的操作裡。
- bug 成立要兩個條件：有 callback 入口 + V8 在 callback 後**沒重新驗證**快取狀態。利用 = 找到這種內建 + 在 callback 裡做對應破壞。
- JIT 層有更深的版本：若 TurboFan 錯判某操作「無副作用」而省了 deopt，callback 能在省了檢查的機器碼裡動手（Part 3）。

## 自我檢核

- [ ] 能列出至少 5 個「看似無害卻會執行使用者程式碼」的操作，並說出各自的 callback 入口。
- [ ] 不看筆記，能解釋 TOCTOU 在 V8 的具體形狀（取狀態→callback→用舊狀態）。
- [ ] 能說出一個 bug 要成立，除了「有 callback 入口」還需要什麼條件。
- [ ] 能針對 Ch 10/11/9 各說出「要在 callback 裡做什麼破壞」來觸發它。

## 延伸閱讀

### 技術文章 / writeup

- **[Circumventing Chrome's hardening of typer bugs / side-effect writeups](https://googleprojectzero.blogspot.com/)** — Project Zero（相關系列）
  - **這篇說什麼**：真實 bug 如何用 valueOf/getter 在內建中途改變狀態，以及 V8 後續的 hardening。
  - **讀哪裡**：涉及 side-effect / typer 的那幾篇的「觸發時機」段落。
  - **為什麼值得讀**：把本章的 TOCTOU 形狀放進真實攻防與緩解史。
  - **前提**：本章 + Ch 9、Ch 11。

- **[Exploiting V8 `Array.prototype` / sort comparator 類 bug 的 writeup（各家 CTF/Pwn2Own）](https://saelo.github.io/)** — saelo 等
  - **這篇說什麼**：比較函式 / 迭代器中途 detach 或改 length 的經典利用。
  - **讀哪裡**：比較函式注入與 reclaim 時機那段。
  - **為什麼值得讀**：最直接示範「多次 callback」怎麼分階段動手。
  - **前提**：本章 + Ch 10、Ch 11。

### 官方 / Spec / 原始碼

- **[ECMAScript — ToPrimitive / OrdinaryToPrimitive / Proxy exotic objects](https://tc39.es/ecma262/#sec-toprimitive)**
  - **讀哪裡**：ToPrimitive 的 valueOf/toString 呼叫順序；Proxy 各 trap 的觸發條件。
  - **和本章關聯**：callback 入口的規範出處——哪個操作「必須」呼叫哪個 hook。
  - **前提**：本章；對照入口清單看。

- **[`src/compiler/` operator 的副作用屬性](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/src/compiler/)**（Part 3 會再讀）
  - **讀哪裡**：operator 的 `Operator::kNoWrite` 等 flag 定義。
  - **學到什麼**：V8 怎麼建模副作用、哪裡可能錯判——Part 3 bug 的前置。
  - **前提**：會讀 C++；讀完 Ch 15 更有感。

Part 2 的 bug class 到此齊備：型別混淆、OOB、UAF、整數邊界、callback 副作用。接著用一個真實 CVE 把它們串起來看（Ch 14），然後練習 B 讓你親手對 bug 做分診——判斷一個 bug 屬於哪類、能走多遠。

→ [Ch 14 CVE 拆解：elements-kind 型別混淆](./14-cve-teardown-elements-kind.md)

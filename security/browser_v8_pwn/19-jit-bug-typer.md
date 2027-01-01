# Ch 19 — 實戰 JIT bug：typer 範圍錯誤變 OOB

> **目標**：用一個真實、公開、文件齊全的 typer bug（V8 的 `Math.expm1` 型別推斷 bug）把 Ch 16（range）、Ch 18（bounds-check 消除）串成一條可觸發的鏈，看「typer 把範圍算窄 → CheckBounds 被不當消除 → OOB」在真實程式裡的確切樣子，以及 CheckBounds hardening 之後這類 bug 的天花板怎麼變。

> **環境**：V8 x86-64。本章以 **hardening 之前（約 2018 年）** 的 V8 為討論基準；hardening 後的差異會專段說明。**認識論聲明**：本章講**機制與成因**到可理解、可在你自有的受控環境對照公開 writeup 研究的程度；完整的武器化利用鏈不在本章展開，改指向原作者的公開 writeup。所有 gdb/輸出為示意，**本寫作環境未實跑 V8**。

## 為什麼需要這個？

Ch 16、Ch 18 給了你抽象的鏈：typer 範圍算窄 → 下游刪掉本該有的 bounds check → OOB。但抽象的鏈容易讓人以為「這種 bug 要很刻意才會有」。真實情況相反——**typer 有上百條範圍規則，每條都要在所有邊界輸入下正確，漏一個邊界就是一個 bug**。`Math.expm1` 就是最乾淨的教科書案例：一個數學函式的回傳範圍規則，漏掉了一個特殊輸出，結果讓 typer 發出一張「不涵蓋真實值」的保證書。

看懂這個真實案例的價值在於：你會從「知道有這種 bug」變成「知道這種 bug 長在哪、怎麼找、怎麼確認它是真的可利用」。這是分診（練習 B）能力的升級——從讀別人的描述，到自己對著 typer 的規則判斷「這條規則在邊界對不對」。

## 先建立直覺

`Math.expm1(x)` 算的是 `e^x - 1`（比直接 `exp(x)-1` 對小 x 更精確，這是它存在的理由）。問題是它的**回傳值在某個特殊輸入下有一個不起眼的特例**：

```
   Math.expm1(-0)  的回傳是  -0   （不是 +0！）
```

`-0`（負零）是 IEEE-754 裡和 `+0` 位元不同、但數值相等的特殊值（Ch 6 提過它會害 Smi 陣列升級）。`e^(-0) - 1 = 1 - 1 = 0`，但依規範，`expm1(-0)` 要回 `-0` 以保留符號。而 V8 的 typer 當年為 `Math.expm1` 寫的範圍規則**說它回傳 `[0, +∞)` 之類不含 `-0` 的型別**——漏了 `-0` 這個輸出。

```
   typer 的保證書：Math.expm1(x) 的型別 ∈ {PlainNumber ≥ 0}  ← 不含 -0
   真實情況：      Math.expm1(-0)   = -0                      ← 漏了這個
```

一句話直覺：**一個數學函式的 typer 規則漏了 `-0` 這個邊界輸出，於是 typer 向下游保證「這裡不會是 -0」——而這個謊言可以被放大成數值範圍的謊言，最後兌現成 OOB。**

## 底層機制：從 -0 到越界

`-0` 本身只是一個數值，怎麼變 OOB？關鍵是**下游如何使用 typer 的型別保證**。這裡的放大靠「typer 對 `-0` 的錯誤認知會傳播到依賴它的運算」：

```
  1. let x = Math.expm1(input);   typer 以為 x 永遠不是 -0（規則漏了）
  2. 用一個對 +0 / -0 行為不同的運算把「是不是 -0」放大成「範圍差異」
       經典手法：Object.is(x, -0)、或透過 x 參與的算術，讓
       「typer 以為的範圍」和「真實可能的值」分岔
  3. 把這個被 typer 低估的值拿去當陣列 index / 影響 length 計算
  4. bounds-check elimination（Ch 18）依 typer 的（錯誤）範圍刪掉 CheckBounds
  5. 餵 input = -0 → 真實值超出 typer 保證的範圍 → 越界
```

核心還是 Ch 16 的鐵律：**typer 算窄（漏掉 -0 這個真實輸出）= 保證書造假 = 下游據此刪檢查 = OOB**。而且因為是 typer 的編譯期「證明」，**不留 deopt**（Ch 16/17 講過）——檢查是真的沒了。

> 這裡的「放大」步驟（把 `-0` 的漏報變成可觀測的範圍/index 差異）有若干具體技巧，Andrea Biondo 的 writeup 示範得非常清楚。本章到「為什麼漏報 `-0` 能被放大成越界」為止；要看把它接成完整 OOB 陣列、再到 addrof/任意讀寫的每一步，讀延伸閱讀的原文（在你自己 build 的舊版 d8 上對照）。

## 觸發的形狀（概念示意）

下面是**概念骨架**，展示觸發的形狀，不是可直接運行的武器化 PoC（實際放大細節見原作者 writeup，**未實測**）：

```js
// 概念示意：形狀而非完整 exploit
function trigger(input) {
  // input 平時餵正數，warm-up 讓 TurboFan 相信 Math.expm1 這裡的回傳型別
  let x = Math.expm1(input);
  // ...用一個對 -0 敏感的運算，把 typer 低估的事實放大成一個被低估的 index/length...
  // ...據此存取某陣列...
  return /* 一個會落到界外的存取 */;
}

// warm-up：餵正常輸入幾千次，誘導 TurboFan 優化並烘焙「x 不是 -0」的假設（Ch 15）
%PrepareFunctionForOptimization(trigger);
for (let i = 0; i < 100000; i++) trigger(1.0);
%OptimizeFunctionOnNextCall(trigger);
trigger(1.0);

// 背叛假設：餵 -0，真實回傳是 -0，超出 typer 保證 → 刪了檢查的機器碼越界
trigger(-0);
```

形狀要記住的三拍：**warm-up 誘導 typer 的錯誤保證 → 優化（烘焙 + 刪檢查）→ 餵邊界輸入（-0）背叛保證**。Part 3 之後所有 JIT PoC 都是這三拍，只是「哪個 typer 規則漏了哪個邊界」不同。

## CheckBounds hardening 之後

這個 bug 是 2018 年的。它（和整類 typer bug）正是促使 V8 加入 **CheckBounds hardening**（Ch 18）的原因之一。hardening 後：

```
  即使 typer 說「安全」、即使 CheckBounds 邏輯上被消除，
  實際 load/store 仍帶一道無法被 typer 繞過的夾制/trap
  → 餵 -0 觸發 bug，index 被硬體層級夾回合法範圍 / 越界則 trap
  → 這個 bug 在 hardening 後多半只能製造 crash，拿不到任意 OOB
```

所以：**在 hardening 前的 V8，這是一條通往任意讀寫的乾淨路；在 hardening 後，純靠它多半只能 crash**。要在新版利用 typer bug，通常得找「影響的是 length 本身而非直接 index」或攻擊 hardening 未覆蓋路徑的變體（Ch 18 進階、doar-e 的繞過文）。這就是為什麼學這個 bug 要標清楚**你研究的是哪個時代的 V8**——同一個 bug，天花板天差地別。

## 怎麼自己找這類 bug

把這個案例逆向成一套找 bug 的方法（分診能力的延伸）：

1. **列出所有 typer 有特殊規則的運算**：`Math.*`、算術、位元、型別轉換、陣列操作——每個都有 range 規則（`operation-typer.cc`）。
2. **對每條規則問「它在邊界輸入下對嗎」**：`-0`、`NaN`、`±Infinity`、`±2⁵³`、空陣列、極大/極小——逐一對照該運算的真實語意（spec）和 typer 給的 range。
3. **找「真實輸出不被 range 涵蓋」的那條**：那就是 typer bug 候選。
4. **確認下游會據此刪檢查**：光有錯誤 range 還不夠，要有路徑把它用在 bounds-check elimination 或 length 計算上。
5. **評估 hardening 天花板**：hardening 後它還能不能繞過，決定值不值得做。

這套方法也是 fuzzer（Ch 36）在自動化的事——生成大量「邊界輸入 × typer 敏感運算」的組合去撞。

## 對比與取捨

| 環節 | 誰負責 | 這個案例的具體 |
|---|---|---|
| 錯誤來源 | typer 規則 | `Math.expm1` 的 range 漏了 `-0` |
| 放大 | 對 -0 敏感的運算 | 把漏報放大成被低估的 index/length |
| 兌現 | bounds-check elimination | 依錯誤 range 刪 CheckBounds |
| 逃生門 | 無（typer 證明不留 deopt） | 檢查真的沒了 |
| 天花板 | hardening 與否 | 前：任意 OOB；後：多半只能 crash |

本質：一個數學函式的一個邊界被漏寫，透過「typer 證明 → 刪檢查」這條沒有逃生門的鏈，就能變成記憶體越界。**typer bug 的威力和脆弱性都來自「typer 是正確性契約、而契約有上百條、每條都可能漏邊界」。**

## 踩雷集錦

1. **以為 `-0` 本身是漏洞**：`-0` 只是個數值。漏洞是 **typer 的規則沒把 `-0` 算進回傳型別**，導致下游據此刪檢查。盯的是「規則涵蓋了真實輸出嗎」，不是 `-0` 這個值。
2. **沒 warm-up / 沒優化就測**：這個 bug 只在 TurboFan 編出的機器碼裡（刪了檢查）才觸發。直譯器下 `Math.expm1(-0)` 行為正常。沒走三拍，PoC 不觸發（Ch 15）。
3. **拿舊 PoC 在新版 V8 跑卻只 crash 就以為沒修**：很可能是 hardening 擋住了（檢查邏輯上刪了但底層夾制還在）。crash ≠ 可利用。先確認版本在不在 hardening 之後。
4. **以為修了這個 `Math.expm1` 就沒事**：patch 改的是這一條規則。typer 還有上百條，同類 bug（別的函式漏別的邊界）層出不窮——這是一個 bug **家族**，不是單一 bug。
5. **把 typer bug 和 Ch 20 的 side-effect bug 混為一談**：typer bug 是「範圍算錯、無 deopt」；side-effect/CheckMaps bug 是「保護被不當消除、該 deopt 沒 deopt」。兩者都在 TurboFan，但出錯的環節、找法、patch 不同。

## 進階：再往深一層

- **`operation-typer.cc` 裡的 `Math` 規則**：去讀 `Math.expm1`、`Math.sign`、`Math.max`/`min` 等的 typer 規則，對照它們在 `-0`/`NaN` 的真實語意，親眼看「一條規則怎麼漏邊界」。歷史 patch 就是在這裡補 `-0`。
- **`-0` 在 V8 型別系統的表示**：V8 的 Type 有 `MinusZero` 這個獨立的 bit。typer 規則要正確地 union/exclude 它。理解 Type lattice（Ch 16 進階）才懂規則怎麼寫才對。
- **放大技巧的通用性**：把「某值被 typer 低估」放大成「index/length 被低估」有固定套路（透過 `Object.is`、位元運算、陣列長度運算）。讀多個 typer bug writeup 會看到同一套放大模式反覆出現。
- **hardening 繞過**：doar-e 的「Circumventing Chrome's hardening of typer bugs」示範「攻擊 length 而非 index」等繞法，是 hardening 後 typer bug 仍可利用的關鍵。

## 本章重點整理

- `Math.expm1` typer bug：typer 為它寫的回傳 range **漏了 `-0`** 這個真實輸出，發出不涵蓋真實值的保證書。
- 放大鏈：typer 漏報 `-0` → 用對 `-0` 敏感的運算放大成被低估的 index/length → bounds-check elimination 依錯誤 range 刪 CheckBounds → 餵 `-0` 越界。**無 deopt**。
- 觸發三拍：**warm-up 誘導錯誤保證 → 優化（刪檢查）→ 餵邊界輸入背叛保證**。
- **hardening 前**是通往任意讀寫的乾淨路；**hardening 後**多半只能 crash，要繞過得攻擊 length 或未覆蓋路徑。研究前先確認 V8 時代。
- 這是一個 bug **家族**：typer 上百條規則，每條都可能漏邊界；找法是逐條對照「真實輸出 vs range 涵蓋」。

## 自我檢核

- [ ] 能解釋「為什麼 `Math.expm1(-0)=-0` 這個特例會變成 typer bug」——問題在規則還是在 `-0`？
- [ ] 不看筆記，能說出觸發這類 bug 的三拍，以及為什麼少了 warm-up 就不觸發。
- [ ] 能解釋為什麼這個 bug 沒有 deopt 逃生門（連回 Ch 16）。
- [ ] 能說出 CheckBounds hardening 怎麼改變這個 bug 的天花板，以及為什麼「crash ≠ 可利用」。
- [ ] 能描述「怎麼自己在 `operation-typer.cc` 找同類 bug」的方法。

## 延伸閱讀

### 技術文章 / writeup

- **[Exploiting the Math.expm1 typing bug in V8](https://abiondo.me/2019/01/02/exploiting-math-expm1-v8/)** — Andrea Biondo
  - **這篇說什麼**：本章這個 bug 的原始、完整 writeup——從 typer 漏 `-0`、放大、刪 CheckBounds、到 OOB 陣列與後續原語的每一步。
  - **讀哪裡**：全篇。bug 成因與「放大成 OOB」那段對應本章機制；後面的原語構造是 Part 4 的實作，讀完 Ch 23 再回來最有收穫。
  - **為什麼值得讀**：typer bug 的教科書級第一手，本章的機制敘述即以它為準。
  - **前提**：本章 + Ch 16、Ch 18。

- **[Circumventing Chrome's hardening of typer bugs](https://doar-e.github.io/blog/2019/05/09/circumventing-chromes-hardening-of-typer-bugs/)** — Jeremy Fetiveau
  - **這篇說什麼**：CheckBounds hardening 怎麼擋 typer bug，以及「攻擊 length 而非 index」的繞過。
  - **讀哪裡**：hardening 機制與繞過那兩段。
  - **為什麼值得讀**：回答本章「hardening 後還能怎麼辦」，決定 typer bug 的現代天花板。
  - **前提**：本章 + Ch 18。

### 官方 / 原始碼

- **[`src/compiler/operation-typer.cc` 的 Math 規則與相關 patch](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/src/compiler/operation-typer.cc)**
  - **讀哪裡**：`Math.expm1` 及鄰近函式的 typer 規則；用 git blame 看修補怎麼補上 `-0`。
  - **學到什麼**：一條 range 規則的真實長相、以及「漏邊界」在 code 裡是什麼樣子——自己找同類 bug 的第一手。
  - **前提**：會讀 C++；本章 + Ch 16。

typer bug 是「範圍算錯、無保護」。下一章看另一種 TurboFan bug——**escape analysis 與副作用建模錯誤**：不是範圍算錯，是 TurboFan 誤判「某物件沒逃逸 / 某操作無副作用」，而現實有個隱藏 callback 背叛了它。

→ [Ch 20 實戰 JIT bug：escape analysis 與副作用](./20-jit-bug-escape-analysis.md)

# Ch 18 — bounds-check 消除：範圍如何變成越界

> **目標**：把 Ch 16（typer range）和 Ch 17（投機/保護）接起來，看 TurboFan 最直接通往 OOB 的優化——**bounds-check elimination（邊界檢查消除）**：它怎麼依據 typer 推斷的範圍證明「這個 index 一定在界內」而刪掉 `CheckBounds`，這個刪除在什麼條件下合法、什麼條件下製造 OOB，以及 V8 後來加的 **CheckBounds hardening** 如何改變這類 bug 的天花板。

> **環境**：V8 13.x、x86-64。概念適用 sea-of-nodes 與 Turboshaft；hardening 行為版本敏感，會標注。

## 為什麼需要這個？

陣列存取 `a[i]` 在 V8 裡預設帶一個 **bounds check**：`if (i >= a.length) deopt/throw`。這個檢查每次存取都跑，在熱迴圈裡是明顯開銷。TurboFan 的一個重要優化就是：**如果能證明 `i` 一定在 `[0, a.length)`，就把這個檢查刪掉。** 對 `for (i=0;i<a.length;i++) a[i]` 這種迴圈，刪掉後迴圈體乾淨又快——這是合法且有巨大價值的優化。

但「證明 `i` 在界內」靠的是什麼？**typer 推斷的 range（Ch 16）**。於是前兩章的機制在這裡匯流成一條最致命的鏈：

```
  typer 說 i ∈ [0, N]   →   bounds-check elimination 相信它   →   刪掉 CheckBounds   →   若實際 i 能超過 N：OOB
```

bounds-check elimination 是 typer bug「兌現」成記憶體越界的地方。typer 把範圍算窄（Ch 16）本身還不會出事，是**這個 pass 根據那個錯誤範圍刪掉了真實需要的檢查**，才把「推斷錯誤」變成「越界讀寫」。看懂這章，你就懂了 V8 史上最經典一類 bug（Math.expm1、各種算術 typer bug）的最後一哩。

## 先建立直覺

把 bounds check 想成陣列門口的**保全**，每個要進去的 index 都要被盤問「你的號碼小於總數嗎？」。TurboFan 看到 typer 開的「保證書」——「這批號碼都 ∈ [0, 99]」——就跟保全說：「這些我擔保過了，放行，不用盤問。」於是撤掉保全。

```
   正常：a[i] → 保全盤問 i < len？ → 過才進
   優化後（有 typer 保證書 i∈[0,99] 且 len=100）：
          a[i] → 撤掉保全，直接進   ← 合法：保證書是真的
   typer bug（保證書是假的，i 其實能到 100）：
          a[i] → 撤掉保全，直接進   ← i=100 走進界外 → OOB
```

一句話直覺：**bounds-check elimination 是「憑 typer 的保證書撤掉保全」。保證書真（range 正確）就安全；保證書假（typer 算窄）就是 OOB。這個 pass 本身沒錯，它只是忠實地相信了上游。**

## 合法消除長什麼樣

先看**正確**的消除，建立對照。幾種 TurboFan 能合法刪 CheckBounds 的情況：

```
  (1) index 被明確遮罩：
      i = i & 0xf;  a[i]   // typer: i∈[0,15]；若 a.length≥16，刪檢查合法
  (2) 迴圈上界即長度：
      for (i=0; i<a.length; i++) a[i]   // induction analysis: i<len，刪檢查合法
  (3) 常數 index + 已知長度：
      a[3]（a 已知長度 ≥4）   // 刪檢查合法
  (4) 前面已檢查過、之間沒改 length：
      if (i < a.length) { ...; a[i]; }   // 支配的檢查已保證，後面可省
```

這些都是**正確**的：typer 的 range 真的涵蓋了所有可能的 `i`，刪掉檢查不會越界。V8 每天靠這些消除跑得飛快。關鍵在 (4) 的但書——「**之間沒改 length**」。如果中間有個 callback 把 `a` 縮短了（Ch 13），前面的檢查就不再保證後面——這正是 bug 的縫。

## 底層機制：三種讓消除變不安全的縫

**(1) typer range 算窄（Ch 16）**：最經典。某運算的 typer 規則漏了邊界，給 `i` 一個不含真實值的 range。pass 忠實地據此刪檢查 → 真實值出現 → OOB。這類 bug 的「錯」在 typer，但「兌現」在這個 pass。

```
  i = buggy_op(x);    // typer 說 i∈[0,1]，實際某 x 讓 i=2
  a[i];               // 刪了 CheckBounds（信 i∈[0,1]）→ i=2 時 OOB
```

**(2) length 在檢查後被改（Ch 13）**：支配的檢查保證了「當時」`i < len`，但中間 callback 改了 `a.length`（或換 backing store），pass 若沒意識到這個 side effect、仍把後面的存取當「已被保護」→ 用過期的長度保證 → OOB。

```
  if (i < a.length) {        // 檢查：此刻 i < len
     evil();                 // callback 把 a.length 改小 / detach
     a[i] = ...;             // pass 以為「上面檢查過了」→ 但 len 變了 → OOB
  }
```

**(3) 整數運算讓 index 繞界（Ch 12）**：index 計算中的溢位/截斷讓 typer 的範圍推斷和真實值分岔。

這三種縫其實是前面三章（typer / callback / 整數）在「消除 bounds check」這個出口的三種投影。**bounds-check elimination 是它們共同的兌現點。**

### CheckBounds hardening：V8 的反制

typer bug 太好用、太多，V8 後來加了 **CheckBounds hardening**（約 2019 起）：即使 typer 證明了「安全」、即使 CheckBounds 被「消除」，V8 在實際的記憶體存取指令層面仍插入一道**無法被 typer 繞過的遮罩/夾制**——例如把 index 和真實長度做一次硬體層級的無條件夾制，或讓越界存取 trap 而非讀寫任意記憶體。

```
  hardening 後：即使邏輯上刪了 CheckBounds，
  實際 load/store 仍帶一道「index 被無條件夾到合法範圍 / 越界則 trap」的保護
  → typer bug 只能讓你存取「被夾住的範圍內」，拿不到任意 OOB
```

影響：**後 hardening 時代，純 typer bug 往往只能 crash，不再直接給任意 OOB**——除非能繞過 hardening（例如用 typer bug 影響的不是直接 index 而是 length 本身，或攻擊 hardening 沒覆蓋的路徑）。這是為什麼新版 V8 的利用更依賴其他 bug 類型（UAF、Map 混淆、Maglev 新面），或更精巧的 typer bug 變體。Ch 38（緩解）會系統講，Ch 19 的 PoC 要標清楚針對的是 hardening 前還是後的 V8。

## 具體範例：合法 vs 不合法消除

合法消除（可在 d8 用 Turbolizer 觀察 CheckBounds 消失，**未實測示意**）：

```js
// bce_ok.js
function f(a, x) {
  let i = x & 7;           // typer: i∈[0,7]
  return a[i];             // a 長度≥8 時，CheckBounds 合法被消除
}
// warm-up f（a 固定長度 8），--trace-turbo 看 a[i] 的 CheckBounds 在優化後不見了
```

不合法消除的形狀（概念示意，非真 bug——真 bug 在 Ch 19）：

```js
// 概念示意：若 some_op 的 typer 規則算窄，給 i 一個假的 [0,7]
function g(a, x) {
  let i = some_buggy_op(x);  // typer 誤判 i∈[0,7]，實際某 x 讓 i=8
  return a[i];               // 刪了 CheckBounds → i=8 越界讀（hardening 前）
}
```

兩者在 IR 上看起來一樣（都刪了 CheckBounds），差別只在「typer 的 range 是真是假」。這也是為什麼找這類 bug 要盯 **typer 規則的正確性**（Ch 16），而不是盯 bounds-check elimination 這個 pass 本身——pass 是無辜的執行者。

> 動手方向：在 hardening 後的新版 d8 上，就算你人工把 `i` 弄到界外（例如直接 `a[большое]`），觀察它是 crash（trap）還是讀到垃圾——體會 hardening 讓「邏輯上越界」不再等於「拿到任意記憶體」。

## 對比與取捨

| 情況 | typer range | 消除是否安全 | hardening 後結果 |
|---|---|---|---|
| 遮罩/迴圈/常數 index | 正確 | 安全 | 正常加速 |
| typer 規則算窄 | **假（過窄）** | 不安全 → OOB | 多半只能 crash（被夾/trap） |
| length 被 callback 改 | 原本正確、事後失效 | 不安全 → OOB | 視 hardening 是否覆蓋該路徑 |
| 整數繞界 | 和真實分岔 | 不安全 → OOB | 同上 |

本質取捨：bounds-check elimination 是「用 typer 的正確性換掉每次存取的檢查開銷」。它把效能和 typer 的可信度**直接綁定**。hardening 則是「不完全信任 typer，在最底層再加一道便宜的硬保護」——用一點點速度換「typer bug 不再等於任意 OOB」。

## 踩雷集錦

1. **怪罪 bounds-check elimination 這個 pass**：它沒錯，它忠實執行 typer 的結論。bug 在 typer 的 range 規則（Ch 16）或 side-effect 建模（Ch 17）。盯上游。
2. **以為刪了 CheckBounds 就一定能任意 OOB**：hardening 後多半不行——底層還有一道夾制/trap。評估 typer bug 的天花板前，先確認目標 V8 版本在不在 hardening 之後。
3. **忽略「檢查後 length 被改」**：支配的 bounds check 只保證「檢查當下」。中間有 callback 改 length，後面的「已保護」存取就可能越界。看 (4) 類消除務必查「之間有沒有 side effect」。
4. **把整數溢位和 typer bug 混為一談**：都可能讓 index 繞界，但一個是整數運算算錯（Ch 12）、一個是 typer 規則漏邊界（Ch 16）。patch 改的地方不同，找 bug 的著眼點也不同。
5. **以為 hardening 無法繞過**：它提高門檻但非萬能。若 typer bug 影響的是 **length 本身**（而非直接 index），或攻擊 hardening 未覆蓋的存取形式，仍可能繞過。別把 hardening 當終結。

## 進階：再往深一層

- **induction variable analysis**：迴圈 index 的 range 推斷是 bounds-check elimination 最常依賴的，也最容易出錯（迴圈次數、步長、溢位）。`src/compiler/` 的 loop analysis 是這類 bug 的富礦。
- **CheckBounds 的 flag 與 lowering**：CheckBounds 節點帶 flag 標示它能否被消除、是否要 hardening。看 `simplified-lowering` 怎麼把它 lower 成帶夾制的存取，就懂 hardening 的實作。
- **繞過 hardening 的思路**：歷史上有「typer bug 影響 length 計算而非 index」「用 bug 構造 OOB 到不受 hardening 保護的物件欄位」等繞法。doar-e 的 hardening 繞過文是入門。
- **Turboshaft 下的對應**：CFG IR 下 bounds-check 消除的實作不同，但「依範圍證明刪檢查」的本質一樣。打新版要對照 Turboshaft 的對應 pass。

## 本章重點整理

- bounds-check elimination 依 **typer 推斷的 range** 證明 `i` 在界內，從而刪掉 `CheckBounds`——合法時是重要加速。
- 它是 typer bug 的**兌現點**：typer range 算窄（Ch 16）、length 被 callback 改（Ch 13/17）、整數繞界（Ch 12），都在這裡被「刪掉本該有的檢查」而變成 OOB。
- pass 本身無辜；bug 在它所信任的上游（typer / side-effect 建模）。找這類 bug 盯 typer 規則，不盯這個 pass。
- **CheckBounds hardening**（約 2019+）在底層再加一道夾制/trap，使純 typer bug 後 hardening 時代多半只能 crash、不再直接給任意 OOB——評估天花板必看目標版本。

## 自我檢核

- [ ] 能完整說出「typer range → bounds-check elimination → OOB」這條鏈，並指出每一環誰負責、誰出錯。
- [ ] 能各舉一個合法消除和一個不合法消除，說明差別只在 range 真假。
- [ ] 不看筆記，能解釋 CheckBounds hardening 做什麼、為什麼它讓很多 typer bug 從「任意 OOB」降級到「只能 crash」。
- [ ] 能說出三種讓消除變不安全的縫，各對應前面哪一章。

## 延伸閱讀

### 技術文章 / writeup

- **[Exploiting the Math.expm1 typing bug in V8](https://abiondo.me/2019/01/02/exploiting-math-expm1-v8/)** — Andrea Biondo
  - **這篇說什麼**：typer range bug → 刪 CheckBounds → OOB array → 任意讀寫的全鏈。
  - **讀哪裡**：CheckBounds 消除與 OOB 構造那段，正是本章鏈的真實落地。
  - **為什麼值得讀**：這條鏈最完整的公開範例，Ch 19 直接前導。
  - **前提**：本章 + Ch 16。

- **[Circumventing Chrome's hardening of typer bugs](https://doar-e.github.io/blog/2019/05/09/circumventing-chromes-hardening-of-typer-bugs/)** — Jeremy Fetiveau
  - **這篇說什麼**：CheckBounds hardening 的機制，以及「攻擊 length 而非 index」等繞過思路。
  - **讀哪裡**：hardening 描述與繞過那兩段。
  - **為什麼值得讀**：本章 hardening 段的權威出處，理解後 hardening 時代 typer bug 的天花板。
  - **前提**：本章 + Ch 16。

### 官方 / 原始碼

- **[`src/compiler/` 的 simplified-lowering 與 CheckBounds 處理](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/src/compiler/)**
  - **讀哪裡**：CheckBounds 的 lowering 與 hardening flag。
  - **學到什麼**：消除與硬保護在實作裡怎麼共存——hardening 的第一手。
  - **前提**：會讀 C++；本章 + Ch 16。

機制講齊了（管線、typer、投機/deopt、bounds-check 消除）。接下來三章進入真刀真槍：用真實 bug 把這些機制串成可觸發的 OOB 與原語。第一刀是最經典的 **typer bug**。

→ [Ch 19 實戰 JIT bug：typer 範圍錯誤變 OOB](./19-jit-bug-typer.md)

# Ch 16 — typer 與 range types：TurboFan 怎麼推斷範圍

> **目標**：鑽進 TurboFan 最關鍵的階段——**typer**：它怎麼為每個 IR 節點推斷型別，尤其是數值的 **range type（數值範圍，如「這個值 ∈ [0, 99]」）**。理解 range 怎麼透過運算傳播、typer 的推斷為什麼必須是「保守的過近似」、以及**一個推斷過窄/過寬的 bug 怎麼讓下游消除本該存在的檢查**——這是 V8 JIT bug 最核心的機制。

> **環境**：V8 13.x、x86-64。概念適用 sea-of-nodes 與 Turboshaft（typer 的角色不變）；經典 typer bug 文獻多為 sea-of-nodes 時代。

## 為什麼需要這個？

Ch 15 說 TurboFan 靠「假設」省檢查。其中最肥沃的一類假設是**數值範圍**。考慮 `a[i]`：如果 TurboFan 能證明「`i` 一定 ∈ [0, a.length)」，它就能**安全地刪掉 bounds check**——這是合法且重要的優化（Ch 18）。問題是：TurboFan 怎麼「證明」 `i` 的範圍？答案就是 typer 推斷出的 **range type**。

於是因果鏈變成：**typer 說 `i ∈ [0, 99]` → bounds-check elimination 相信它、刪掉檢查 → 若實際上 `i` 能到 100，就 OOB。** 整條鏈的信任根是 typer 的範圍推斷。如果 typer 的某條推斷規則有 bug——把範圍算窄了（漏掉某些可能值）——那麼「被證明安全」其實不安全，下游刪掉的檢查就製造了 OOB。這就是傳說中的 **typer bug**，V8 史上最經典、最高價值的 bug 類別（Math.expm1、Array.prototype.indexOf、各種算術 typer 的範圍錯誤）。這章把「範圍怎麼推、哪裡會推錯」講透，Ch 18、Ch 19 接著講「推錯之後怎麼變 OOB」。

## 先建立直覺

把 typer 想成一個**謹慎的會計**，他要為每個數字標一個「保證落在裡面」的區間。他的鐵律是：**標的區間必須涵蓋所有實際可能的值**（可以標得比實際寬，叫過近似；但**絕不能標得比實際窄**——漏掉一個可能值就是災難）。

```
   實際可能的值：{2, 5, 7, 99}
   ✔ 合法推斷（過近似）：[0, 100]   涵蓋全部，安全（可能少優化，但不出錯）
   ✔ 更緊的合法推斷：   [2, 99]    也涵蓋全部
   ✘ 有 bug 的推斷：    [2, 50]    漏掉了 99！下游若據此刪檢查 → 99 變 OOB
```

一句話直覺：**typer 的範圍只能「寬了沒事、窄了出事」。typer bug 幾乎都是某條規則在某個邊界把範圍算窄了，於是一個實際會出現的值被「證明不會出現」，下游據此刪掉的檢查就漏了。**

> 這和本 repo `advanced_optimization` 課教的「抽象解釋 / 區間分析」是同一回事：range type 就是一種抽象域，typer 就是在這個抽象域上做傳播。差別是——寫編譯器時 range 算窄只是「可能誤判出錯、崩潰」，在 V8 裡算窄是**可被利用的記憶體安全漏洞**。

## range type 怎麼傳播

typer 為數值節點標 range，並讓 range 隨運算**傳播**。幾個例子（概念）：

```
  若 x ∈ [0, 10], y ∈ [0, 5]
    x + y  ∈ [0, 15]         （下界相加、上界相加）
    x - y  ∈ [-5, 10]        （上界減下界、下界減上界）
    x * y  ∈ [0, 50]         （要考慮符號組合，較複雜）
  若 x ∈ [0, 99]
    x & 0xff（位元遮罩） ∈ [0, 99]（遮罩後不會更大，但也要正確處理）
    Math.min(x, 50) ∈ [0, 50]
    a.length（已知 a 是某長度）→ 某具體或符號範圍
```

這些傳播規則寫在 typer 裡，每個 JS 運算（算術、位元、`Math.*`、陣列操作）都有一條。**規則多、邊界情況多，就是 bug 多的原因**：浮點的 `-0`/`NaN`/`Infinity`、整數的溢位、`Math` 函式在特殊輸入的行為、型別轉換的邊界——每一處都要正確反映到 range 上，漏一個就可能算窄。

### 經典 bug 形狀：某運算的 range 規則漏了邊界

歷史上多個 typer bug 長這樣：某個 `Math.*` 或算術運算的 typer 規則，在某些輸入下真實輸出會超出規則算出的 range。例如（示意，非精確重現）一個函式在 `-0`、`NaN` 或極大值時的真實回傳，沒被它的 range 規則涵蓋，於是 typer 給出一個**不包含真實值**的 range。下游一旦用這個過窄 range 去消 bounds check 或算陣列 index，真實值一出現就 OOB。

```
  typer 說：Foo(x) ∈ [0, 1]      （規則這樣寫）
  實際上： Foo(某特殊 x) = 2     （規則漏了這個邊界）
  下游：   用 Foo(x) 當 index，因「∈[0,1]」刪了 bounds check
  觸發：   餵那個特殊 x → index=2 → 刪了檢查 → OOB
```

## 底層機制：為什麼「過窄」比「推不出」更危險

typer 面對三種結果：

```
  推得出且正確（含過近似）：安全。下游可放心優化。
  推不出（給最寬的 Any/Number）：安全但保守。下游不敢優化，留著檢查。
  推得出但過窄（bug）：危險。下游「放心」優化，但基礎是錯的 → OOB。
```

關鍵洞見：**typer 的安全性是下游所有「依範圍優化」的前提**。typer 不是「可選的加速」，它是「正確性契約」——它向下游保證「這個值真的在這個範圍內」。契約一旦被違反（範圍算窄），下游不是「少優化」，而是**基於謊言做了不安全的刪除**。這就是為什麼 typer bug 威力特別大、特別穩：它直接把一個「本該安全的優化」變成「穩定的記憶體越界」，而且因為是編出的機器碼，又快又可靠。

### typer bug 與 deopt 的關係

你可能會問：TurboFan 不是有 deopt 逃生門嗎？為什麼不觸發？因為 **deopt 保護的是「型別/Map 變了」這類假設，不是「typer 的 range 規則算對了沒」**。typer 推範圍是編譯期的「證明」，它一旦證明「i ∈ [0,99] 所以不越界」，就直接刪掉 bounds check，**不留 deopt**——因為它「確信」不需要。所以 typer bug 沒有逃生門：範圍算錯 = 檢查真的沒了 = 直接 OOB。這和「假設 Map 不變但留 deopt」的 bug（Ch 17）性質不同，typer bug 通常更乾脆致命。

## 具體範例：觀察 typer 的範圍

在 d8 用 Turbolizer（`--trace-turbo`）可以看到每個節點標注的 type/range（**未實測，示意**）。概念上的觀察目標：

```js
// range.js  —  warm-up 後看 TurboFan 給某個值標什麼 range
function f(x) {
  x = x & 0xf;            // typer 應推斷 x ∈ [0, 15]
  let a = [1.1, 2.2, ...];// 長度 16 的 double 陣列
  return a[x];            // 因 x∈[0,15] 且 len=16，bounds check 應被合法消除
}
// warm-up f，用 --trace-turbo 看 x 的 range 標注與 a[x] 的 CheckBounds 是否被刪
```

這個例子裡 typer 推對了（`x&0xf ∈ [0,15]`），刪檢查是**合法**的——展示 typer 的正常工作。typer bug 的 PoC 則是找一個「typer 把 range 標錯」的運算替換掉 `x & 0xf`，讓刪檢查變成不安全。具體的真實 bug 構造在 Ch 19，這裡先看懂「range → 刪檢查」的正常形狀，才看得出 bug 版哪裡不對。

> 動手方向：在你的 d8 上，對上面的 `f` warm-up 後用 Turbolizer 找到 `a[x]` 對應的節點，確認 `x` 的 type 標注是 `Range(0, 15)` 之類，並觀察 bounds-check 節點在哪個 pass 後消失。親眼看過一次「合法消除」，Ch 19 的「不合法消除」才有對照。

## 對比與取捨

| typer 推斷結果 | 下游行為 | 速度 | 安全 |
|---|---|---|---|
| 正確且緊 | 大膽優化、刪檢查 | 最快 | 安全（前提：推對） |
| 正確但寬（過近似） | 保守，留部分檢查 | 中 | 安全 |
| 推不出（Any） | 不優化、全留檢查 | 慢 | 安全 |
| **過窄（bug）** | 大膽優化、刪檢查 | 快 | **OOB** |

本質取捨：typer 越能推出「緊而正確」的範圍，優化越激進、越快；但這把「正確性」全押在 typer 的每一條規則上。規則一多一細，過窄 bug 的風險就上升——速度與「正確性契約的脆弱性」直接交換。

## 踩雷集錦

1. **以為 typer 只是加速、錯了頂多慢**：錯。typer 是下游優化的**正確性契約**。範圍算窄不是少優化，是「基於謊言刪掉安全檢查」→ OOB。
2. **以為 deopt 會接住 typer bug**：不會。typer 的範圍證明是編譯期的，刪檢查後**不留 deopt**。typer bug 沒有逃生門，這是它特別致命的原因。
3. **把「過寬」當 bug**：過寬（過近似）是**安全**的——頂多少優化。只有**過窄**（漏掉真實可能值）才是漏洞。分清方向。
4. **忽略浮點邊界**：`-0`、`NaN`、`Infinity`、`±2⁵³` 這些是 typer 規則最常算錯的地方。看一個運算的 typer 規則，先問「它在這些邊界輸入下，真實輸出有沒有被 range 涵蓋」。
5. **以為範圍是整數專屬**：typer 也推浮點、型別（是不是 SMI、是不是某 Map）、以及這些的組合。OOB 常來自整數 range，但型別推斷錯（Ch 14 的 elements-kind）也是 typer 家族。

## 進階：再往深一層

- **`src/compiler/typer.cc` 與 `operation-typer.cc`**：每個運算的 range 傳播規則在這裡。要親眼看「某 `Math` 函式的 typer 規則怎麼寫、邊界對不對」就讀這兩個檔。歷史 typer bug 的 patch 多半就是改這裡的某條規則。
- **Type 的格（lattice）結構**：V8 的 Type 不只 range，是一個包含 None/各種 primitive/Range/Union/Any 的格。typer 在這個格上做 meet/join。理解格結構才懂「推不出就給 Any」是怎麼回事。
- **CheckBounds 的 `AbortOnOutOfBounds` 與 hardening**：V8 後來對 typer bug 加了緩解——即使 typer 說安全，某些 CheckBounds 仍保留「若真越界則不讀寫/trap」的 hardening（Ch 38）。理解 hardening 才知道新版為何某些 typer bug 只能 crash 不能利用。
- **typer 與 loop induction**：迴圈變數的 range 推斷（induction variable analysis）特別容易出錯——迴圈跑幾次、邊界條件、溢位，都影響 range。很多 OOB 出在迴圈 index 的 range 推斷。

## 本章重點整理

- typer 為每個數值節點推斷 **range type**，鐵律是「只能過近似（寬了沒事），絕不能算窄（漏掉真實可能值）」。
- range 隨運算傳播，每個 JS 運算一條規則；規則多、邊界多，**過窄 bug** 就是在某個邊界漏掉真實輸出。
- typer 是下游優化的**正確性契約**：它說「安全」，下游就刪 bounds check **且不留 deopt**。所以 typer bug 沒有逃生門、特別致命。
- 因果鏈：typer 範圍算窄 → bounds-check elimination 刪掉本該有的檢查 → 真實值出現 → OOB（Ch 18、Ch 19 展開）。

## 自我檢核

- [ ] 能解釋為什麼 typer 的 range「寬了沒事、窄了出事」，並各舉一個安全/危險的推斷。
- [ ] 不看筆記，能說出「typer bug 為什麼不會被 deopt 接住」。
- [ ] 能描述 range 怎麼透過一個算術/位元運算傳播，以及哪些邊界輸入最容易算錯。
- [ ] 能把「typer 範圍 → 刪 bounds check → OOB」這條鏈完整說出來，並指出信任根在哪。

## 延伸閱讀

### 技術文章 / writeup

- **[Exploiting the Math.expm1 typing bug in V8](https://abiondo.me/2019/01/02/exploiting-math-expm1-v8/)** — Andrea Biondo
  - **這篇說什麼**：一個真實 typer range bug（`Math.expm1` 的回傳 range 漏了 `-0`）怎麼一路變成 OOB 與任意讀寫。
  - **讀哪裡**：typer 推斷錯誤與「刪 CheckBounds」那段——正是本章因果鏈的真實案例。
  - **為什麼值得讀**：typer bug 的教科書級範例，Ch 19 的直接前導。
  - **前提**：本章 + Ch 15。

- **[Circumventing Chrome's hardening of typer bugs](https://doar-e.github.io/blog/2019/05/09/circumventing-chromes-hardening-of-typer-bugs/)** — Jeremy Fetiveau（doar-e）
  - **這篇說什麼**：typer bug 的緩解（CheckBounds hardening）以及怎麼繞過，解釋 typer bug 的後 2019 時代。
  - **讀哪裡**：hardening 機制與繞法那段。
  - **為什麼值得讀**：補上本章進階段的 hardening，理解新版 typer bug 的天花板。
  - **前提**：本章 + Ch 18。

### 官方 / 原始碼

- **[`src/compiler/typer.cc` 與 `operation-typer.cc`](https://chromium.googlesource.com/v8/v8.git/+/refs/heads/main/src/compiler/typer.cc)**
  - **讀哪裡**：某個 `Math` 函式或算術運算的 typer 規則，對照它的真實語意看 range 對不對。
  - **學到什麼**：range 傳播規則長什麼樣、歷史 patch 改了哪裡——找 typer bug 的第一手。
  - **前提**：會讀 C++；本章 + Ch 15。

typer 推出範圍、也推斷「這個物件是某 Map」這類型別假設。但型別假設和 range 不同——它**留了逃生門**。下一章先把這套「假設 → 保護節點 → deopt 回退」的投機機制講清楚，才看得懂為什麼有些 bug 被 deopt 接住、有些（如 typer bug）沒有。

→ [Ch 17 投機最佳化與 deopt：假設、保護與回退](./17-speculative-opt-deopt.md)

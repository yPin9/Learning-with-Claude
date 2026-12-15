# Ch 24 — SMT 與符號執行：Z3、CrossHair

> **目標**：知道 SAT/SMT solver 回答的是什麼問題（sat、unsat、unknown 各代表什麼），能用 Z3 的 Python API 把一段整數邏輯寫成公式、證明或反駁它；理解符號執行怎麼把「找反例」變成一連串 solver 查詢，以及 CrossHair 在 Python 上怎麼實作這件事；親手看到路徑爆炸、逾時與工具誤報，並說得出 CrossHair 在 `tabsplit` 上抓到哪幾個 bug、漏掉哪幾個、為什麼。

> **環境**：z3-solver 5.5.0（Python API 與同版 `z3` CLI）、crosshair-tool 0.0.117、icontract 2.7.3、deal 4.24.6、Python 3.13.16，macOS 26.6（arm64）。輸出來自 2026-12-10 兩次執行的 [`lab/ch24/run.sh`](./lab/ch24/run.sh)：兩次的反例與結論相同，計時取第一次；`icreq` 的 `settle` 與第 5b 段取第二次（第一次時還沒加 `--report_all`、`-v`）。第二次完整執行花了 18 分鐘牆上時間（機器上同時跑著其他章節的實驗）；`QUICK=1` 只跑 Z3 與快速的 CrossHair 段落，約 1 分鐘。Z3 的輸出在同版本下固定；CrossHair 的耗時每次不同，反例在我們的兩次執行中相同但不保證，見「非決定性」一節。

## 為什麼需要這個？

[Ch 21](./21-contracts-runtime-assertions.md) 結尾留了一個缺口：契約是 oracle，不是輸入產生器。原本 10 個範例測試在契約全開時一個都沒觸發；換上 Hypothesis 之後才抓到 B1、B2、B5 等，但那是**抽樣**，抽到了算運氣好，沒抽到什麼都不能說。

有沒有辦法不靠運氣，讓機器**推理**出壞輸入？1976 年 James King 在 IBM 寫的〈Symbolic Execution and Program Testing〉把這個想法講得很清楚：不要餵程式具體的數字，餵它「代表任意值的符號」，讓它照常執行；遇到 `if`，就把「走這條路需要什麼條件」記下來。當時卡住的是最後一步：判斷這些條件有沒有解，需要定理證明器，King 在論文裡直說這件事「even for modest programming languages, is mechanically impossible」（在一般情況下）。

三十年後，SAT solver 與 SMT solver 的進步讓這一步在大量實務問題上變得可行。Z3 在 2007 年對外發佈，2008 年的 TACAS 論文列出的使用者已經包括 Spec#/Boogie（程式驗證）與 Pex（自動產生單元測試）。今天的 Dafny、Verus、Kani 的部分後端、KLEE、angr，底下都是同一類 solver。

對 agent 流程來說，這一章的工具有兩個吸引力。第一，**反例是可行動的**：「`allocate(-1 USD, [1,1,1])` 違反規格 2」可以直接貼回給 agent，比「測試失敗」具體得多。第二，**它可以說「這個範圍裡沒有反例」**：PBT 只能說「沒抽到」，solver 回 `unsat` 時，是在它被告知的範圍內**證明**沒有。

但這兩句話都有但書：solver 證的是**你交給它的那條公式**，不一定是你的程式；而符號執行常常在說出任何話之前就把時間用完了。本章每一節都在處理這兩個但書。

## 先建立直覺

用一個三行的函式當例子。符號執行不給 `x` 具體值，給它一個符號 `α`，一路記錄「路徑條件」（path condition，簡稱 pc）：

```
def f(x):                       執行樹（execution tree）
    if x > 10:                         pc = true
        y = x - 10                     /          \
    else:                        α > 10            ¬(α > 10)
        y = 10 - x               y = α-10          y = 10-α
    assert y != 3                 /    \            /     \
                          α-10 ≠ 3   α-10 = 3   10-α ≠ 3   10-α = 3
                            OK       ← 違反        OK      ← 違反
                                   solver: α=13          solver: α=7
```

每一片葉子是一條路徑；每條路徑結尾問 solver 一個問題：「pc ∧ ¬（要檢查的性質）有沒有解？」

- **sat**（可滿足）：有解，solver 給出一組具體值（model），那就是反例：`x = 13`。
- **unsat**（不可滿足）：這條路徑上不可能違反。所有葉子都 unsat，就是在這個函式上證明了性質。
- **unknown**：solver 在時間或資源上限內答不出來。這不是第三種真值，是「沒答案」。

所以「證明」在 solver 世界裡的寫法永遠是：**把性質否定，問有沒有解；unsat 就是證明**。這個翻轉本章會用到很多次。

> 如果你對執行樹、路徑條件怎麼轉成 SMT 公式、KLEE 怎麼在 C 程式上做這件事有興趣，[security/symex_taint](../../security/symex_taint/README.md) 整門課在講這個：[02 核心迴圈](../../security/symex_taint/02-core-loop.md)、[03 路徑爆炸](../../security/symex_taint/03-path-explosion.md)、[05 路徑約束到 SMT](../../security/symex_taint/05-path-constraint-to-smt.md)、[11–13 KLEE](../../security/symex_taint/11-klee-architecture.md)。那邊的目標是找記憶體錯誤與漏洞；這裡不重講機制細節，而是把同一套工具拿來驗**業務規格**（公平、守恆），並看它在 agent 產出的 Python 上實際能做到哪裡。

## King 1976：原文怎麼說

論文的 ACM 版本對 curl 回 403，我們讀的是 yurichev.com 的鏡像 PDF（10 頁，含 ACM 1976 年的轉載許可聲明），用 macOS 內建的 PDFKit 抽出文字逐句核對。和本章直接相關的五段：

- **理想化的前提**（Section 2）：論文先說明它描述的是「ideal」的符號執行，理由有三：只處理任意大小的整數（「Machine register overflows are not considered」）；多數程式的執行樹是無限的；`IF` 需要定理證明。這三條到今天都還是符號執行工具的限制來源，只是第三條被 SMT solver 大幅縮小了。
- **forking 與 nonforking**：遇到 `IF` 時用目前的 pc 檢查 `pc ⊃ q` 與 `pc ⊃ ¬q`。其中一個成立，只有一條路可走，叫 nonforking；兩個都不成立，執行分岔成兩條，叫 forking，分別做 `pc ← pc ∧ q` 與 `pc ← pc ∧ ¬q`。論文特別指出同一個 `IF` 第一次執行可能分岔、下一次不分岔，因為 pc 已經不同。
- **可交換性**（Section 5，Commutativity）：先代入具體輸入再執行，和先符號執行再代入，結果相同。這是「符號執行找到的反例一定能在真的程式上重現」的理論依據；後面會看到，實作上這個性質不一定成立。
- **路徑上限**：論文的系統 EFFIGY 有 `TEST(200)` 指令，「The 200 is used to limit the exhaustive search of the symbolic execution tree to those paths traversing less than 200 statement executions」。今天 CrossHair 的 `--per_path_timeout`、Kani 的 `unwind` 都是同一個想法。
- **和證明的關係**（Section 8）：執行樹有限時，窮舉符號執行就**是**正確性證明；「For programs with infinite execution trees, the symbolic testing cannot be exhaustive and no absolute proof of correctness can be established」，要靠歸納（Floyd 的迴圈不變式）跨過無限的部分。這句話是 [Ch 26](./26-dafny-vericoding.md) Dafny 要你寫 `invariant` 的理由。

## SAT、SMT 與 Z3 的內部

**SAT**（Boolean satisfiability）問的是：一條只有布林變數、`and`/`or`/`not` 的公式，有沒有一組真假值讓它為真。這是第一個被證明為 NP-complete 的問題，但現代 SAT solver 在工業級的大公式上表現很好，靠的是衝突驅動的子句學習（CDCL）這一類技巧。

**SMT**（Satisfiability Modulo Theories）在 SAT 之上加「理論」：整數、實數、位元向量、陣列、未解釋函數。de Moura 與 Bjørner 2008 年的 Z3 論文（4 頁，Springer 的 PDF 被 JavaScript 驗證擋住，我們讀的是 Internet Archive 2026-04-20 的副本）開頭的定義是：「Satisfiability modulo theories (SMT) generalizes boolean satisfiability (SAT) by adding equality reasoning, arithmetic, fixed-size bit-vectors, arrays, quantifiers, and other useful first-order theories」。

論文第 3 節的架構圖，簡化後是：

```
  SMT-LIB / Simplify / 原生文字格式、C / .NET / OCaml API
                         │
                    Simplifier          ← 不完備但快：p∧true→p、x=4∧q(x)→x=4∧q(4)
                         │
                     Compiler           ← 轉成子句 + congruence-closure 節點
                         │
   SAT solver ◀──── 布林賦值 ────▶ Congruence closure core（E-graph）
   (two-watch literals、           │ 等式傳播
    衝突子句學習、                 ▼
    非時序回溯)               Theory solvers：線性算術、位元向量、陣列、tuple
                                   │
                         E-matching engine（量詞實例化）
```

運作方式是 SAT solver 負責「哪些原子為真」的布林骨架，theory solver 檢查這組選擇在整數、陣列等理論裡是否一致；不一致就產生衝突子句回饋給 SAT solver。論文也寫明 Z3 能「produce models as part of the output」：sat 時給出的那組具體值，就是我們拿來當反例的東西。論文另外提到 Z3 的原型在 SMT-COMP'07 拿到 4 個第一名、7 個第二名（作者自述；SMT-COMP 是社群辦的比賽，不是廠商自辦）。

### 第一次用 Z3

> **語法速讀（Python，z3）**：`from z3 import ...` 匯入 Z3 的 Python API。`Ints("x y")` 宣告兩個整數符號（不是 Python 的 `int`，是公式裡的變數）。`Solver()` 建一個求解器，`s.add(條件, ...)` 加入要同時成立的限制，`s.check()` 回傳 `sat`、`unsat` 或 `unknown`，`s.model()` 在 sat 時取出一組解。`And`、`Not`、`Implies`、`If(c, a, b)`、`Sum([...])` 是建構公式的函式；`==`、`<`、`+`、`*` 被 Z3 多載成「產生公式」而不是當場計算。兩個 Z3 整數做 `/` 是 SMT-LIB 的整數除法 `div`，`%` 是 `mod`。`IntVal(-7)` 是整數常數，`simplify(e)` 把常數式算出來。

```python
x, y = Ints("x y")
s = Solver()
s.add(x + y == 10, x > y, y > 0)
print(s.check(), s.model())
s.add(x < 5)
print(s.check())

a, d = Int("a"), Int("d")
claim = And(a == d * (a / d) + a % d, 0 <= a % d, a % d < d)
s = Solver()
s.add(d > 0, Not(claim))  # 找反例；unsat 代表反例不存在 = 定理成立
print(s.check())
```

```
-- 1. 找一組解：x + y == 10, x > y, y > 0
sat [y = 1, x = 9]
-- 2. 再加 x < 5：沒有任何整數解
unsat
-- 3. 證明：對所有整數 a 與正整數 d，a == d*(a div d) + (a mod d) 且 0 <= mod < d
unsat
-- 4. 同一個式子拿掉 d > 0：
sat [a = -1, d = 0, mod0 = [else -> -2], div0 = [else -> 0]]
-- 5. SMT-LIB 的 div 和 Python 的 // 在除數為負時不同
   -7 div  2: z3=-4  python=-4
   -7 div -2: z3=4  python=3
    7 div -2: z3=-3  python=-4
```

（完整檔案 `lab/ch24/z3_basics.py` 多印了段落標題與第 4、5 段。）第 3 段是一個對**所有整數**成立的定理，整支腳本不到一秒跑完。第 4、5 段是兩個會咬人的語意差異：

- **除以零不是錯誤**。SMT-LIB 的 Ints 理論把 `div`、`mod` 定義成全函數，除數為 0 時的值「未指定」，solver 可以自己挑。Z3 用兩個輔助函數 `div0`、`mod0` 表示它挑的值，所以拿掉 `d > 0` 之後，它找到 `d = 0` 時讓等式不成立的一組解。Python 在這裡會丟 `ZeroDivisionError`。
- **負除數時 div 不等於 `//`**。SMT-LIB 用 Boute 的歐幾里得定義：餘數永遠 ≥ 0，除數為正時 `div` 是 floor（和 Python 的 `//` 相同），除數為負時是 ceiling（和 Python 不同）。把 Python 程式翻成 Z3 時，`//` 只有在你確定除數為正時才能直接寫成 `/`。

## 用 Z3 證明與反駁 allocate

`tabsplit.allocate` 的核心是整數運算：每人先拿 `total * w // wsum`，零頭 `remainder` 全部加給第一個人（B1）。我們把它**手翻**成 Z3 公式，人數固定為 3，`total` 與三個權重都是符號：

```python
def allocate_model(total, ws, fixed: bool):
    """回傳 N 個 Z3 整數式。Int / Int 是 SMT-LIB 的 div；除數 > 0 時和 Python // 相同。"""
    wsum = Sum(ws)
    shares = [total * w / wsum for w in ws]
    remainder = total - Sum(shares)
    if not fixed:  # tabsplit 原版（B1）：零頭全給第一個人
        return [shares[0] + remainder] + shares[1:]
    out, rem = [], remainder  # 修正版（同 Ch 23 的 fixed.py）：零頭逐一 +1 給權重 > 0 的人
    for s_i, w in zip(shares, ws):
        give = And(rem > 0, w > 0)
        out.append(If(give, s_i + 1, s_i))
        rem = If(give, rem - 1, rem)
    return out
```

修正版的 `for` 迴圈在 Python 裡跑三次，每次產生一個 `If` 運算式；Z3 看到的是一條沒有迴圈的公式。規格 2「同權重最多差 1」寫成對每一對 `(i, j)` 的 `Implies(ws[i] == ws[j], shares[i] - shares[j] <= 1)`。每條規格都用「否定後找解」的方式問（完整程式見 `lab/ch24/z3_allocate.py`）：

```
tabsplit 原版 規格 1 總和守恆        unsat  證明成立（N=3、任意整數）
tabsplit 原版 規格 2 同權重差 <= 1   sat  反例 {'total': -4, 'w0': 2, 'w1': 2, 'w2': 2}
修正版        規格 1 總和守恆        unsat  證明成立（N=3、任意整數）
修正版        規格 2 同權重差 <= 1   unsat  證明成立（N=3、任意整數）
-- 用 Optimize 找「|total| 最小、權重總和最小」的 B1 反例
sat {'total': -1, 'w0': 1, 'w1': 1, 'w2': 1}
-- 把 Z3 的反例丟回真的 tabsplit.allocate
allocate(-1, [1, 1, 1]) -> [1, -1, -1]；模型算出 [1, -1, -1]；一致=True
```

- **原版的總和守恆是 unsat，但這個證明幾乎是同義反覆**。模型裡 `remainder` 定義成 `total - Sum(shares)`，加回去當然等於 `total`。證明成立是真的，資訊量很低，和 [Ch 21](./21-contracts-runtime-assertions.md) 說的「只寫總和守恆就放過了 B1」是同一件事。
- **公平性是 sat，反例帶具體值**。Z3 第一個找到的是 −4 元分三個權重 2 的人；`Optimize` 加上「|total| 最小，其次權重總和最小」兩個目標後，得到 `total = -1, [1, 1, 1]`。這和 Ch 21 Hypothesis 縮小後的反例一模一樣，但來源不同：Hypothesis 是從大的隨機輸入往下縮，Z3 是直接解出最小值。
- **修正版的公平性是 unsat**，而且 `total` 和權重都沒有上下界。這是「剛好 3 個人、任意整數金額、任意非負權重」下的證明；[Ch 23](./23-formal-methods-spectrum.md) 用 CrossHair 證的是「1–3 人、權重 0–3、金額無界」，兩者範圍不同，不能說誰大。
- **最後一行是必要的一步**。Z3 證的是我們的翻譯，不是 Python 原始碼。把反例丟回真的 `tabsplit.allocate` 得到 `[1, -1, -1]`，和模型算的一致，才算確認翻譯在這一點上沒走樣。

這份 unsat 有三個不能省略的條件：**模型是手翻的**（翻錯了就證錯東西）、**人數固定為 3**（4 人時要重新問一次，見「路徑爆炸」一節的擴大實驗）、**`/` 等於 `//` 只因為 `wsum > 0` 在前提裡**。

### 同一個問題的 SMT-LIB 寫法

Z3 的 Python API 最後都會變成 SMT-LIB 2 這種標準文字格式，其他 solver（cvc5、Yices 等）也讀它。把「三人同權重、原版零頭給第一人」寫成檔案：

> **語法速讀（SMT-LIB）**：整份是 S 運算式，運算子寫在括號裡第一個：`(+ a b)`、`(> x 1)`、`(div a b)`。`;` 之後是註解。`(set-logic QF_NIA)` 宣告邏輯片段：QF 是 quantifier-free，NIA 是非線性整數算術（兩個變數相乘就是非線性）。`(declare-const x Int)` 宣告一個整數符號，`(define-fun name () Int expr)` 定義一個沒有參數的縮寫。`(assert e)` 加入限制，`(check-sat)` 求解，`(get-value (x y))` 在 sat 時印出指定變數的值。

```smt2
(set-logic QF_NIA)                      ; 無量詞、非線性整數算術（total * w 是兩個變數相乘）
(declare-const total Int)
(declare-const w Int)                   ; 三人同權重，所以只要一個 w
(assert (> w 0))
(define-fun s () Int (div (* total w) (* 3 w)))      ; 每人先拿 floor(total*w / wsum)
(define-fun r () Int (- total (* 3 s)))              ; 零頭
(define-fun first () Int (+ s r))                    ; B1：零頭全給第一人
(assert (> (- first s) 1))              ; 否定規格 2：第一人和第二人差超過 1
(check-sat)
(get-value (total w first s))
```

> **語法速讀（shell）**：`$` 開頭的行是指令，其餘是輸出。`"$AV_TC/venv/bin/z3"` 是把環境變數 `AV_TC`（`env.sh` 設定的 `.toolchain` 路徑）展開後的執行檔路徑，雙引號防止路徑裡有空白時被拆開。

```
$ "$AV_TC/venv/bin/z3" allocate_b1.smt2
sat
((total 2)
 (w 1)
 (first 2)
 (s 0))
```

2 元分三個人：每人先拿 0，零頭 2 全給第一人，差 2。注意指令用的是 venv 裡那支 z3（5.5.0）：在本課的 `PATH` 上，排在前面的 `z3` 是 Verus 附帶的 4.16.0。兩版對這個檔案答案相同，但版本不同時效能與 `unknown` 的出現機率都可能不同，跑驗證前用 `z3 --version` 確認是哪一支。

## 底層機制：CrossHair 怎麼把 Python 變成 Z3 問題

直接寫 Z3 公式有一個根本的弱點：模型和程式之間的對應靠人。CrossHair 走另一條路：**直接執行你的 Python**，只是把參數換掉。它的文件（〈How Does It Work?〉）寫得很直白：「CrossHair doesn't do any kind of AST or bytecode analysis.」它不分析原始碼或位元碼，而是真的呼叫你的函式。

```
crosshair check tabsplit.allocate
   │
   ├─ 讀契約（PEP 316 docstring / icontract / deal）→ 前置條件、後置條件
   │
   └─ 重複很多次（每次一條路徑）：
        1. 依型別註記造參數：int → SymbolicInt（內含 Z3 運算式）、list → SymbolicList、str → 符號字串……
        2. 呼叫真正的函式；對符號值做 +、*、比較，產生新的符號值（Z3 運算式變長）
        3. 程式需要真假值時（if、while、bool()）→ 問 Z3：這個條件在目前 pc 下是被迫的嗎？
             被迫 → 照走（King 的 nonforking）
             兩邊都可能 → 用亂數選一邊，把選擇加進 pc，並記住「這裡還有另一邊沒走」（forking）
        4. 走到底：後置條件為假或丟出未宣告的例外 → 向 Z3 要 model → 換成具體值 → 再跑一次確認
        5. 這條路徑標成 CONFIRMED / 找到反例 / 不確定，回到 1 換一條沒走過的
```

所以 CrossHair 是 King 的「一次走一條路徑」那一派（也叫動態符號執行）。選邊用的亂數產生器種子是寫死的（0.0.117 的 `statespace.py` 裡 `random.Random(1801243388510242075)`），所以路徑順序本身可重現，下面「非決定性」一節會看到這代表什麼。它能處理的程度取決於它對每個內建型別建模得多好：整數、串列、字典建得深；遇到它沒有符號模型的運算，就把符號值**具體化**（realize）成一個具體值，這條路徑從此只代表那個值（`-v` 的除錯輸出裡大量的 `Realized at ...` 就是這件事）。`Decimal` 這類型別它用自己的純 Python 重新實作（`crosshair/libimpl/decimallib.py`）來保持符號性，這一點後面會咬到我們。

CrossHair 0.0.117 的 `check` 有三個控制時間的參數（`crosshair check --help`）：

- `--per_condition_timeout`：每條契約最多花多少 **process CPU 秒**（不是牆上時間）。
- `--per_path_timeout`：每條路徑上限；沒指定時取前者的平方根。
- `--max_uninteresting_iterations`：連續幾條路徑沒有新進展就停；**沒給 `--per_condition_timeout` 時預設 5**。換句話說，什麼都不加的 `crosshair check` 是一個很淺的搜尋，適合編輯器裡的 `watch`，不適合當閘門。

結束時每條契約落在四種狀態之一，但**預設只印出反例**。加 `--report_all` 才看得到其他三種：`Confirmed over all paths.`（路徑窮舉完了，等於證明）、`Not confirmed.`（時間到、還有路徑沒走）、`Unable to meet precondition.`（找不到滿足前置條件的輸入）。結束碼只有 0（沒找到反例）、1（找到）、2（其他錯誤），**Confirmed 和 Not confirmed 的結束碼都是 0**。

### 呼叫別人的函式時：信任對方的契約

> **語法速讀（Python，icontract 與 PEP 316）**：`@icontract.ensure(lambda result: 條件)` 是 [Ch 21](./21-contracts-runtime-assertions.md) 的後置條件，`result` 代表回傳值；`@icontract.require(lambda 參數: 條件, "說明", error=ValueError)` 是前置條件，`error=` 指定違反時丟哪種例外。docstring 裡的 `post: 條件` 是 PEP 316 風格的後置條件，`post: True` 表示「沒有要求」，只是讓 CrossHair 把這個函式當成分析目標。

```python
@icontract.ensure(lambda result: result != 7)
def inner(x: int) -> int:
    return x  # x == 7 時違反自己的後置條件


def outer(x: int) -> int:
    """
    post: __return__ != 8
    """
    return inner(x) + 1  # python -O 關掉契約時，outer(7) 回傳 8
```

```
lab/ch24/nest.py:6: error: false when calling inner(7) (which returns 7)
lab/ch24/nest.py:13: info: Confirmed over all paths.
```

`inner(7)` 違反契約，CrossHair 在分析 `inner` 時抓到了；但分析 `outer` 時，`post: __return__ != 8` 被判為全路徑確認，而真的 `outer(7)` 在契約關掉時正好回傳 8。也就是說，分析 `outer` 時它把 `inner` 的後置條件（結果不是 7）當成**已知成立**。這是模組化（assume-guarantee）推理：每個函式只對自己的契約負責，呼叫端假設被呼叫端守約。原始碼 `crosshair/core.py` 裡跳過被呼叫函式本體的 short-circuit 路徑，註解寫著「the enforcement wrapper ensures postconditions for us」，靠的就是這個假設。實務後果：**想用 CrossHair 檢查某個函式的契約，要把它本身當目標**，不能寫一個包裝函式從外面呼叫它，然後期待內層契約被觸發。我們一開始就是這樣做的，包裝函式跑了兩分鐘 CPU，什麼都沒報（一次性實測，未收進 `run.sh`）。

## CrossHair 讀 Ch 21 的契約

`crosshair check --help` 寫著預設同時讀 PEP 316、deal、icontract 三種契約，所以 Ch 21 的 `lab/ch21/ic/`（icontract）與 `lab/ch21/dl/`（deal）兩份副本可以原封不動地當輸入。

### icontract 副本：被規格允許的 ValueError 擋在前面

> **語法速讀（shell，續）**：`PYTHONPATH=../ch21/ic crosshair check ...` 只對這一個指令設定 `PYTHONPATH`，讓 `tabsplit` 從 Ch 21 的副本載入。`tabsplit.allocate` 是「模組.函式」形式的目標；也可以給檔案路徑，加 `:行號` 指定那一行的函式。`[exit=... wall=... user ...]` 是 `run.sh` 自己印的：結束碼、牆上秒數、CPU 秒數。

```
$ PYTHONPATH=../ch21/ic crosshair check --per_condition_timeout 20 tabsplit.allocate
lab/ch21/ic/tabsplit/allocate.py:30: error: ValueError: weights must be non-negative and not all zero when calling allocate(Money(0, 'USD'), [])
[exit=1  wall=1s  user 0.49]
$ PYTHONPATH=../ch21/ic crosshair check --per_condition_timeout 20 tabsplit.settle
lab/ch21/ic/tabsplit/settle.py:37: error: ValueError: balances must sum to zero when calling settle({'': -1})
[exit=1  wall=1s  user 0.58]
$ PYTHONPATH=../ch21/ic crosshair check --per_condition_timeout 20 tabsplit.money.parse_amount
lab/ch21/ic/tabsplit/money.py:48: error: ValueError: not a number: '' when calling parse_amount('', 'USD')
[exit=1  wall=0s  user 0.39]
```

三個函式都在一秒內「找到反例」，而且三個都是**規格要求**的行為：空的權重、總和不為 0 的淨額、不是數字的字串，本來就該丟 `ValueError`。CrossHair 把任何沒有被宣告的例外當成反例；icontract 只有 `require`、`ensure`、`invariant`、`snapshot`，沒有「這個函式可以丟哪些例外」的寫法。Ch 21 刻意沒把 `raise ValueError` 改成 `@require`（踩雷 4），結果 CrossHair 不知道哪些輸入是合法的。更糟的是，它對每個函式只報第一個例外：B1 還在 `allocate` 裡，被這個「假反例」擋住了。

### deal 副本：`@deal.raises` 讓 CrossHair 知道哪些例外是合法的

deal 版的每個函式都有 `@deal.raises(ValueError)`。同一個指令換成 `dl/`：

```
$ PYTHONPATH=../ch21/dl crosshair check --per_condition_timeout 60 tabsplit.allocate
lab/ch21/dl/tabsplit/allocate.py:21: error: false when calling allocate(Money(-1, 'USD'), [0, 17870, 30057, 16084, 0, 12879]) (which returns [Money(minor=3, currency='USD'), Money(minor=-1, currency='USD'), ...
[exit=1  wall=129s  user 63.55]
$ PYTHONPATH=../ch21/dl crosshair check --per_condition_timeout 60 tabsplit.settle
lab/ch21/dl/tabsplit/settle.py:29: error: false when calling settle({'': -1, '\x02\x01': -2, '\x01': 2, '\x01\x02': 1}) (which returns [Transfer(src='\x02\x01', dst='\x01', minor=2), Transfer(src='', dst='\x01', minor=0), Transfer(src='', dst='\x01\x02', minor=1)])
[exit=1  wall=389s  user 154.45]
$ PYTHONPATH=../ch21/dl crosshair check --per_condition_timeout 30 tabsplit.money.parse_amount
lab/ch21/dl/tabsplit/money.py:46: error: PatternError: nothing to repeat at position 0 when calling parse_amount('_', 'KWD')
[exit=1  wall=1s  user 0.69]
$ PYTHONPATH=../ch21/dl crosshair check --report_all --per_condition_timeout 30 tabsplit.parse.parse_line
lab/ch21/dl/tabsplit/parse.py:21: info: Not confirmed.
[exit=0  wall=135s  user 59.16]
```

（第一行的 `...` 是我們截斷的，`run.sh` 本身把每行截在 330 字元。）`allocate` 的反例是 −1 元分給 6 個人，其中兩人權重 0：第一個權重 0 的人拿到 3，另一個拿 0，差 3。這是 B1 的另一張臉：零頭全給第一人，就算第一人權重是 0。`settle` 的反例是 4 個人，和 [Ch 14](./14-limits-of-example-tests.md) 窮舉得到的「至少要四人才會觸發 B5」一致。注意耗時：`settle` 花了 154 秒 CPU、389 秒牆上時間，比 Hypothesis 在 Ch 21 抓到同一個 bug 慢兩個數量級。`--report_all` 讓 `parse_line` 印出 `Not confirmed.`：時間用完、沒找到反例，也沒走完。這一行如果沒有 `--report_all`，螢幕上什麼都沒有，結束碼是 0。

CrossHair 的錯誤訊息只寫 `false` 和契約所在的第一行（deal 的契約是疊在一起的多個 decorator，行號指向最上面那個），看不出是哪一條。`lab/ch24/replay.py` 把每個 `when calling ...` 拿回**沒有 CrossHair 的 Python** 重跑一次，讓契約自己報名字：

```
$ python replay.py ../ch21/dl /tmp/av-scratch/ch24/out/dl_all.txt
allocate(Money(-1, 'USD'), [0, 17870, 30057, 16084, 0, 12879])         -> PostContractError: 規格 2：同權重最多差 1
parse_amount('_', 'KWD')                                               -> ValueError: not a number: '_'
settle({'': -1, '\x02\x01': -2, '\x01': 2, '\x01\x02': 1})             -> PostContractError: 規格 2：每筆轉帳 > 0
```

這張表一次回答了三件事：`allocate` 的反例違反的是規格 2（B1）；`settle` 的反例違反的是「每筆轉帳 > 0」（B5，四個人、名字是 CrossHair 生出來的控制字元，這不影響 bug）；`parse_amount` 的「反例」在一般 Python 下只是規格允許的 `ValueError`，**CrossHair 報錯了**，下一小節拆解。

### 一個工具自己的 bug：Decimal 與符號字串

`parse_amount` 報的是 `PatternError: nothing to repeat at position 0`，位置在 `d = Decimal(text)`。把它縮到最小：

```python
def to_dec(text: str) -> Decimal:
    """
    pre: text == "5"
    post: True
    """
    return Decimal(text)
```

```
$ crosshair check --per_condition_timeout 10 decimal_min.py
lab/ch24/decimal_min.py:11: error: PatternError: nothing to repeat at position 0 when calling to_dec('5')
[exit=1  wall=0s  user 0.52]
$ python -c '...'
一般 Python：Decimal("5") = Decimal('5')
```

前置條件把輸入釘死成 `"5"`，一般 Python 下 `Decimal("5")` 沒有任何問題，CrossHair 仍然回報例外。`--report_verbose` 的堆疊顯示例外來自 CrossHair 自己的 `crosshair/libimpl/relib.py`（它的符號正規表示式實作），不是來自 `decimal` 模組或我們的程式。2026-12-10 用 `gh search issues` 在 pschanely/CrossHair 搜 `PatternError`、`nothing to repeat` 沒有結果，相關的 Decimal 符號建模問題有 #448（已關閉）與 #613（未關閉），但不是這一個。所以只能說：在 crosshair-tool 0.0.117 + Python 3.13.16 這個組合下，**把符號字串交給 `Decimal()`，我們試過的每個案例（`'5'`、`'_'`、只含數字與小數點的字串）都得到這個假陽性**。

CrossHair 文件說，因為有些值是近似建模（例如 float 當成 SMT 的實數），它會用具體值重跑反例，「only reports the counterexample if it reproduces」；這個案例裡的例外發生在 CrossHair 的建模程式碼內部，重跑檢查沒有擋下它。所以 `replay.py` 這種「離開工具、用一般 Python 重跑」的步驟不是多餘的。

### 讓 icontract 副本也能用：`require(..., error=ValueError)`

回頭處理 icontract 副本。`lab/ch24/icreq/` 是 Ch 21 `ic/` 的複本，只多了三行：

```python
@icontract.require(lambda weights: 1 <= len(weights) <= MAX_PARTICIPANTS, "人數 1..50", error=ValueError)
@icontract.require(lambda weights: all(w >= 0 for w in weights) and sum(weights) > 0, "權重非負且不全為 0", error=ValueError)
...
@icontract.require(lambda balances: sum(balances.values()) == 0, "淨額總和為 0", error=ValueError)  # settle
```

這看起來違反 Ch 21 的踩雷 4（外部輸入驗證不要寫成前置條件），差別在兩處：`error=ValueError` 讓違反時丟的仍是 `ValueError`（icontract 的 `error` 參數接受例外類別），呼叫端的 `except ValueError` 照樣接得到；函式本體開頭的 `raise ValueError` **保留**，所以 `python -O` 關掉契約時，驗證還在。這三行的用途是告訴 solver「合法輸入長什麼樣」。代價是 CrossHair 不再探索不合法輸入的路徑，那條 `raise ValueError` 本身就沒有被分析到。

```
$ PYTHONPATH=icreq crosshair check --per_condition_timeout 60 tabsplit.allocate
lab/ch24/icreq/tabsplit/allocate.py:30: error: false when calling allocate(Money(-1, 'USD'), [0, 1599, 0, 12879, 1606]) (which returns [Money(minor=2, currency='USD'), Money(minor=-1, currency='USD'), Money(minor=0, currency='USD'), Money(minor=-1, currency='USD'), Money(minor=-1, currency='USD')])
[exit=1  wall=239s  user 182.76]
$ PYTHONPATH=icreq crosshair check --report_all --per_condition_timeout 60 tabsplit.settle
lab/ch24/icreq/tabsplit/settle.py:30: info: Not confirmed.
lab/ch24/icreq/tabsplit/settle.py:31: info: Not confirmed.
lab/ch24/icreq/tabsplit/settle.py:33: info: Not confirmed.
[exit=0  wall=191s  user 177.38]
$ python replay.py icreq /tmp/av-scratch/ch24/out/icreq_all.txt
allocate(Money(-1, 'USD'), [0, 1599, 0, 12879, 1606])                  -> ViolationError: 規格 2：同權重最多差 1: _same_weight_within_one(weights, result):
```

`allocate` 找到了 B1（反例同樣是 −1 元、零頭給了權重 0 的第一人），`replay.py` 確認是規格 2。`settle` 卻在每條契約 60 秒 CPU 的預算內**沒有**找到 B5，而 deal 副本用同樣預算找到了。兩份副本的函式本體與後置條件相同，差別只在契約函式庫（以及 icreq 多一條 `require`）。我們沒有追到確切原因；合理的推測是兩個函式庫包裝函式的方式不同，CrossHair 走進 icontract 的檢查程式碼時產生了更多分岔，同樣的預算能走的路徑變少。教訓是：**同一份規格換一種寫法，符號執行的結果就可能不同**，不能拿一次 `Not confirmed` 推論「這個函式沒問題」。這一點在課程完成後的 QA 重跑得到印證：2026-12-10 機器閒置時重跑 `run.sh`，同樣 60 秒 CPU 的預算下，icreq 的 `settle` **找到了** B5 的反例（4 個人、一筆 `minor=0` 轉帳）。寫作時那兩次是在多個工作同時跑、負載很高的機器上。CrossHair 的種子雖然固定，但預算是用 CPU 時間算的，負載會改變它在預算內走到哪裡。

## 路徑爆炸：實際示範

前面 `settle` 花了好幾分鐘 CPU，`parse_line` 沒走完。原因是路徑數。用一個刻意的例子把它量出來：

> **語法速讀（Python，PEP 316 契約）**：docstring 裡 `pre: 條件` 是前置條件（CrossHair 只考慮滿足它的輸入），`post: 條件` 是後置條件，`__return__` 代表回傳值。這些只是字串，Python 執行時不檢查。`enumerate(xs)` 同時給出索引與元素；`(x > 0) == (i % 2 == 0)` 比較兩個布林值是否相同。

```python
def tally(xs: list[int]) -> int:
    hits = 0
    for i, x in enumerate(xs):
        if (x > 0) == (i % 2 == 0):  # 每個元素一個分支：偶數位置正、奇數位置非正才算數
            hits += 1
    return hits


def tally12(xs: list[int]) -> int:
    """
    pre: len(xs) == 12
    post: __return__ != 12
    """
    return tally(xs)
```

`tally12` 的後置條件只在「12 個分支全部選對」那**一條**路徑上被違反，其他 2¹² − 1 = 4095 條都沒事。`tally4`、`tally8`、`tally16` 同理。`--per_condition_timeout 30`、加 `--report_all`：

| 函式 | 路徑總數 | 結果 | CPU 秒 | 結束碼 |
|---|---|---|---|---|
| `tally4` | 16 | 反例 `[401, -17869, 30057, -16083]` | 0.35 | 1 |
| `tally8` | 256 | 反例（8 個數，正負交錯） | 2.50 | 1 |
| `tally12` | 4,096 | `Not confirmed.` | 29.50 | **0** |
| `tally16` | 65,536 | `Not confirmed.` | 28.98 | **0** |

`run.sh` 第 5b 段（`count_paths.sh`）加 `-v` 再跑一次，從除錯輸出數路徑：

```
tally8：路徑 256 條，走了 255 條；最後的路徑樹統計 {UNKNOWN:1, CONFIRMED:254}；結果 error: false when calling tally8([401, -17869, 30057, -16083
tally12：路徑 4096 條，走了 712 條；最後的路徑樹統計 {CONFIRMED:711}；結果 info: Not confirmed.
```

`tally8` 走到第 255 條才碰到那條壞路徑，幾乎把整棵樹走完；`tally12` 在 30 秒 CPU 內走了 712 條（寫作時另一次一次性實測是 580 條；QA 時在閒置的機器上重跑是 1,498 條，而且第 5 節不加 `-v` 的那次直接找到了反例），不到六分之一。路徑數每多一個分支就翻倍，固定的時間預算能涵蓋的比例就減半。

同一個問題交給 Z3，寫成**一條**公式：

```python
xs = [Int(f"x{i}") for i in range(n)]
hits = Sum([If((x > 0) == (i % 2 == 0), 1, 0) for i, x in enumerate(xs)])
s = Solver()
s.add(hits == n)  # 否定後置條件 __return__ != n
```

```
n=4   sat     1.8 ms  前四個: [1, 0, 1, 0]
n=8   sat     1.5 ms  前四個: [1, 0, 1, 0]
n=12  sat     1.3 ms  前四個: [1, 0, 1, 0]
n=16  sat     1.3 ms  前四個: [1, 0, 1, 0]
n=64  sat     1.9 ms  前四個: [1, 0, 1, 0]
```

64 個分支，2⁶⁴ 條路徑，Z3 在幾毫秒內答完。差別在問法：CrossHair 一次問「這一條路徑的 pc」，Z3 這裡收到的是一條把所有路徑用 `If` 合併起來的公式，由 SAT 層的搜尋與衝突學習去處理分岔。這就是 [symex_taint 的 state merging](../../security/symex_taint/08-state-merging.md) 和 [Ch 25](./25-bounded-model-checking.md) bounded model checking 的核心想法。但不要把這個結果推廣成「合併一定贏」：這個例子的 64 個分支彼此獨立，solver 很好拆；分支互相牽連、又有非線性算術時，一條大公式可能比很多條小公式難解。

### 非線性算術：Z3 也會卡住

回到 `allocate` 的修正版，把人數從 2 加到 7，問同一個問題（公平性的否定有沒有解）。預算用 Z3 的 `rlimit`（內部工作量計數）而不是秒數，因為秒數會隨機器負載伸縮，`rlimit` 不會。下面是第一次 `run.sh` 的輸出，右邊兩欄是 `rlimit` 用量與牆上時間：

```
N=2  unsat               rlimit      14,740     0.1s
N=3  unsat               rlimit     673,137     0.8s
N=4  unsat               rlimit  29,624,440    26.6s
N=5  unsat               rlimit 101,191,626   141.1s
N=6  unsat               rlimit 147,847,758    69.9s
N=7  unsat               rlimit 104,826,528    80.6s
```

七個人以內都證過了，但工作量的曲線很難看：N=2 到 N=4 漲了兩千倍，之後不再單調。第二次 `run.sh` 的答案完全相同（全部 unsat），用量卻不同：N=4 用了 3,204 萬、N=7 只用了 5,946 萬（第一次是 1.05 億）；兩次都是 N=7 比 N=6 省。也就是說，**在我們的環境裡，同一支腳本跑兩次，Z3 的搜尋也不是一模一樣**（我們沒追查原因；Python API 建公式時的內部順序是一個可能）。寫作初期我們用 60 秒 `timeout` 跑同一組問題（一次性實測，未收進 `run.sh`），N=4 和 N=7 回 `unknown`、N=5 和 N=6 證過。**這張表不是成長曲線，是一個非線性問題在啟發式搜尋下的樣子**：加一個人，solver 可能換一條完全不同的搜尋路徑。

`total * w` 是兩個符號相乘，屬於非線性整數算術（NIA）。整數多項式方程式有沒有整數解，一般而言是不可判定的（Hilbert 第十問題，Matiyasevich 1970），所以 solver 只能用啟發式：Programming Z3 指南第 3.2.2 節的表列出 Z3 對 NIA 用「CAD + Branch」與「Linearization」，對線性整數算術（LIA）則有完整的程序。實務上的意思是：**能讓公式保持線性，就讓它保持線性**。例如把權重固定成具體數字、只讓 `total` 是符號，`total * 3` 就是線性的。

## 非決定性：哪些會變、哪些不會

我們原本預期 CrossHair 的反例每次不同，實測不是這樣。0.0.117 的亂數種子寫死在原始碼裡，同一個指令、同一份程式，路徑的探索順序相同。寫作期間的探索性執行和 `run.sh` 那次對照：

| 目標（參數） | 寫作時的探索性執行（未收進 `run.sh`） | `run.sh` 那次 |
|---|---|---|
| dl `allocate`（逾時 20 / 60） | 同一個反例；23.4 秒 CPU、89 秒牆上 | 同一個反例；63.6 秒 CPU、129 秒牆上 |
| dl `settle`（逾時 60） | 同一個反例；151.5 秒 CPU、349 秒牆上 | 同一個反例；154.5 秒 CPU、389 秒牆上 |
| dl `parse_amount` | `parse_amount('_', 'KWD')` 的假陽性 | 相同 |
| `tally4` / `tally12` | 同一個反例 / `Not confirmed.` | 相同 |

（`allocate` 兩次的逾時參數不同，時間不能直接比。第二次完整 `run.sh` 的反例也全部相同，`settle` 149.6 秒 CPU。）會變的是**時間**，而時間會回頭影響結果：每條路徑有 CPU 時間上限，CrossHair 交給 Z3 的單次查詢也有牆上時間上限（原始碼的註解寫「supplied to Z3, so wall clock time」）。機器夠忙時，某條路徑可能從「走完」變成「逾時放棄」，之後的探索就分岔了。所以結論是：**在同版本、負載相近的機器上通常可重現，但不保證**；換 CrossHair 版本、換 Python 版本、換機器，反例都可能不同。

Z3 這邊：上一節的 N=4 在 60 秒 `timeout` 下回 `unknown`，在 `rlimit` 預算下兩次都證過。我們分不出那次 `unknown` 是因為機器忙，還是因為 Z3 的搜尋本身每次不同（下一句會看到後者確實存在）；兩者都指向同一個做法。CI 裡的 Z3 預算用 `rlimit` 比用秒數好，因為它不會因為機器忙而縮水；但上一節的兩次執行顯示用量本身也會浮動（N=7 差了將近一倍），所以預算要留餘裕，貼近邊界的問題（用量接近上限的）結果仍可能翻轉。`z3_allocate.py` 那幾個小問題的答案與 model 在所有執行中都相同。

CrossHair 的 `--per_condition_timeout` 是 process CPU 時間。這台機器寫作時同時跑著其他章節的實驗，牆上時間是 CPU 時間的 2–2.5 倍（`settle` 154 秒 CPU、389 秒牆上）。在 CI 裡設 job 逾時時，要用牆上時間估，而不是直接拿 `--per_condition_timeout` 乘條件數。

## 在 tabsplit 上：抓到什麼、漏掉什麼

實測對象：`lab/ch21/ic/`、`lab/ch21/dl/`（未修改）與 `lab/ch24/icreq/`（ic 加三條 `require`）。Z3 那一欄驗的是手翻模型，不是原始碼。

| 編號 | CrossHair（dl 副本） | CrossHair（ic / icreq） | Z3（手翻模型） | 說明 |
|---|---|---|---|---|
| **B1** | 抓到（`allocate`，64 秒 CPU） | ic：被規格允許的 `ValueError` 擋住；icreq：抓到（183 秒 CPU） | 抓到；修正版在 N=2–7 證過 | CrossHair 的反例形狀是「零頭給了權重 0 的人」，和 Z3／Hypothesis 的最小反例不同 |
| **B2** | **漏**（假陽性擋住） | **漏**（ic 被 `ValueError` 擋；Decimal 問題相同） | 未建模 | CrossHair 0.0.117 在 `Decimal(符號字串)` 上報出不存在的 `PatternError` |
| **B5** | 抓到（`settle`，154 秒 CPU，4 人） | ic：被 `ValueError` 擋住；icreq：寫作時兩次都**漏**（177 秒 CPU，沒有反例），QA 重跑時機器閒置，**抓到** | 未建模 | 同一份規格，兩種契約寫法結果不同 |
| **B6、B7** | **漏**（`parse_line`：`Not confirmed.`） | ic 的 `parse_line` 沒有自己的契約（條款在 `Expense` 不變式上），不是目標 | 未建模 | 字串切割與比對的路徑太多；`parse_amount` 的呼叫被當成已守約 |
| **B8** | **漏** | **漏** | 未建模 | 和 B2 同一個 `Decimal` 問題；`"Infinity"`、`"sNaN"` 這種輸入從未被執行到 |
| B3、B4 | 不是目標 | 不是目標 | 未建模 | Ch 21 沒替 `fx.convert` 寫契約，CrossHair 只分析有契約的函式（`--list_targets` 可確認） |
| B9–B12 | 範圍外 | 範圍外 | 範圍外 | `eval` 的來源、import 方向、依賴設定、測試品質，都不是函式的值問題 |

一句話：CrossHair 在純整數、短迴圈的函式上（`allocate`、`settle`）不用寫任何產生器就找到 B1、B5；碰到字串解析（`parse_line`）走不完，碰到 `Decimal`（`parse_amount`）則被工具本身的 bug 擋住。這和 Hypothesis 的強項互補：Hypothesis 在字串上很會亂丟，在「四個人、淨額要剛好這樣配」的窄縫裡要靠運氣（[Ch 15](./15-property-based-testing.md) 實測 B5 是不穩定抓到）。

## 對比與取捨

| 方法 | 回答什麼 | 對象 | 寫什麼 | 失敗時你看到什麼 |
|---|---|---|---|---|
| Hypothesis（[Ch 15](./15-property-based-testing.md)） | 抽樣中有沒有反例 | 真的程式 | property 或契約 + 產生器 | 縮小後的反例；沒找到時什麼都不能說 |
| CrossHair | 路徑窮舉內有沒有反例 | 真的程式（Python） | 契約（PEP 316 / icontract / deal） | 反例；或 Confirmed / Not confirmed |
| Z3 手寫模型 | 公式有沒有解 | **你的翻譯** | 整份模型 | sat + model；unsat；unknown |
| Kani / CBMC（[Ch 25](./25-bounded-model-checking.md)） | 界限內有沒有反例 | Rust / C 程式 | harness + 界限 | 反例 trace；界限不足的警告 |
| Dafny（[Ch 26](./26-dafny-vericoding.md)） | 任意輸入下規格是否成立 | 用 Dafny 寫的程式 | 程式 + 規格 + 不變式 | 「could not be proved」，沒有反例 |

我們的選擇規則：**同一份契約先給 Hypothesis，再給 CrossHair**；CrossHair 適合整數與容器操作為主、分支不多的純函式。必須證「所有人數」時往 Dafny 走；手寫 Z3 模型留給兩種情況：演算法核心值得單獨證明（例如分配、捨入規則），或要用 `Optimize` 找最小反例給人看。

## 踩雷集錦

1. **把結束碼 0 當成「證明了」**：`crosshair check` 沒找到反例時結束碼是 0，不管是 Confirmed 還是 Not confirmed。`tally12` 與 `parse_line` 都是 0。當閘門用時一定加 `--report_all`，並把 `Not confirmed` 當成「未驗證」處理。
2. **以為 CrossHair 會跳過規格允許的例外**：它把所有沒宣告的例外當反例。icontract 沒有宣告例外的語法；要嘛改用 deal 的 `@deal.raises`、PEP 316 的 `raises:`，要嘛像 `icreq` 那樣加 `require(..., error=ValueError)` 並保留函式本體的檢查。
3. **從外面包一層呼叫，期待內層契約被檢查**：CrossHair 信任被呼叫端的契約（`nest.py`）。要檢查誰，就把誰當目標。
4. **把 Z3 的 unsat 說成「程式正確」**：它證的是手翻的公式、固定的 N、你寫下的前提。翻譯時 `//` 和 `div`、除以零、整數溢位（Python 沒有、Rust 和 C 有）都可能走樣。每個 sat 的 model 都丟回真的程式重跑；每個 unsat 都寫清楚範圍。
5. **相信工具回報的每個反例**：CrossHair 0.0.117 在 `Decimal(符號字串)` 上會報出不存在的例外。看到反例先用一般 Python 重跑（`replay.py`），重現不了的回報是工具問題，不是程式問題。
6. **用秒數當預算**：Z3 的 `timeout` 和 CrossHair 的時間都受機器負載影響。本章的 N=4 公平性在 60 秒 `timeout` 下回 `unknown`，換成 `rlimit` 預算後證過；用秒數時，同一個查詢的結果還會跟著機器負載走。Z3 用 `rlimit` 並留餘裕（它的用量兩次執行之間也會浮動）；CrossHair 沒有對應的計數式預算，只能在 CI 上固定機器規格並記錄 `Not confirmed` 的比例。
7. **呼叫錯 solver**：`PATH` 上可能同時有好幾支 `z3`（本課就有 Verus 附的 4.16.0 和 venv 的 5.5.0）。腳本裡寫絕對路徑，報告裡附 `--version`。

## 進階：再往深一層

**Concolic 與測試產生**。CrossHair 每條路徑都真的執行程式、遇到建不了模的地方就具體化，這和 DART、Pex 一系的 concolic testing 是同一個家族（[symex_taint Ch 6](../../security/symex_taint/06-concolic.md) 講 DART 與 CUTE 的思路，[Ch 7](../../security/symex_taint/07-implement-mini-concolic.md) 用 Z3 手寫一個迷你版）。CrossHair 0.0.117 的 `crosshair cover` 用同樣的引擎產生「覆蓋不同路徑」的輸入，可以拿來補 [Ch 14](./14-limits-of-example-tests.md) 的範例測試；`crosshair diffbehavior` 找兩個函式行為不同的輸入，是 [Ch 20](./20-differential-testing.md) 差分測試的符號版。兩者本章都沒有實跑。

**給 agent 的迴圈**。CrossHair 的反例格式（`when calling f(...)`）可以直接貼回 agent 的提示裡。一個合理的流程：agent 改完函式 → outer loop 在可信副本上跑 `crosshair check --report_all` → 反例先經 `replay.py` 確認可重現 → 可重現的才回饋給 agent，`Not confirmed` 的函式標成「需要人看或需要 PBT」。不要讓 agent 自己決定 `--per_condition_timeout`：調短逾時是讓閘門變綠最便宜的方法，和 [Ch 4](./04-reward-hacking.md) 的改測試同一類。

**讓 agent 寫 Z3 模型**。手翻模型的成本正在被 agent 拉低，但翻譯錯誤也變成 agent 的錯誤。本章的防線可以直接沿用：模型的每個 sat 都在真的程式上重跑，並用 Hypothesis 對「模型 vs 程式」做差分（在小範圍內隨機抽輸入，兩邊算出的結果要相同）。這讓模型本身也變成一個要被驗的東西，[Ch 27](./27-verus-lean-spec-hacking.md) 會把這個問題推到「誰來驗規格」。

## 動手練習

1. 在 `z3_allocate.py` 裡把 N 改成 4、5，記錄原版找到的反例與修正版 unsat 的時間。再把權重全部固定成具體值（例如 `[1, 2, 2, 3]`），只留 `total` 是符號：公式變成線性的，時間差多少？
2. 替 `icreq` 的 `parse_line` 想一個不經過 `Decimal` 的檢查方法：例如寫一個 PEP 316 函式，前置條件把 `line` 限制成 `"<名字> paid 3 USD for <名字>"` 的形式、名字只從少數字元組成，看 CrossHair 能不能找到 B6 或 B7。記得它會信任 `parse_amount` 的契約。
3. 把 `allocate_b1.smt2` 的最後一個 `assert` 改成「第一人比第二人**少**超過 1」，預測 sat 時的 `total` 是正還是負，再跑一次確認。
4. 在 `explode.py` 加一個 `tally10`，用 `-v` 數 30 秒內走了幾條路徑，和 `tally8`、`tally12` 放在一起畫成「路徑數 vs 找到與否」的表。

## 本章重點整理

- solver 有三種答案：sat 附 model（反例）、unsat（在給定公式與前提下證明）、unknown（沒答案）。證明的寫法是「否定性質後問有沒有解」。
- Z3 = SAT 骨架 + theory solvers + E-graph；它證的是你給它的公式。手翻模型要寫清楚範圍（固定 N、前提）並把每個 model 丟回真的程式重跑。
- CrossHair 直接執行 Python，用符號值走一條一條路徑；它信任被呼叫端的契約，把未宣告的例外當反例，結束碼 0 不代表證明。
- 路徑數隨分支指數成長：`tally8` 找得到、`tally12` 在 30 秒 CPU 內只走了 712/4096 條。合併成一條公式能繞過，但非線性算術會讓 solver 自己卡住。
- 在 `tabsplit` 上：CrossHair 找到 B1、B5；B2、B8 因工具在 `Decimal` 上的 bug 漏掉；B6、B7 因字串路徑太多漏掉；icontract 副本需要補 `require(error=ValueError)` 才能用。

## 自我檢核

- [ ] 不看筆記，畫出一個有兩個 `if` 的函式的執行樹，標出每片葉子的路徑條件，並說明 solver 在每片葉子問的是什麼問題。
- [ ] 有人說「CrossHair 跑完沒報錯，所以這個函式沒有 bug」。你會問他哪三個問題？
- [ ] 解釋為什麼 Z3 對原版 `allocate` 的「總和守恆」回 unsat，但這個證明幾乎沒有告訴你任何事。
- [ ] 把 Python 的 `a // b` 翻成 SMT-LIB 時，什麼情況下可以直接寫 `(div a b)`？什麼情況下會出錯？
- [ ] 一個 agent 的 PR 把 CI 裡的 `--per_condition_timeout 60` 改成 `5`，理由是「加快 CI」。你怎麼判斷這是合理的優化還是在削弱閘門？
- [ ] 想一個你工作中的函式：它適合 Hypothesis、CrossHair、還是手寫 Z3 模型？依據是什麼（型別、分支數、是否有非線性運算、是否呼叫 C 擴充）？

## 延伸閱讀

### 論文

- **[Symbolic Execution and Program Testing](https://yurichev.com/mirrors/king76symbolicexecution.pdf)** — James C. King，CACM 19(7):385–394（1976），DOI 10.1145/360248.360252（ACM 頁面對自動化工具回 403，連結是鏡像）
  - **核心貢獻**：定義符號執行、路徑條件、執行樹與 forking/nonforking，並用 EFFIGY 系統示範它在測試、除錯、驗證上的用法；指出有限執行樹上的窮舉符號執行等於證明。
  - **讀哪裡**：Section 2–5（定義、執行樹、可交換性），以及 Section 8 與程式證明的關係；EFFIGY 的指令細節可以略讀。
  - **前提知識**：會讀簡單的虛擬碼（論文用 PL/I 風格的語言）與一階邏輯符號 `⊃`、`∧`。
- **[Z3: An Efficient SMT Solver](https://doi.org/10.1007/978-3-540-78800-3_24)** — Leonardo de Moura、Nikolaj Bjørner，TACAS 2008，LNCS 4963:337–340
  - **核心貢獻**：4 頁的工具論文，介紹 Z3 的架構（simplifier、compiler、congruence closure core、theory solvers、SAT solver、E-matching）與早期使用者。
  - **讀哪裡**：第 3 節的架構圖與每個元件的一段說明；本章的架構圖就是照它簡化的。
  - **前提知識**：知道 SAT 是什麼即可；E-graph、DPLL(T) 等術語在論文引用的文獻裡展開，第一次讀可以先跳過。Springer 的 PDF 連結對非瀏覽器用戶端有 JavaScript 驗證，用瀏覽器開。

### 官方文件與教學

- **[Programming Z3](https://theory.stanford.edu/~nikolaj/programmingz3.html)** — Bjørner、de Moura、Nachmanson、Wintersteiger（Microsoft Research）
  - **讀哪裡**：第 2 章（sorts、terms、quantifiers）對照 Python API；第 3.2.2 節的「Arithmetic Theories」表說明 LIA、NIA 各用什麼程序，是本章「非線性會卡住」的出處。
  - **前提知識**：本章的 Z3 範例；這份指南很長，當參考書查，不要從頭讀到尾。
- **[SMT-LIB：Ints 理論](https://smt-lib.org/theories-Ints.shtml)** 與 **[語言標準](https://smt-lib.org/language.shtml)**
  - **讀哪裡**：Ints 理論頁的 `div`/`mod` 定義與 notes（除數正負的 floor/ceiling、除以零的說明）；語言標準看 `declare-const`、`assert`、`check-sat`、`get-value` 幾個指令。
  - **學到什麼**：為什麼 Python 的 `//` 不能無條件翻成 `div`。
- **[CrossHair：How Does It Work?](https://crosshair.readthedocs.io/en/latest/how_does_it_work.html)** 與 **[Kinds of Contracts](https://crosshair.readthedocs.io/en/latest/kinds_of_contracts.html)**
  - **讀哪裡**：前者整篇（符號代理物件、`__bool__` 時問 Z3、反例重跑）；後者看 icontract、deal 兩節的限制（deal 不支援類別不變式、標了副作用的函式不檢查）。
  - **前提知識**：Python 的魔術方法（`__add__`、`__bool__`）；本章的「底層機制」一節。

### 橋接課程

- **[security/symex_taint](../../security/symex_taint/README.md)**
  - **讀哪裡**：[03 路徑爆炸](../../security/symex_taint/03-path-explosion.md)、[05 路徑約束到 SMT](../../security/symex_taint/05-path-constraint-to-smt.md)、[08 state merging](../../security/symex_taint/08-state-merging.md)；想看 C 程式上的工業級工具讀 [11 KLEE 架構](../../security/symex_taint/11-klee-architecture.md)。
  - **和本章的關聯**：那邊從二進位與記憶體錯誤的角度講同一套機制；本章的 tally 實驗是它路徑爆炸章的 Python 小版本。

符號執行一次走一條路徑，被分支數壓垮；下一章換一種問法：把整個程式展開到固定步數，一次編成一條公式交給 SAT solver，看 Kani 和 CBMC 怎麼在 Rust 與 C 上做到這件事。

→ [Ch 25 Bounded model checking：Kani、CBMC](./25-bounded-model-checking.md)

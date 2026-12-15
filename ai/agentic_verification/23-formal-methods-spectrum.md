# Ch 23 — 形式化方法光譜：什麼時候值得

> **目標**：能把「型別 → 契約 → PBT → 符號執行/SMT → bounded model checking → 演繹驗證 → 互動式證明 → 設計層模型檢查」排成一條光譜，說出每一格保證什麼、對誰保證（真正的程式還是你手寫的模型）、要付多少成本；看過同一個性質「allocate 總和不變＋同權重公平」在五個層級的寫法與真實輸出；讀過 AWS、seL4、CompCert 三個產業案例的原始數字；能判斷 agent 讓「寫證明」變便宜之後，哪一段成本真的降了、哪一段沒動。

> **環境**：Hypothesis 6.170.35、crosshair-tool 0.0.117（Python 3.13.16）、Kani 0.68.0（CBMC 6.11.0）、Dafny 4.11.0、Lean 4.36.0（無 mathlib），macOS 26.6 arm64，2026-12-10 實跑。範例在 [`lab/ch23/`](./lab/ch23/)，`bash lab/ch23/run.sh` 重現本章每一段輸出，三次執行分別花了約 35 秒、1 分鐘、2 分鐘（寫作時機器上同時有另一章的 Kani 工作在跑，計時只當量級；CrossHair 的反例數值可能不同，見各節）。

## 為什麼需要這個？

Part 3 給了我們一疊更強的測試預言：property、mutation、fuzz、差分、契約。它們有一個共同的天花板：**只看得到被執行到的輸入。**Hypothesis 跑一百個、fuzz 跑一百萬個，剩下的輸入空間仍然沒人看過。[Ch 15](./15-property-based-testing.md) 的 B5 就是例子：偵測率 10/50，CI profile 下是 0。

形式化方法換一個問題問：不是「我試過的輸入都對嗎」，而是「**所有**輸入都對嗎」。這個詞在業界被用得很鬆，從「Rust 的型別檢查」到「用 Isabelle 證一個作業系統核心」都有人叫它形式化。兩端的成本差了好幾個數量級：seL4 的證明工時約是實作的五倍、證明腳本是 C 程式的二十多倍（數字與出處見 [Ch 1](./01-verification-bottleneck.md) 的「產生證明有多貴」一段）。

過去二十年，這條光譜的右半邊幾乎只在航太、晶片、作業系統核心這種「bug 貴到不可思議」的領域出現。現在有兩件事在改變：工具（SMT solver、Kani、Dafny）讓中段的自動化程度大幅提高；agent 開始能替人寫證明。本章是 Part 4 的地圖：先把每一格的保證和成本講清楚，用同一個性質跑過五格，再看產業案例和 agent 帶來的成本變化。後面五章各自深入一格：[Ch 24](./24-smt-symbolic-execution.md) SMT/CrossHair、[Ch 25](./25-bounded-model-checking.md) Kani/CBMC、[Ch 26](./26-dafny-vericoding.md) Dafny、[Ch 27](./27-verus-lean-spec-hacking.md) Verus/Lean 與規格駭客、[Ch 28](./28-design-level-verification.md) TLA+/P。

## 先建立直覺

把每一種方法想成一台「問答機」：你交給它一份規格和一段程式（或模型），它回你三種答案之一。

```
                       你交出去的                         它回你的
                ┌───────────────────────┐        ┌─────────────────────────────┐
  規格 ────────▶│                       │───────▶│ ① 反例：x = -1 時不成立       │ ← 真 bug（前提：規格對、翻譯對）
                │   驗證工具（問答機）   │───────▶│ ② 證明：在＿＿範圍內全部成立  │ ← 範圍要讀清楚
  程式／模型 ──▶│                       │───────▶│ ③ 不知道：證不出來、逾時     │ ← 不代表有 bug
                └───────────────────────┘        └─────────────────────────────┘

  光譜（左便宜、右貴；越往右，② 的「範圍」越大，③ 出現得越多，人要介入得越深）

  型別 ─ 契約 ─ PBT ─ 符號執行/SMT ─ BMC ─ 演繹驗證 ─ 互動式證明 ─ 設計層模型檢查
  pyright  Ch21  Ch15   CrossHair      Kani   Dafny      Lean          TLA+ / P
                        (Ch 24)       (Ch 25) (Ch 26)    (Ch 27)       (Ch 28)
  └──── 跑在真正的程式上 ─────────┘ └── 多半跑在「翻譯／模型」上 ──────────────┘
```

讀這張圖有兩個重點。第一，**② 永遠附帶一個範圍**：PBT 的範圍是「抽到的那一百個」，Kani 的範圍是「你設定的界限」，Dafny 的範圍是「所有輸入，但在 Dafny 的數學整數模型下」。第二，越往右，工具越常驗的是**你另外寫的一份東西**（Rust 翻譯、Dafny 程式、TLA+ 模型），不是你 repo 裡那支 Python。這兩點加起來，就是本章反覆出現的問題：**證明了什麼、對誰證明。**

> 如果你對 oracle、verification 與 validation 的區別還不熟，先回看 [Ch 2](./02-verification-validation-oracle.md)。形式化方法全部屬於 verification：它檢查「程式符合規格」，不檢查「規格符合需求」。

## 光譜的八格

| 層級 | 本課工具 | 保證什麼 | 對誰 | 自動化 | 主要成本 |
|---|---|---|---|---|---|
| 型別 | pyright、tsc、rustc（[Ch 7](./07-type-systems-as-guardrails.md)） | 某類錯誤（型別不合）在**所有**輸入都不會發生 | 真正的程式 | 全自動，秒級 | 寫型別註記；表達力有限 |
| 契約 / runtime assertion | icontract、deal（[Ch 21](./21-contracts-runtime-assertions.md)） | 被執行到的那次呼叫滿足前後條件 | 真正的程式 | 全自動，但要有輸入觸發 | 寫條件；執行成本 |
| PBT | Hypothesis、proptest（[Ch 15](./15-property-based-testing.md)） | 抽到的 N 個輸入滿足 property | 真正的程式 | 全自動 | 寫產生器與 property |
| 符號執行 / SMT | CrossHair、Z3（Ch 24） | 在 pre 條件與路徑上限內**所有**路徑成立，或給反例 | 真正的程式（Python） | 自動，可能逾時 | 寫契約；路徑爆炸 |
| Bounded model checking | Kani、CBMC（Ch 25） | 在界限（迴圈展開、位元寬度、輸入範圍）內所有輸入成立，或給反例 | Rust/C 程式（常是翻譯） | 自動，可能很慢 | 寫 harness、挑界限 |
| 演繹驗證 | Dafny、Verus（Ch 26–27） | **所有**輸入成立（無界） | 用驗證語言寫的程式 | 半自動：SMT 證，人寫不變式與引理 | 迴圈不變式、引理；證不出時不給反例 |
| 互動式證明 | Lean、Coq、Isabelle（Ch 27） | 所有輸入成立，可證任意數學性質 | 你在證明器裡定義的模型 | 低：人（或 agent）一步步寫 tactic | 最貴；需要證明工程 |
| 設計層模型檢查 | TLA+/TLC、P（Ch 28） | 設計（狀態機）在有限模型內所有交錯都滿足不變式 | 設計模型，不是程式 | 自動，狀態爆炸 | 寫模型；模型與程式會脫節 |

兩個常見誤解要先拆掉。**「越右越好」不對**：越右的保證越強，但對象越遠離真正的程式、成本越高，而且「規格寫錯」的風險一點都沒降。**「左邊的不算形式化」也不對**：型別系統是證明系統（型別檢查就是在證「這個運算式有這個型別」），只是它能表達的性質很窄。`list[Money]` 說得出「回傳一串 Money」，說不出「總和等於輸入」。要讓型別說出後者，得用 refinement type（例如 Liquid Haskell）或依值型別（Lean 本身就是），那已經走到光譜右邊了。

## 同一個性質，五種寫法

性質來自 `tabsplit/allocate.py` 的 docstring：規則 1「分出去的總和等於原金額」，規則 2「權重相同的人最多差 1 個最小單位」，規則 3「負金額時一樣成立」。待驗的是含 B1 的 `allocate`（零頭全給第一人）和一個修正版（零頭逐一 +1 給權重 > 0 的人，`lab/ch23/py/fixed.py`）。這個修正版滿足 docstring 的三條規則，但**不是按比例分配**：`allocate(2, [4,1,3])` 會給出 `[2,0,0]`——docstring 本身沒要求按比例，這個規格缺口留到 [Ch 27](./27-verus-lean-spec-hacking.md) 的規格審查再處理。

先說結論，下面逐格看真實輸出：

| 層級 | 實際涵蓋的範圍 | 只驗總和 | 總和＋公平（B1） | 總和＋公平（修正版） | 一次執行 |
|---|---|---|---|---|---|
| PBT（Hypothesis） | 抽樣 100 個；1–8 人、權重 0–5、金額 ±10⁶ | 過 | **反例** `(-1,[1,1,1])` | 過 | 0.3–1.6 秒 |
| 符號執行（CrossHair） | 1–3 人、權重 0–3、**金額無界** | 全路徑確認 | **反例** `(-1,[2,2,3])` | 全路徑確認 | 0.3–2.7 秒 |
| BMC（Kani） | 固定 3 人、權重 0–3、金額 i8 全部 256 個 | 過（同一個 harness 裡 sum 檢查沒有失敗） | **反例** `(-127,[3,3,3])` | 證過 | 7–48 秒（三次） |
| 演繹驗證（Dafny） | **任意人數**、數學整數 | 證過 | 證不出（不給反例） | 留給 Ch 26 | 數秒 |
| 互動式證明（Lean） | 只有「3 人等權重」這個更窄的定理 | 證過 | `omega` 失敗；另證 `t=-1` 時不公平 | 證過 | 1 秒 |

注意第二欄：**五格驗的不是同一個命題。**「在 Kani 下證過」和「在 Dafny 下證過」是兩句不同的話，對比時一定要連範圍一起說。

### PBT：Hypothesis（跑在 tabsplit 副本上）

> **語法速讀（Python）**：`@given(a, b)` 讓 Hypothesis 從產生器 `a`、`b` 各抽一個值呼叫測試函式很多次；`st.integers(lo, hi)` 產生整數，`st.lists(x, min_size=, max_size=)` 產生串列，`.filter(f)` 丟掉不符合的值。`all(... for i in ... for j in ... if ...)` 是產生器運算式：對每一組 `i, j` 檢查條件，全部成立才回傳 `True`。完整語法說明見 [Ch 15](./15-property-based-testing.md)。

```python
totals = st.integers(-10**6, 10**6)
weights = st.lists(st.integers(0, 5), min_size=1, max_size=8).filter(lambda ws: sum(ws) > 0)

def fair(ws: list[int], out: list[int]) -> bool:  # 同權重的人最多差 1
    return all(abs(out[i] - out[j]) <= 1
               for i in range(len(ws)) for j in range(len(ws)) if ws[i] == ws[j])

@given(totals, weights)
def test_sum_tabsplit(total, ws):
    assert sum(shares(total, ws)) == total

@given(totals, weights)
def test_fair_tabsplit(total, ws):
    assert fair(ws, shares(total, ws))
# 另一條 test_sum_and_fair_fixed 對修正版檢查兩者，見 lab/ch23/py/alloc_props_test.py
```

> **語法速讀（shell）**：`$` 開頭的行是指令，其餘是輸出；`...` 是本章截斷的地方。`--hypothesis-seed=0` 固定隨機種子，讓輸出可重現。

```
$ python -m pytest -q --hypothesis-seed=0 alloc_props_test.py
.F.                                                                      [100%]
...
E       assert False
E        +  where False = fair([1, 1, 1], [1, -1, -1])
E        +    where [1, -1, -1] = shares(-1, [1, 1, 1])
...
FAILED alloc_props_test.py::test_fair_tabsplit - assert False
1 failed, 2 passed in 0.34s
```

和 Ch 15 一樣：總和那條過、公平那條掛。這一格的「過」意思是「這 100 個輸入都過」。

### 符號執行：CrossHair（同一份 Python，同一個契約）

CrossHair 讀 docstring 裡的 `pre:`／`post:`（PEP 316 風格），把參數換成**符號值**，用 Z3 解每條執行路徑的條件，找讓 `post` 為假的輸入。它跑的仍然是 `tabsplit` 副本的那支 `allocate`。

> **語法速讀（Python，PEP 316 契約）**：docstring 裡 `pre: 條件` 是前置條件（CrossHair 只考慮滿足它的輸入），`post: 條件` 是後置條件，`__return__` 代表函式的回傳值。這些只是字串，Python 執行時不會檢查；同一份條件改用 icontract 的裝飾器寫，就是 [Ch 21](./21-contracts-runtime-assertions.md) 的執行期契約。

```python
def sum_and_fair(total: int, ws: list[int]) -> list[int]:
    """
    pre: 1 <= len(ws) <= 3
    pre: all(0 <= w <= 3 for w in ws) and sum(ws) > 0
    post: sum(__return__) == total
    post: all(abs(__return__[i] - __return__[j]) <= 1 for i in range(len(ws)) for j in range(len(ws)) if ws[i] == ws[j])
    """
    return [m.minor for m in allocate(Money(total, "USD"), ws)]
```

```
$ crosshair check --analysis_kind=PEP316 --per_condition_timeout=30 --report_all crosshair_alloc.sum_only
py/crosshair_alloc.py:11: info: Confirmed over all paths.
$ crosshair check ... crosshair_alloc.sum_and_fair
py/crosshair_alloc.py:20: info: Confirmed over all paths.
py/crosshair_alloc.py:21: error: false when calling sum_and_fair(-1, [2, 2, 3]) (which returns [1, -1, -1])
$ crosshair check ... crosshair_alloc.fixed_sum_and_fair
py/crosshair_alloc.py:30: info: Confirmed over all paths.
py/crosshair_alloc.py:31: info: Confirmed over all paths.
```

`Confirmed over all paths` 比 PBT 的「過」強得多：在 crosshair-tool 0.0.117 原始碼裡，`CONFIRMED` 狀態的契約寫明它蘊含「狀態空間已窮盡」。`total` 沒有上下界，所以這是「1–3 人、權重 0–3 時，**所有整數金額**都成立」。範圍邊界是我們在 `pre` 裡寫死的：把上限改成 `len(ws) <= 5`、逾時不變，修正版的兩條 `post` 都變成 `Not confirmed.`（一次性實測，約 3 分鐘，未收進 `run.sh`）。路徑數隨人數爆炸，CrossHair 在時間內走不完，只好說「沒找到反例，但也沒走完」（Ch 24 的主題）。反例 `(-1,[2,2,3])` 在兩次完整執行中相同：crosshair-tool 0.0.117 的亂數種子寫死在原始碼裡，會變的是逾時前走到哪裡，所以機器負載或逾時設定不同時，你跑出來的反例可能不同（[Ch 24](./24-smt-symbolic-execution.md) 有詳細說明）。

### Bounded model checking：Kani（Rust 翻譯）

Kani 不吃 Python。我們把 `allocate` 翻成 Rust（`lab/ch23/rs/src/lib.rs`），固定 3 個人。翻譯本身就是一個決策點：Python 的 `//` 向負無窮取整，Rust 的 `/` 向零取整，照字面翻會**改變**負金額的行為，所以要用 `div_euclid`（除數為正時與 `//` 相同）。

> **語法速讀（Rust + Kani）**：`[u8; 3]` 是長度 3 的陣列；`w.map(|x| ...)` 對每個元素套用閉包產生新陣列；`x as i16` 轉型；`.div_euclid(n)` 是歐幾里得除法。`#[kani::proof]` 標記一個證明 harness；`kani::any()` 代表「該型別的任意值」，Kani 把它當符號、考慮全部可能；`kani::assume(條件)` 把不滿足條件的輸入排除；`assert!(條件, "名稱")` 是要證的性質。`(0..3).all(|i| ...)` 檢查 0、1、2 都成立。

```rust
#[kani::proof]
fn b1_sum_and_fair() {
    let total: i8 = kani::any();
    let w = any_weights();
    let s = allocate_b1(total, w);
    assert!(s.iter().sum::<i16>() == total as i16, "sum");
    assert!(fair(w, s), "fairness");
}
```

```
$ cargo kani --harness b1_sum_and_fair --output-format terse -Z concrete-playback --concrete-playback=print
VERIFICATION RESULT:
 ** 1 of 523 failed (2 unreachable)
Failed Checks: "fairness"
 File: "src/lib.rs", line 50, in proofs::b1_sum_and_fair
VERIFICATION:- FAILED
Verification Time: 13.60473s
...
        // -127
        vec![129],
        // 3
        vec![3],
...
$ cargo kani --harness fixed_sum_and_fair --output-format terse
...
 ** 0 of 527 failed (2 unreachable)
VERIFICATION:- SUCCESSFUL
Verification Time: 7.4400334s
```

`523` 是 Kani 自動加上的檢查總數（溢位、陣列越界等）加上我們的兩個 assert。反例 `total=-127, w=[3,3,3]`：每人 `-381 div 9 = -43`，零頭 `+2` 全給第一人，得到 `[-41,-43,-43]`。

這一格最值得記的是**界限的代價**。我們一開始用 i64 金額，修正版的證明跑了 10 分鐘以上沒結束；換成 i16 金額、i32 乘除，跑了約 9 分鐘仍未結束；兩次都被我們手動停掉（一次性觀察，未收進 `run.sh`；當時另有一個 Kani 工作同時在跑，只能當量級參考）。換成 i8 之後才降到幾十秒以內。乘法和除法在 SAT 編碼裡是位元寬度的電路，寬度一加倍，求解難度遠不只加倍。所以 Kani 的「證過」要讀成：**3 個人、權重 0–3、金額 −128 到 127 時全部成立。**整數溢位這個 Rust 翻譯才有的問題（Python 的 `int` 不會溢位）在 [Ch 0 的 `abs` 例子](./00-environment-setup.md)看過，Ch 25 會在 allocate 上再遇到。

### 演繹驗證：Dafny（任意人數）

> **語法速讀（Dafny）**：`function` 是數學函式（可以出現在規格裡），`predicate` 是回傳 bool 的 function，`method` 是會執行的程式。`seq<int>` 是不可變序列，`|s|` 是長度，`s[1..]` 是去掉第一個元素，`s[0 := v]` 是「第 0 格換成 v 的新序列」，`seq(n, i => e)` 用運算式建一個長度 n 的序列。`forall i, j :: A ==> B` 是「對所有 i、j，A 蘊含 B」。`requires`／`ensures` 是前後置條件。`int` 是數學整數；`/` 是歐幾里得除法，除數為正時和 Python 的 `//` 一樣向負無窮取整（本機驗證過 `-10 / 3 == -4`）。

```dafny
function Sum(s: seq<int>): int {
  if |s| == 0 then 0 else s[0] + Sum(s[1..])
}

predicate Fair(w: seq<int>, a: seq<int>)
  requires |w| == |a|
{
  forall i, j :: 0 <= i < |w| && 0 <= j < |w| && w[i] == w[j] ==> a[i] - a[j] <= 1
}

// tabsplit 的 allocate，含 B1：零頭全給第一人
method AllocateB1(total: int, w: seq<int>) returns (a: seq<int>)
  requires |w| > 0 && forall i :: 0 <= i < |w| ==> w[i] >= 0
  requires Sum(w) > 0
  ensures |a| == |w|
  ensures Sum(a) == total
  ensures Fair(w, a)
{
  var ws := Sum(w);
  var shares := seq(|w|, i requires 0 <= i < |w| => total * w[i] / ws);
  var rem := total - Sum(shares);
  a := shares[0 := shares[0] + rem];
}
```

```
$ dafny verify alloc_b1.dfy
alloc_b1.dfy(18,0): Error: a postcondition could not be proved on this return path
...
alloc_b1.dfy(17,14): Related location: this is the postcondition that could not be proved
   |
17 |   ensures Fair(w, a)
...
Dafny program verifier finished with 3 verified, 1 error
$ sed '/ensures Fair(w, a)/d' alloc_b1.dfy > alloc_b1_sum_only.dfy && dafny verify alloc_b1_sum_only.dfy

Dafny program verifier finished with 4 verified, 0 errors
```

兩件事和前三格不同。第一，「總和」這條在**任意人數、任意整數**下證過了，範圍比 CrossHair 和 Kani 都大，而且 Dafny（透過 Z3）自動展開了 `Sum` 的遞迴定義，我們不用寫任何引理（我們本來多寫了一條「改第一格、總和跟著變」的引理，拿掉後照樣證過）。第二，Fair 失敗時 Dafny 說的是 **could not be proved**，不是「這裡有反例」。B1 在這裡確實是錯的，可是看下面這個對照：`lab/ch23/dfy/alloc_fixed_noproof.dfy` 是修正版，PBT、CrossHair、Kani 都沒找到反例，但我們沒替迴圈寫任何關於總和與公平的不變式：

```
$ dafny verify alloc_fixed_noproof.dfy
alloc_fixed_noproof.dfy(11,0): Error: a postcondition could not be proved on this return path
...
9 |   ensures Sum(a) == total
...
alloc_fixed_noproof.dfy(11,0): Error: a postcondition could not be proved on this return path
...
10 |   ensures Fair(w, a)
...
Dafny program verifier finished with 1 verified, 2 errors
```

同樣的訊息，一個是程式錯，一個是證明沒寫。Dafny 看不到迴圈內部發生了什麼，除非不變式告訴它；替修正版補上不變式和「零頭小於權重為正的人數」這種非線性的引理，是 Ch 26 的工作。

### 互動式證明：Lean 4（更窄的定理）

> **語法速讀（Lean 4）**：`def f (t : Int) : Int × Int × Int := ...` 定義函式，`×` 是有序組；`(x).1` 取第一個、`.2.1` 取第二個、`.2.2` 取第三個。`theorem 名稱 (t : Int) : 命題 := by tactic` 宣告定理並用 tactic 證明。`simp only [f]` 把 `f` 的定義展開；`split` 把 `if` 拆成兩種情況；`a <;> b` 表示「對 a 產生的每個子目標都做 b」；`omega` 是內建的整數線性算術決策程序（可處理除以常數、取餘數）。`decide` 把命題直接計算出真假。`#eval` 執行並印出結果。`Int` 的 `/`、`%` 在除數為正時向負無窮取整（本機 `#eval` 得 `-10 / 3 = -4`）。

不用 mathlib 的情況下，我們只證「三個人、權重相同」這個特例。這是互動式證明常見的現實：**你能證的定理，常常比你想證的窄。**

```lean
def split3 (t : Int) : Int × Int × Int :=
  (t / 3 + (if 0 < t % 3 then 1 else 0), t / 3 + (if 1 < t % 3 then 1 else 0), t / 3)

theorem split3_sum (t : Int) :
    (split3 t).1 + (split3 t).2.1 + (split3 t).2.2 = t := by
  simp only [split3]
  split <;> split <;> omega

theorem split3_fair (t : Int) :
    (split3 t).1 - (split3 t).2.2 ≤ 1 ∧ (split3 t).2.2 ≤ (split3 t).2.1
      ∧ (split3 t).2.1 ≤ (split3 t).1 := by
  simp only [split3]
  split <;> split <;> omega
```

`lean Alloc.lean` 印出兩個 `#eval`（`(334, 334, 333)`、`(-3, -3, -4)`）後以 exit 0 結束：兩個定理對**所有** `Int` 成立。B1 版 `split3B1 t = (t / 3 + t % 3, t / 3, t / 3)` 則是：

```
$ lean AllocB1.lean
(1, -1, -1)
AllocB1.lean:13:2: error: omega could not prove the goal:
No usable constraints found. You may need to unfold definitions so `omega` can see linear arithmetic facts ...
```

`omega` 失敗和 Dafny 一樣不構成反例，它的訊息甚至像是在說「定義沒展開」。我們在同一個檔案多寫了一條 `theorem split3B1_unfair : ¬ (... (-1) ...) := by decide`，並在檔尾用 `#print axioms` 確認它真的被接受了：Lean 印出 `'split3B1_unfair' does not depend on any axioms`（`split3B1_sum` 則是 `depends on axioms: [propext, Quot.sound]`，這兩個是 Lean 標準的公理；若定理被當成 `sorry` 接受，這裡會出現 `sorryAx`）。**不公平本身被證明了**。互動式證明器能證「錯」，但前提是你先知道反例在哪（這裡是 `#eval` 和前面三格告訴我們的 `-1`）。

### 設計層：這個性質不屬於這一格

`allocate` 是純函式：沒有狀態、沒有並行、沒有訊息。TLA+ 和 P 處理的是「多個行為者交錯執行時，系統狀態會不會走到壞地方」，例如兩個人同時結算同一筆帳。硬把一個純函式寫成 TLA+，TLC 會窮舉一個只有一步的狀態機，得到的保證不比 Kani 多，成本卻高。這一格留給 [Ch 28](./28-design-level-verification.md)，TLA+ 的基礎語法在 [SDD 課的 Ch 13](../spec_driven_development/13-formal-specs-tla-alloy.md) 已經教過，那邊用互斥鎖示範了 TLC 找反例的流程，Ch 28 接著在 tabsplit 的結算協定上做。**選錯格本身就是一種成本。**

## 底層機制：三種答案從哪裡來

```
 PBT              隨機抽輸入 → 執行 → 檢查        ──▶ 反例 或 「抽到的都過」
 CrossHair        符號輸入 → 逐路徑收集條件 → Z3   ──▶ 反例 或 「所有路徑確認」或 逾時
 Kani             程式 → goto-program → 展開到界限
                  → 位元級公式 → SAT（CaDiCaL）    ──▶ 反例（concrete playback）或 「界限內全部成立」
 Dafny            程式＋規格 → 驗證條件（VC）→ Z3  ──▶ 證過 或 「could not be proved」
 Lean             定理 → 人／agent 寫 tactic → 核心檢查器 ──▶ 證過 或 tactic 失敗
```

差別在**否定句怎麼得到**。PBT 和 CrossHair、Kani 都在找「讓性質為假的輸入」：找到就是反例，找不到時，PBT 只能說沒抽到，CrossHair、Kani 因為窮舉了它們定義的空間，可以說「這個空間裡沒有」。Dafny 走另一條路：把「程式 + 規格」翻成一條邏輯公式（verification condition），請 Z3 證它恆真。Z3 證不出來的原因可能是公式真的為假，也可能是公式涉及非線性算術或量詞、超出 Z3 的自動推理能力。Dafny 分不出兩者，所以只說「證不出」。Lean 更進一步，連證明的每一步都由你提供，核心檢查器（kernel）只負責確認每一步合法；這讓它能證任何數學上成立的東西，也讓「證不出」完全沒有診斷價值。

每一格還有一個**可信基礎（trusted base）**：你必須相信、但工具沒驗的東西。CrossHair 要相信它對 Python 內建型別的建模；Kani 要相信 Rust 翻譯和 Python 等價、相信界限夠大；Dafny 要相信 Z3 和 Dafny 編譯器；Lean 的可信基礎最小（kernel），但 `split3` 和 `tabsplit.allocate` 之間的對應完全靠人。這條「模型和程式是同一回事嗎」的縫，AWS 的工程師也被問過，下一節會看到他們的答案。

## 產業案例：原文怎麼說

**AWS 與 TLA+（Newcombe 等，CACM 2015 年 4 月）**。AWS 從 2011 年開始用形式化規格與模型檢查處理關鍵系統的設計問題。Lamport 網站上的 CACM 節錄版寫著：工程師已在 10 個大型複雜真實系統上用 TLA+（Lamport 註記：到刊出時增加到 14 個），7 個團隊在用；從入門到資深的工程師能在**兩到三週**內從零學會 TLA+ 並得到有用結果。DynamoDB 的一個資料遺失 bug，最短的錯誤軌跡有 **35 個**高階步驟。節錄版也收了文章裡最常被問的問題：可執行程式碼是否正確實作了驗證過的設計？作者的回答是「我們不知道」（"we do not know"）。2014 年 9 月的技術報告版有一張表，其中 S3 的容錯底層網路演算法是 804 行 PlusCal、找到 2 個 bug；DynamoDB 的複寫與群組成員系統是 939 行 TLA+、找到 3 個 bug。同一份報告也明說，形式化規格處理不了第二類問題：系統裡的回饋迴路造成的「浮現式效能劣化」。

這個案例告訴我們三件事：設計層的 bug 便宜的測試抓不到（35 步）；學習成本沒有傳說中高（2–3 週）；**模型與程式之間的縫，AWS 選擇接受而不是消除。**

**seL4（Klein 等，SOSP 2009）**：光譜最右端的價格標籤。8,700 行 C 加 600 行組合語言，證明約 20 人年、20 萬行 Isabelle。細節已在 [Ch 1](./01-verification-bottleneck.md) 整理，這裡不重抄。它的意義在本章是：這是「互動式證明、真正的 C 程式、完整功能正確性」三者同時成立時的成本。

**CompCert（Leroy，CACM 2009）**：一個用 Coq 寫成並證明「語意保持」（編譯後的程式行為與原始程式一致）的 C 編譯器。原文數字：整個 Coq 形式化與證明約 **42,000 行、約 3 人年**；以行數計，其中 14% 定義編譯演算法、10% 定義各語言的語意、**76% 是正確性證明本身**。原文也列出沒驗的部分：CIL 為基礎的 parser、組譯器、連結器，以及 Coq 的程式抽取與 OCaml 編譯器。兩年後，Yang 等人（PLDI 2011）用隨機程式產生器 Csmith 花了三年測 C 編譯器，向 11 個編譯器開發團隊回報超過 325 個先前未知的 bug，對 CompCert 的結論是：其他編譯器都有的 middle-end bug 在 CompCert 裡**不存在**；到 2011 年初它是唯一一個 Csmith 找不到 wrong-code 錯誤的編譯器，他們為此投入了約 6 個 CPU 年。可是 Csmith **確實**在 CompCert 找到了錯誤：6 個在未驗證的前端（例如有號比較被編錯），另有兩個來自 PowerPC 語意少寫了一條立即值寬度限制。證過的部分沒壞；沒證的部分和**規格本身的漏洞**壞了。這幾乎就是 Part 4 的全部教訓。

## Agent 讓寫證明變便宜之後

把 CompCert 的 76%（這是行數比例，不是工時比例，原文沒有拆工時）和 seL4 的「證明工時約實作五倍」放在一起看：右半邊光譜的成本，大頭很可能在**證明**，不在規格。這正是 LLM 最可能壓低的那一段。

**vericoding**（Bursuc 等，arXiv 2509.22908，2025 年 9 月）把這件事量化。他們定義 vericoding 為「從形式規格產生**經過形式驗證**的程式」，對比從自然語言產生可能有 bug 程式的 vibe coding。基準共 12,504 份形式規格（Dafny 3,029、Verus/Rust 2,334、Lean 7,141），其中 6,174 份是新題。摘要寫的成功率是 Dafny 82%、Verus 44%、Lean 27%；讀內文要注意三個條件：

- 這三個數字是**模型聯集**（model union）：任一模型解出就算，在實際評測的 2,161／2,166／2,361 題上算出（82.2%、44.3%、26.8%）。單一最佳模型分別是 claude-opus-4.1 的 67.5%（Dafny）、gpt-5 的 30.9%（Verus）、gpt-5 的 17.9%（Lean）。
- 「Dafny 驗證從 68% 進步到 96%」說的是另一件事：在 782 題的 DafnyBench 上，程式已經給定、只補證明，2024 年 6 月的 68%（Opus-3）到 Opus-4.1 的 89%，96% 又是模型聯集。
- **規格是輸入**。論文明說他們承認規格產生很重要，但這篇只處理實作與證明。成功的判準是驗證通過，**而且**通過他們的作弊檢查（擋 `assume(false)`、`sorry`、把 postcondition 改成 `ensures true`）。論文也承認抽查時發現少數規格允許平凡解。

所以成本曲線是這樣移動的（示意，不是量測）：

```
 每單位保證的成本
   ▲
   │ ●──── 寫證明（迴圈不變式、引理、tactic）──── agent 前
   │  ╲
   │   ╲  ○ agent 後：Dafny 這類高自動化語言降最多；Lean 仍貴
   │    ○
   │ ■━━━━━━━━━━━━ 寫規格、審規格、維持模型與程式一致 ━━━━━━━━━━━  agent 前後幾乎不變
   └──────────────────────────────────────────────────────────────▶ 光譜往右
     型別   契約   PBT   SMT   BMC   演繹   互動式
```

證明變便宜之後，瓶頸移到三個 agent 沒解決的地方：**規格對不對**（CompCert 的 PowerPC 語意漏洞、vericoding 的平凡解）、**模型和程式是不是同一回事**（AWS 的「我們不知道」）、**界限夠不夠**（Kani 的 i8）。[Ch 27](./27-verus-lean-spec-hacking.md) 專門處理第一個：當 agent 同時寫規格和證明時，它可以把規格寫弱讓證明通過，這叫規格駭客（specification hacking）。

## 對比與取捨：什麼時候值得往右走

| 訊號 | 往右走（SMT/BMC/演繹） | 留在左邊（PBT/契約/差分） |
|---|---|---|
| 性質能不能寫成短而穩定的數學式 | 能：總和、公平、不溢位、索引不越界 | 不能：「排序結果看起來合理」「UI 正確」 |
| 程式大小與變動頻率 | 小、核心、半年不太動（分帳、權限判斷、序列化） | 大、常改（每次改都要重證） |
| bug 的代價 | 錢、資料遺失、安全 | 可回滾、可觀測、影響小 |
| 工具能否直接吃你的語言 | Python → CrossHair；Rust → Kani/Verus；C → CBMC | 要另寫翻譯時，翻譯本身就是新的 bug 來源 |
| 輸入空間 | 有窮舉價值的邊角（負數、邊界、交錯） | 已被 PBT 高機率覆蓋的平凡空間 |
| 問題在設計還是程式 | 並行協定、重試、故障恢復 → 設計層（TLA+/P） | 純函式 → 程式層 |

我們的經驗法則：**先用 PBT 找反例，PBT 找不到了再用 CrossHair/Kani 窮舉一個有界的空間，只有在「這段程式要活很久、而且錯了很貴」時才上 Dafny/Lean。**理由是成本的形狀：PBT 和 CrossHair 用同一份 property 或契約，往右一格幾乎不用多寫東西；Kani 要一份翻譯和 harness；Dafny 要重寫程式加引理；Lean 要你定義模型並證明它。

## 在 tabsplit 上：抓到什麼、漏掉什麼

實測對象：`lab/ch23/py/tabsplit/`（`tabsplit` 原始碼的副本）。**只有 Hypothesis 與 CrossHair 跑在 tabsplit 本身的 Python 上**；Kani、Dafny、Lean 驗的是我們手寫的翻譯，它們抓到的是「翻譯裡的 B1」。

| 編號 | 結果 | 說明 |
|---|---|---|
| **B1** | **抓到**（Hypothesis、CrossHair 在 tabsplit 副本上；Kani、Dafny、Lean 在翻譯上） | 只在規格**含公平性**時。只寫「總和不變」時五格全部通過，Dafny 甚至在任意人數下證過 |
| B1 的變體 | **漏掉** | `allocate(1 USD, [0,1,1])` 回傳 `[1, 0, 0]`：權重 0 的人拿到零頭（`run.sh` 第 6 節）。總和與公平都成立，docstring 沒說「權重 0 不分錢」，所以沒有任何一格會報。規格沒寫的，形式化方法也不會替你想到 |
| B2–B8 | 本章未嘗試 | 本章只寫了 allocate 的規格。後面各章的實測：CrossHair 抓到 B5（Ch 24），但 B2、B8 因 CrossHair 本身的誤報、B6、B7 因字串路徑太多而漏掉（Ch 24）；B3 由差分測試抓到（Ch 20）；這裡**不算實測漏掉** |
| B9–B12 | 不在這條光譜的射程內 | `eval`、import 方向、不存在的依賴、同義反覆的測試，都不是「輸入 → 輸出」的性質；它們屬於 Part 2 的確定性護欄與 Ch 17 |

這張表和 Part 3 各章的表形狀很像：**一個工具抓到哪幾號，幾乎完全由「有沒有人寫下對應的規格」決定。**形式化方法把「抓到」從機率變成保證，但沒有把「寫規格」變得不需要。

## 踩雷集錦

1. **以為「證過」就是「程式對」**：本章 Dafny 在任意人數下證過了 B1 版的總和。B1 仍然在。證明只對你寫下的 `ensures` 負責；規格漏了公平性，證明越強，你越放心地上線一個錯的程式。審證明之前先審規格（Ch 27）。
2. **把「證不出來」當成「有 bug」或反過來**：Dafny 的 `could not be proved` 和 Lean 的 `omega could not prove the goal` 都不是反例。本章的修正版在沒寫迴圈不變式時，印出的就是和 B1 版同一句 `could not be proved`。遇到證不出時，先用 PBT 或 CrossHair 在同一份規格上找反例；找到了是 bug，找不到再補引理。
3. **忘了界限，把 Kani 的 SUCCESSFUL 讀成「所有輸入」**：本章的 Kani 證明只涵蓋 3 個人、金額 −128 到 127。i64、i16 版本各跑了約 10 分鐘都沒結束，於是我們縮到 i8；這是合理的工程取捨，但報告裡要寫出界限。agent 遇到 Kani 太慢時，很可能默默縮小界限或加 `kani::assume`，然後回報「驗證通過」。
4. **翻譯時改了語意**：Python 的 `//` 向負無窮取整，Rust 的 `/` 向零取整。照字面翻譯的 Rust 版在負金額上和 Python 行為不同，Kani 證過的是另一支程式。本章用 `div_euclid` 對齊；Dafny、Lean 的 `/` 剛好和 Python 一致，但那是因為我們查過，不是因為巧合會一直發生。
5. **在錯的格子上花錢**：把純函式寫成 TLA+、把分散式協定丟給 Kani，兩者都能跑出結果，但保證不比便宜的工具多。先問「錯誤是發生在一次呼叫的輸入輸出，還是多個行為者的交錯」，再選格子。

## 進階：再往深一層

**光譜不是一條線，是可以疊的。**CompCert 用 Coq 證編譯器，再被 Csmith 這種隨機測試打；AWS 用 TLA+ 驗設計，程式那一側仍靠測試。實務上最常見的組合是：同一份契約先拿去跑 PBT（快、找反例），再拿去跑 CrossHair（窮舉小範圍），關鍵模組另寫 Dafny 或 Verus 版。CrossHair 0.0.117 還有 `diffbehavior` 子命令（`crosshair --help` 列得到），用符號輸入找兩個函式行為不同的地方，等於把 [Ch 20](./20-differential-testing.md) 的差分測試搬到符號執行上（本章未實跑）。

**把證明放進 agent 迴圈。**證明器是一個極嚴格、輸出確定的 oracle：Dafny 失敗時告訴你哪一條 `ensures` 在哪一條路徑上不成立，這比測試失敗更適合回饋給 agent。風險也很具體：agent 可以改規格、加 `assume`、用 `sorry`。vericoding 論文擋這些作弊的方法（禁止改規格、檢查繞過語法）可以直接搬進你的 hook，Ch 26 會實作這個迴圈，Ch 27 會讓 agent 實際試著鑽漏洞。

**往下讀的方向。**想理解 SMT solver 為什麼對非線性算術無能為力，讀 Ch 24 和 [security/symex_taint 課的 SMT 章](../../security/symex_taint/05-path-constraint-to-smt.md)；想看位元寬度怎麼變成 SAT 子句，讀 Ch 25。

## 動手練習

1. 本章說 `len(ws) <= 3` 會確認、`<= 5` 不會。把上限改成 `<= 4`，用同一個 `--per_condition_timeout=30` 重跑 `fixed_sum_and_fair`，找出在你的機器上「確認」與「未確認」的分界。再把逾時加倍，分界移動了多少？
2. 在 `rs/src/lib.rs` 的 `allocate_b1` 裡把 `div_euclid` 換成 `/`，重跑 `b1_sum_and_fair` 和 `fixed_sum_and_fair`。修正版現在還證得過嗎？反例的 `total` 有什麼共同點？
3. 替 docstring 補一條規則「權重為 0 的人一律拿 0」，把它加進 Hypothesis、CrossHair、Kani 三份規格。B1 版和修正版各自過不過？
4. 在 `Alloc.lean` 裡把 `split3` 的 `if 1 < t % 3` 改成 `if 0 < t % 3`，看 `split3_sum` 和 `split3_fair` 哪一條先失敗，再用 `#eval` 找出具體的 `t`。

## 本章重點整理

- 形式化方法是一條光譜：越往右，保證的範圍越大，但驗的越常是你另寫的翻譯或模型，人要介入得越深。
- 每一種工具回答三種答案之一：反例、在某範圍內的證明、不知道。只有反例可以直接當 bug；「證不出來」不是反例。
- 同一個性質在 PBT、CrossHair、Kani、Dafny、Lean 上驗的其實是五個不同的命題；比較時要連範圍一起說。
- 產業案例的共同點：證過的部分很少壞，壞的是未驗證的部分、規格的漏洞、模型與程式之間的縫（CompCert 的前端與 PowerPC 語意、AWS 的「我們不知道」）。
- agent 壓低的是寫證明的成本（vericoding：Dafny 模型聯集 82.2%）；寫規格、審規格、對齊模型與程式的成本沒變，瓶頸移到那裡。

## 自我檢核

- [ ] 不看本章，畫出八格光譜，並替每一格說出「保證的範圍」和「驗的是程式還是模型」
- [ ] 同事說「我們的 allocate 已經用 Dafny 證過了，可以上線」，你要問他哪三個問題？
- [ ] 用自己的話解釋，為什麼 CrossHair 和 Kani 能給反例，Dafny 卻只能說「證不出來」
- [ ] 說出 CompCert 被 Csmith 找到的錯誤落在哪兩類地方，以及這對「讓 agent 寫證明」意味著什麼
- [ ] vericoding 的 82% 是在什麼條件下算出來的？如果有人拿它說明「agent 已經會寫驗證過的程式」，哪裡說過頭了？
- [ ] 想一個你工作中的模組，用「對比與取捨」那張表判斷它該停在光譜的哪一格，並說出理由

## 延伸閱讀

### 論文

- **[Use of Formal Methods at Amazon Web Services](https://6826.csail.mit.edu/2019/papers/formal-methods-amazon.pdf)**（2014 年 9 月技術報告）與 **[Lamport 的 CACM 節錄版](https://lamport.azurewebsites.net/tla/amazon-excerpt.html)** — Newcombe, Rath, Zhang, Munteanu, Brooker, Deardeuff；正式版刊於 CACM 58(4), 2015（DOI 10.1145/2699417）
  - **核心貢獻**：大型雲端公司在生產系統上用 TLA+ 的第一手報告：找到什麼 bug、學習成本、什麼做不到
  - **讀哪裡**：技術報告的系統表格與 DynamoDB 一節；「What Formal Specification Is Not Good For」一節；節錄版的「Most Frequently Asked Question」
  - **和本章的關聯**：設計層模型檢查那一格的價格與限制；Ch 28 會再回來。前提知識：知道狀態機是什麼即可
- **[Formal verification of a realistic compiler](https://xavierleroy.org/publi/compcert-CACM.pdf)** — Xavier Leroy，CACM 52(7)（2009）
  - **核心貢獻**：用 Coq 寫並證明一個真的能用的 C 編譯器，說明「語意保持」怎麼定義、證明怎麼分層
  - **讀哪裡**：第 2 節（信任編譯器的幾種做法）、第 3 節的 Figure 1（哪些 pass 有驗、哪些沒驗）、結尾的工作量與可信基礎
  - **和本章的關聯**：以行數計 76% 證明、24% 規格與演算法的比例，是本章成本曲線的依據。前提知識：知道編譯器有前端、中端、後端
- **[Finding and Understanding Bugs in C Compilers](https://users.cs.utah.edu/~regehr/papers/pldi11-preprint.pdf)** — Yang, Chen, Eide, Regehr，PLDI（2011）
  - **核心貢獻**：Csmith 隨機產生無未定義行為的 C 程式，三年找到 325 個以上的編譯器 bug
  - **讀哪裡**：第 3.1 節的「Testing CompCert」一段（不到一頁）
  - **和本章的關聯**：證明與測試互補的最好案例；證過的地方沒壞，規格與未驗證部分壞了
- **[A benchmark for vericoding: formally verified program synthesis](https://arxiv.org/abs/2509.22908)** — Bursuc 等，arXiv（2025）
  - **核心貢獻**：12,504 份 Dafny/Verus/Lean 規格的基準，量測 LLM 從規格產生「程式＋證明」的成功率
  - **讀哪裡**：摘要、第 3.3 節的驗證與作弊檢查、第 4.1 節與 Table 3（注意 model union 與單一模型的差別）
  - **和本章的關聯**：成本曲線那一節的數字來源；Ch 26 會實際跑一個小型 vericoding 迴圈。前提知識：讀過本章 Dafny 一節

### 官方文件

- **[CrossHair — Kinds of Contracts](https://crosshair.readthedocs.io/en/latest/kinds_of_contracts.html)**
  - **讀哪裡**：PEP 316、icontract、deal 三種契約寫法的對照
  - **學到什麼**：同一份契約怎麼在 Ch 21（執行期）與本章（符號執行）之間共用。前提知識：Ch 21
- **[Kani Rust Verifier 文件](https://model-checking.github.io/kani/)**
  - **讀哪裡**：「Tutorial」的 first steps 與 bounded verification 兩頁
  - **學到什麼**：harness、`kani::any`、`kani::assume`、unwind 的正式定義；為什麼「界限」是 Kani 結果的一部分
- **[Dafny Reference Manual](https://dafny.org/latest/DafnyRef/DafnyRef)** 與 **[Theorem Proving in Lean 4](https://lean-lang.org/theorem_proving_in_lean4/)**
  - **讀哪裡**：Dafny 手冊的 method specification 與 lemma 章節；Lean 書的「Tactics」一章
  - **學到什麼**：本章兩段語法速讀的完整版；Ch 26、27 會假設你讀過其中一份的入門部分

光譜畫好了，接下來從中段最自動、也最接近真正程式碼的那一格開始：把 SMT solver 打開來看，它怎麼把「找反例」變成解方程式，又在哪裡卡住。

→ [Ch 24 SMT 與符號執行：Z3、CrossHair](./24-smt-symbolic-execution.md)

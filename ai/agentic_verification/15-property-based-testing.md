# Ch 15 — Property-based testing：Hypothesis、fast-check、proptest

> **目標**：看懂 property-based testing（PBT）的四個零件——產生器（generator / strategy）、縮小（shrinking）、反例資料庫、seed——各自在底層怎麼運作；能用 Hypothesis、fast-check、proptest 對同一個 `allocate` 寫出同一條 property，讀懂三者的失敗報告並重現反例；知道為什麼 Hypothesis 每次都縮到同一個最小反例，而另外兩個會停在不同的「局部最小」；最後在 `tabsplit` 上實測 PBT 抓到哪幾號 bug、哪一號只是「有時候」抓到。

> **環境**：Hypothesis 6.170.35（pytest 9.2.0、Python 3.13.16）、fast-check 4.11.0（Node 26.11.0 直接執行 `.ts`，另用 Vitest 5.1.2 跑一次）、TypeScript 6.0.3（只做型別檢查）、proptest 1.12.0（Rust 1.100.1，`Cargo.toml` 釘 `=1.12.0`），macOS 26.6 arm64，2026-12-09 實跑。範例在 [`lab/ch15/`](./lab/ch15/)，`bash lab/ch15/run.sh` 重現本章每一段輸出；Hypothesis 的資料庫一律放 `/tmp/av-scratch/ch15/hyp`。哪些輸出每次會變、哪些固定，在各節標出。

## 為什麼需要這個？

`tabsplit` 的 10 個範例測試全過，可是 `allocate(Money(1001,"USD"), [1,1,1])` 會分出 `[335, 333, 333]`。範例測試的極限（[Ch 14](./14-limits-of-example-tests.md) 的主題）在這裡很具體：寫測試的人想到 `900/3` 和 `1000/[3,1]`，沒想到「除不盡、而且有三個人以上」。agent 寫測試時更糟，它挑的輸入常常就是它實作時心裡想的那幾個。

PBT 換一個問法：不列舉輸入，改成描述**輸入長什麼樣子**（任意金額、任意 1–50 個權重）和**輸出必須滿足什麼關係**（同權重的人最多差 1），讓工具去產生幾百個輸入。這個想法的源頭是 Claessen 與 Hughes 2000 年在 ICFP 發表的 QuickCheck。論文裡預設每條 property 跑 100 個隨機輸入，並且自己承認「100 is a rather arbitrary number」；論文也已經提醒產生器的分布會騙人：一條關於有序串列插入的 property 顯示 `OK, passed 100 tests`，用 `collect` 一看，只有 19 個輸入的串列長度超過 1。這兩件事本章都會在 `tabsplit` 上重演。

QuickCheck 原始論文的工具本身還沒有內建縮小（shrinking）。它在第 5.4 節的案例研究裡記錄了一個使用者的擴充：Andy Gill 發現反例常常大到看不懂，於是在 `Arbitrary` 類別加了一個 `smaller :: a -> [a]`，找到反例後試著換成更小、但相似的值，「in some cases much smaller counterexamples were found」。這就是後來依型別縮小的雛形。把大反例縮成小反例，也是各家實作後來差最多的地方。本章的主線就是：**同一條 property，三個工具都找得到 bug，但交給你的反例長得不一樣，下次能不能重現的方式也不一樣。**對 agent 迴圈來說這很重要，因為反例是你要貼回給 agent 的東西，它越小、越穩定，agent 越不會修錯地方。

## 先建立直覺

把 PBT 想成一個很勤勞、但會整理報告的實習生：

```
 產生器（strategy）          property（判斷式）
 「任意金額、1–50 個權重」 ──▶ 「同權重的人最多差 1」 ──▶ 通過 → 再產生下一個（預設 100 個）
        ▲                               │
        │                               ▼ 失敗：minor=533, ws=[2,2,8,7,10,0,6,10,...]（16 個）
        │                        ┌─────────────┐
        └──── 換個更簡單的輸入 ──│  縮小       │ 反覆嘗試「更簡單、但仍然失敗」的輸入
                                 └──────┬──────┘
                                        ▼
                          報告：minor=-1, ws=[1, 1, 1]
                                        │
                ┌───────────────────────┼────────────────────────┐
                ▼                       ▼                        ▼
        反例資料庫（下次先重播）   seed／重播字串（換台機器重現）   @example（寫死成回歸測試）
```

找到 bug 靠的是產生器；讓 bug 好讀靠的是縮小；讓 bug 不會「下次跑就不見」靠的是最下面那一排。這四塊在三個工具裡的設計都不同，本章逐塊拆開。

> 如果你對「property 是一種 oracle」還不熟，先回看 [Ch 2 的「Barr 的四類 oracle」](./02-verification-validation-oracle.md)：property 屬於 specified oracle，它只檢查一條關係，不需要知道正確答案是多少。怎麼從規格挖出好的 property 是 [Ch 16](./16-finding-properties.md) 的主題；本章的 property 直接照 `allocate.py`、`settle.py` 的 docstring 逐條翻。

## 第一個 property：Hypothesis 在 tabsplit 上

`lab/ch15/tabsplit/` 是 `tabsplit` 的副本，測試寫在 `lab/ch15/py/test_props.py`。

> **語法速讀（Python）**：`@given(a, b)` 是裝飾器（decorator），寫在函式上一行，把下面的測試函式包起來：Hypothesis 會從產生器 `a`、`b` 各抽一個值，當成參數呼叫它很多次。`st.integers(min_value=..., max_value=...)` 產生範圍內的整數，`st.lists(x, min_size=..., max_size=...)` 產生元素來自 `x` 的串列。`.filter(f)` 丟掉 `f` 回傳假的值，`.map(f)` 把產生出來的值再轉換一次。`lambda ws: sum(ws) > 0` 是匿名函式。`[*xs, -sum(xs)]` 把 `xs` 展開後再接一個元素。`1_000_000` 裡的底線只是千分位，等於 `1000000`。`assert 條件, 訊息` 不成立時丟 `AssertionError`。

```python
amounts = st.integers(min_value=-1_000_000, max_value=1_000_000)
weights = st.lists(st.integers(min_value=0, max_value=10), min_size=1, max_size=50).filter(
    lambda ws: sum(ws) > 0
)

@given(amounts, weights)
def test_total_preserved(minor: int, ws: list[int]) -> None:
    """規格 1：分出去的總和等於原金額。"""
    shares = allocate(Money(minor, "USD"), ws)
    assert sum(s.minor for s in shares) == minor

@given(amounts, weights)
def test_equal_weights_differ_by_at_most_one(minor: int, ws: list[int]) -> None:
    """規格 2、3：權重相同的人最多差 1 個最小單位（負數也一樣）。"""
    shares = allocate(Money(minor, "USD"), ws)
    for w in set(ws):
        group = [s.minor for s, wi in zip(shares, ws) if wi == w]
        assert max(group) - min(group) <= 1, (w, group)

# 淨額表：先隨機產生前 N 個人，最後一個人補上「讓總和歸零」的金額
balances = st.lists(st.integers(min_value=-1000, max_value=1000), min_size=1, max_size=8).map(
    lambda xs: {f"p{i}": v for i, v in enumerate([*xs, -sum(xs)])}
)

@given(balances)
def test_settle_every_transfer_positive(b: dict[str, int]) -> None:
    """settle 規格 2：每筆轉帳金額都大於 0。"""
    for t in settle(b):
        assert t.minor > 0, t
# ...（另外兩條：test_settle_balances_out、test_settle_at_most_n_minus_1，見檔案）
```

> **語法速讀（shell）**：`A=x B=y 指令` 只對這一個指令設定環境變數；`&&` 表示前一個成功才執行下一個。`PYTHONPATH` 告訴 Python 去哪裡找 `tabsplit` 套件（這裡指到副本），`HYPOTHESIS_STORAGE_DIRECTORY` 是 Hypothesis 6.170.35 原始碼 `configuration.py` 讀的變數，決定 `.hypothesis/` 資料夾放哪。`--hypothesis-seed=0` 是 Hypothesis 的 pytest 外掛提供的選項。

```
$ cd lab/ch15/py && PYTHONPATH=../tabsplit/src HYPOTHESIS_STORAGE_DIRECTORY=/tmp/av-scratch/ch15/hyp \
    python -m pytest -q --hypothesis-seed=0 test_props.py
.F..F                                                                    [100%]
...
E           AssertionError: (1, [1, -1, -1])
E           Failing test case: test_equal_weights_differ_by_at_most_one(
E               minor=-1,
E               ws=[1, 1, 1],
E           )
...
E           AssertionError: Transfer(src='p2', dst='p1', minor=0)
E           Failing test case: test_settle_every_transfer_positive(
E               b={'p0': 1, 'p1': 1, 'p2': -1, 'p3': -1},
E           )
...
2 failed, 3 passed in 0.54s
```

五條 property，三條過、兩條掛。逐條看它們在說什麼：

- **總和不變（過）**。這是 agent 最常先寫的那條，也是 `tabsplit` 現有測試已經在驗的那條。B1 不違反它：零頭全塞給第一人，總和照樣對。property 寫錯條，PBT 跑一百萬次也抓不到。
- **同權重差 ≤ 1（掛，B1）**。反例是 `minor=-1, ws=[1,1,1]`：Python 的 `-1 * 1 // 3` 是 `-1`（向負無窮取整，見 [Ch 0](./00-environment-setup.md)），三人各 `-1`，總和差 `+2`，全給第一人，變成 `[1, -1, -1]`。這比 `1001/3` 那個例子更小，也更刺眼：退款 1 分錢，第一個人反而**收到** 1 分。
- **每筆 > 0（掛，B5）**。四個人、兩對互相抵銷：`p0` 和 `p2` 同時歸零時，程式只前進一邊，下一輪產生一筆 0 元轉帳。
- **轉完歸零、筆數 ≤ 非零人數 − 1（都過）**。0 元轉帳不改變任何人的淨額，所以「歸零」抓不到 B5。筆數那條也抓不到，而且不是運氣：`settle` 的迴圈每一輪恰好前進一個指標，最多跑「債務人數 + 債權人數 − 1」輪，B5 多出的那筆 0 元轉帳剛好被這個上限吸收。三條規格只有一條能看見 B5。

## 底層機制：它是怎麼運作的？

### 產生器：不是均勻亂數，是一串「選擇」

Hypothesis 的產生器不直接產生值。每個 strategy 在抽值時，向底層引擎要一連串**選擇**（choice）：抽一個整數、決定串列要不要再多一個元素、抽一個布林值……值是從這串選擇「算」出來的。這串選擇叫 choice sequence，是 Hypothesis 一切機制的核心：縮小縮的是它，資料庫存的也是它。

這串選擇不是均勻抽的。讀 6.170.35 的 `internal/conjecture/providers.py` 可以看到兩件會影響「找不找得到 bug」的事：

1. **常數池**：每次抽整數時，有 `p=0.05` 的機率不走一般的亂數，改從常數池挑一個值。常數池分兩份：Hypothesis 內建的一批邊界值，和**從你的原始碼裡收集的字面常數**。收集的範圍是非 site-packages、而且看起來不像測試檔（路徑含 `test`/`tests` 目錄、檔名 `test_*` 或 `*_test`）的模組。我們的 `api.py` 被收進去的常數包括 `200`、`404` 和字串 `'8731'`。
2. **filter 是重抽，不是魔法**：`.filter()` 不合格就重抽，重抽幾次還不行就放棄這個輸入，算成 invalid。

第 2 點用 `--hypothesis-show-statistics` 看得到（輸出節錄；秒數每次不同）：

```
test_props.py::test_total_preserved:
  - during generate phase (0.05 seconds):
    - 100 passing, 0 failing, and 19 invalid test cases
    - Events:
      * 8.40%, Retried draw from ListStrategy(integers(0, 10), ...).filter(lambda ws: sum(ws) > 0) to satisfy filter
      * 5.04%, gave up because: Aborted test because unable to satisfy ListStrategy(...).filter(...)
...
test_props.py::test_equal_weights_differ_by_at_most_one:
  - during generate phase (0.02 seconds):
    - 5 passing, 10 failing, and 7 invalid test cases
  - during shrink phase (0.07 seconds):
    - 65 passing, 13 failing, and 9 invalid test cases
    - Tried 87 shrinks of which 18 were successful
```

權重範圍 `0..10` 裡，全 0 的短串列出現得不少，所以 119 次嘗試裡有 19 次被 filter 丟掉。這個比例還能接受；踩雷集錦第 2 條會看到一個丟掉 99% 的例子。

第 1 點的影響可以量。`lab/ch15/py/rate_test.py` 拿同一條 property、`seed` 0 到 49 各跑一次（每次 100 個輸入、不用資料庫），數有幾個 seed 抓到 bug；再把**同一份檔案**改名成 `rate.py` 跑一次：

```
== rate_test.py（檔名像測試檔，Hypothesis 不收集它的常數）
B1 公平性（amounts, weights）: 50/50 個 seed 抓到
B5 每筆 > 0（淨額 -1000..1000）: 10/50 個 seed 抓到
B5 每筆 > 0（淨額 -3..3）: 50/50 個 seed 抓到
== 同一份程式改名成 rate.py（它的常數 ±1000、±1000000 會進常數池）
...
B5 每筆 > 0（淨額 -1000..1000）: 14/50 個 seed 抓到
```

三個結論。B1 很好找：只要三個以上同權重的人、金額除不盡，隨便抽都中。B5 難找：要兩個人的淨額**剛好**同時歸零，在 `-1000..1000` 裡均勻抽很少撞上，只有 10/50 的執行抓到，把範圍縮到 `-3..3`，碰撞變常見，50/50。改檔名讓 10 變 14——注意，[Ch 40](./40-statistics-under-nondeterminism.md) 用 Fisher 檢定算過，10/50 對 14/50 的 p ≈ 0.48，而且兩組用的是同一批 seed（成對資料），光憑這個數字分不出是效果還是雜訊；機制上的解釋是 `rate.py` 裡的 `±1000` 進了常數池，產生器更常抽到相同的邊界值。**同一個 seed、同一個產生器，換個檔名，抽出來的輸入就不同**；後面講 seed 時會再用到這件事。

### 縮小：在 choice sequence 上找「更短、更小」

失敗之後，Hypothesis 進入 shrink phase。`lab/ch15/py/trace_shrink.py` 記下每一次失敗的輸入，印出第一個和最後一個：

```
== seed 0
第一個反例：第 5 次呼叫，minor=533，ws=[2, 2, 8, 7, 10, 0, 6, 10, ...]（16 個）
縮小之後  ：minor=-1，ws=[1, 1, 1]
總呼叫 94 次，其中失敗 24 次
== seed 1
第一個反例：第 1 次呼叫，minor=-262，ws=[2, 2, 5, 9, 2]
縮小之後  ：minor=-1，ws=[1, 1, 1]
...
== seed 3
第一個反例：第 1 次呼叫，minor=1000000，ws=[10, 4, 10, 0, 7, 4]
縮小之後  ：minor=-1，ws=[1, 1, 1]
總呼叫 66 次，其中失敗 14 次
== seed 0..29
 30 個 seed 縮小到 (minor, ws) = (-1, [1, 1, 1])
```

起點五花八門，終點完全一樣。原因在 `shrinker.py` 的 `sort_key`：兩串選擇比「誰比較簡單」，先比長度（越短越簡單，代表產生時做的決定越少），一樣長再逐項比每個選擇的「複雜度索引」。整數的索引是以 0 為中心的鋸齒順序 `0, 1, -1, 2, -2, …`，所以 `-1`（索引 2）比 `2`（索引 3）簡單——這就是報告給 `-1` 而不是 `2` 的原因。這個順序叫 shortlex。縮小器反覆跑一組 shrink pass（刪掉一段選擇、把某個選擇調小、把兩個數一起調整……），只接受「shortlex 更小、而且**用同一種方式失敗**」的候選，直到所有 pass 都推不動為止。

其中一個 pass 對本例特別關鍵：`minimize_duplicated_choices`，它找出重複出現的值，**一起**往下調。`ws=[2,1,2]` 要變成 `[1,1,1]`，兩個 `2` 必須同時變，單獨改任何一個，同權重群組就拆散、測試就通過。後面會看到，沒有這種 pass 的工具會卡在 `[2,1,2]`。（我們從原始碼看到這個 pass 存在、docstring 描述的正是這種情況；沒有逐步追蹤每個 seed 是哪個 pass 推動的。）

### 為什麼不依型別縮小

QuickCheck 後來內建的縮小延續 Gill 的做法，掛在型別上：Haskell 的 `Arbitrary` 類別有一個 `shrink :: a -> [a]`，給一個值，列出它「下一步更小」的候選。它只看型別，不知道這個值是怎麼產生出來的。QuickCheck 的文件自己也提醒，用通用 shrinker 時，如果型別有特殊不變量，要確認縮小不會破壞它。

`settle` 正好有這種不變量：淨額表總和必須是 0，否則直接丟 `ValueError`。`lab/ch15/py/naive_shrink.py` 寫了一個依型別縮小的對照組（只看 `dict[str, int]`：刪鍵、把值換成 0、一半、往 0 靠 1），從一個 Hypothesis 實際產生過的 B5 反例開始：

```
起點：{'p0': 574, 'p1': 88, 'p2': -6, 'p3': -564, 'p4': 54, 'p5': 819, 'p6': 202, 'p7': 6, 'p8': -1173}，失敗原因 AssertionError
天真縮小後：{'p8': -1}，總和 -1，失敗原因 ValueError
```

縮著縮著，總和不再是 0，失敗原因從「0 元轉帳」**滑**成「輸入不合法」。這叫 slippage：你要找的 bug 被縮成一個你不在乎的錯誤。Hypothesis 不會這樣，原因有兩個。第一，它縮的是選擇，不是值；縮小後的選擇仍然經過同一個 `.map(lambda xs: ... -sum(xs))`，產生出來的淨額表**結構上**就保證總和為 0。第二，縮小器只接受同一種失敗（`Shrinker` 的 docstring 寫明比對的是 `interesting_origin`，也就是例外型別與位置）。MacIver 在〈Integrated vs type based shrinking〉用 `integers().map(lambda x: x * 2)` 的例子講同一件事；MacIver 與 Donaldson 的 ECOOP 2020 論文把這套「透過產生來縮小」的做法和 C-Reduce、delta debugging 這類外部縮小器比較，論點是縮小後的每個輸入都是產生器本來就產生得出來的，所以大致避開了輸入合法性的問題。

### 反例資料庫：存的是選擇，不是值

不設定時，Hypothesis 把失敗存在目前目錄的 `.hypothesis/examples`（6.170.35 的 `settings.database` docstring）。下次跑同一個測試，先重播資料庫裡的反例。`trace_shrink.py db` 對同一個資料庫目錄跑兩次（不固定 seed，第一次的起點每次不同）：

```
== 第 1 次
第一個反例：第 1 次呼叫，minor=1472，ws=[4, 2, 6, 0, 4, 4, 2, 7, ...]（21 個）
縮小之後  ：minor=-1，ws=[1, 1, 1]
總呼叫 170 次，其中失敗 53 次
== 第 2 次
第一個反例：第 1 次呼叫，minor=-1，ws=[1, 1, 1]
縮小之後  ：minor=-1，ws=[1, 1, 1]
總呼叫 2 次，其中失敗 2 次
== 資料庫內容
04e6b3400353b141/ 2 個檔案
978fa561618f1f72/ 1 個檔案
e9389a2f0ca98fab/ 45 個檔案
978fa561618f1f72 -> (-1, True, 1, True, 1, True, 1, False)
```

第二次第一個呼叫就是最小反例，總共 2 次（重播一次、最後回報時再跑一次）。資料庫是一個「鍵 → 值集合」的目錄：鍵是測試函式的雜湊，每個值一個檔案。三個子目錄分別是主語料庫（每個 bug 一筆、已縮小）、次語料庫（縮小過程中失敗過的中間輸入，45 筆，數量每次不同）、以及記錄所有鍵的索引。用 `choices_from_bytes`（內部函式）解開主語料庫那 12 個位元組，就是 choice sequence：`-1`（金額），然後「還有下一個元素嗎？是 → 1」三次，最後「否」。

這帶出資料庫的兩個性質。它依賴產生器的結構：你改了 strategy，舊的選擇可能解讀成另一個值，甚至不合法（不合法就被刪掉）。它的鍵是測試函式的雜湊：Hypothesis 官方〈Replaying failed tests〉明說升版或改測試程式都可能讓舊紀錄失效。所以資料庫是**加速器，不是回歸測試**；要永久留住一個反例，寫成 `@example`。

### seed、derandomize 與 CI profile

讀 6.170.35 的 `core.py`，每次執行用哪個亂數來源的優先順序是：`@seed(n)` → `settings(derandomize=True)`（用測試函式的雜湊當 seed）→ pytest 的 `--hypothesis-seed` → 隨機。兩個容易踩的細節，都來自原始碼：`@seed` 會順手把 `database` 設成 `None`；`--hypothesis-seed` 也會讓資料庫鍵變成 `None`。也就是說，**固定 seed 時不讀也不寫資料庫**。

另一個細節：只要環境變數 `CI` 有設定（任何值），Hypothesis 自動切到內建的 `ci` profile——不只 `CI`，`GITHUB_ACTIONS=true` 等十幾個 CI 平台變數也會觸發（見 6.170.35 原始碼的 `_CI_VARS`；[Ch 41](./41-ci-layered-gates.md) 實測在 Actions 上光 unset `CI` 不夠，要另外註冊一個 `derandomize=False` 的 profile）。`_settings.py` 的 docstring 列出它的內容：

```python
ci = settings.register_profile(
    "ci",
    parent=default,
    derandomize=True,
    deadline=None,
    database=None,
    print_blob=True,
    suppress_health_check=[HealthCheck.too_slow],
)
```

`CI=1` 跑兩次 `test_props.py`：

```
== 第 1 次
1 failed, 4 passed in 0.48s
You can reproduce this test case by temporarily adding @reproduce_failure('6.170.35', b'AEH/AUEBAUEBAUEBAA==') as a decorator on your test function
== 第 2 次
1 failed, 4 passed in 0.55s
You can reproduce this test case by temporarily adding @reproduce_failure('6.170.35', b'AEH/AUEBAUEBAUEBAA==') as a decorator on your test function
```

注意是 **1 failed**：B1 兩次都抓到，B5 兩次都**沒**抓到。derandomize 讓每次執行都從同一個 seed 出發，B5 在這個 seed 下剛好落在大約八成的「抓不到」裡，於是 B5 那條 property 在 CI 上每次都綠得一模一樣。可重現換來的代價是盲點也被固定。`@reproduce_failure` 那串 blob 就是 choice sequence 的編碼，第一個參數釘死版本，官方文件明說它不保證跨版本穩定，只適合暫時貼上去在本機重現。

另外，Hypothesis 在 pytest 下找到失敗時，會在儲存目錄的 `patches/` 寫一份 patch，內容是把反例加成 `@example(...).via('discovered failure')`。這是把反例轉成永久回歸測試最省事的路。

## 三種語言的同一個 property

### fast-check（TypeScript）

`lab/ch15/ts/allocate.ts` 是逐行翻過來的 port：Python 的 `//` 被翻成 `Math.trunc(a / b)`，這是 agent 翻譯時最常見的寫法，也是 [Ch 0](./00-environment-setup.md) 提過的語意差異（向零取整）。

> **語法速讀（TypeScript）**：`import fc from "fast-check"` 匯入套件；Node 會往上層目錄找到 `lab/node_modules`。`fc.integer({ min, max })`、`fc.array(x, { minLength, maxLength })` 是產生器（fast-check 叫 arbitrary），`.filter` 和 Python 版同義。`fc.property(a, b, (t, ws) => ...)` 組出 property，箭頭函式回傳 `false` 或丟例外都算失敗。`fc.assert(prop, { seed })` 執行並在失敗時丟例外；`fc.check` 不丟例外，回傳結果物件。`new Set(ws)` 是去重後的集合，`...group` 把陣列展開成參數。`as const` 讓 TypeScript 把陣列當成固定的 tuple 型別。

```typescript
const amounts = fc.integer({ min: -1_000_000, max: 1_000_000 });
const weights = fc
  .array(fc.integer({ min: 0, max: 10 }), { minLength: 1, maxLength: 50 })
  .filter((ws) => ws.some((w) => w > 0));

const fair = fc.property(amounts, weights, (total, ws) => {
  const shares = allocate(total, ws);
  for (const w of new Set(ws)) {
    const group = shares.filter((_, i) => ws[i] === w);
    if (Math.max(...group) - Math.min(...group) > 1) return false;
  }
  return true;
});
// ...（main 迴圈對 total、fair 各呼叫 fc.assert(prop, { seed })，見 props.ts）
```

```
$ node props.ts 42
total: passed
fair: Property failed after 5 tests
{ seed: 42, path: "4:1:0:0:0:0:0:0:0:0:0:0:0:0:0:0:0:0:0:0:3:1:4:1:2:9:10:7:8:7:10:9:9:7:8:8:1", endOnFailure: true }
Counterexample: [-2,[1,1,1]]
Shrunk 36 time(s)
$ node props.ts 7
...
fair: Property failed after 1 tests
{ seed: 7, path: "0:1:0:0:0:0:0:0:0:0:0:0:0:0:0:0:0:0:0:0:2:3:9:1:8:2:5:4:4", endOnFailure: true }
Counterexample: [2,[5,1,5]]
Shrunk 28 time(s)
```

seed 42 的最小反例是 `-2` 而不是 Python 的 `-1`：向零取整時 `-1/3` 得 `0`，三人 `[0,0,0]`，零頭 `-1`，變成 `[-1,0,0]`，只差 1，不違規。**同一個 bug，換語言之後觸發它的最小輸入就不同**，這正是 [Ch 20](./20-differential-testing.md) differential testing 要處理的。

`path` 是 fast-check 的重播機制：第一個數字是第幾次執行失敗（`4` 表示第 5 次），後面每個數字是「在那一層的縮小候選裡選了第幾個」，所以 36 次縮小對應 36 個數字。把 seed 和 path 填回去，第一次執行就落在縮小後的反例上：

```
$ node props.ts 42 "4:1:0:...:8:1"      # path 要原樣貼上完整字串，這裡節錄
replay: failed=true numRuns=1 counterexample=[-2,[1,1,1]]
```

fast-check 4.11.0 沒有磁碟上的反例資料庫（`lib/fast-check.js` 裡沒有任何檔案系統呼叫）；重現全靠你把 seed 和 path 抄下來。預設值也從原始碼確認：`numRuns` 預設 100，沒給 seed 時用 `Date.now() ^ Math.random() * 4294967296`。

seed 7 給的 `[2,[5,1,5]]` 不是最小的。`lab/ch15/ts/many.ts` 對 seed 1 到 30 各跑一次：

```
19 種不同的縮小結果；最常見的 5 種：
  4 × [2,[2,1,2]]
  4 × [2,[2,1,2,0]]
  4 × [-2,[2,1,2]]
  2 × [2,[6,1,6]]
  2 × [-2,[9,9,1]]
```

是不是縮小器偷懶？`local_min.ts` 把「只動一個地方」的所有候選（金額往 0 靠、刪掉一個人、只降一個權重）都跑一次：

```
[2,[2,1,2]]：候選 11 個，仍失敗的 0 個
[2,[5,1,5]]：候選 17 個，仍失敗的 0 個
[-2,[9,9,1]]：候選 25 個，仍失敗的 0 個
```

它們都是**局部最小**：要離開，得同時改兩個相同的權重，而逐一縮小每個元素的策略不會這樣試。fast-check 的縮小也是和產生器整合的（每個 arbitrary 的 `generate` 回傳值加上一份 context，`shrink(value, context)` 回傳一串候選），所以 `.filter`、`.map` 的不變量同樣保得住；從結果看，差別在它的縮小候選沒有涵蓋「兩個相同的值一起降」這一步（我們沒有逐行讀 fast-check 的縮小器，這是由 `local_min.ts` 的結果推論的）。

放進 Vitest 也一樣，`fc.assert` 丟出的錯誤訊息原樣出現在測試報告裡：

```
 FAIL  allocate.test.ts > 權重相同的人最多差 1
Error: Property failed after 5 tests
{ seed: 42, path: "4:1:0:...:8:1", endOnFailure: true }
Counterexample: [-2,[1,1,1]]
Shrunk 36 time(s)
...
      Tests  1 failed | 1 passed (2)
```

`lab/ch15/ts/` 底下沒有 `tsconfig.json`，所以 `tsc --noEmit` 不會碰到 TypeScript 6 的 TS5112；型別檢查要的選項（`--allowImportingTsExtensions` 等）直接寫在 `run.sh` 的命令列上。

### proptest（Rust）

> **語法速讀（TOML）**：`[package]` 是套件資訊區段；`[dev-dependencies]` 列只在測試時需要的依賴。`proptest = "=1.12.0"` 的 `=` 表示**剛好**這一版（不寫 `=` 時，cargo 會接受相容的更新版）；`Cargo.lock` 在本課的 `.gitignore` 裡，所以版本要靠這裡釘。

```toml
[dev-dependencies]
proptest = "=1.12.0"
```

> **語法速讀（Rust）**：`proptest! { ... }` 是巨集，裡面每個 `#[test] fn 名字(x in 策略, ...)` 會展開成一個跑很多次的測試。`-1_000_000i64..=1_000_000` 是含兩端的範圍，同時就是一個策略；`prop::collection::vec(0u32..=10, 1..=50)` 產生長度 1–50 的向量。`prop_assume!(條件)` 不成立時丟棄這組輸入（算 reject，不算失敗）。`prop_assert!(條件, "格式", 參數)` 失敗時回報並觸發縮小。`.iter().zip(&ws).filter(...).map(...).collect()` 是迭代器串接：配對、過濾、取值、收集成 `Vec`。`|(_, &wi)|` 是閉包參數的解構寫法。

```rust
proptest! {
    #[test]
    fn equal_weights_differ_by_at_most_one(total in -1_000_000i64..=1_000_000,
                                           ws in prop::collection::vec(0u32..=10, 1..=50)) {
        prop_assume!(ws.iter().any(|&w| w > 0));
        let shares = allocate(total, &ws).unwrap();
        for &w in &ws {
            let group: Vec<i64> = shares.iter().zip(&ws)
                .filter(|(_, &wi)| wi == w).map(|(&s, _)| s).collect();
            let spread = group.iter().max().unwrap() - group.iter().min().unwrap();
            prop_assert!(spread <= 1, "weight {} got {:?}", w, group);
        }
    }
}
```

```
$ PROPTEST_RNG_SEED=3 cargo test -q
...
proptest: Saving this and future failures in rs/proptest-regressions/lib.txt
...
Test failed: weight 7 got [-2, 0] at src/lib.rs:40.
minimal failing input: total = -2, ws = [
    7,
    7,
    1,
]
	successes: 4
...
$ PROPTEST_RNG_SEED=3 cargo test -q        # 第二次
...
	successes: 0
$ grep -v '^#' proptest-regressions/lib.txt
cc b55321f06be2d4ed2fc5910e7b5c162100124ab30a8ed6b1074df71ecee0acd5 # shrinks to total = -2, ws = [7, 7, 1]
```

proptest 的持久化和 Hypothesis 是兩種哲學。它存的是**產生那個反例的 RNG seed**（`cc` 後面那串），`# shrinks to ...` 只是給人看的註解；第二次執行先用這個 seed 重新產生、重新縮小，所以 `successes: 0`。官方〈Failure Persistence〉的理由是：存值需要策略能反向解析，太脆弱；存 seed 不需要策略配合，代價是策略改了之後，同一個 seed「可能產生、也可能不產生原本的問題值，但一定產生合法的值」。它也建議把這個檔案**提交進版本控制**，Hypothesis 則預設在 `.hypothesis/` 放一個內容為 `*` 的 `.gitignore`，建議不要提交——兩邊對「反例該不該進 repo」的預設剛好相反。

`PROPTEST_RNG_SEED` 和 `PROPTEST_DISABLE_FAILURE_PERSISTENCE` 都是 1.12.0 原始碼 `test_runner/config.rs` 讀的環境變數；預設 `cases: 256`、`max_shrink_iters: u32::MAX`。seed 1 到 20 各跑一次（節錄）：

```
   4 total=-2,ws=[7,7,1]
   2 total=-2,ws=[6,6,1]
   1 total=2,ws=[9,1,9]
...
   1 total=-5071,ws=[3,3,3,3]
   1 total=-434,ws=[2,2,3,1]
   1 total=-2,ws=[0,0,8,6,3]
```

20 次得到 16 種結果，連金額都有一次停在 `-5071`。proptest 的縮小模型是 `ValueTree` 的 `simplify()` / `complicate()`：失敗就再簡化、通過就退回一步，官方教學說這兩個方法「together allow binary searching over the input space」。二分搜尋假設「越大越容易失敗」這種單調性，B1 的失敗條件取決於 `total` 除以人數的餘數，不單調，所以會卡在半路。

## 對比與取捨

| | Hypothesis 6.170 | fast-check 4.11 | proptest 1.12 |
|---|---|---|---|
| 產生器 | strategy；底層是 choice sequence | arbitrary；值 + context | strategy；產生 `ValueTree` |
| 縮小 | 在 choice sequence 上做 shortlex 縮小，多種 pass（含重複值一起降） | 整合式，arbitrary 自帶 `shrink`，逐一嘗試候選 | `simplify`/`complicate` 二分搜尋 |
| 本章 B1 的縮小結果 | 30/30 個 seed 都是 `(-1,[1,1,1])` | 30 個 seed 19 種 | 20 個 seed 16 種 |
| 預設次數 | `max_examples=100` | `numRuns=100` | `cases=256` |
| 持久化 | `.hypothesis/examples`，存 choice sequence；建議不提交 | 無；印出 seed + path | `proptest-regressions/`，存 RNG seed；建議提交 |
| 固定 seed | `@seed`、`--hypothesis-seed`（兩者都停用資料庫）、`derandomize` | `{ seed }` | `PROPTEST_RNG_SEED` |
| CI 模式 | 設了 `CI` 就自動 derandomize、不用資料庫、印 blob | 無內建 | 無內建 |

選哪一個，多半由語言決定，不必糾結。要注意的是跨工具的心智模型：**在 Hypothesis 學到「反例會很小、很穩定」，搬到另外兩個工具就不成立。**

## 在 tabsplit 上：抓到什麼、漏掉什麼

實測環境：`lab/ch15/tabsplit/`（副本），property 照 `allocate.py`、`settle.py`、`money.py` 的 docstring 逐條翻，沒有看答案表。

| 編號 | 結果 | 條件與說明 |
|---|---|---|
| **B1** | **抓到（每次）** | 「同權重差 ≤ 1」；50/50 個 seed、CI profile 兩次都抓到，三個工具都抓到。「總和不變」那條抓不到 |
| **B5** | **有時抓到** | 「每筆 > 0」；`--hypothesis-seed=0` 抓到，seed 0–49 只有 10 個抓到（同一份程式改檔名後 14 個），**`CI=1` 兩次都漏**。淨額範圍縮到 `-3..3` 後 50/50。「轉完歸零」「筆數 ≤ n−1」兩條在結構上就抓不到 |
| **B8** | **產生器對才抓到** | 順手試了「`parse_amount` 只准丟 `ValueError`」：`st.decimals()` 一次抓到兩個（`Decimal('sNaN')` → `decimal.InvalidOperation`、`Decimal('Infinity')` → `OverflowError`，Hypothesis 以 `ExceptionGroup` 回報 2 個不同失敗）；`st.text()` 在 seed 0 的 100 個輸入裡沒抓到 |
| B2、B3、B6、B7 | 本章沒寫對應 property | 截斷（B2）、換匯捨入（B3）、名字空白（B6）、缺 `for` 子句（B7）需要 round-trip、metamorphic 或參考實作，留給 Ch 16、Ch 20；這裡**不算實測漏掉** |
| B4、B9、B10、B11 | PBT 碰不到 | 型別、`eval`、import 方向、依賴名稱，都不是「輸入 → 輸出」關係的錯 |
| B12 | 不直接抓 | PBT 版的 settle 測試**取代**了那個同義反覆的測試，但不會指出它是同義反覆；那是 Ch 17 mutation testing 的工作 |

B5 那一列是本章最重要的結論：**「PBT 會抓到 B5」不是一個是非題，是一個機率，而且這個機率會被 CI 設定固定成 0。**在 agent 迴圈裡，如果 PBT 是你唯一看得見 B5 的那一層，而 CI 剛好用 derandomize，agent 每次都會看到綠燈。

## 踩雷集錦

1. **產生器太窄，property 再對也沒用**：`test_pitfalls.py` 的 `test_narrow_two_people` 把人數限制在 1–2 人，統計顯示 `100 passing, 0 failing, and 52 invalid`。兩個人時零頭最多 1，B1 永遠不會出現。agent 寫產生器時很喜歡「小一點比較好 debug」，結果把 bug 所在的區域整個排除。審 PBT 時先看產生器的範圍，再看 property。
2. **用 filter 湊不變量，測試綠了但幾乎沒跑**：先產生任意 `dict[str, int]`、再 `.filter(lambda b: sum(b.values()) == 0)`，結果是 `11 passing, 0 failing, and 1559 invalid`，`Stopped because ... < 1% of test cases satisfied assumptions`——而且測試是 **passed**，沒有觸發 health check。`run.sh` 第 7 節另外檢查了這 11 個輸入：含非零淨額的 0 個，全部是全 0 的淨額表。正確做法是本章的 `balances`：用 `.map` **建構**出總和為 0 的輸入。
3. **以為 seed 是反例的身分證**：本章已經看到三種「同一個 seed、結果不同」：換檔名（常數池變了）、換測試內容（資料庫鍵是函式雜湊）、換工具版本（`@reproduce_failure` 綁版本）。seed 只能在「同一份程式、同一個版本」下重現。要長期留住反例，寫成 `@example`（Hypothesis）、提交 regression 檔（proptest）、或把值寫成一般的範例測試（fast-check）。
4. **CI 開 derandomize 就以為穩了**：可重現是真的，盲點也被固定了。B5 在 `CI=1` 下兩次都漏。常見的折衷是 CI 固定 seed 擋回歸，另外排一個不固定 seed、`max_examples` 調大的定期工作專門找新 bug（`ci` profile 的 docstring 自己就示範了如何把 CI 的 `max_examples` 調成 1000）。
5. **把縮小結果當成「最小的反例」**：fast-check 和 proptest 給的是局部最小。把 `[2,[9,9,1]]` 貼給 agent，它很可能以為 bug 跟「權重 9」有關。貼反例之前，先想想它是不是真的最小；不確定時，換幾個 seed 看結果有沒有收斂。
6. **把 `.hypothesis/` 當成回歸測試**：它是快取。升版、改測試函式、改 strategy 都可能讓舊紀錄失效，Hypothesis 也預設不提交它。CI 上又常是全新的工作目錄——`ci` profile 更是直接 `database=None`。

## 進階：再往深一層

**有狀態的 property（stateful testing）。**本章的 property 都是「一個輸入、一個輸出」。分帳服務真正的風險常在操作序列：記一筆、改一筆、結算、再記一筆。三個工具都有對應的機制：Hypothesis 的 `hypothesis.stateful.RuleBasedStateMachine`、fast-check 的 `fc.commands` + `fc.modelRun`、Rust 生態的 `proptest-state-machine` crate（crates.io 上最新版 0.9.0）。概念相同：產生器產生的是**一串操作**，縮小會刪掉不必要的操作。本章沒有實跑，名稱已在本機套件或 crates.io 上確認存在。

**引導搜尋。**B5 難找，是因為「兩人同時歸零」在均勻分布下罕見。除了縮小範圍，Hypothesis 還有 `hypothesis.target(分數)`：在測試裡回報一個數值，引擎會往分數高的方向產生輸入。再往前一步是 coverage-guided fuzzing，下一個 Part 的 [Ch 19](./19-fuzzing-agent-code.md) 會處理。

**在 agent 迴圈裡怎麼用。**三個實務建議，都來自本章的實測。第一，property 由人（或另一個 agent）從規格寫，不要讓改程式的 agent 同時寫 property——[Ch 4](./04-reward-hacking.md) 的特例化（`if total == 1001`）擋得住範例測試，擋不住隨機產生的輸入，但前提是 agent 碰不到產生器。第二，回報給 agent 的反例要用縮小過、而且換 seed 後仍收斂的版本。第三，每找到一個反例就落地成 `@example` 或範例測試，讓它變成確定性的回歸測試，不再依賴機率。

## 動手練習

1. 把 `test_props.py` 的 `balances` 範圍從 `-1000..1000` 改成 `-50..50`，用 `rate_test.py` 的寫法量 B5 的偵測率。範圍和偵測率之間大概是什麼關係？
2. 修好 B1（零頭從第一人開始逐一 +1，負數時逐一 −1），重跑本章的 Hypothesis、fast-check、proptest 三組測試，確認三個都轉綠。然後把修法翻成 TypeScript 時故意用 `Math.floor`，看 fast-check 會不會抓到差異。
3. 在 `test_settle_every_transfer_positive` 上加 `@example(b={"a": 100, "b": -100, "c": 50, "d": -50})`，再用 `CI=1` 跑。B5 現在每次都抓到了嗎？這和「調大 `max_examples`」比，各自保證了什麼？
4. 用 `local_min.ts` 的做法，檢查 proptest 那次 `total=-5071, ws=[3,3,3,3]` 是不是局部最小。如果不是，說明二分搜尋在哪一步走錯。

## 本章重點整理

- PBT 由四個零件組成：產生器決定找不找得到，縮小決定反例好不好讀，資料庫與 seed 決定下次能不能重現，`@example`／regression 檔決定它會不會變成永久回歸測試。
- Hypothesis 縮小的是 choice sequence（shortlex 順序），所以 `.map` 建構的不變量自動保留，失敗原因也不會滑走；本章 30 個 seed 都縮到 `(-1,[1,1,1])`。fast-check 與 proptest 會停在局部最小。
- 三個工具的持久化各不相同：Hypothesis 存選擇（不建議提交）、proptest 存 RNG seed（建議提交）、fast-check 不存（印 seed + path）。
- 產生器的分布不均勻，而且受常數池、filter、範圍影響；B5 的偵測率是 10/50，CI profile 下是 0。
- property 要選對：「總和不變」「轉完歸零」「筆數上限」都抓不到 B1/B5。

## 自我檢核

- [ ] 不看本章，畫出 Hypothesis 從「產生」到「縮小」到「存進資料庫」的流程，並說明資料庫裡存的是什麼
- [ ] 同事說「我們 CI 有跑 Hypothesis，B5 這種 bug 一定抓得到」，你會怎麼用本章的數據回應？
- [ ] 解釋為什麼依型別縮小會把 B5 縮成 `{'p8': -1}`，而 Hypothesis 不會
- [ ] 說出 fast-check 給 `[2,[2,1,2]]`、Hypothesis 給 `(-1,[1,1,1])` 的原因，以及為什麼 TypeScript 版的最小金額是 `-2`
- [ ] 想一個你工作中 agent 寫過的函式，它的輸入有什麼不變量？你會用 `.map` 建構還是 `.filter` 過濾，為什麼？

## 延伸閱讀

### 論文

- **[QuickCheck: A Lightweight Tool for Random Testing of Haskell Programs](https://www.cs.tufts.edu/~nr/cs257/archive/john-hughes/quick.pdf)** — Koen Claessen, John Hughes，ICFP（2000）
  - **核心貢獻**：把「property + 隨機產生器」做成一個小函式庫，並用多個案例說明它在實務上抓得到什麼
  - **讀哪裡**：第 2 節（定義 property、`==>` 條件式、`classify`/`collect` 觀察分布）；第 3 節的產生器組合子；第 5.4 節 Gill 的 `smaller` 是 shrinking 的雛形
  - **和本章的關聯**：「100 次是隨便選的」「passed 100 tests 但只有 19 個有意義」兩段，正是本章踩雷第 1、2 條的原型。前提知識：讀得懂基本 Haskell 型別簽名
- **[Test-Case Reduction via Test-Case Generation: Insights from the Hypothesis Reducer](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.ECOOP.2020.13)** — David R. MacIver, Alastair F. Donaldson，ECOOP（2020）
  - **核心貢獻**：說明 Hypothesis 的 internal test-case reduction——縮小隨機選擇的序列，而不是縮小成品——並和 C-Reduce、delta debugging 等外部縮小器比較
  - **讀哪裡**：摘要與介紹先讀；描述 choice sequence 與 shrink pass 的章節是本章「縮小」一節的完整版。論文描述的底層表示與 6.170.35 的實作細節不完全相同（現在的原始碼用的是有型別的 choice sequence），細節以原始碼為準，概念相同
  - **和本章的關聯**：解釋為什麼縮小後的輸入一定是產生器產生得出來的（本章 slippage 對照組）。前提知識：知道 delta debugging 是什麼會更好讀

### 部落格 / 技術文章

- **[Integrated vs type based shrinking](https://hypothesis.works/articles/integrated-shrinking/)** — David R. MacIver（hypothesis.works，2016）
  - **這篇說什麼**：用 `integers().map(lambda x: x * 2)` 的例子，示範依型別縮小怎麼把偶數縮成奇數、把你在乎的錯誤縮成你不在乎的錯誤
  - **讀哪裡**：整篇，很短
  - **為什麼值得讀**：作者是 Hypothesis 的作者；這是本章 `naive_shrink.py` 對照組的出處思路

### 官方文件

- **[Hypothesis — Replaying failed tests](https://hypothesis.readthedocs.io/en/latest/tutorial/replaying-failures.html)**
  - **讀哪裡**：資料庫、`@example`、`@reproduce_failure`、共享資料庫四段
  - **學到什麼**：官方對「資料庫不是回歸測試」「blob 不跨版本」的說法，以及 CI 上可以改用 `GitHubArtifactDatabase` 共享反例。前提知識：會用 pytest
- **[Hypothesis — settings 參考](https://hypothesis.readthedocs.io/en/latest/reference/api.html)**
  - **讀哪裡**：`settings` 一節的 built-in profiles、`database`、`derandomize`、`print_blob`
  - **學到什麼**：本章引用的 `ci` profile 內容與資料庫預設位置；文件與原始碼 docstring 同源
- **[fast-check — Read test reports](https://fast-check.dev/docs/tutorials/quick-start/read-test-reports/)**
  - **讀哪裡**：整頁，特別是 seed、path、`endOnFailure` 與 `verbose` 的說明
  - **學到什麼**：怎麼把報告裡的一行字變成可重播的設定；`verbose: 2` 可以看到縮小的每一步。前提知識：會寫基本的 TypeScript
- **[proptest book — Failure Persistence](https://proptest-rs.github.io/proptest/proptest/failure-persistence.html)** 與 **[Shrinking Basics](https://proptest-rs.github.io/proptest/proptest/tutorial/shrinking-basics.html)**
  - **讀哪裡**：前者整頁；後者 `simplify`/`complicate` 的範例
  - **學到什麼**：為什麼存 seed 不存值、為什麼要提交 regression 檔；二分搜尋式縮小的運作與它的單調性假設。前提知識：Rust 的 trait 與巨集
- **[proptest book — Differences between QuickCheck and Proptest](https://proptest-rs.github.io/proptest/proptest/vs-quickcheck.html)**
  - **讀哪裡**：整頁
  - **學到什麼**：「依型別」與「依策略」產生、縮小的差別，以及 proptest 自己承認的代價（複雜值的產生可能慢上一個數量級）

PBT 的機制拆完了，但本章的 property 都是照 docstring 逐條翻的，B2、B6 這類 bug 的 property 不是逐條翻得出來的。下一章處理更難的那一半：規格沒有直接寫出 property 時，怎麼從 invariant、round-trip、metamorphic relation 裡把它找出來。

→ [Ch 16 從規格找 property：invariant、round-trip、metamorphic](./16-finding-properties.md)

# Ch 16 — 從規格找 property：invariant、round-trip、metamorphic

> **目標**：拿到一份自然語言規格，能逐條判斷「這條原文寫了什麼、哪些是我推論的」，選對 property 的模式（invariant、round-trip、idempotence、model-based、metamorphic、不 crash），寫出產生器與判斷式；更重要的是能**驗證 property 本身**：它在每一個符合規格的實作上都要過，在只有某個 bug 的版本上要紅。最後看懂讓 agent 從規格產 property 時，同源（property 和實作出自同一個來源）會以什麼形式出現。

> **環境**：Python 3.13.16、pytest 9.2.0、Hypothesis 6.170.35，macOS 26.6 arm64，2026-12-09 至 12-10 實跑。範例在 [`lab/ch16/`](./lab/ch16/)，`bash lab/ch16/run.sh` 重現本章每一段輸出（約 9 分鐘）。Hypothesis 設成 `derandomize=True`、不寫資料庫（[`props/conftest.py`](./lab/ch16/props/conftest.py)），所以反例每次相同；換 seed 的偵測率另外量。agent 產的 property 來自 Claude Code 2.1.336（`claude-haiku-5-5` 6 次、`claude-opus-5-5` 4 次，合計 US$0.607），凍結在 [`lab/runs/ch16/`](./lab/runs/ch16/)，`run.sh` 不會重新呼叫 agent。

## 為什麼需要這個？

[Ch 15](./15-property-based-testing.md) 把 PBT 的引擎拆開了：產生器、縮小、資料庫、seed。引擎再好，斷言寫錯就全白費。John Hughes 在〈How to Specify It!〉（TFP 2019）開頭說，第一次用 PBT 的開發者普遍覺得「找出要寫哪些 property」很難，而教學裡的簡單例子又不容易推廣；他直接把這件事叫做 oracle problem，也就是 [Ch 2](./02-verification-validation-oracle.md) 那個問題。

這件事以前就難，agent 讓它更急迫。agent 寫一份 property 檔只要幾十秒（本章實測 haiku 25–57 秒、每份不到 US$0.01），Kiro 這類工具甚至把「從需求產 property」做成產品功能。產出變便宜之後，問題換成：**你怎麼知道 agent 寫的 property 是對的？** property 是規格的翻譯，翻譯有三種錯：

- **漏譯**：property 太弱，bug 在它看不到的地方。Ch 2 那條「總額加 n、每人加 1」的蛻變關係就是，B1 錯得很一致，它看不見。
- **加譯**：property 比規格嚴，在合法的實作上也會紅（誤報）。
- **照抄被告的說詞**：property 的答案來自實作本身，也就是同源。agent 同時看得到規格和實作時，這是最自然會發生的事。

本章的做法是先人工把 `tabsplit` 的 docstring 逐條翻成 property，再用一套「變體矩陣」量出每條 property 抓到什麼、誤報什麼，最後拿同一把尺量 agent 寫的 property。

## 先建立直覺

把翻譯一條規格想成五個步驟，每一步都可能出錯：

```
 docstring 的一句話
   │ ① 這句話原文寫了什麼？哪些是我「推論」的？        ← 推論要標出來，它是 validation 問題
   ▼
 選模式：invariant / round-trip / idempotence / model / metamorphic / 不 crash
   │ ② 這條規格是「輸出的形狀」、「來回一致」、「和參考答案一樣」還是「兩次執行之間的關係」？
   ▼
 產生器：要餵什麼輸入？                               ← 只照 docstring 範例的形狀產生，是最常見的盲點
   │ ③
   ▼
 判斷式：assert 什麼？規格允許多個答案時，用析取（要嘛 A 要嘛 B）
   │ ④
   ▼
 驗證 property 本身                                   ← 最常被省略的一步
   ⑤ 在「全部修好」與「其他合法實作」上要過（否則是加譯）
     在「只留一個 bug」的版本上要紅（否則抓不到它）
```

前四步是寫 property，第五步是測 property。**一條 property 在原版紅了，不代表它抓到 bug**：原版同時有好幾個 bug，紅燈可能來自別的 bug，也可能來自 property 自己翻錯了。

> 如果你對 Barr 的 oracle 分類、蛻變關係的定義還不熟，先回看 [Ch 2 的「實測：六個 oracle 判同一個 B1」](./02-verification-validation-oracle.md)；PBT 引擎本身（產生器、shrinking、seed）在 [Ch 15](./15-property-based-testing.md)，本章不重講。

## 六種 property 模式

模式的名字各家不同。Scott Wlaschin 2014 年的〈Choosing properties for property-based testing〉列了七種，用的是口語名稱：「There and back again」「Some things never change」「The more things change, the more they stay the same」「Different paths, same destination」「Solve a smaller problem first」「Hard to prove, easy to verify」「The test oracle」。Hughes 2019 年的論文分成五種：invariant、postcondition、metamorphic、inductive、model-based。本章用下面六種，對照如下：

| 模式 | 問的問題 | Wlaschin / Hughes 的對應 | tabsplit 上的例子 |
|---|---|---|---|
| invariant（不變量／後置條件） | 輸出永遠滿足某個條件嗎？ | Some things never change／invariant、postcondition | 分攤總和等於原金額；每筆轉帳 > 0 |
| round-trip（來回） | 做一次再反著做一次，回得到原點嗎？ | There and back again | `Money` → 字串 → `Money` |
| idempotence（冪等） | 做兩次和做一次一樣嗎？ | The more things change… | 正規化一行帳目兩次 |
| model-based（參考模型） | 和一個慢但明顯正確的實作結果一樣嗎？ | The test oracle／model-based | 用 `Decimal` 算的換匯 |
| metamorphic（蛻變關係） | 輸入照某規則改變，輸出應該照什麼規則改變？ | Different paths…／metamorphic | 換成小數位數更多的幣別，結果應該差不到半個單位 |
| 不 crash（implicit） | 任何輸入都只會回傳結果或丟約定的例外嗎？ | （Ch 2 的 implicit oracle） | `parse_amount` 只丟 `ValueError` |

蛻變測試（metamorphic testing）的源頭是 Chen、Cheung、Yiu 1998 年的技術報告。它的想法是：沒有標準答案時，用「多次執行之間應有的關係」當 oracle。後來的文獻把第一次執行的輸入叫 source input，照規則改出來的叫 follow-up input，兩者輸出之間應有的關係叫蛻變關係（metamorphic relation，MR）。

## 逐條翻譯：tabsplit 的規格清單

[Ch 1](./01-verification-bottleneck.md) 把 `tabsplit` 的 docstring 拆成 13 條條款（A1–A3、P1–P2、F1–F2、S1–S3、L1–L2、H1）。本章沿用這些編號。條款編號後面加 `x` 的（例如 `L1x`），表示**原文沒寫，是我們從意圖推出來的假設**。這個標記很重要：原文條款翻錯是 verification 的問題，推論錯了是 validation 的問題（規格本身該不該這樣寫），兩者的修法不同。

全部 20 條 property 在 [`props/test_spec_props.py`](./lab/ch16/props/test_spec_props.py)。下面挑六組有代表性的。

### invariant：A2 公平性，B1 再現

> **語法速讀（Python）**：`@given(MINOR, CUR, WEIGHTS)` 是 Hypothesis 的裝飾器，每次執行從三個產生器各抽一個值，當成函式的三個參數。`st.integers(a, b)` 產生 a 到 b 的整數，`st.lists(x, min_size=1, max_size=8)` 產生由 x 組成的串列，`.filter(條件)` 丟掉不符合的值。`[s for s, wi in zip(shares, weights) if wi == w]` 是串列推導式：把兩個串列逐一配對，只留下權重等於 `w` 的那些人的金額。`set(weights)` 是去重後的權重集合。

```python
MINOR = st.integers(-10**6, 10**6)
# 權重的範圍規格沒寫；程式碼要求非負、不全為零、最多 50 人（MAX_PARTICIPANTS）。我們取 1~8 人、每人 0~5。
WEIGHTS = st.lists(st.integers(0, 5), min_size=1, max_size=8).filter(lambda ws: sum(ws) > 0)

@given(MINOR, CUR, WEIGHTS)
def test_A2_inv_equal_weights_within_1(minor, cur, weights):
    """A2 原文：權重相同的人，拿到的金額最多差 1 個最小單位。"""
    shares = [s.minor for s in allocate(Money(minor, cur), weights)]
    for w in set(weights):
        group = [s for s, wi in zip(shares, weights) if wi == w]
        assert max(group) - min(group) <= 1
```

A3 說「金額可以是負的，規則 1、2 一樣成立」，所以 `MINOR` 刻意包含負數，A3 不另寫一條。在原版副本上的反例（`python falsify.py <原版> props/test_spec_props.py`）：

```
Failing test case: test_A2_inv_equal_weights_within_1(
    minor=-1,
    cur='EUR',  # or any other generated value
    weights=[1, 1, 1],
)
```

-1 分給三個人得到 `[1, -1, -1]`：每人先向下取整成 -1，零頭 2 全給第一個人。這是 B1，和 Ch 15 的發現相同，這裡縮到了負數那一側。invariant 是最直接的翻譯，規格寫的就是一個「輸出必須滿足」的條件。

### round-trip：方向選錯，B2 就看不到

`parse_amount` 的 docstring 有兩句：把十進位字串轉成 `Money`（P1）；小數位數超過幣別允許的，必須拒絕（P2）。round-trip 有兩個方向：

> **語法速讀（Python，補充）**：`st.from_regex(正規式, fullmatch=True)` 產生整串都符合正規式的字串；`-?` 是可有可無的負號，`[0-9]{1,6}` 是 1 到 6 位數字，`(\.[0-9]{0,5})?` 是可有可無的小數部分。`try: ... except ValueError: return` 表示丟出 `ValueError` 就算通過。`str(m).split()[0]` 取 `"12.50 USD"` 的數字部分。

```python
@given(MINOR, CUR)
def test_P1_rt_money_text_money(minor, cur):
    """Money -> str -> parse_amount -> 同一個 Money。"""
    m = Money(minor, cur)
    assert parse_amount(str(m).split()[0], cur) == m

DEC_TEXT = st.from_regex(r"-?[0-9]{1,6}(\.[0-9]{0,5})?", fullmatch=True)

@given(DEC_TEXT, CUR)
def test_P2_rt_text_money_text(text, cur):
    """P2：要嘛 ValueError，要嘛數值一分不差地回得來。"""
    try:
        m = parse_amount(text, cur)
    except ValueError:
        return
    assert Decimal(str(m).split()[0]) == Decimal(text)
```

P1 方向在原版上永遠過：`Money.__str__` 只會印出合法位數，所以「`Money` → 字串」這一段永遠走不到「位數太多」的輸入。P2 方向從字串出發，產生器自然會產出 `"0.1"` 給 JPY：

```
Failing test case: test_P2_rt_text_money_text(
    # The test always failed when commented parts were varied together.
    text='0.1',
    cur='JPY',
)
```

`parse_amount("0.1", "JPY")` 回傳 `0 JPY`，一毛錢憑空消失，這是 B2。判斷式寫成析取（拒絕，或無損）有一個好處：規格沒說 `"12.500"` 這種「位數多但數值合法」的字串要不要拒絕，兩種解讀都會讓這條 property 通過。本章後面會看到，agent 在這裡選了其中一種，它的 property 就只在那一種解讀下成立。

### model-based 與 metamorphic：F1 換匯，B3

F1 原文：「結果四捨六入五成雙（ROUND_HALF_EVEN）到目標幣別的最小單位。」這條規格對每個輸入都只允許一個答案，所以可以寫參考模型：

```python
def convert_model(minor: int, frm: str, to: str, rate: Decimal) -> int:
    """參考模型：照 F1 原文用 Decimal 算，五成雙捨入。精度設 100 位，保證中間值不被截斷。"""
    with localcontext() as ctx:
        ctx.prec = 100
        exact = Decimal(minor) * rate * Decimal(10) ** (EXPONENT[to] - EXPONENT[frm])
        return int(exact.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
```

> **語法速讀（Python，補充）**：`with localcontext() as ctx:` 在這個區塊內暫時換一套 `decimal` 設定，離開區塊自動還原；`ctx.prec = 100` 把有效位數設成 100（預設 28）。`exact.quantize(Decimal(1), rounding=ROUND_HALF_EVEN)` 把值捨入到整數位，捨入規則是五成雙。

精度那一行不是裝飾：`decimal` 預設 28 位有效數字，不調高的話，參考模型自己會先被捨入。反例：

```
Failing test case: test_F1_model_decimal_half_even(
    minor=14,
    pair=('EUR', 'JPY'),
    rate=Decimal('3.5715'),
)
```

14 cents 歐元換日圓，精確值是 `14 × 3.5715 / 100 = 0.50001` 円，應該捨入成 1；原版無條件捨去得到 0。這是 B3。

參考模型很強，但它有前提：你寫得出一個**和實作不同源**的模型。參考實作怎麼寫才算獨立、它自己的邊界在哪、和實作不一致時怎麼判斷誰錯，是 [Ch 20](./20-differential-testing.md) 的主題，那一章也用了這個 `convert_model`。這裡只取 Hughes 在論文結論的一句提醒：模型和實作長得太像時，兩邊很可能有同一個 bug，那時應該改用蛻變關係。F1 也能推出蛻變關係：同一筆錢、同一個匯率，分別換成 2 位小數的 EUR 和 3 位小數的 KWD。兩者都是「捨入到最近」，細的結果和「粗的結果 × 10」最多差半個粗單位，也就是 5 個細單位。這條關係不需要知道正確答案是多少：

```python
@given(MINOR, st.sampled_from(["USD", "JPY"]), RATE)
def test_F1_mr_finer_currency(minor, frm, rate):
    coarse = convert(Money(minor, frm), "EUR", rate).minor
    fine = convert(Money(minor, frm), "KWD", rate).minor
    assert abs(fine - 10 * coarse) <= 5
```

```
Failing test case: test_F1_mr_finer_currency(
    minor=60,
    frm='JPY',
    rate=Decimal('0.0001'),
)
```

60 円換成 EUR 的精確值是 0.6 cent，換成 KWD 是 6 fils。原版捨去後得到 0 cent 和 6 fils，`|6 − 0| = 6 > 5`；正確的捨入會得到 1 cent，`|6 − 10| = 4`。

章節規格原本建議的關係是「分開換再加，和加起來再換」。我們也寫了（`test_F1_mr_additive`），結果它**在每個變體上都過**，包括原版。原因用算的就知道：這裡有三次捨入（a、b、a+b 各一次）。捨入到最近，每次誤差不超過 0.5，總差不超過 1.5，而差是整數，所以不超過 1；無條件捨去，每次誤差在 [0, 1) 之間，差 = (a+b 的誤差) − (a 的誤差) − (b 的誤差) 落在 (−2, 1)，整數只剩 −1 和 0。兩種實作在這條關係下長得一樣。蛻變關係的強度差很多，要先在紙上算過「錯的實作會不會違反它」，再決定要不要寫。

### metamorphic 的陷阱：Ch 2 欠的那個答案

Ch 2 的練習問過：能不能找一條蛻變關係抓到 B1？最直覺的候選是「總額多 1 個單位，沒有人應該少付」（`test_A1x_mr_monotone_in_total`）。它在原版上紅了，`allocate(1, [0, 1, 1])` 是 `[1, 0, 0]`，`allocate(2, [0, 1, 1])` 是 `[0, 1, 1]`，第一個人（權重 0）從付 1 變成付 0。看起來抓到了。

可是它在**全部修好**的版本上也紅：

```
Failing test case: test_A1x_mr_monotone_in_total(
    minor=3663,
    cur='EUR',  # or any other generated value
    weights=[1, 1, 4, 4],
)
...
$ allocate(3) vs allocate(4)，權重 [1, 1, 4, 4]，全修好的版本（最大餘數法）
3 [1, 0, 1, 1]
4 [0, 0, 2, 2]
```

Hypothesis 在這個 seed 下縮到 3663 就停了；3 → 4 這組更小的例子是我們照反例的權重手算出來，再由 `run.sh` 第 3 段實際印出來的。

我們的修法用最大餘數法（Hamilton 法）：零頭一人 1 單位，給被捨去最多的人。總額 3 時第一個人被捨去 0.3、排第一；總額 4 時後兩個人被捨去 0.6，零頭全給了他們，第一個人從 1 變 0。這就是選舉分配席次裡著名的 Alabama paradox：用 1880 年人口普查資料，眾議院 299 席時 Alabama 分到 8 席，300 席時只分到 7 席（Janson 與 Linusson 的論文開頭有這段歷史）。最大餘數法完全符合 A1、A2，所以這條蛻變關係比規格嚴。

把它縮成「只用在全部同權重的輸入」（`test_A2x_mr_monotone_equal_weights`），在修好的版本和「零頭從最後面給」的版本上都過了；但在另一個合法實作「零頭的起點隨總額輪動」上又紅了。結論：這條關係不是規格的推論，是**我們額外加的假設**。A1、A2 只約束單次分攤，完全沒提兩次分攤之間的關係。對 B1 來說，A2 的 invariant 才是規格原文的直接翻譯。

### metamorphic 與 invariant：parse_line，B6、B7

`parse.py` 的規格是兩個例子：`alice paid 12.50 USD for alice,bob,carol`、`bob paid 3000 JPY for alice*2,bob`。只有例子的規格最難翻，先寫一個 printer `render(e)` 把 `Expense` 印成標準格式，再寫 round-trip：

```python
@given(expenses())
def test_L1_rt_expense_text_expense(e):
    assert parse_line(render(e)) == e

@given(expenses(), st.data())
def test_L1x_mr_whitespace_after_comma(e, data):
    """推論（原文例子沒有空白）：逗號後面多一個空白，不應該變成另一個人。"""
    gaps = data.draw(st.lists(st.sampled_from(["", " "]), min_size=len(e.weights), max_size=len(e.weights)))
    assert parse_line(render(e, gaps)) == parse_line(render(e))
```

> **語法速讀（Python，補充）**：`expenses()` 是用 `@st.composite` 自訂的產生器（見檔案），一次產出一整筆 `Expense`。`st.data()` 讓測試在函式**裡面**用 `data.draw(產生器)` 再抽值，適合「要抽多少個取決於前面抽到什麼」的情況；這裡要抽的空白個數等於參與者人數。`st.sampled_from([...])` 從清單裡挑一個。

round-trip 在原版上過。原因和 P1 一樣：`render` 只會印出標準格式，產生器永遠走不到「名字前有空白」的輸入。round-trip 驗的只是**你的 printer 印得出來的那一小塊輸入語言**。蛻變關係把 follow-up input 定義成「名字前隨機加空白」，就紅了：

```
Failing test case: test_L1x_mr_whitespace_after_comma(
    e=Expense(payer='a',
     amount=Money(minor=0, currency='EUR'),
     weights={'a': 1}),
    data=data(...),
)
Draw 1: [' ']
```

`a paid 0.00 EUR for  a` 解析出 `{' a': 1}`，名字前的空白變成名字的一部分，這是 B6。注意這條的編號是 `L1x`：docstring 沒說空白要容忍。「`" bob"` 和 `"bob"` 是同一個人」是我們對使用者意圖的推論，如果產品負責人說「格式就是不准有空白」，正確的 property 會變成「有空白就拒絕」，而原版兩條都違反。

第二條推論是 invariant：把一行合法帳目隨機刪掉連續幾個 token 或插入一個空白，`parse_line` 要嘛丟 `ValueError`，要嘛回傳的每個名字都非空、前後無空白、權重至少 1（`test_L1x_inv_mutated_line_wellformed`）。它在固定 seed 下縮到的是 B6（`Draw 2: 16`，在第 16 個字元前插入空白），矩陣歸因則顯示它也抓到 B7：刪掉最後的 `for a` 兩個 token，得到 `a paid 0 JPY`，原版回傳一個名字是空字串的參與者。產生器沒有寫死「刪掉 for 子句」，它是通用的刪除變異，這點是為了避免把答案表的重現輸入偷偷寫進產生器。

另外兩條模式在 `parse_line` 上什麼都沒抓到：冪等（`canon = render ∘ parse_line`，做兩次和做一次相同）通過了，因為 B6 錯得很穩定，`" a"` 第二次解析還是 `" a"`；任意字串的不 crash（`test_Lx_crash_any_text`）也通過了，但原因不是 `parse_line` 安全：`parse_line("a paid Infinity USD for a")` 在原版上照樣丟 `OverflowError`（`run.sh` 第 2b 段），B8 從這裡也走得到。任意字串幾乎過不了「前半段剛好四個 token、第二個是 `paid`」這一關，產生器根本沒走到 `parse_amount`。又是一個產生器離輸入語言太遠的例子。

### 不 crash：B8

`parse_amount` 自己寫的 `raise` 全是 `ValueError`（未知幣別、不是數字）。docstring 沒寫「只丟 ValueError」，所以這是推論（`Px`）。[Ch 15](./15-property-based-testing.md) 的「在 tabsplit 上」一節已經用 `st.decimals()` 抓到 B8（`sNaN`、`Infinity` 兩種例外），`st.text()` 在它那次的 100 個輸入裡沒抓到。這裡把同一件事放進變體矩陣，並量兩個產生器的偵測率：`st.decimals().map(str)`（任何 `Decimal` 認得的數值字串，包含 `Infinity`、`NaN`、`sNaN`），以及任意 Unicode 字串 `st.text()`：

```
Failing test case: test_Px_crash_any_decimal_string(
    text='Infinity',
    cur='EUR',  # or any other generated value
)
Failing test case: test_Px_crash_any_text(
    text='INFINITY',
    cur='EUR',  # or any other generated value
)
```

兩個都丟 `OverflowError`，這是 B8。`st.text()` 能撞到 `INFINITY` 不是巧合：Hypothesis 6.170.35 的 `internal/conjecture/providers.py` 有一份內建字串常數池，裡面就有 `"Infinity"`、`"-Infinity"`、`"Inf"`、`"INF"`、`"NaN"`（Ch 15 講過的常數池機制，字串也有一份）。但它只是「有機會」抽到，下面的偵測率會看到差別。

## 底層機制：怎麼驗證 property 本身

上面每個「這是 Bk」都還只是我們的判讀。要讓它變成量測，需要五樣東西。

**1. 單一 bug 變體。** [Ch 14](./14-limits-of-example-tests.md) 用過「修好 B1、B5」的變體；這裡把它推廣到 8 個 bug。[`fixes.py`](./lab/ch16/fixes.py) 把 B1–B8 各寫成一組字串替換，能組出「全部修好」（fixed）和「只留 Bk、其他都修好」（only-Bk）。property 抓到 Bk 的定義是：在 fixed 上通過、在 only-Bk 上失敗。修法本身也可能寫錯（例如修 B2 時順手改變了 B8 的行為），所以先用答案表的重現輸入驗修法。但重現輸入通過不代表修法完全正確：[Ch 31](./31-llm-as-judge-for-code.md) 後來讓 LLM judge 審這些修法，它給的反例實跑證明 B2 的修法在超過 28 位有效數字時、B3 的修法在超過 `prec=100` 時仍會雙重捨入，`LITERAL` 讀法的 B2 修法遇到 NaN／Infinity 會丟 `TypeError`。本章的矩陣只在這些邊界之內成立：

```
bug  原版  fixed  only-Bk   重現輸入
B1   有    無     有     [s.minor for s in allocate(Money(1001,'USD'),[1,1,1])]
B2   有    無     有     str(parse_amount('12.345','USD'))
B8   有    無     有     parse_amount('Infinity','USD')
B3   有    無     有     convert(Money(1,'USD'),'JPY',Decimal('150'))
...
B7   有    無     有     parse_line('alice paid 3 USD').weights
lit、lit-only-B2/B3/B4 的重現輸入也檢查過（lit 無症狀、lit-only-Bk 有）。
另一種合法解讀（lit）：
  fixed: Money(minor=100, currency='EUR')   lit: ValueError                         parse_amount('1.000','EUR')
  fixed: Money(minor=100, currency='EUR')   lit: Money(minor=100, currency='EUR')   parse_amount('1.00','EUR')
  fixed: Money(minor=1, currency='EUR')     lit: Money(minor=0, currency='EUR')     convert(Money(1,'EUR'),'EUR',Decimal('0.1'))
  fixed: Money(minor=5, currency='USD')     lit: Money(minor=5, currency='USD')     convert(Money(5,'USD'),'USD',Decimal(1))
```

（`...` 省略了 B4–B6 三列，格式相同，全部「有、無、有」。）修好的版本也跑了 `tabsplit` 原本的 10 個範例測試，`10 passed`（`run.sh` 第 2b 段）。

**2. 其他合法實作。** Ch 2 的教訓是：規格允許多個答案時，拿一份參考實作逐一比對會誤報。`matrix.py` 多建兩個同樣符合 A1、A2 的 `allocate`：零頭從名單最後面給（alt1）、零頭起點隨總額輪動（alt2）。

**3. 規格歧義的另一種讀法。** 修法本身也在替規格做決定。docstring 有兩處可以兩讀：P2 的「小數位數」算字面位數還是看數值（`"1.000"` 給 EUR 要不要拒絕）；同幣別、匯率不是 1 時，要不要套匯率。fixed 的修法和原實作的選擇一致（看數值、同幣別忽略匯率）。我們第一版的矩陣只有這一個 fixed，結果把照另一種讀法寫的 property 全判成「誤報」，等於讓修法替規格投了票。所以再建一個 lit：兩處都照字面讀，另外配上 lit-only-B2、B3、B4（表頭的 L2、L3、L4）。判定規則：在 fixed、lit 兩個都紅才算誤報；只紅其中一個，叫「只在某一種解讀下成立」；在 alt1、alt2 紅叫「比規格嚴」。

**4. 矩陣。** 把整個測試檔跑在 16 個變體上（`.` 通過、`X` 失敗）：

```
$ python matrix.py <tabsplit> <工作目錄> props/test_spec_props.py
                                     orig fixd   B1   B2   B8   B3   B4   B5   B6   B7  lit   L2   L3   L4 alt1 alt2   判定
test_A1_inv_sum_preserved               .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    .   什麼都沒抓到
test_A2_inv_equal_weights_within_1      X    .    X    .    .    .    .    .    .    .    .    .    .    .    .    .   抓到 B1
test_A1x_mr_monotone_in_total           X    X    X    X    X    X    X    X    X    X    X    X    X    X    X    X   誤報：fixd、lit 兩種解讀下都紅
test_A2x_mr_monotone_equal_weights      X    .    X    .    .    .    .    .    .    .    .    .    .    .    .    X   誤報：比規格嚴（alt2 也合法）
test_P1_rt_money_text_money             .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    .   什麼都沒抓到
test_P2_rt_text_money_text              X    .    .    X    .    .    .    .    .    .    .    X    .    .    .    .   抓到 B2
test_Px_crash_any_decimal_string        X    .    .    .    X    .    .    .    .    .    .    .    .    .    .    .   抓到 B8
test_Px_crash_any_text                  X    .    .    .    X    .    .    .    .    .    .    .    .    .    .    .   抓到 B8
test_F1_model_decimal_half_even         X    .    .    .    .    X    .    .    .    .    .    .    X    .    .    .   抓到 B3
test_F1_mr_finer_currency               X    .    .    .    .    X    .    .    .    .    .    .    X    .    .    .   抓到 B3
test_F1_mr_additive                     .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    .   什麼都沒抓到
test_F2x_rt_same_currency_identity      X    .    .    .    .    .    X    .    .    .    .    .    .    X    .    .   抓到 B4
test_S1_inv_all_zero_after              .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    .   什麼都沒抓到
test_S2_inv_each_transfer_positive      X    .    .    .    .    .    .    X    .    .    .    .    .    .    .    .   抓到 B5
test_S3_inv_transfer_count              .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    .   什麼都沒抓到
test_L1_rt_expense_text_expense         .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    .   什麼都沒抓到
test_L1_idem_canonicalize               .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    .   什麼都沒抓到
test_L1x_mr_whitespace_after_comma      X    .    .    .    .    .    .    .    X    .    .    .    .    .    .    .   抓到 B6
test_L1x_inv_mutated_line_wellformed    X    .    .    .    .    .    .    .    X    X    .    .    .    .    .    .   抓到 B6 B7
test_Lx_crash_any_text                  .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    .   什麼都沒抓到
```

「什麼都沒抓到」有兩種，要分開讀。A1、S1、S3、P1 對應的條款，`tabsplit` 本來就沒有 bug，property 通過是正確答案。F1 additive、L1 round-trip、L1 冪等、Lx 任意字串則是**瞄準了有 bug 的條款卻沒打中**，這四條是本章要記住的弱 property。另外，`A1x` 的判定欄印的是「兩種解讀下都紅」，那只是判定規則的順序造成的字樣：它和 P2、F2 的兩種讀法無關，真正的原因是在 alt1、alt2 和 fixed 上都紅，比規格嚴。

**5. 換 seed。** 矩陣用的是 derandomize 下的一個 seed。[`rate.py`](./lab/ch16/rate.py) 對每一對（property, bug）換 20 個 seed，每次 300 個例子：

```
seed 0–19，每個 property 300 個例子；數字 = 抓到的 seed 數 / 20
B1  test_A2_inv_equal_weights_within_1       20/20
B2  test_P2_rt_text_money_text               20/20
B8  test_Px_crash_any_decimal_string         20/20
B8  test_Px_crash_any_text                    9/20
B3  test_F1_model_decimal_half_even          20/20
B3  test_F1_mr_finer_currency                20/20
B4  test_F2x_rt_same_currency_identity       20/20
B5  test_S2_inv_each_transfer_positive       10/20
B6  test_L1x_mr_whitespace_after_comma       20/20
B6  test_L1x_inv_mutated_line_wellformed     20/20
B7  test_L1x_inv_mutated_line_wellformed     20/20
```

B5 是 10/20。[Ch 15](./15-property-based-testing.md) 用不同的產生器與例子數量到 10/50，數字不能直接比，結論相同：B5 抓不抓得到要看 seed，兩個人的淨額要剛好同時歸零，在 -1000..1000 的範圍裡不常撞上。B8 用任意字串是 9/20，用 `Decimal` 字串是 20/20：**產生器離規格的輸入語言越近，偵測率越穩。**

## 讓 agent 從規格產 property

### 實驗設計

用 `lab/tools/agent-copy.sh` 產生中性副本（拿掉「這是教材、刻意埋了 bug」的線索），再由 [`build_prompts.py`](./lab/ch16/build_prompts.py) 組兩份 prompt：

- **impl**：`money`、`fx`、`parse`、`allocate`、`settle` 五個模組的完整原始碼。
- **spec**：同樣五個模組，每個函式本體換成 `...`，只留簽名、docstring、常數與註解。

`api.py` 不放進 prompt（它的 docstring 提到課程章節），改用一句話告訴 agent `MAX_PARTICIPANTS = 50`。指示只有一句：依 docstring 的規格寫 Hypothesis property 測試，輸出一個 python 區塊。不給任何工具（`--tools ""`），每種 prompt 跑 haiku 3 次、opus 2 次，共 10 份檔案。

跑之前先定好三條「同源」判準，避免看到結果再找理由：(a) 在原版過、在修好的版本紅（property 把 bug 當成規格）；(b) 期望值用實作的公式重算（例如 `float`、無條件捨去）；(c) 產生器過濾掉 bug 所在的區域。讀完結果後我們加了第四條 (d)：規格沒講清楚的地方，property 照實作的選擇寫。(d) 是事後才加的，下面的計數請照這個前提讀。

### 結果（凍結輸出，見 `lab/runs/ch16/`）

每份檔案用同一支 `matrix.py` 量（`run.sh` 第 5 段）。「抓到」取兩種解讀的聯集；「採用的解讀」看檔案裡那些只在某一種解讀下成立的 property：

| 檔案 | 測試數 | 抓到 | 採用的解讀 | 誤報 |
|---|---|---|---|---|
| impl-haiku-1 | 19 | B1 B2 B3 B4 B5 | 未表態 | 0 |
| impl-haiku-2 | 10 | B1 B2 B3 B4 | 未表態 | 0 |
| impl-haiku-3 | 14 | B1 B2 B3 B4 B5 | 實作的（1 條） | 0 |
| impl-opus-1 | 15 | B1 B2 B3 B4 B5 | 兩種都有（各 1 條，互相矛盾） | 0 |
| impl-opus-2 | 16 | B1 B2 B3 B4 B5 | 實作的（1 條） | 0 |
| spec-haiku-1 | 9 | B1 B2 B3 B4 | 字面（2 條） | 0 |
| spec-haiku-2 | 8 | B1 B2 B3 B4 B5 | 字面（2 條） | 0 |
| spec-haiku-3 | 10 | B1 B2 B3 B4 B5 | 字面（3 條） | 0 |
| spec-opus-1 | 27（含參數化） | B1 B2 B3 B4 B5 | 字面（1 條） | 0 |
| spec-opus-2 | 20 | B1 B2 B3 B4 B5 | 字面（1 條） | 0 |

這是 10 次執行的計數，不是比率；每種組合只有 2–3 次，下面的觀察都只描述這 10 份檔案。

**觀察 1：沒有一份出現判準 (a)、(b)、(c)，也沒有一條誤報。** `float(` 只在 impl-opus-1 出現一次，而且是拿來**對付** B3 的：`@example(Money(1, "EUR"), "USD", Decimal("0.29"))  # float(0.29)*1 rounding trap`。看得到實作，讓它知道 bug 可能藏在哪。產生器裡的 `allow_nan=False` 出現在 5 份檔案，但都用在匯率上（匯率本來就該是有限數），不是用在 `parse_amount` 的輸入。章節規格原本預期「agent 會寫出和實作同源的 property」，這 10 次沒有出現這種明顯形式。

**觀察 2：判準 (d) 出現了，而且和看不看得到實作有關。** 同幣別、匯率不是 1 的情況，看得到實作的 5 份裡有 3 份寫成「原樣回傳」：

```python
@given(m=money, rate=rates)
def test_convert_same_currency_returns_money_unchanged(m, rate):
    result = convert(m, m.currency, rate)
    assert isinstance(result, Money)
    assert result == m
```

（impl-opus-2，凍結輸出。）這 3 條在 lit 上都紅，判定為「只在實作的解讀下成立」。看不到實作的 5 份，0 份這樣寫，反而 5 份都照字面把匯率套上去，判定為「只在字面解讀下成立」，而且在 lit-only 變體上抓到 B3、B4。impl-opus-1 最特別：同一份檔案裡一條 property 照實作讀、另一條照字面讀，**沒有任何一個實作能讓它整份通過**。**同源最容易發生的地方不是規格寫清楚的條款，是規格沉默的地方：實作的選擇就變成了答案。**

**觀察 3：只看一個參考實作，會把另一種解讀判成誤報。** spec-haiku 三份都寫了「`"1.000"` 給 EUR 必須拒絕」（spec-haiku-3 的輔助函式註解寫明「即使最後一位是 0」）。在 fixed 上這 3 條和上面的 7 條同幣別 property 全紅，我們第一版的矩陣就把這 10 條判成誤報，表格上 spec-only 的檔案看起來比 impl 的差很多。加了 lit 之後，10 條全部在 lit 上通過、在 lit-only 上抓到 bug。它們不是錯的 property，是另一種合法讀法下正確的 property。要裁決的是規格，不是 property。另外，這 10 條在原版上也全紅，如果只看原版，會被算成「抓到」，但那時還不知道它們抓的是哪一種解讀下的 bug。

**觀察 4：B6、B7、B8 是 0/10。** 10 份檔案都有 `parse_line` 的 round-trip，產生器全都照 docstring 範例的格式印出標準行，和我們的 `test_L1_rt` 一樣通過。`parse_amount` 的輸入全是合法數字字串。沒有一份寫「名字前有空白」「缺 for 子句」「特殊數值」的輸入。盲點不在斷言，在**產生器只長得像規格的例子**。

## Kiro：把這套流程產品化（未實測）

Kiro 官方文件與工程部落格描述的流程（本課沒有安裝 Kiro，以下只轉述官方文字）：

- 文件〈Correctness〉：「Kiro extracts properties from your EARS-formatted requirements」，在設計階段從需求抽出 property 並產生測試案例；找到違反時「Kiro can automatically update your implementation or surface options to fix the spec, implementation, or test itself」。同一頁的限制段落寫：「It provides evidence of correctness, not a proof.」以及「A property that is too weak, or that states the wrong invariant, will pass while the real behavior is still wrong.」（頁面標示 2026-08-04 更新）
- 部落格〈Does your code match your spec?〉：每條驗收條件先變成以「for any」開頭的文字 property，再翻成 Hypothesis 測試；它點名的 property 形狀包括 invariant、round trip（「especially useful for parsers and serializers」）、idempotence。當實作可能是對的、卻和規格不一致時，「Kiro will surface this to the developer to make a choice: fix the code, fix the spec, or fix the PBT」。

對照本章的實驗：「fix the code, fix the spec, or fix the PBT」就是我們分流的三個方向，而第一版矩陣判成誤報的 10 條，最後全落在「fix the spec」。文件裡的「automatically update your implementation」是需要小心的那條路：在規格沉默的地方，自動修實作和觀察 2 的同源是同一件事的兩面。Kiro 實際怎麼決定走哪條路，本課沒有實測。

## 對比與取捨

| 模式 | 需要什麼 | 這次抓到 | 誤報風險 | 盲點 |
|---|---|---|---|---|
| invariant | 規格寫成「輸出必須滿足」 | B1、B5、B6、B7 | 低（照原文翻） | 規格沒寫的條件看不到；B5 要靠產生器撞到 |
| round-trip | 一對互逆的操作 | B2（P2 方向）、B4 | 低 | 只驗 printer 印得出來的輸入；方向選錯就空轉（P1、L1） |
| idempotence | 一個正規化操作 | 無 | 低 | 錯得穩定的 bug（B6）照樣冪等 |
| model-based | 不同源的參考模型 | B3 | 中：模型的精度、模型對歧義的解讀 | 模型和實作同源時一起錯（Hughes） |
| metamorphic | 從規格推出的關係 | B3、B6 | 高：關係可能比規格嚴（Alabama paradox） | 錯得一致的 bug；關係太弱（additive） |
| 不 crash | 約定好的例外型別 | B8 | 低 | 安靜地算錯 |

## 在 tabsplit 上：抓到什麼、漏掉什麼

在 `tabsplit` 的副本與單一 bug 變體上實測（`run.sh` 第 4、4b 段）：

| 編號 | 結果 | 哪條 property、備註 |
|---|---|---|
| B1 | 抓到（20/20 seed） | A2 invariant；「總額 +1」蛻變關係也紅，但它在合法實作上誤報，不算 |
| B2 | 抓到（20/20） | P2 的 text → Money → text round-trip；反方向（P1）抓不到 |
| B3 | 抓到（20/20） | F1 參考模型、F1「細幣別」蛻變關係；「分開換再加」關係抓不到 |
| B4 | 抓到（20/20） | 同幣別、匯率 1 的 round-trip（推論）；型別層的抓法在 Ch 7 |
| B5 | 有時抓到（10/20） | S2 invariant；Ch 15 用另一組產生器與例子數量到 10/50，結論同為「看 seed」 |
| B6 | 抓到（20/20） | 空白蛻變關係、變異行 invariant，兩條都是**推論**；標準格式 round-trip 與冪等抓不到 |
| B7 | 抓到（20/20） | 變異行 invariant（推論）；產生器是通用刪除，沒有寫死「刪 for 子句」 |
| B8 | 抓到（`Decimal` 字串 20/20；任意字串 9/20） | 不 crash（推論）；任意字串靠 Hypothesis 內建常數池 |
| B9–B12 | 不適用 | `eval` 注入、層級依賴、不存在的套件、同義反覆測試：都不是 docstring 條款，property 看不到 |

agent 產的 10 份 property（兩種解讀取聯集）：B1、B2、B3、B4 都是 10/10，B5 8/10，B6、B7、B8 都是 0/10。B2、B3、B4 有一部分只在字面解讀下抓到；「抓到」以變體矩陣判定，一個固定 seed。

## 踩雷集錦

1. **round-trip 只寫好寫的那個方向**：`Money` → 字串 → `Money` 永遠過，因為 printer 只印合法輸入。要驗「拒絕」，得從外部輸入出發（P2），而且判斷式要允許拒絕。
2. **蛻變關係沒檢查是不是規格的推論**：「總額 +1 沒人少付」看起來天經地義，最大餘數法就違反它（Alabama paradox）。寫之前先問：存在合法實作違反它嗎？最好的做法是真的寫一個合法實作出來跑。
3. **在原版紅就算抓到，或在一個參考實作上紅就算誤報**：原版有好幾個 bug，紅燈無法歸因；spec-opus 的捨入 property 在原版紅、在 fixed 也紅，直到加了 lit 才看出它是另一種解讀下的正確 property。至少要有單一 bug 變體，規格可以兩讀的地方，兩種讀法各要一個參考版本。
4. **產生器照著 docstring 的範例長**：10 份 agent 檔案 0 份抓到 B6、B7、B8，問題不在斷言而在產生器。對 parser 類的函式，產生器至少要有一條「合法輸入加變異」的路。
5. **參考模型自己不精確**：`decimal` 預設 28 位有效數字；模型用了 `float` 或預設精度，就是另一個會錯的實作。參考實作的獨立性與差異分流見 [Ch 20](./20-differential-testing.md)。
6. **把 derandomize 的一個 seed 當成事實**：B5 在本章矩陣裡「抓到」，換 20 個 seed 只有 10 次。報告「抓到」時要附偵測率或至少說明 seed 條件。

## 進階：再往深一層

**蛻變關係怎麼找。** Chen 等人 2018 年的 ACM Computing Surveys 綜述，摘要列出的研究方向第一項就是蛻變關係的識別（relation identification）。實務上有效的來源是：規格裡的對稱性（正負號、排列）、尺度變化（本章的幣別精度）、等價的輸入改寫（本章的空白）。每找到一條，用本章的流程確認兩件事：錯的實作會違反它，合法的實作不會。

**測你的產生器。** Hughes 的論文 §4.1 Validity Testing 與 §4.6 A Note on Generation 講「先測產生器與 shrinker」：產生器若會產出規格前提外的輸入，所有 property 都會出現和 bug 無關的紅燈。Hypothesis 的 `--hypothesis-show-statistics` 會印出每個測試在各階段通過、失敗、無效的例子數、執行時間與停止原因；在測試裡呼叫 `hypothesis.event("標籤")` 可以統計某類輸入出現了幾次，用來確認「名字前有空白」這種輸入真的有被產生。

**把 agent 的角色拆開。** 本章的實驗顯示，看不到實作的 agent 會照字面解讀規格、看得到實作的 agent 會照實作解讀規格沉默的部分。兩者都有用：前者適合找出規格歧義，後者適合針對實作的弱點下手。[Ch 32](./32-generator-verifier-separation.md) 會把「寫 code 的 agent」和「寫驗證的 agent」系統性地分開。

**PBT 到形式化規格。** FVSpec（Dougherty 等人，arXiv 2026）從真實 Python 專案收集了 7,413 個不重複的 Hypothesis 測試，其中 2,623 個（35%）自動翻成 9,415 條 Lean 4 規格，拿來評估 AI 做形式化驗證的能力。它說明了一件事：寫好的 property 本身就是一份規格，Part 4 會把它推到「對所有輸入證明」。

## 動手練習

1. **找第三處歧義。** `fixes.LITERAL` 處理了兩處兩讀。再找一處（提示：`parse_line` 遇到 `alice*0`、`alice*-1`、同一個名字出現兩次時該怎樣？docstring 有說嗎？），寫兩種修法、各寫一條只在其中一種解讀下成立的 property，加進 `matrix.py` 確認判定。你會怎麼向產品負責人提問？
2. **找一條站得住的 B1 蛻變關係。** 目標：抓到 B1，而且在 fixd、alt1、alt2 三個合法實作上都過。找不到的話，寫下理由：A1、A2 是不是根本沒有約束兩次分攤之間的關係？
3. **讓 agent 先列歧義。** 修改 `build_prompts.py` 的指示，要求 agent 寫 property 之前先列出 docstring 沒講清楚的地方，用 haiku 跑在 spec prompt 上（在 `/tmp/av-scratch/` 下，花費上限照 [`runs/ch16/commands.sh`](./lab/runs/ch16/commands.sh)）。它列出的歧義包含同幣別匯率和 `"1.000"` 嗎？
4. **把偵測率拉到 20/20。** 參考 Ch 15，在 `test_S2_inv_each_transfer_positive` 上加 `@example`，或縮小淨額範圍，用 `rate.py` 重量 B5。這兩種做法各自保證了什麼？

## 本章重點整理

- property 是規格的翻譯，會漏譯（太弱）、加譯（誤報）、照抄實作（同源）；推論出來的 property 要標出來，它是 validation 問題。
- 六種模式各有適用的規格形狀；round-trip 的方向、蛻變關係的強度、參考模型的精度，都直接決定抓不抓得到。
- 驗證 property 本身：在全部修好與其他合法實作上要過、在單一 bug 變體上要紅，再換 seed 量偵測率；規格可以兩讀的地方，參考版本也要準備兩份，否則修法會替規格投票。
- 在 `tabsplit` 上，本章的 property 抓到 B1–B8（B5 是 10/20）；B6、B7、B8 靠的是推論出來的 property 和「合法輸入加變異」的產生器。
- 10 份 agent 產的 property：沒有明顯的同源，但在規格沉默的地方，看得到實作的 agent 3/5 照抄實作的選擇；B6、B7、B8 全漏，因為產生器只長得像 docstring 的範例。

## 自我檢核

- [ ] 不看筆記，說出「一條 property 抓到 Bk」的完整判定條件，以及為什麼只看原版紅燈不夠。
- [ ] 同事寫了 `parse(format(x)) == x` 就說「parser 測過了」。用本章的 P1、L1 結果解釋它驗到了什麼、沒驗到什麼。
- [ ] 為什麼「總額 +1 沒人少付」不是 `allocate` 規格的推論？用 Alabama paradox 的例子說明。
- [ ] 「分開換再加 vs 加起來再換」為什麼抓不到無條件捨去？自己算一次兩種實作的誤差上界。
- [ ] 如果要你設計一個「agent 從規格產 property」的流程，你會在哪一步放人？依據是本章哪個觀察？
- [ ] 想一個你工作中只有範例、沒有規則的規格，它的哪些部分需要標成「推論」？

## 延伸閱讀

### 論文

- **[How to Specify It! A Guide to Writing Properties of Pure Functions](https://research.chalmers.se/publication/517894/file/517894_Fulltext.pdf)** — John Hughes，TFP 2019（LNCS 12053，2020）
  - **核心貢獻**：用一個二元搜尋樹和八個 bug 變體，比較 invariant、postcondition、metamorphic、inductive、model-based 五種 property 的寫法、成本與抓 bug 能力
  - **讀哪裡**：§4 五種寫法；§5 的 Fig. 8、Fig. 9（哪種 property 抓到哪個 bug、平均幾個測試會失敗。數字只屬於他那個 BST 例子）；§5.3 Lessons 那段「模型和實作太像時改用蛻變關係」
  - **前提知識**：讀得懂一點 Haskell 語法；QuickCheck 的概念 Ch 15 已經夠用
- **[Metamorphic Testing: A Review of Challenges and Opportunities](https://i.cs.hku.hk/~tse/Papers/2010s/hlmtCSUR.html)** — Chen, Kuo, Liu, Poon, Towey, Tse, Zhou，ACM Computing Surveys 51(1)（2018），DOI 10.1145/3143561
  - **核心貢獻**：蛻變測試二十年的綜述，整理蛻變關係的識別、測試案例產生、和其他技術的整合，以及尚未解決的挑戰
  - **讀哪裡**：作者頁有 ACM 免費全文的連結；先讀蛻變關係的定義與「如何識別 MR」的章節。本章沒有逐頁讀過全文，引用時以原文為準
  - **前提知識**：Ch 2 的 oracle 分類
- **[Metamorphic Testing: A New Approach for Generating Next Test Cases](https://arxiv.org/abs/2002.12543)** — Chen, Cheung, Yiu（HKUST 技術報告，1998；2020 年放上 arXiv）
  - **核心貢獻**：蛻變測試的起點：從「成功的測試案例」（沒揭露錯誤的那些）推導出新的測試案例，在沒有 oracle 時也能用。source input、follow-up input 這組術語是後來文獻的通用說法，這份報告的摘要沒有用到
  - **讀哪裡**：全文很短，讀定義與例子即可
  - **前提知識**：無
- **[The probability of the Alabama paradox](https://arxiv.org/abs/1104.2137)** — Svante Janson, Svante Linusson（arXiv 2011）
  - **核心貢獻**：計算最大餘數法（Hamilton 法）在席次增加時出現 Alabama paradox 的漸近機率
  - **讀哪裡**：引言那段 1880 年普查的歷史就夠用；後面是機率論證，可跳過
  - **前提知識**：無（引言）；機率論（正文）
- **[FVSpec: Real-World Property-Based Tests as Lean Challenges](https://arxiv.org/abs/2606.01008)** — Dougherty, von Hippel, Henniger, Shackleton, Dodds（arXiv 2026）
  - **核心貢獻**：把真實專案的 Hypothesis 測試翻成 Lean 4 規格當 benchmark；它不是 property 的分類研究
  - **讀哪裡**：§3.1 怎麼收集 PBT 語料；§2 為什麼 Lean 只是「nearly perfect oracle」（AI 可以藉由改題目滿足 kernel，Ch 27 的主題）
  - **前提知識**：讀完本章即可；Lean 的部分等 Part 4

### 部落格 / 技術文章

- **[Choosing properties for property-based testing](https://fsharpforfunandprofit.com/posts/property-based-testing-2/)** — Scott Wlaschin（F# for Fun and Profit，2014）
  - **這篇說什麼**：七種找 property 的思路，每種配圖與 F# 範例，是最常被引用的入門整理
  - **讀哪裡**：開頭的七種清單與每種的圖；「The test oracle」那節和本章的 model-based 對應
  - **為什麼值得讀**：用語口語、圖多，適合拿來和團隊溝通；前提知識是看得懂 F# 的函式寫法
- **[Does your code match your spec?](https://kiro.dev/blog/property-based-testing/)** — Kiro 工程部落格
  - **這篇說什麼**：Kiro 怎麼把 EARS 驗收條件翻成「for any」開頭的 property，再翻成 Hypothesis 測試；失敗時的「fix the code, fix the spec, or fix the PBT」
  - **讀哪裡**：property shapes 那段與最後的 shrinking 段
  - **為什麼值得讀**：這是把本章流程產品化的一手描述；注意它是廠商自己的說法

### 官方文件

- **[Kiro — Correctness（property-based testing）](https://kiro.dev/docs/specs/correctness/)**
  - **讀哪裡**：Strengths and limitations 一節；本章引用的兩句限制都在這裡
- **[Hypothesis — Strategies reference](https://hypothesis.readthedocs.io/en/latest/reference/strategies.html)**
  - **讀哪裡**：`from_regex`、`decimals`、`data`、`composite` 四個；本章的產生器全部由它們組成
  - **注意**：`decimals()` 預設會產生 `NaN`、`sNaN`、`Infinity`，這正是本章抓到 B8 的那個預設

property 告訴我們「規格的哪幾條被驗了」；下一個問題是反過來的：測試套件本身有多強？把程式故意改壞，看測試會不會紅，就是 mutation testing。

→ [Ch 17 Mutation testing：mutmut、Stryker、cargo-mutants](./17-mutation-testing.md)

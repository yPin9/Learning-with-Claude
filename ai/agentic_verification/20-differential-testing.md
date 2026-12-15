# Ch 20 — Differential testing：拿參考實作當答案

> **目標**：會寫一份「慢、笨、明顯正確」的參考實作，用 Hypothesis 驅動它和受測實作逐筆比對，在 `tabsplit` 的副本上抓到 B3；能架一條 Python ↔ TypeScript 的跨語言差分管線（常駐 node 子行程），知道傳輸層本身會製造或藏住差異；最重要的是，看到不一致之後會**分流**：是哪一邊錯、兩邊都錯、兩邊都對，還是規格根本沒寫。

> **環境**：Python 3.13.16 + Hypothesis 6.170.35、Node 26.11.0（直接執行 `.ts`），macOS 26.6 arm64，2026-12-09 實跑。範例在 [`lab/ch20/`](./lab/ch20/)，`bash lab/ch20/run.sh` 重現本章每一段輸出（下文的「第 N 節」指 `run.sh` 的段落編號）。Hypothesis 一律固定 seed；耗時那一段每次不同；agent 翻譯是凍結檔，`run.sh` 不呼叫 `claude`。

## 為什麼需要這個？

Ch 15 的 property 解決了「不用列舉輸入」，但留下另一半問題：**有些規格很難寫成 property。** `fx.convert` 的規格是「結果四捨六入五成雙到目標幣別的最小單位」。你能寫出「結果是整數」「同幣別不變」這種弱 property，可是要判斷 `convert(Money(5001, "JPY"), "USD", Decimal("0.000001"))` 該是 0 還是 1，你得**把正確答案算出來**——也就是再寫一份實作。

這就是差分測試（differential testing）的出發點。McKeeman 在 1998 年那篇命名論文裡說得很直接：差分測試處理的是一個特定問題，「the cost of evaluating test results」。產生一百萬個輸入很便宜，判斷一百萬個輸出對不對很貴；如果手邊有兩個以上「可比較的系統」，讓它們互相當答案，判斷的成本就降到一個 `==`。

agent 時代，「另一份實作」到處都是，而且很便宜：

- agent 把 Python 服務**翻成** TypeScript 給前端用——原版就是翻譯版的參考。
- agent 宣稱做了**純重構**——重構前的版本就是重構後的參考。
- 你可以叫 agent 用完全不同的寫法（Decimal、BigInt、暴力窮舉）寫一份**慢但明顯正確**的版本——它就是快版本的參考。

[Ch 2](./02-verification-validation-oracle.md) 已經把這種 oracle 歸類為 pseudo-oracle，也實測過它的代價：規格允許多種答案時，`==` 會把合法的 `ref_last` 誤報 4 次。本章不重做那個分析，而是往前走兩步：把差分接上 Hypothesis 的產生器與縮小，以及處理差分真正難的部分——**不一致出現之後，誰說了算。**

## 先建立直覺

把差分測試想成兩個會計各自記同一本帳，月底對帳：

```
               同一個輸入（Hypothesis 產生、縮小）
                    │                     │
                    ▼                     ▼
             受測實作 A              參考實作 B
                    │                     │
                    └────────┬────────────┘
                             ▼
                     比對（== 或等價關係）
                 ┌───────────┴────────────┐
               一致                      不一致
                 │                          │
     「兩邊都對」或「兩邊錯得一樣」          ▼
      ← 差分在這裡是瞎的              分流（triage）：
                                    ├─ 輸入在規格之外？      → 修產生器 / 補規格
                                    ├─ 只差在表示法（-0）？  → 修比對方式
                                    ├─ 傳輸層弄壞了資料？    → 修 harness
                                    └─ 真的語意不同：拿規格仲裁
                                         ├─ A 違反規格 → A 錯
                                         ├─ B 違反規格 → B 錯（參考也會錯）
                                         ├─ 兩邊都違反 → 兩邊都錯
                                         └─ 兩邊都符合 → 規格是關係，不是 bug
```

兩個要記住的不對稱：**一致不代表正確**（左邊那條路），**不一致不代表受測那一邊錯**（右邊那棵樹）。本章每個實驗都會碰到這兩點。

> 如果你對「規格是函式還是關係」還不熟，先回看 [Ch 2 的「底層機制：規格是關係，不是函式」](./02-verification-validation-oracle.md)。

## 歷史：從 DIGITAL 的 C 編譯器到 Csmith

**McKeeman（1998）。** William McKeeman 在 *Digital Technical Journal* 10(1) 發表〈Differential Testing for Software〉，記錄 DIGITAL（後來的 Compaq）用這個方法測 C 編譯器的經驗。他的定義是：差分測試需要「two or more comparable systems」，餵它們一連串機械產生的測試案例，「If (we might say when) the results differ or one of the systems loops indefinitely or crashes, the tester has a candidate for a bug-exposing test」。注意措辭是 **candidate**——候選，不是定案。

論文列出讓差分有效的三個問題，二十多年後仍然是本章的骨架：

1. **測試品質**：亂數字串餵給編譯器，大多只換到一條語法錯誤訊息，覆蓋很淺。他把產生器分成 7 級，從「ASCII 字元序列」一路到「model-conforming C program」。
2. **誤報（false positives）**：兩個程式結果不同，卻可能都對——C 編譯器對 unspecified、undefined、implementation-defined 的構造本來就能自由選擇。
3. **雜訊**：觸發 bug 的隨機測試通常很長，要縮成短的才好修（他稱為 test reduction）。

他也提到兩個和 agent 時代直接相關的用法：汰換舊編譯器時，「Differential testing can compare the old and the new, flagging all new results (correct or not) that disagree with the old results」；以及多數決——跑一百萬個測試，以「failed tests per million runs」當品質指標，落敗者「can either fix the bugs or prove the majority wrong」。結論段還有一句很誠實的話：「It has proven unpopular with the developers of the tested software」，而且找到的 bug「Most of the bugs were in the comparison compilers」——參考系統本身也是 bug 的來源。

**Csmith（PLDI 2011）。** Yang、Chen、Eide、Regehr 的〈Finding and Understanding Bugs in C Compilers〉把這件事做到極致。摘要的數字：花三年、向編譯器開發者回報了超過 325 個先前未知的 bug，「Every compiler we tested was found to crash and also to silently generate wrong code」；內文的分項是 79 個 GCC、202 個 LLVM。

Csmith 和前人最大的差別，正好對應 McKeeman 的第二個問題：它產生的程式**避開** C99 的 191 種 undefined behavior 與 52 種 unspecified behavior，讓每個程式「have a single meaning according to the C standard」。只有這樣，「checksum 不同」才能直接等於「編譯器有 bug」。換成本章的話：**Csmith 把產生器限制在規格是函式的區域裡，所以 `==` 才是對的 oracle。**另外兩個值得帶走的細節：

- **投票**：論文寫「Given three or more implementations, a tester can use voting to heuristically determine which implementations are wrong」，並說他們從沒見過多數編譯器給出同一個錯誤結果，甚至「we have not seen even two unrelated compilers produce the same incorrect output」。重點在 **unrelated**；[Ch 2 延伸閱讀的 Knight & Leveson](./02-verification-validation-oracle.md) 正好是反例：獨立開發的版本仍會在同樣的地方失敗。
- **CompCert**：經過形式化驗證的 CompCert 在「unproved parts」被找到會靜默產生錯誤程式碼的 bug；但其他編譯器都有的 middle-end bug 它一個都沒有；論文寫到，截至 2011 年初，開發中版本的 CompCert 是唯一一個 Csmith 找不到 wrong-code 錯誤的編譯器，而他們為此投入了約六個 CPU-year。這是 Part 4 的伏筆：驗證過的部分真的不同，沒驗證的部分照樣要測。

## 參考實作怎麼寫：慢、笨、明顯正確

參考實作的唯一工作是**讓人一眼看出它是對的**。效能、優雅、重用都不重要；和受測實作**長得不一樣**反而重要。

> **語法速讀（Python）**：`from decimal import ...` 匯入十進位浮點數型別 `Decimal`，它用十進位精確表示 `0.29`（`float` 做不到）。`with localcontext() as ctx:` 開一個暫時的運算環境，區塊結束就還原；`ctx.prec` 是有效位數，`ctx.traps[Inexact] = True` 表示「任何需要捨入的運算都丟例外」。`x.quantize(Decimal(1), rounding=ROUND_HALF_EVEN)` 把 `x` 捨入到整數位，模式是五成雙。`10 ** shift` 在 `shift` 為負時會得到小數。

```python
ISO4217_MINOR_UNITS = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}


def ref_convert(minor: int, frm: str, to: str, rate: Decimal) -> int:
    shift = ISO4217_MINOR_UNITS[to] - ISO4217_MINOR_UNITS[frm]
    with localcontext() as ctx:
        ctx.prec = 100              # 夠大：本課的輸入最多二十幾位數
        ctx.traps[Inexact] = True   # 乘法若需要捨入就丟例外：參考實作自己證明「中間值是精確的」
        exact = Decimal(minor) * rate * Decimal(10) ** shift
    with localcontext() as ctx:     # 捨入也要在寬的 context 裡做：預設 context 只有 28 位
        ctx.prec = 100
        return int(exact.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
```

（完整檔案 [`lab/ch20/py/ref_fx.py`](./lab/ch20/py/ref_fx.py)。）三個刻意的決定：

1. **不 import `tabsplit` 的任何東西**，連幣別小數位表都自己從 ISO 4217 抄一份。如果參考實作 `from tabsplit.money import EXPONENT`，那張表錯了（例如 KWD 寫成 2），兩邊會錯得一模一樣，差分永遠是綠的。這是 Ch 2「oracle 要從實作以外的地方來」在程式碼層級的落地。
2. **讓參考實作證明自己**：`Inexact` trap 讓乘法只要不精確就當掉。參考實作當掉是好事——它在告訴你「這個輸入超出我能保證的範圍」，而不是默默給一個可疑的答案。
3. **捨入只做一次、模式寫死**。受測實作的錯通常就藏在「中間步驟捨入了幾次」。

第二個 `localcontext` 是實測撞出來的。第一版把 `quantize` 寫在 context 外面，`run.sh` 第 5 節重現了當時的錯誤：

```
######## 5. 參考實作自己的邊界：預設 context 只有 28 位
預設 prec = 28
prec=28 的乘積 : 9.999999999000000000000001000E+31
prec=100 的乘積: 99999999990000000000000009999999.999000
quantize 超過 28 位 -> InvalidOperation
ref_convert(10**25 JPY->KWD) = 99999999990000000000000000000000
```

Python `decimal` 的預設 context 是 28 位有效數字、`ROUND_HALF_EVEN`（`decimal.getcontext()` 實測）。上面的輸入是 `10**25 + 1` 円：在預設 context 裡，乘法超過 28 位會**默默捨入**（尾巴的 `9999999.999` 被吃成 `1000`，沒有任何警告），`quantize` 超過 28 位則丟 `InvalidOperation`。參考實作也是程式，它也有自己的有效範圍。

> Ch 16 的 [`lab/ch16/props/test_spec_props.py`](./lab/ch16/props/test_spec_props.py) 也有一個 Decimal 版的 `convert_model`，在那裡它是「model-based property」。同一個想法，本章關心的是另一面：參考實作的獨立性、它自己的邊界，以及不一致之後怎麼分流。

## Hypothesis 驅動差分：在 tabsplit 副本上抓 B3

先直接呼叫，看 B3 的兩個症狀（第 1 節）：

```
100 USD->EUR @ 0.29: tabsplit 28  參考 29
1 USD->JPY @ 150: tabsplit 1  參考 2
float 中間值： 28.999999999999996 1.5
```

第一行是浮點誤差（`0.29` 在 `float` 裡比 0.29 小一點，乘 100 得 28.999…，`int()` 截斷成 28）；第二行是捨入模式（1.5 應該五成雙到 2，`int()` 向零截斷成 1）。兩個根因，同一個症狀。

接著讓 Hypothesis 產生輸入。差分測試的 property 只有一行：受測實作 == 參考實作。

> **語法速讀（Python，Hypothesis）**：`@given(A, B, ...)` 讓 Hypothesis 依序從每個產生器取值、當參數呼叫測試函式。`st.sampled_from([...])` 從清單中挑一個；`st.decimals(min_value=..., max_value=..., places=6)` 產生最多 6 位小數的 `Decimal`；`@settings(max_examples=500, database=None)` 設定跑 500 個輸入、不寫反例資料庫。`importlib.import_module(name)` 依字串匯入模組，`os.environ.get("FX_IMPL", 預設值)` 讀環境變數，讓同一個測試檔能換受測實作。

```python
convert = importlib.import_module(os.environ.get("FX_IMPL", "tabsplit.fx")).convert

CUR = st.sampled_from(["USD", "EUR", "JPY", "KWD"])
MINOR = st.integers(min_value=-10**12, max_value=10**12)
RATE = st.decimals(min_value=Decimal("0.000001"), max_value=Decimal(10000), places=6)


def same(minor: int, frm: str, to: str, rate: Decimal) -> None:
    assert convert(Money(minor, frm), to, rate) == Money(ref_convert(minor, frm, to, rate), to)


@settings(max_examples=500, database=None)
@given(MINOR, CUR, CUR, RATE)
def test_naive(minor, frm, to, rate):
    same(minor, frm, to, rate)
```

檔案裡還有兩個變體：`test_cross_currency`（`frm != to` 才比）和 `test_in_domain`（同幣別時把 rate 換成 1）。三個一起跑在 `lab/ch20/tabsplit/`（副本）上，`--hypothesis-seed=0`（第 2 節，`grep` 過濾後）：

```
minor = 0, frm = 'USD', to = 'USD', rate = Decimal('0.000001')
E       AssertionError: assert 0 == Money(minor=0, currency='USD')
minor = 5001, frm = 'JPY', to = 'USD', rate = Decimal('0.000001')
E       AssertionError: assert Money(minor=0, currency='USD') == Money(minor=1, currency='USD')
E           minor: 0 != 1
minor = 0, frm = 'USD', to = 'USD', rate = Decimal('1')
E       AssertionError: assert 0 == Money(minor=0, currency='USD')
FAILED test_diff_fx.py::test_naive - AssertionError: assert 0 == Money(minor=...
FAILED test_diff_fx.py::test_cross_currency - AssertionError: assert Money(mi...
FAILED test_diff_fx.py::test_in_domain - AssertionError: assert 0 == Money(mi...
3 failed in 3.47s
```

（Hypothesis 的完整報告裡，rate 會印成 `rate=int_to_decimal(1)`：`places=6` 的產生器在原始碼裡是 `integers(...).map(int_to_decimal)`，整數 1 乘上 10⁻⁶ 就是 0.000001。看 pytest 印的 `rate = Decimal('0.000001')` 那行比較清楚。）

**第一個測試縮小出來的根本不是 B3。** `convert(Money(0, "USD"), "USD", ...)` 回傳 `0`（`int`），參考實作回傳 `Money(0, "USD")`，`0 == Money(...)` 是 False——這是 B4（同幣別回傳 `int`，用 `# type: ignore` 消音）。Hypothesis 把「同一個例外型別、同一行」的失敗視為同一個 bug，然後縮到最簡單的那個；同幣別、金額 0 比任何換匯都簡單。差分測試**順手抓到了一個型別錯誤**，但也把你想找的 B3 蓋住了。

第二個測試排除同幣別後，B3 出現：5001 円 × 0.000001 × 10² = 0.5001 美分，五成雙該進位成 1，`tabsplit` 截斷成 0。縮小的結果很漂亮：**為什麼是 5001 不是 5000？** 因為 0.5000 剛好是平手，五成雙捨入到偶數 0，和截斷的結果一樣——兩邊一致。Hypothesis 停在「剛好越過一致區」的邊界上。換 seed 會停在別的邊界（第 2 節後段，每個 seed 固定、不同 seed 不同）：

```
minor = 65, frm = 'JPY', to = 'USD', rate = Decimal('0.000077')
minor = 35528, frm = 'USD', to = 'EUR', rate = Decimal('0.000015')
```

精確值分別是 0.5005 與 0.53292，都是「剛過 .5、被截斷成 0」。三個 seed 都落在捨入模式這個根因上，沒有一個讓你看到浮點誤差那一類——**縮小給你的是一個最簡單的反例，不是所有根因。**下一節處理這件事。

## 底層機制：差異分流

縮小回答「最簡單的失敗長什麼樣」；分流（triage）回答「總共有幾種失敗、各佔多少」。做法是跑大量輸入，對每一個不一致問一串固定的問題，把它歸到一個根因桶子裡。[`triage.py`](./lab/ch20/py/triage.py) 的判斷順序：

```
不一致 ──▶ 回傳值不是 Money？ ───────────────────── A 型別（B4）
        └▶ 同幣別、rate 不是 1？ ───────────────── B 規格沒定義
        └▶ 精確值的小數部分剛好 .5？ ─────────────── C 平手（tie）
        └▶ 實作 == 精確值向零截斷？ ──────────────── D 截斷（捨入模式錯）
        └▶ 以上皆非 ──────────────────────────────── E 浮點誤差（再分 |精確值| < 或 ≥ 2^53）
```

順序很重要：越前面的問題越便宜、越「蓋得住」後面的。第 4 節，20000 筆輸入（`random.Random(20)`，每次相同）：

```
== tabsplit.fx vs ref_convert
20000 筆輸入（同幣別 4978 筆），不一致 11857 筆
    4978  A 回傳型別不是 Money（int）
          例：-330717 KWD -> KWD @ 2681.8871：實作 -330717，參考 -886945656，精確值 -886945656.0507
     288  C 剛好 .5 的平手（tie）
          例：-641293 JPY -> KWD @ 1135.7715：實作 Money(minor=-728362312549, currency='KWD')，參考 -728362312550，精確值 -728362312549.5000
    5507  D 向零截斷（規格要五成雙）
          例：201543 EUR -> USD @ 1006.7425：實作 Money(minor=202901903, currency='USD')，參考 202901904，精確值 202901903.6775
      53  E 浮點誤差：連向零截斷的值都不對（|精確值| < 2^53）
          例：-7884 JPY -> KWD @ 2121.8405：實作 Money(minor=-16728590501, currency='KWD')，參考 -16728590502，精確值 -16728590502.0000
    1031  E 浮點誤差：連向零截斷的值都不對（|精確值| ≥ 2^53）
          例：438160875971395 JPY -> KWD @ 5446.223：實作 Money(minor=2386321840415558860800, currency='KWD')，參考 2386321840415558791085，精確值 2386321840415558791085.000
```

逐桶讀：

- **D 是主力（5507 筆）**：B3 的捨入模式錯，跨幣別的 15022 筆輸入裡超過三分之一都中。這是 Hypothesis 三個 seed 都縮到的那一類。C 桶的 288 筆是它的特例：精確值剛好 .5，截斷的結果又剛好不是偶數。
- **E 小量級的 53 筆最危險**：精確值是整數 −16728590502，`float` 算成 −16728590501.99…，再截斷就差 1。量級遠小於 2^53（約 9×10¹⁵），一般人不會懷疑浮點。它就是 `100 USD × 0.29` 那種錯。
- **E 大量級的 1031 筆**：超過 2^53，`float` 連整數部分都表示不了，差了幾萬。這一桶的比例**完全取決於產生器**：我們讓 10% 的金額落在 ±10¹⁵，才有這麼多。真實分帳很少有這種金額，但如果規格沒寫上限，它就是規格允許的輸入。
- **A 蓋住了 B**：4978 筆同幣別全部落在 A，因為 `tabsplit` 對同幣別一律回傳 `int`。B 這一桶要等 A 修掉才看得到。

把 B3、B4 修好（[`fx_fixed.py`](./lab/ch20/py/fx_fixed.py)，假設這是 agent 交回來的修法）再跑一次：

```
== fx_fixed vs ref_convert
20000 筆輸入（同幣別 4978 筆），不一致 4974 筆
    4974  B 規格沒定義：同幣別、rate 卻不是 1
          例：-330717 KWD -> KWD @ 2681.8871：實作 Money(minor=-330717, currency='KWD')，參考 -886945656，精確值 -886945656.0507
```

跨幣別的不一致歸零；剩下的 4974 筆是**規格本身的洞**。同幣別時，修好的實作回傳原值（忽略 rate），參考實作照乘 rate。誰對？規格只說「1 單位 m.currency = rate 單位 to」，同幣別時 rate ≠ 1 是自相矛盾的輸入，規格沒說要拒絕還是忽略。這時候**沒有任何一邊錯**，該做的是：

1. 把問題丟回規格擁有者（人），決定「拒絕」還是「忽略」；
2. 把決定寫進 docstring；
3. 讓產生器只產生規格有定義的輸入（`test_in_domain` 的做法），或者把「拒絕」也納入比對。

`fx_fixed` 在第 3 節的 Hypothesis 結果印證了同一件事：`test_naive` 縮小到 `minor = 1, frm = 'USD', to = 'USD', rate = Decimal('0.000001')` 失敗，`1 failed, 2 passed`，另外兩個都過。這就是 Csmith 避開 undefined behavior 的原因的縮小版：**產生器跑出規格的定義域，差分就開始產生雜訊。**

### 參考實作錯了怎麼辦

McKeeman 說他們找到的 bug 多數在「comparison compilers」裡。我們故意寫一個錯的參考：作者把「四捨六入五成雙」讀成「四捨五入」（`ref_convert_half_up`，用 `ROUND_HALF_UP`）。拿修好的實作去比：

```
== fx_fixed vs ref_convert_half_up（寫錯的參考）
20000 筆輸入（同幣別 4978 筆），不一致 5251 筆
    4974  B 規格沒定義：同幣別、rate 卻不是 1
          例：-330717 KWD -> KWD @ 2681.8871：實作 Money(minor=-330717, currency='KWD')，參考 -886945656，精確值 -886945656.0507
     277  C 剛好 .5 的平手（tie）
          例：929650 EUR -> USD @ 32.25：實作 Money(minor=29981212, currency='USD')，參考 29981213，精確值 29981212.50
```

多出來的 277 筆全在平手桶。精確值 29981212.50，實作給偶數 29981212，參考給 29981213。差分只說「不一樣」；**判決要回到規格原文**——「五成雙」，所以錯的是參考。如果你的流程是「差分紅了就叫 agent 修實作」，agent 很可能把正確的五成雙改成四捨五入，讓測試變綠（本章沒有實跑這個情境，這是推論）。[Ch 4](./04-reward-hacking.md) 的獎勵駭客在這裡換了個形式：不是改測試，是**向錯的 oracle 靠攏**。

## 跨語言差分：Python vs TypeScript（node 子行程）

[Ch 0](./00-environment-setup.md) 用四種語言寫了同一個 `split`，順手發現 Python 的 `//` 向負無窮取整、TypeScript 的 `Math.trunc` 向零取整。當時是靠肉眼比兩個輸入；這裡把它系統化。場景是：Python 的 `split` 是線上跑了很久的「舊系統」，agent 把它翻成 TypeScript。我們準備了五個 TypeScript 版本：

| 檔案 | 來源 | 整數除法 | 數字型別 |
|---|---|---|---|
| `split_trunc.ts` | Ch 0 原檔加 `export` | `Math.trunc` | `number` |
| `split_floor.ts` | 手寫的「小心翻譯」 | `Math.floor` | `number` |
| `split_bigint.ts` | 手寫 | 自己修正成 floor | `bigint` |
| `split_agent_haiku.ts` | claude-haiku-5-5 翻譯（凍結） | `Math.floor` | `number` |
| `split_agent_opus.ts` | claude-opus-5-5 翻譯（凍結） | `Math.floor` | `number` |

### 協定：先決定怎麼傳，再決定怎麼比

跨語言差分最容易被忽略的元件是**中間那條管子**。Node 端的 driver 一行讀一個 JSON 請求、一行寫一個 JSON 回應：

> **語法速讀（TypeScript）**：`import { createInterface } from "node:readline"` 匯入 Node 內建的逐行讀取器。檔案最上層可以直接寫 `await`（ES module 的 top-level await）；`await import(url)` 在執行期依路徑載入模組，`{ split, allocate } = ...` 是解構，取出模組匯出的兩個函式。`for await (const line of ...)` 逐行等待輸入。`Object.is(x, -0)` 能分辨 `-0` 和 `0`（`-0 === 0` 是 true，所以 `===` 不行）。`bigint` 是任意精度整數型別，字面值寫成 `0n`，`BigInt("123")` 從字串建立。`(e as Error)` 是型別斷言，只影響編譯期。

```typescript
const show = (x: number | bigint): string =>
  typeof x === "bigint" ? x.toString() : Object.is(x, -0) ? "-0" : String(x);

for await (const line of createInterface({ input: process.stdin })) {
  const req = JSON.parse(line);
  let res: object;
  try {
    const total = lossy ? Number(req.total) : req.total;  // lossy：total 先變成 JS number
    const out = req.weights ? allocate(Number(total), req.weights)
      : big ? split(BigInt(total), BigInt(req.n)) : split(Number(total), req.n);
    res = lossy ? { ok: out.map(Number) } : { ok: out.map(show) };
  } catch (e) {
    res = { err: (e as Error).name };
  }
  process.stdout.write(JSON.stringify(res) + "\n");
}
```

三個協定決定，每一個都是實測後才定下來的：

1. **金額用字串傳**。`JSON.parse("9007199254740993")` 在 JS 裡得到 `9007199254740992`——超過 `Number.MAX_SAFE_INTEGER`（2^53 − 1）的整數在**解析時**就失真了，受測函式根本沒機會出錯。
2. **輸出也轉成字串，保留 `-0` 和 `NaN`**。`JSON.stringify([-0])` 是 `[0]`，`JSON.stringify([NaN])` 是 `[null]`。
3. **例外只傳類別名稱**，讓 Python 端能比「兩邊是不是都拒絕」。

第 6a 節直接把三個邊界輸入丟給三個版本，最後一段是 `--lossy`（天真協定）：

```
== split_trunc
{"ok":["-1","-0","-0"]}
{"ok":["3002399751580332","3002399751580330","3002399751580330"]}
{"ok":["NaN"]}
== split_floor
{"ok":["1","-1","-1"]}
{"ok":["3002399751580332","3002399751580330","3002399751580330"]}
{"ok":["NaN"]}
== split_bigint
{"ok":["1","-1","-1"]}
{"ok":["3002399751580331","3002399751580331","3002399751580331"]}
{"err":"RangeError"}
== split_trunc --lossy
{"ok":[-1,0,0]}
{"ok":[3002399751580332,3002399751580330,3002399751580330]}
{"ok":[null]}
JSON.parse("9007199254740993") = 9007199254740992
Intl 格式化 -0： -$0.00
Python: [1, -1, -1] [3002399751580331, 3002399751580331, 3002399751580331]
Python split(5, 0) -> ZeroDivisionError
```

三個輸入是 `split(-1, 3)`、`split(2^53 + 1, 3)`、`split(5, 0)`。天真協定把 `-0` 抹成 `0`、把 `NaN` 抹成 `null`——而 `-0` 不是無害的：`Intl.NumberFormat` 會把它印成 **`-$0.00`**，使用者會在帳單上看到「負零元」。`split(5, 0)` 在 Python 丟 `ZeroDivisionError`，`number` 版本**安靜地回傳 `[NaN]`**，`bigint` 版本丟 `RangeError`。後兩個都和 Python 不同，但「拒絕 vs 拒絕」只差在例外名稱，「拒絕 vs 回傳 NaN」才是真的語意差異。我們把產生器限制在 `n ≥ 1`，這一類就不進入下面的比對；要納入的話，比對規則得寫成「兩邊都拒絕就算一致」。

Python 端用一個常駐行程和 node 對話：

> **語法速讀（Python）**：`subprocess.Popen([...], stdin=PIPE, stdout=PIPE, text=True)` 啟動子行程並接上它的標準輸入與輸出，`text=True` 讓管子讀寫字串。`self.p.stdin.write(...)` 之後要 `flush()`，資料才會真的送出；`self.p.stdout.readline()` 阻塞到讀到一整行。`json.dumps` / `json.loads` 是 JSON 的編碼與解碼。

```python
class Node:
    def __init__(self, module: str, *flags: str) -> None:
        self.p = subprocess.Popen(["node", str(TS / "driver.ts"), str(TS / module), *flags],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def split(self, total: int, n: int) -> list[str] | str:
        self.p.stdin.write(json.dumps({"total": str(total), "n": n}) + "\n")
        self.p.stdin.flush()
        res = json.loads(self.p.stdout.readline())
        return [str(x) for x in res["ok"]] if "ok" in res else "raise " + res["err"]
```

為什麼要常駐？第 9 節的量測（耗時每次不同）：

```
每筆開一個 node：173.3 ms/筆；常駐一個 node：0.043 ms/筆；約 3998 倍
```

下一節每個 Hypothesis 跑 1000 個例子再加上縮小，常駐行程連同 Python 啟動約 0.5–1.1 秒（`run.sh` 第 6b 節印的 `real`，實測 0.51、0.95、1.10 秒，每次不同）；照每筆 100–200 ms 換算，每筆開一次 node 光是 1000 個例子就要兩三分鐘（這是推算，沒有實跑）。代價是 driver 必須是純函式呼叫，不能有跨請求的狀態——否則上一筆輸入會污染下一筆。

### Hypothesis 找反例，規格做仲裁

第 6b 節，`total` 在 ±10¹⁸、`n` 在 1–20，seed 0、1000 筆（省略 `real` 耗時行）：

```
== split_trunc.ts
縮小後的反例： split(-1, 2)：Python ['0', '-1']，TS ['-1', '-0']
== split_floor.ts
縮小後的反例： split(9007199254740993, 1)：Python ['9007199254740993']，TS ['9007199254740992']
== split_bigint.ts
1000 筆全部一致
== split_bigint.ts --lossy
縮小後的反例： split(9007199254740993, 1)：Python ['9007199254740993']，TS ['9007199254740992']
```

- `split_trunc` 縮到 `split(-1, 2)`：Ch 0 的取整差異，外加一個 `-0`。
- `split_floor` 修好了取整，但 `number` 撐不過 2^53 + 1——**連 `n = 1`、什麼都不用除**都錯。
- `split_bigint` 1000 筆全部一致。
- **同一個 `split_bigint` 換成天真協定，就「錯」了**，反例和 `split_floor` 一字不差。如果你沒有先做第 6a 節的協定檢查，會把一個 harness bug 歸咎給最正確的那個實作。

縮小只給一個反例。第 6c 節跑 5000 筆（`random.Random(20)`），每個不一致都用 allocate 規格的 1（總和不變）與 2（同權重差 ≤ 1）檢查兩邊，再分桶：

```
split_trunc.ts：5000 筆，不一致 2652 筆
   1827  兩邊都違反規格 → 兩邊都錯
         例：split(-18374, 4)：Python ['-4592', '-4594', '-4594', '-4594']，TS ['-4595', '-4593', '-4593', '-4593']
    552  Python 符合規格、TS 違反 → TS 錯
         例：split(64264568729877926, 1)：Python ['64264568729877926']，TS ['64264568729877930']
    213  TS 符合規格、Python 違反 → Python（原版）錯
         例：split(-14344, 3)：Python ['-4780', '-4782', '-4782']，TS ['-4782', '-4781', '-4781']
     60  兩邊都符合規格 → 合法的不同答案，不是 bug
         例：split(-44959, 2)：Python ['-22479', '-22480']，TS ['-22480', '-22479']
split_floor.ts：5000 筆，不一致 950 筆
    633  兩邊都違反規格 → 兩邊都錯
         例：split(-9355786001374081, 3)：Python ['-3118595333791359', '-3118595333791361', '-3118595333791361']，TS ['-3118595333791360', '-3118595333791360', '-3118595333791360']
    317  Python 符合規格、TS 違反 → TS 錯
         例：split(64264568729877926, 1)：Python ['64264568729877926']，TS ['64264568729877930']
split_bigint.ts：5000 筆，不一致 0 筆
```

這張表把「差分紅了 = 新版錯」的直覺拆得很徹底：

- **213 筆是「舊系統」錯**：`split(-14344, 3)` 的 Python 版差了 2，違反公平性；翻譯版反而對。Ch 0 看到的 `split(-10, 3)` 就是這一類。
- **1827 筆兩邊都錯**：`split(-18374, 4)` 餘數是 2，Python 和 `Math.trunc` 版都把零頭整包丟給第一個人。
- **60 筆兩邊都對**：零頭給了不同的人，規格兩種都允許——Ch 2 的 `ref_last` 誤報在這裡重演。
- **`split_bigint` 0 筆不一致，但它和 Python 一樣有 B1**：`split(1001, 3)` 兩邊都是 `[335, 333, 333]`。忠實的翻譯把 bug 也忠實地翻過去了，差分在這裡**完全看不見**。

注意分流用的仲裁者是規格條款寫成的判斷式，也就是 [Ch 15](./15-property-based-testing.md) 的 property。差分負責「指出哪裡可疑」，property 負責「判誰對」；只有差分、沒有 property，你只能看到 2652 筆「不一樣」，不知道該修哪一邊。

### 讓 agent 翻譯，再用差分驗收

把同一段 Python 交給兩個模型翻譯（提示詞只說「Translate ... keep its behavior」，沒有提示負數或大數；`--tools ""` 純文字回覆，在 repo 外執行）。凍結輸出在 `lab/runs/ch20/haiku`、`lab/runs/ch20/opus`，花費分別是 US$0.0011 與 US$0.0324。下面是 haiku 的版本（示意，凍結輸出）：

```typescript
export function split(total: number, n: number): number[] {
  if (n === 0) {
    throw new RangeError("integer division or modulo by zero");
  }
  if (n < 0) {
    throw new RangeError("list index out of range");
  }
  const q = Math.floor(total / n);
  const r = total - q * n;
  const shares: number[] = new Array(n).fill(q);
  shares[0] += r;
  return shares;
}
```

兩個模型都比 Ch 0 的手寫翻譯細心：都用 `Math.floor`，都特別處理 `n = 0`，連錯誤訊息都模仿 Python。opus 還加了註解「Python's // floors toward negative infinity」。但兩個都沿用 `number`，第 10 節的差分結果和 `split_floor` 幾乎一樣：

```
== haiku（cost 0.00114509）
縮小後的反例： split(9007199254740993, 1)：Python ['9007199254740993']，TS ['9007199254740992']
split_agent_haiku.ts：5000 筆，不一致 950 筆
...
== opus（cost 0.0323904）
縮小後的反例： split(9007199254740993, 1)：Python ['9007199254740993']，TS ['9007199254740992']
split_agent_opus.ts：5000 筆，不一致 953 筆
...
```

（`...` 省略的分桶與 `split_floor` 同型：haiku 633/317，opus 626/327。）這是一次實驗、每個模型各一次，不能推論「模型一定會這樣翻」。但它示範了兩件事：agent 對**它知道的**語意差異（floor vs trunc）處理得很好，對**它沒被問到的**差異（Python int 是任意精度）兩個模型做了同樣的選擇。如果你打算「叫兩個 agent 各寫一份再互相比對」，這就是 Knight & Leveson 的警告：兩份獨立產生的實作，在同一個地方一起錯。

## 舊版本當參考：重構與遷移

重構的規格是「行為完全不變」，也就是說規格**是函式**——這時候 `==` 是完全正確的 oracle，不會有 Ch 2 那種誤報。[`refactor.py`](./lab/ch20/py/refactor.py) 模擬一個 agent 的「純重構」：抽出 helper、改用 `divmod`，順手把零頭交給權重最大的人（作者以為原版就是這樣）。和 `tabsplit` 原版的 `allocate` 逐筆比（第 8 節，seed 0）：

```
縮小後的反例：total=1, weights=[0, 1, 1]
  舊版： [1, 0, 0]
  新版： [0, 1, 0]
```

差分抓到行為改變，這是它的本分。但反例本身揭露了更有意思的事：**舊版把 1 分錢分給權重 0 的人**。這算 bug 嗎？allocate 的規格三條都沒說「權重 0 的人必須拿 0」。分流結果是「規格沉默」——又一個要丟回給人的問題，不是 agent 該自己決定的。McKeeman 描述的汰換舊編譯器正是這種用法：「flagging all new results (correct or not) that disagree with the old results」。**correct or not**——差分只保證「一樣」，不保證「對」。

## 對比與取捨

| 參考的來源 | 優點 | 盲點 | 適用情境 |
|---|---|---|---|
| 慢但明顯正確的版本（Decimal、BigInt、暴力窮舉） | 可以刻意寫得和受測實作不同源 | 參考本身的邊界（28 位）、規格讀錯（HALF_UP） | 數值、捨入、演算法最佳化 |
| 舊版本 | 現成、免費；重構時 `==` 正好是規格 | 舊版的 bug 會被當成規格保護起來 | 重構、遷移、升級依賴 |
| 另一種語言的翻譯 | agent 翻譯時自然就有兩份 | 數字模型、取整、例外語意不同；傳輸層會說謊 | 跨語言移植、前後端共用邏輯 |
| 多個獨立實作投票（N-version） | 三份以上能投票定誰錯 | 錯誤相關（同一個 agent、同一份提示會錯在同處） | 編譯器、解析器、協定實作 |
| property（Ch 15–16） | 不需要第二份實作；能判「兩邊都錯」 | 弱規格寫不出精確答案（換匯捨入） | 規格能寫成關係時 |

差分和 property 不是二選一：本章每一次分流都需要 property 當仲裁者，而 property 寫不出精確答案的地方由差分補上。

## 在 tabsplit 上：抓到什麼、漏掉什麼

實測環境：`lab/ch20/tabsplit/`（副本）；參考實作只依 `fx.py`、`allocate.py` 的 docstring 寫。

| 編號 | 結果 | 條件與說明 |
|---|---|---|
| **B3** | **抓到（兩個根因都抓到）** | Hypothesis 差分在 seed 0、1、2 都抓到捨入模式那一類（反例都是「精確值剛過 .5」）；浮點誤差那一類要靠分流才看得見（20000 筆裡 53 筆量級 < 2^53、1031 筆 ≥ 2^53） |
| **B4** | **抓到（順帶）** | 不是刻意找的：同幣別時 `int != Money`，`test_naive` 第一個縮小出來的就是它，而且它會蓋住 B3 與「同幣別 rate ≠ 1」的規格洞 |
| **B1** | **部分抓到，靠規格仲裁** | allocate 的 TS port（Ch 15）對 `tabsplit` 原版差分（第 7 節，5000 筆）：1823 筆不一致，其中 233 筆仲裁為「Python 錯」（負金額時 B1 讓差距超過 1）；但另有 **736 筆兩邊一致、而且兩邊都違反規格**，差分完全看不見。純 Python 的正確參考本章沒有寫，留給練習 |
| B2、B5、B6、B7、B8 | 本章沒寫對應的參考實作 | 不算實測漏掉；它們用 property 或 fuzz 更直接（Ch 15、16、19） |
| B9、B10、B11、B12 | 差分碰不到 | `eval`、import 方向、依賴名稱、同義反覆的測試，都不是「同一輸入、兩份輸出」的問題 |

第 7 節的完整輸出：

```
5000 筆，不一致 1823 筆；一致但兩邊都違反規格 736 筆（差分看不見）
    734  兩邊都對（合法的不同答案）
         例：allocate(-89, [3, 3])：Python ['-44', '-45']，TS ['-45', '-44']
    611  兩邊都錯
         例：allocate(-242, [2, 1, 1, 2])：Python ['-79', '-41', '-41', '-81']，TS ['-82', '-40', '-40', '-80']
    245  TS 錯
         例：allocate(-93, [3, 3, 2])：Python ['-34', '-35', '-24']，TS ['-36', '-34', '-23']
    233  Python 錯
         例：allocate(-72, [1, 1, 3])：Python ['-13', '-15', '-44']，TS ['-15', '-14', '-43']
```

最大的一桶（734 筆）是**合法的不同答案**——如果你沒做分流，差分報告裡四成是誤報。

## 踩雷集錦

1. **規格是關係，卻用 `==` 比對**：第 7 節 1823 筆不一致裡有 734 筆兩邊都對。報告這麼吵，團隊很快就會把差分關掉。比對前先問：規格允許幾種答案？允許多種就比「是否都在允許集合內」，或先把兩邊正規化（例如排序後再比）。
2. **傳輸層製造差異，也藏住差異**：JSON 數字超過 2^53 在解析時就失真，`-0` 變 `0`、`NaN` 變 `null`。實測天真協定讓最正確的 BigInt 版「錯」在 `2^53 + 1`。寫跨語言 harness 時，先拿已知答案的邊界輸入直接打 driver（第 6a 節），確認管子是透明的，再開始找 bug。
3. **參考實作和受測實作同源**：共用常數表、共用 helper、或叫同一個 agent 用同一份提示寫兩份。它們會錯在同一處，差分是綠的。參考實作要用不同的方法寫（Decimal vs float、BigInt vs number），能不 import 受測程式碼就不 import。
4. **一個 bug 蓋住另一個**：B4 讓 4978 筆同幣別輸入全進 A 桶，「同幣別 rate ≠ 1」的規格洞要等 B4 修好才浮現；Hypothesis 也只會給你最簡單的那一個反例。修完一類要重跑分流，不要以為第一個反例就是全部。
5. **產生器跑出規格的定義域**：同幣別、rate ≠ 1 的 4974 筆不是 bug，是雜訊。Csmith 花大力氣避開 191 種 undefined 與 52 種 unspecified behavior，就是為了讓「不同」等於「錯」。看到大量不一致時，先懷疑輸入是不是合法。
6. **參考實作也有邊界**：Python `decimal` 的預設 context 是 28 位，超過時乘法默默捨入、`quantize` 丟 `InvalidOperation`。參考實作當掉是好訊號，默默算錯才可怕——用 trap 讓它當掉。
7. **一致就以為正確**：`split_bigint` 和 Python 5000 筆全部一致，兩邊都有 B1。差分驗證的是「兩份程式等價」，不是「程式符合規格」。

## 進階：再往深一層

**投票與 N-version。**兩份實作不一致時，你只知道「至少一個錯」；三份以上可以投票。Csmith 就是這樣用 GCC、LLVM 和其他編譯器互相判。在 agent 流程裡，可以叫不同模型、不同提示、不同語言各寫一份，但本章那兩份 agent 翻譯已經示範了風險：錯誤是相關的。投票前先刻意製造多樣性（例如規定其中一份必須用任意精度整數、另一份必須用窮舉），而不是寄望「不同模型」自然帶來獨立性。

**跨版本、跨設定的差分。**Csmith 比的不只是不同編譯器，也比同一個編譯器的不同最佳化等級。同樣的思路可以搬到很多地方：同一個服務的舊版與新版（[Ch 44](./44-post-deploy-verification.md) 的 shadow traffic 就是上線後的差分）、同一段 SQL 在兩種資料庫上、同一個函式開與不開某個 feature flag。

**差分 fuzzing。**本章的產生器是 Hypothesis 的隨機產生；把它換成 coverage-guided fuzzer，就是差分 fuzzing。[security/advanced_fuzzing 的 Ch 15 差分 Fuzzing](../../security/advanced_fuzzing/15-differential-fuzzing.md) 用 `json` vs `ujson` 示範了這條路，並整理了 Frankencerts（X.509）、JS 引擎等真實案例；那一章偏 harness 與 coverage，本章偏 oracle 與分流，可以互補著讀。

**縮小要保持合法。**Csmith 論文指出，現成的 C 程式縮小工具會在縮小過程中引入 undefined behavior，「The resulting programs are small but useless」。Hypothesis 的縮小在產生器的定義域內進行，自動保留了這個性質（Ch 15 的主題）；如果你用自己的縮小器，記得每一步都要重新檢查輸入合法。

## 動手練習

1. 在 `triage.py` 的分類前加一條：「同幣別而且 rate ≠ 1 → 規格要求拒絕」。改 `fx_fixed.py` 讓它在這種輸入丟 `ValueError`，再改參考實作與比對規則，讓「兩邊都拒絕」算一致。重跑第 4 節，確認不一致歸零。
2. 寫一份 `allocate` 的正確參考實作（零頭依「最大餘數法」分配），對 `tabsplit` 原版跑 Hypothesis 差分。你會遇到第 7 節 734 筆那種「合法的不同答案」——把比對改成「同權重的人排序後相同」，誤報消失了嗎？B1 還抓得到嗎？
3. 把 driver 改成每筆請求都 `JSON.parse` 數字（拿掉字串協定），重跑 `python xlang.py hypo split_bigint.ts`。確認你看到的反例和第 6b 節的 `--lossy` 一樣，然後寫一段 Python 斷言，讓 harness 在啟動時先自我檢查 `2^53 + 1` 能不能原樣往返。
4. 用 `claude -p --model claude-haiku-5-5` 再要一次 `split` 的翻譯，這次在提示裡加「amounts may exceed 2^53」。它改用 `bigint` 了嗎？重跑第 6b、6c 節，記下花費。

## 本章重點整理

- 差分測試用第二份實作當 oracle，把「判斷輸出對不對」的成本降成一個比對；McKeeman 1998 年命名，Csmith 用它在三年內向 GCC、LLVM 等回報超過 325 個 bug。
- 參考實作要慢、笨、和受測實作不同源，並且讓它在超出能力範圍時當掉（`Inexact` trap、寬的 context）。
- 在 `tabsplit` 上：Hypothesis 差分抓到 B3（捨入模式那一類），分流再找出浮點誤差那一類；順帶抓到 B4；allocate 的跨語言差分只在負數區看見 B1，另有 736 筆一致但兩邊都錯。
- 不一致之後要分流：輸入合不合法、是不是表示法差異、傳輸層有沒有說謊，最後才拿規格仲裁哪一邊錯；參考實作和舊系統都可能是錯的那一邊。
- 一致不代表正確：忠實的翻譯會連 bug 一起翻過去，獨立產生的實作會錯在同一處。

## 自我檢核

- [ ] 不看本章，畫出「不一致 → 分流」的決策樹，並說明為什麼「型別不符」要排在「規格沒定義」前面
- [ ] 解釋 Hypothesis 為什麼縮到 `minor=5001` 而不是 5000，以及這個反例為什麼看不到 B3 的浮點誤差那一類
- [ ] 同事說「我們讓 agent 把服務翻成 TypeScript，差分測試全綠，可以上線了」。用本章的 `split_bigint` 和 agent 翻譯的結果，各舉一個他漏掉的風險
- [ ] 說出 Csmith 為什麼要避開 undefined 與 unspecified behavior，並對應到本章「同幣別 rate ≠ 1」的 4974 筆
- [ ] 想一個你工作中正在進行的重構或遷移：舊版本能當參考嗎？規格是函式還是關係？傳輸層要注意什麼？

## 延伸閱讀

### 論文

- **[Differential Testing for Software](https://web.archive.org/web/20230306000947/https://www.hpl.hp.com/hpjournal/dtj/vol10num1/vol10num1art9.pdf)** — William M. McKeeman，*Digital Technical Journal* 10(1):100–107（1998）
  - **核心貢獻**：為這個方法命名，記錄 DIGITAL 用多個 C 編譯器互相比對的實務，包含 7 級測試產生器、測試縮小、分散執行與它在組織內「不受歡迎」的社會面
  - **讀哪裡**：開頭的摘要與「Differential Testing」一節（三個問題：測試品質、誤報、雜訊）；「Testing C Compilers」的 7 級清單；結尾「Summary and Directions」。原站 hpl.hp.com 已無法連線，連結是 Internet Archive 2023 年的存檔
  - **前提知識**：無；知道 C 有 undefined behavior 會更容易讀懂誤報那段
- **[Finding and Understanding Bugs in C Compilers](https://users.cs.utah.edu/~regehr/papers/pldi11-preprint.pdf)** — Xuejun Yang, Yang Chen, Eric Eide, John Regehr，PLDI（2011）；作者版 preprint
  - **核心貢獻**：Csmith——產生只有單一語意的隨機 C 程式，做隨機差分測試；三年回報超過 325 個 bug，並比較 GCC 與 LLVM 各階段的 bug 分布
  - **讀哪裡**：§1 引言（目標與 CompCert 的段落）；§2.1「Randomized Differential Testing using Csmith」（投票的定義）；§2.4 Safety Mechanisms（怎麼避開 undefined behavior）；§4 Discussion 的「No ground truth」段。§3.2 的長期品質趨勢可以略讀
  - **前提知識**：讀得懂 C；不需要編譯器背景，但知道 front end / middle end / back end 的分工會幫助理解 Table 4

### 官方文件與工具

- **[Python — decimal 模組](https://docs.python.org/3/library/decimal.html)**
  - **讀哪裡**：「Context objects」（`prec`、`rounding`、`traps`）、「Signals」裡的 `Inexact` 與 `InvalidOperation`、`quantize()` 的說明
  - **學到什麼**：本章參考實作的每個設計都對應到這幾段：為什麼預設 28 位、為什麼 trap `Inexact` 能讓參考實作自我檢查
  - **前提知識**：知道 `float` 不能精確表示 0.1
- **[MDN — Number.MAX_SAFE_INTEGER](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/MAX_SAFE_INTEGER)** 與 **[MDN — BigInt](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/BigInt)**
  - **讀哪裡**：前者的 Description 一節；後者「Description」下的「Operators」小節（`/` 會把小數部分向零截斷）
  - **學到什麼**：跨語言差分在 JS 一側的兩個根本限制：`number` 超過 2^53 不精確，`bigint` 的除法語意和 Python 不同
  - **前提知識**：無

### 本 repo 的相關章節

- **[security/advanced_fuzzing Ch 15 — 差分 Fuzzing](../../security/advanced_fuzzing/15-differential-fuzzing.md)**：用 coverage-guided fuzzing 驅動差分（`json` vs `ujson`），並整理真實案例庫；本章的分流與協定檢查可以直接套到那裡的 harness

差分告訴我們「兩份程式哪裡不一樣」，property 告訴我們「哪一份違反規格」。下一章換一個位置放 oracle：直接寫進程式裡，讓每一次執行都自己檢查前置條件、後置條件與不變式。

→ [Ch 21 Contract 與 runtime assertion](./21-contracts-runtime-assertions.md)

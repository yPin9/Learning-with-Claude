# Ch 21 — Contract 與 runtime assertion

> **目標**：把規格寫成「掛在函式身上的前置條件、後置條件、不變式」，讓每一次呼叫（範例測試、Hypothesis、staging、甚至生產環境）都自帶 oracle；知道 icontract 與 deal 在底層怎麼檢查、`python -O` 會把什麼關掉、成本多少，以及契約在 `tabsplit` 上抓到哪幾個 bug、漏掉哪幾個。

> **環境**：Python 3.13.16、icontract 2.7.3、deal 4.24.6、Hypothesis 6.170.35，macOS 26.6（arm64）。本章輸出都是 2026-12-09 由 [`lab/ch21/run.sh`](./lab/ch21/run.sh) 跑出來的；計時與 `deal test` 的覆蓋率每次不同，其餘輸出固定。

## 為什麼需要這個？

[Ch 2](./02-verification-validation-oracle.md) 把測試拆成兩半：餵輸入的 test prefix，和判對錯的 oracle。範例測試的 oracle 只存在於你寫下的那幾個輸入上；Part 3 前幾章的 property（[Ch 15](./15-property-based-testing.md)、[Ch 16](./16-finding-properties.md)）把 oracle 推廣成對任意輸入成立的判斷式，但它仍然**住在測試檔裡**，只在跑測試時生效。

契約（contract）把 oracle 搬進函式本身。規格第 2 條「權重相同的人最多差 1」不再是某個測試裡的 `assert`，而是 `allocate` 的後置條件：**誰呼叫、在哪裡呼叫，都會被檢查**。範例測試、Hypothesis、fuzz、整合測試、staging 流量，全部自動變成這條規格的檢驗者。

這個想法很老。Hoare 1969 年的公理語意用「前置斷言、程式、後置斷言」的三元組描述正確性：執行前 P 成立，執行完 Q 就成立；Bertrand Meyer 在 1980 年代設計 Eiffel 時把它做成語言內建的 `require` / `ensure` / `invariant`，並取名 Design by Contract（DbC），1992 年在 IEEE Computer 發表〈Applying "Design by Contract"〉。Python 有過 PEP 316（2003），提議把 `inv:`、`pre:`、`post:` 寫進 docstring，狀態至今是 Deferred；後來社群改用 decorator 實作，icontract 與 deal 是兩個常見的函式庫。

為什麼在 agent 時代特別值得回頭看：

- **規格離實作最近**。agent 改 `allocate` 時，契約就在函式頭上，讀得到、也會在它自己跑的每個測試裡觸發。
- **契約是三種東西同時**：給人和 agent 讀的文件、執行期檢查、以及後面工具的輸入（本章接 Hypothesis；[Ch 24](./24-smt-symbolic-execution.md) 的 CrossHair 會拿同一份契約去找反例）。
- **但契約是被動的**：它只檢查真的被執行到的輸入。這一點本章會用實測說清楚。

## 先建立直覺

把一個函式想成一份外包合約。呼叫者（client）和函式（supplier）各有義務、各有好處，一方的義務就是另一方的好處：

```
            client 的義務 = 前置條件 (require / pre)
            「我給你的 weights 非空、非負、總和 > 0」
                         │
                         ▼
 ┌──────────────────────────────────────────────┐
 │  allocate(total, weights)                     │   ← 不變式 (invariant)：物件建好之後、
 │  函式本體可以「假設」前置條件成立             │     每次公開方法進出時都要成立
 └──────────────────────────────────────────────┘
                         │
                         ▼
            supplier 的義務 = 後置條件 (ensure / post)
            「總和不變；同權重的人最多差 1」
```

Meyer 用表格整理這個對稱，套在 `allocate` 上是這樣：

| | 義務 | 好處 |
|---|---|---|
| client（呼叫者） | 給合法的 weights | 拿到總和正確、公平的分配 |
| supplier（`allocate`） | 回傳的結果滿足規格 1、2 | 不用處理不合法的 weights |

違反時該怪誰也跟著確定：前置條件被違反是呼叫者的 bug，後置條件或不變式被違反是函式自己的 bug。

> 如果你對「oracle 從哪裡來」還不熟，先回看 [Ch 2](./02-verification-validation-oracle.md) 的「Barr 的四類 oracle」：契約屬於 specified oracle，是人把自然語言規格翻譯成判斷式的產物。

## Meyer 原文核對

1992 年的 IEEE Computer 論文（vol. 25 no. 10，pp. 40–51）在 ETH 網站的 PDF 帶有 OCR 文字層，我們用 macOS 內建的 PDFKit（`osascript -l JavaScript`，不需安裝任何工具）抽出文字逐字核對。OCR 偶有錯字（例如把 `put_child` 讀成 `put-child`），下面的引文已對照上下文確認。和本章直接相關的幾段：

- **契約表**：Table 1 用快遞當例子，分「Party / Obligations / Benefits」三欄；表格之後是「No Hidden Clauses rule」：契約寫明的義務之外，不能再對 client 加任何要求。上一節 `allocate` 的表就是照這個格式。
- **違反即 bug**：「any runtime violation of an assertion is not a special case but always the manifestation of a software bug」，接著「A precondition violation indicates a bug in the client (caller)」、「A postcondition violation is a bug in the supplier (routine)」。
- **不要防禦性地重複檢查**：「Defensive programming revisited」一節批評教科書鼓勵「include as many checks as possible, even if they are redundant with checks made by callers」，主張「If the contract is precise and explicit, there is no need for redundant checks」，並說「The stronger the precondition, the heavier the burden on the client, and the easier for the supplier」——誰來檢查是分工問題。
- **不變式**：「A class invariant is a property that applies to all instances of the class, transcending particular routines」，必須「preserved by every exported routine of the class」。
- **執行期監控**：編譯選項從「no assertion monitoring」到檢查全部斷言分成幾級；「The main application of run-time assertion monitoring, then, is debugging」，並且「precondition checking is the default compilation option」。
- **繼承**：「A redeclaration may weaken the original's precondition or it may strengthen the postcondition」，以及「Invariants are always passed on to descendants」。

論文本身沒有談發佈版本該開到哪一級。這部分我們引 Eiffel 官方文件的 DbC 教學頁（頁面未署名作者，2026-12-09 抓原始 HTML 逐字比對）：發佈時「it is usually appropriate to turn off assertion monitoring, or bring it down to the require level」，而寫程式時要「assume ... that in the end monitoring will be turned off」。同一頁也把不重複檢查寫成更硬的規則：「a routine body should never test for the precondition, since it is the client's responsibility to ensure it.」

「假設監控終究會被關掉」是本章很多設計決策的根：**任何「一定要檢查」的東西都不能只寫成斷言**，因為斷言可能被關掉。後面會看到這條規則在 Python 的 `-O` 上怎麼兌現。

## 第一份契約：icontract 加在 tabsplit 副本上

我們把 `lab/tabsplit/src/tabsplit/` 複製到 `lab/ch21/ic/`，**函式本體一字不改**（B1–B12 都還在），只在函式頭上加契約。契約內容逐條對應 docstring 規格。

> **語法速讀（Python）**：`@x` 寫在 `def` 上一行是 decorator，等於 `f = x(f)`，多個 decorator 由下往上套。`lambda a, b: 運算式` 是匿名函式。icontract 用**參數名稱**把 lambda 的參數對到被包裝函式的參數，所以 `lambda weights, result:` 拿到的就是 `allocate` 的 `weights`；`result` 是保留名稱，代表回傳值。`ensure` 的第二個參數是描述字串，違反時會印出來。

```python
@icontract.ensure(lambda weights, result: len(result) == len(weights), "每個權重對應一份")
@icontract.ensure(lambda total, result: all(m.currency == total.currency for m in result), "幣別不變")
@icontract.ensure(lambda total, result: sum(m.minor for m in result) == total.minor, "規格 1：總和守恆")
@icontract.ensure(lambda weights, result: _same_weight_within_one(weights, result), "規格 2：同權重最多差 1")
def allocate(total: Money, weights: list[int]) -> list[Money]:
    if not weights or any(w < 0 for w in weights) or sum(weights) == 0:
        raise ValueError("weights must be non-negative and not all zero")
    ...
```

`_same_weight_within_one` 把結果依權重分組、檢查每組最大減最小 ≤ 1，O(n)。注意我們**沒有**把開頭的 `raise ValueError` 改成 `@icontract.require`：那是規格要求的錯誤行為（呼叫端會 `except ValueError`），不是前置條件。這個區分在踩雷 4 會實測。

用已知會觸發 bug 的輸入呼叫（`demo_catch.py`，同一支腳本換 `PYTHONPATH` 跑原版和契約版）：

> **語法速讀（shell）**：`A=x B=y cmd` 只對這一個指令設定環境變數；`PYTHONPATH=ic` 讓 Python 先從 `ic/` 找 `tabsplit` 套件，所以同一支腳本可以切換測哪個副本。`$` 開頭的行是指令，其餘是輸出。

```
$ PYTHONPATH=ic python demo_catch.py
tabsplit from: ch21/ic/tabsplit/__init__.py
B1  allocate(1001 USD, [1,1,1])          -> ViolationError: 規格 2：同權重最多差 1: _same_weight_within_one(weights, result):
B1  allocate(-10 USD, [1,1,1])           -> ViolationError: 規格 2：同權重最多差 1: _same_weight_within_one(weights, result):
B2  parse_amount("12.345", "USD")        -> ViolationError: 數值必須完全保留: _exact(text, currency, result):
B8  parse_amount("Infinity", "USD")      -> OverflowError: cannot convert Infinity to integer
B8  parse_amount("sNaN", "USD")          -> InvalidOperation: [<class 'decimal.InvalidOperation'>]
B7  parse_line("alice paid 3 USD")       -> ViolationError: 名字不可為空字串: self.payer != "" and "" not in self.weights:
B6  parse_line("... for alice, bob")     -> ViolationError: 我們補的條款：名字前後不得有空白（docstring 沒寫）: all(n == n.strip() for n in 
B5  settle(a:100 b:-100 c:50 d:-50)      -> ViolationError: 規格 2：每筆轉帳 > 0: all(t.minor > 0 for t in result):
B3  convert(100 USD -> EUR @0.29)        -> 回傳 Money(minor=28, currency='EUR')
B4  convert(5 USD -> USD @1)             -> 回傳 5
```

原版對同一組輸入全部安靜地回傳錯誤結果（`[335, 333, 333]`、`Money(minor=1234)`、`{'': 1}`……，見 run.sh 第 1 節）。契約版的四個函式各自怎麼寫：

- **`parse_amount`（B2）**：後置條件 `_exact` 要求「結果換回十進位必須等於輸入」：`Decimal(result.minor).scaleb(-EXPONENT[currency]) == Decimal(text)`。`12.345` 被截成 1234 分，換回來是 12.34，不等。這條沒有規定**怎麼**拒絕，只規定**不准悄悄改值**。
- **`parse_line`（B7、B6）**：寫成 `Expense` 的不變式，因為「名字不能是空字串」是 `Expense` 這種物件本身的性質，不只是 `parse_line` 的。第二條「名字前後不得有空白」**docstring 沒寫**，是我們補的；寫契約逼你決定規格沒講清楚的地方，這本身就是收穫（B6、B7 在 [Ch 3](./03-agent-defect-taxonomy.md) 的分類都是「規格漏讀」）。
- **`settle`（B5）**：三條後置條件對應規格 1–3。

違反訊息是 icontract 最好用的地方。它會把條件裡出現的每個變數的值都印出來，連 `all(...)` 裡是哪一個元素讓它變假都找給你：

```
File lab/ch21/ic/tabsplit/settle.py, line 30 in <module>:
規格 2：每筆轉帳 > 0: all(t.minor > 0 for t in result):
all(t.minor > 0 for t in result) was False, e.g., with
  t = Transfer(src='d', dst='a', minor=0)
balances was {'a': 100, 'b': -100, 'c': 50, 'd': -50}
result was [Transfer(src='b', dst='a', minor=100), Transfer(src='d', dst='a', minor=0), Transfer(src='d', dst='c', minor=50)]
```

對 agent 而言，這段訊息就是一份可行動的 bug 報告：哪條規格、哪個輸入、哪個元素。

**B8 漏了**。B8 的症狀是丟出規格外的例外（`OverflowError`、`InvalidOperation`），函式根本沒有正常回傳，後置條件就不會被檢查。icontract 2.7.3 的 decorator 只有 `require`、`ensure`、`invariant`、`snapshot`，沒有「只准丟哪些例外」這種契約。

## deal：同一份規格的另一種寫法

`lab/ch21/dl/` 是同樣的副本，改用 deal。

> **語法速讀（Python，deal）**：`@deal.ensure(lambda <全部參數>, result: ...)` 拿得到參數和回傳值；`@deal.post(lambda result: ...)` 只拿得到回傳值，所以「同權重最多差 1」這種要看 `weights` 的規格只能用 `ensure`。`@deal.raises(ValueError)` 宣告「只准丟 `ValueError`」；`@deal.has()` 不帶參數表示純函式（不做 I/O、不印東西）。`message=` 是違反時的說明。

```python
@deal.raises(ValueError)  # 規格：輸入不合法時只能丟 ValueError
@deal.has()
@deal.ensure(lambda text, currency, result: _exact(text, currency, result), message="數值必須完全保留")
def parse_amount(text: str, currency: str) -> Money:
```

```
$ PYTHONPATH=dl python demo_catch.py
tabsplit from: ch21/dl/tabsplit/__init__.py
B1  allocate(1001 USD, [1,1,1])          -> PostContractError: 規格 2：同權重最多差 1 (where weights=[1, 1, 1])
...
B2  parse_amount("12.345", "USD")        -> PostContractError: 數值必須完全保留 (where text='12.345', currency='USD')
B8  parse_amount("Infinity", "USD")      -> RaisesContractError: 
B8  parse_amount("sNaN", "USD")          -> RaisesContractError: 
B7  parse_line("alice paid 3 USD")       -> PostContractError: 名字不可為空字串 (where line='alice paid 3 USD')
B6  parse_line("... for alice, bob")     -> PostContractError: 我們補的條款：名字前後不得有空白
B5  settle(a:100 b:-100 c:50 d:-50)      -> PostContractError: 規格 2：每筆轉帳 > 0
...
```

（兩處 `...` 分別省略了 −10 元那行 B1，以及 B3、B4 兩行，結果和 icontract 版相同。）`@deal.raises` 補上了 B8：原始的 `OverflowError` 被接住、改丟 `RaisesContractError`，原例外掛在 `__cause__`（`The above exception was the direct cause of the following exception`）。deal 的訊息比 icontract 精簡，只列 `where` 後面的部分參數，不印回傳值；除錯時你常常得自己重跑一次。

兩個函式庫的違反例外都是 `AssertionError` 的子類別（`show_messages.py` 實測 `isinstance(e, AssertionError)` 為 True），所以 pytest 會把它們當成一般的斷言失敗。

## 底層機制：契約什麼時候被檢查

兩個函式庫都是「用 decorator 把函式包一層」，但包的時機和開關的位置不同：

```
icontract（讀 icontract/_checkers.py）          deal（讀 deal/_runtime/_contracts.py）
──────────────────────────────────────          ──────────────────────────────────────
decorate 時：enabled 為假 → 直接回傳原函式      decorate 時：一律包一層
呼叫時：                                         呼叫時：
  1. 參數依名稱解析成 dict                         0. state.debug 為假 → 直接呼叫原函式
  2. 重入保護：同一函式正在檢查中就不再檢查        1. 檢查 pre（檢查期間暫時關掉 state.debug，
  3. 檢查 require                                     避免契約裡呼叫的函式又觸發契約）
  4. 擷取 snapshot（OLD）                          2. 呼叫原函式；丟例外 → 檢查 raises
  5. 呼叫原函式                                    3. 檢查 post、ensure
  6. 檢查 ensure（result 放進 dict）               4. 回傳
  7. 違反時才重新解析原始碼、產生訊息
不變式：包 __init__、公開方法與 dunder 方法     不變式：攔 setattr 與方法呼叫
        （含繼承自 object 的 __setattr__、__delattr__）
```

三個實務後果：

1. **開關時機**。icontract 的 `enabled` 在 import 時就決定，關掉時完全沒有包裝，零成本；deal 的開關是每次呼叫時看一個全域旗標，所以 `deal.disable()` / `deal.enable()` 可以在執行中切換，代價是關掉時仍有一層函式呼叫（deal 文件說「there is still a small overhead」，要徹底移除得在 import 任何被裝飾的函式**之前**呼叫 `deal.disable(permament=True)`，參數名就是這個拼法）。
2. **兩者預設都跟著 `__debug__`**。icontract 每個 decorator 的 `enabled` 參數預設值是 `__debug__`；deal 的 `state.reset()` 把 `debug` 設成 `__debug__`。所以 `python -O` 會把兩者都關掉。
3. **錯誤訊息靠讀原始碼**。icontract 違反時用 asttokens 回頭解析 decorator 所在的原始碼行，把條件和變數值印出來。這讓訊息很好讀，也帶來踩雷 2。

## assert、python -O 與三種「關掉」

Python 語言參考對 `assert` 的定義是：`assert expression` 等價於 `if __debug__: if not expression: raise AssertionError`，而且「The current code generator emits no code for an assert statement when optimization is requested at compile time」。`-O` 的說明是「Remove assert statements and any code conditional on the value of `__debug__`」。實際看位元碼：

```
$ python show_bytecode.py
optimize=0: RESUME LOAD_FAST LOAD_CONST COMPARE_OP POP_JUMP_IF_TRUE LOAD_ASSERTION_ERROR LOAD_CONST CALL RAISE_VARARGS LOAD_FAST RETURN_VALUE
optimize=1: RESUME LOAD_FAST RETURN_VALUE
```

`optimize=1`（等同 `-O`）時 assert 整段消失，不是「檢查但不丟例外」。同一個 B1 輸入，五種寫法在兩種模式下：

```
$ PYTHONPATH=../tabsplit/src python demo_optimize.py
__debug__ = True
  擋下 AssertionError                ← plain assert
  擋下 ViolationError                ← icontract（預設 enabled=__debug__）
  擋下 ViolationError                ← icontract（enabled=True）
  擋下 PostContractError             ← deal（預設）
  擋下 PostContractError             ← deal（呼叫 deal.enable() 之後）
$ PYTHONPATH=../tabsplit/src python -O demo_optimize.py
__debug__ = False
  回傳 [335, 333, 333]    B1 溜過去   ← plain assert
  回傳 [335, 333, 333]    B1 溜過去   ← icontract（預設 enabled=__debug__）
  擋下 ViolationError                ← icontract（enabled=True）
  回傳 [335, 333, 333]    B1 溜過去   ← deal（預設）
  [warning] RuntimeWarning: It is production but deal is enabled. Is it intentional?
  擋下 PostContractError             ← deal（呼叫 deal.enable() 之後）
```

把 `ic/`、`dl/` 兩個副本整個用 `-O` 跑 `demo_catch.py`，所有契約都不見了，輸出和原版逐行相同（run.sh 第 7 節）。所以「關掉」有三種意思：assert 是**編譯期移除**；icontract 是 **import 期不包裝**（可用 `enabled=True` 強制保留）；deal 是**執行期跳過**（可用 `deal.enable()` 打開，並在 `-O` 下發警告）。

反過來說，如果你的服務啟動指令沒有 `-O`（去 Dockerfile 或 process manager 設定裡確認一次），契約在生產環境就是全開的。這不一定是你要的，也不一定不是；下面「生產環境」一節談怎麼選。

## 契約不會自己找輸入

先做一個會讓人失望的實驗：契約全開，跑 `tabsplit` 原本的 10 個範例測試。

```
$ PYTHONPATH=ic python -m pytest -q -p no:cacheprovider tests_orig
10 passed in 0.12s
$ PYTHONPATH=dl python -m pytest -q -p no:cacheprovider tests_orig
10 passed in 0.11s
```

**一個都沒觸發**。範例測試用的是 900/3、1000/[3,1]、1000/3（零頭 1，剛好合規）這種輸入，碰不到任何 bug。契約是 oracle，不是輸入產生器：沒有人餵壞輸入，它就永遠綠。

所以契約要配上會亂丟輸入的東西。最直接的組合是 Hypothesis：**測試本體不寫任何 assert**，判對錯全交給契約。icontract-hypothesis（從前置條件推導 Hypothesis 策略的工具）這個 venv 沒有安裝，**未實測**；理論上它能從 `require` 自動推出產生器，省掉下面手寫策略的工夫，要驗證得另建 venv 安裝後對 `ic/` 副本跑一次。本章改成手寫 Hypothesis 呼叫契約函式：

> **語法速讀（Python，Hypothesis）**：`@given(x=策略)` 讓 Hypothesis 產生很多組 `x` 呼叫測試；`st.integers(a, b)`、`st.lists(...)`、`st.decimals(...)`、`st.sampled_from([...])` 是內建策略，`.map(str)` 把產生的值轉型。`assume(條件)` 丟掉不符合前提的輸入。`settings(derandomize=True, database=None)` 讓每次跑的隨機序列相同、且不在專案裡留反例資料庫。

```python
FIXED = settings(derandomize=True, database=None, max_examples=300, deadline=None)

@FIXED
@given(minor=st.integers(-10**6, 10**6), weights=st.lists(st.integers(0, 4), min_size=1, max_size=8))
def test_allocate(minor: int, weights: list[int]) -> None:
    assume(sum(weights) > 0)
    allocate(Money(minor, "USD"), weights)          # 沒有 assert：後置條件就是 oracle

@FIXED
@given(text=st.decimals(places=None).map(str), currency=st.sampled_from(sorted(EXPONENT)))
def test_parse_amount(text: str, currency: str) -> None:
    try:
        parse_amount(text, currency)
    except ValueError:
        pass  # 規格允許的錯誤；其他例外照常讓測試失敗
```

`parse_line` 與 `settle` 的測試同理（完整檔案見 `lab/ch21/pbt/test_contracts_as_oracle.py`；`settle` 的產生器把最後一人的淨額設成前面總和的相反數，滿足「總和為 0」的前提）。icontract 版的結果，經 `run.sh` 第 4 節的 grep 濾到只剩「哪個測試、哪條契約、哪個輸入」：

```
________________________________ test_allocate _________________________________
icontract.errors.ViolationError: File lab/ch21/ic/tabsplit/allocate.py, line 27 in <module>:
Failing test case: test_allocate(
    minor=-1,
    weights=[1, 1, 1],
______________________________ test_parse_amount _______________________________
icontract.errors.ViolationError: File lab/ch21/ic/tabsplit/money.py, line 40 in <module>:
Failing test case: test_parse_amount(
    text='0.5',
    currency='JPY',
decimal.InvalidOperation: [<class 'decimal.InvalidOperation'>]
Failing test case: test_parse_amount(
    text='sNaN',
    currency='EUR',  # or any other generated value
OverflowError: cannot convert Infinity to integer
Failing test case: test_parse_amount(
    text='Infinity',
    currency='EUR',  # or any other generated value
_______________________________ test_parse_line ________________________________
icontract.errors.ViolationError: File lab/ch21/ic/tabsplit/parse.py, line 15 in <module>:
Failing test case: test_parse_line(
    payer='alice',
    who=[],
    amount='3',  # or any other generated value
___________________________ test_parse_line_with_for ___________________________
icontract.errors.ViolationError: File lab/ch21/ic/tabsplit/parse.py, line 16 in <module>:
Failing test case: test_parse_line_with_for(
    payer='alice',  # or any other generated value
    who=[' bob'],
_________________________________ test_settle __________________________________
icontract.errors.ViolationError: File lab/ch21/ic/tabsplit/settle.py, line 30 in <module>:
Failing test case: test_settle(
    vals=[1, 1, -1],
5 failed in 1.73s
```

幾個值得注意的地方：

- **縮小後的反例比我們手挑的更小**：B1 縮到 −1 元分三人（`[1, -1, -1]`，差 2），B5 縮到三個人加上補差額的 `last`。
- **B8 在 icontract 版是被「測試」抓到的，不是契約**：`except ValueError` 那行把「只准丟 ValueError」寫在測試裡。deal 版則由 `@deal.raises` 在函式身上抓到（輸出多一行 `deal.RaisesContractError`），規格跟著函式走。
- **B6 被 B7 遮住了**：`test_parse_line` 的產生器明明會產生 `' bob'`，卻只回報 B7（第 15 行的不變式）。我們的推測是 Hypothesis 用「例外型別 + 丟出位置」區分不同 bug，而兩條不變式都從 icontract 內部同一行丟出 `ViolationError`，被當成同一個。另寫一個「for 子句一定存在」的 `test_parse_line_with_for`，B6（第 16 行）立刻出現：`who=[' bob']`。

### deal 內建的測試產生：`deal test` 與 `deal.cases`

deal 有兩個從型別註記自動產生輸入的入口。先試完全不給策略的 CLI 版（`cd dl && python -m deal test --count 200 tabsplit/<模組>.py`，只跑標了 `@deal.has()` 或 `@deal.pure` 的函式）：

```
running tabsplit/money.py
  running parse_amount
    coverage 25% (missing 45-51)
   exit=0
ValueError: unknown currency: 
while generating 'case' from builds(allocate)
running tabsplit/allocate.py
  running allocate
   exit=1
running tabsplit/parse.py
  running parse_line
    coverage 22% (missing 28-34)
   exit=0
running tabsplit/settle.py
  running settle
    coverage 44% (missing 45-54)
   exit=0
```

（`ValueError` 那兩行是 stderr，比 stdout 的 `running` 早印出。）**四個函式一個 bug 都沒找到**，`exit=0` 代表零個失敗案例。覆蓋率的 missing 行號告訴你輸入死在哪裡（行號對照 `dl/tabsplit/` 的檔案）：`parse_amount` 這次 missing 45–51，代表 200 組裡沒有一組的 `currency` 剛好是 `USD`/`EUR`/`JPY`/`KWD`，全在第 43 行的幣別檢查就被擋掉；另一次跑出 75%（missing 49–51），有些通過了幣別檢查，又全被 `Decimal(text)` 拒絕，真正換算的那三行仍然沒跑到。`parse_line` 的隨機字串連 `head.split()` 拆成四段都做不到；`settle` 的 missing 45–54 是整個迴圈本體，隨機 dict 要嘛總和不為 0 在入口被擋，要嘛是空的或全為 0、不需要任何轉帳；`allocate` 更慘，產生 `Money` 時隨機 `currency` 在建構子就爆（`exit=1` 是這個產生錯誤，不是找到 bug），連一次都沒呼叫到。`deal test` 不固定 seed，覆蓋率每次會變（另一次跑出 `parse_amount` 75%、`parse_line` 44%），但四個函式都沒找到 bug 的結論不變。

給 `deal.cases` 補上和上面手寫版相同的策略之後（`pbt/test_deal_cases.py`，`seed=0`），三個函式都失敗：`allocate` 的規格 2、`parse_amount` 的 `RaisesContractError`、`settle` 的規格 2。兩個要知道的預設：`deal.cases` 設定了 `report_multiple_bugs=False`，所以 `parse_amount` 只回報 B8，B2 被藏住；它也設了 `verbosity=quiet`，失敗時不印反例，只給一段 `@reproduce_failure(...)` 的 blob。另外它的回傳型別檢查依賴 typeguard，這個 venv 沒裝，所以那一步被靜默跳過。

教訓：**產生器的品質決定你測到什麼**，契約只負責判決。

### 預告：契約當符號執行的輸入

`crosshair check --help` 寫明預設讀取 PEP 316、deal、icontract 三種契約。換句話說，本章寫的契約不用改，[Ch 24](./24-smt-symbolic-execution.md) 就能拿去讓 SMT solver 找反例。那時候的問題會從「Hypothesis 有沒有碰巧產生壞輸入」變成「solver 能不能證明不存在壞輸入」。

## 在 tabsplit 上：抓到什麼、漏掉什麼

實測環境：`lab/ch21/ic/`（icontract）與 `lab/ch21/dl/`（deal）兩份副本，契約只加在 `allocate`、`parse_amount`、`parse_line`（`Expense`）、`settle` 上。三欄分別是：手動餵已知輸入、原本 10 個範例測試、Hypothesis 驅動。

| 編號 | 已知輸入 | 原 10 測試 | Hypothesis | 說明 |
|---|---|---|---|---|
| **B1** | 抓到 | 漏 | 抓到 | 規格 2 的後置條件；「總和守恆」那條抓不到，因為 B1 的總和是對的 |
| **B2** | 抓到 | 漏 | 抓到 | `_exact` 後置條件；`deal.cases` 預設只報一個 bug，B2 被 B8 遮住 |
| **B5** | 抓到 | 漏 | 抓到 | 「每筆 > 0」後置條件 |
| **B6** | 抓到 | 漏 | 抓到（要另寫產生器） | 靠我們**補的**條款「名字前後不得有空白」，docstring 沒寫 |
| **B7** | 抓到 | 漏 | 抓到 | `Expense` 不變式 / `parse_line` 後置條件 |
| **B8** | icontract 漏、deal 抓到 | 漏 | 兩版都抓到 | 函式沒有正常回傳，後置條件不會執行；deal 靠 `@deal.raises`，icontract 版靠測試裡的 `except ValueError` |
| B3、B4 | 漏 | 漏 | 漏 | 本章沒替 `fx.convert` 寫契約（範圍外，見動手練習 1） |
| B9 | 漏 | 漏 | 漏 | `eval` 的危險在於輸入從哪裡來，契約只看值對不對 |
| B10 | 漏 | 漏 | 漏 | import 方向是結構問題，執行期看不到 |
| B11 | 漏 | 漏 | 漏 | 依賴設定，不在任何函式裡 |
| B12 | 漏 | 漏 | 漏 | 測試本身的問題；契約讓 `test_settle` 多了真的檢查，但測試檔裡的同義反覆還在 |

一句話：契約在函式層級的值錯誤上很強（B1、B2、B5、B6、B7，deal 再加 B8），但**每一個「抓到」都需要有人餵到壞輸入**；只有原本那 10 個範例測試時，契約一個都沒觸發。

## 成本：契約多花多少時間

`bench_cost.py` 量 `allocate` 每次呼叫的時間，只量「契約通過」的路徑（輸入不觸發 B1），因為違反時的成本是產生錯誤訊息，不是常態。方法：三個版本交錯量測 15 輪，各取最小值。n 是參與人數，50 是 `api.py` 的 `MAX_PARTICIPANTS` 上限。這次的結果（每次執行會不同）：

| 副本 | 模式 | n | 無檢查 | 手寫 assert | 契約 |
|---|---|---|---|---|---|
| ic | 一般 | 3 | 1.38 µs | 2.39 µs (1.7x) | 9.80 µs (7.1x) |
| ic | 一般 | 50 | 14.83 µs | 20.49 µs (1.4x) | 29.20 µs (2.0x) |
| ic | `-O` | 3 | 1.42 µs | 1.45 µs (1.0x) | 1.56 µs (1.1x) |
| ic | `-O` | 50 | 17.46 µs | 17.50 µs (1.0x) | 17.61 µs (1.0x) |
| dl | 一般 | 3 | 1.60 µs | 2.79 µs (1.7x) | 6.08 µs (3.8x) |
| dl | 一般 | 50 | 14.54 µs | 19.89 µs (1.4x) | 22.69 µs (1.6x) |
| dl | `-O` | 3 | 1.42 µs | 1.43 µs (1.0x) | 1.46 µs (1.0x) |
| dl | `-O` | 50 | 15.35 µs | 14.82 µs (1.0x) | 15.12 µs (1.0x) |

怎麼讀：

- **固定成本主導小函式**。icontract 版每次呼叫多出約 8 µs（4 條後置條件，加上參數解析與重入保護），對 1.4 µs 的函式就是 7 倍；函式本身做的事越多（n=50），比例越小。這台機器上跑了五次，n=3 的 icontract 倍率都落在 7.1–7.6x，dl 在 3.5–4.1x。
- **兩個副本的契約數量不同**（ic 4 條 `ensure`；dl 2 條 `ensure` + `raises` + `has`），這張表**不是**兩個函式庫的對決，別拿 7.1x 對 3.8x 下結論。
- 機器：Apple Silicon（arm64）、Python 3.13.16，背景有其他工作在跑；`-O` 下三欄都在 1.0x 附近，差異落在量測雜訊內（重跑時看過 0.8x–1.4x 的跳動）。
- 絕對值才是決策依據：一個 HTTP 請求呼叫一次 `allocate`，多 10–20 µs，相對於以毫秒計的請求延遲通常感覺不到；一個批次作業呼叫一千萬次、每次多 10 µs，就是多出 100 秒。

## 生產環境：開不開？

Eiffel 文件的建議是發佈時關掉或降到 `require`，理由是效率、出錯成本、以及對產品的信任程度之間的取捨；Meyer 1992 年則把執行期監控定位成主要用來除錯。三十多年後這個取捨的形狀沒變，但兩個條件變了：一是很多服務的瓶頸在 I/O 而不是 CPU，幾微秒的檢查相對便宜；二是 agent 讓程式碼的改動頻率和「沒人逐行看過」的比例都上升，生產環境的契約變成一道很便宜的最後防線（[Ch 45](./45-observability-as-oracle.md) 會把這個想法擴大成 observability）。

關鍵是違反時要怎麼辦：

- **fail-closed**（擋下、請求失敗）：錯了的代價比請求失敗高的地方，例如「分出去的錢總和不等於原金額」。
- **fail-open**（記錄、照常回傳）：錯了雖然不好、但讓使用者看到 500 更糟的地方，例如公平性差 1 分錢。這時契約是一個偵測器，不是閘門。

`prod_toggle.py` 把三檔策略疊在同一個函式上：總和守恆用 `enabled=True`（`-O` 也不關、違反就擋）；公平性標成 `icontract.SLOW`（只有環境變數 `ICONTRACT_SLOW` 非空、且不在 `-O` 時才檢查）；同一條公平性再用一個自己寫的 `shadow` decorator 抽樣、只記 log。

```
-- 預設
__debug__=True ICONTRACT_SLOW='' SHADOW_RATE=0.0
  回傳 [335, 333, 333] | shadow 違反次數: 0
-- ICONTRACT_SLOW=1
__debug__=True ICONTRACT_SLOW='1' SHADOW_RATE=0.0
  擋下: 同權重最多差 1（SLOW）: fair(weights, result):
-- ICONTRACT_SLOW=1 + -O
__debug__=False ICONTRACT_SLOW='1' SHADOW_RATE=0.0
  回傳 [335, 333, 333] | shadow 違反次數: 0
-- SHADOW_RATE=1.0 + -O
WARNING contract fairness(shadow) violated: args=(Money(minor=1001, currency='USD'), [1, 1, 1]) result=[...]
__debug__=False ICONTRACT_SLOW='' SHADOW_RATE=1.0
  回傳 [335, 333, 333] | shadow 違反次數: 1
```

（最後一段的 `result=[...]` 是我們截斷的。）icontract 的 `error=` 參數可以換成自訂例外，但它的介面是「回傳一個例外讓 icontract 丟出」，沒有「只記錄不丟」的模式，所以 fail-open 要自己包一層。這是 2.7.3 原始碼裡 `error` 參數 docstring 描述的行為。

## 對比與取捨

| 方案 | 抓到什麼 | `-O` 下 | 訊息品質 | 適用 |
|---|---|---|---|---|
| 手寫 `if ...: raise ValueError` | 不合法輸入 | 保留 | 自己寫 | 規格要求的錯誤行為、外部輸入驗證 |
| `assert` | 內部不該發生的狀態 | 編譯期移除 | 只有你給的字串 | 開發期的自我檢查 |
| icontract | pre / post / invariant / OLD | import 期不包裝（可 `enabled=True`） | 印出所有變數值 | 想要最好的違反訊息、類別繼承契約 |
| deal | 上述 + `raises`、`has` 副作用 | 執行期跳過（可 `deal.enable()`） | 精簡 | 要宣告例外與純度、想要內建測試產生 |
| PBT property（Ch 15–16） | 同樣的規格，寫在測試裡 | 不相關（只在測試跑） | Hypothesis 的反例 | 規格需要跨多次呼叫比較（例：等價、單調） |
| 型別（[Ch 7](./07-type-systems-as-guardrails.md)） | 形狀錯誤 | 不相關（靜態） | 編譯器訊息 | 能用型別表達的就先用型別 |

## 踩雷集錦

1. **以為 decorator 順序無所謂**：`@icontract.invariant` 放在 `@dataclass` 裡面（下一行），定義 class 時就爆 `TypeError: Cannot overwrite attribute __delattr__ in class Person`。icontract 會把 class 上的公開方法與 dunder 方法（包括從 `object` 繼承來的 `__setattr__`、`__delattr__`）換成檢查不變式的包裝，直接設在這個 class 上；frozen dataclass 接著要裝自己的 `__setattr__` / `__delattr__`，發現 class 裡已經有了就拒絕。不變式要寫在 `@dataclass` **外面**（上一行）。
2. **把 icontract 的 lambda 契約當一般函式呼叫**：`icontract.ensure(lambda ...)(half)` 不用 `@` 語法，平常沒事，**違反的那一刻**才爆 `SyntaxError: Decorator corresponding to the line 14 could not be found`，連原本的違反訊息都看不到。icontract 靠回頭解析 decorator 原始碼產生訊息；要動態包裝就用具名函式，或改用 `@` 寫法。
3. **以為 deal 的不變式在建構時就檢查**：`@deal.inv` 加在 frozen dataclass 上，`Person("")` 照樣建出來（`frozen dataclass 建構成功： PersonInvarianted(name='')`），直到呼叫方法才丟 `InvContractError`。deal 靠攔截 `setattr` 與方法呼叫，frozen dataclass 的建構子繞過了它。非 frozen 的 dataclass 建構時就會檢查（`pitfalls.py 3` 兩種都實測）。另外 class 名字會被改成 `...Invarianted`，依賴 `__name__` 的程式要注意。
4. **把外部輸入驗證寫成前置條件**：把 `allocate` 開頭的 `raise ValueError` 換成 `@icontract.require`，一般模式下丟的變成 `ViolationError`，呼叫端的 `except ValueError` 接不到；`-O` 下檢查整個消失，`[0, 0]` 一路走到 `// wsum` 變成 `ZeroDivisionError`。Meyer 反對重複檢查，但他也說誰來檢查是「a pragmatic decision about division of labor」；論文裡讀使用者輸入的例子（Figure 12）用的是例外與 retry，不是前置條件。**來自使用者或網路的輸入不是契約，是要驗證的資料**。
5. **以為加了契約就等於有測試**：本章第一個實驗，契約全開、10 個範例測試全綠。契約沒有輸入就沒有判決，一定要配上 PBT、fuzz 或真實流量。
6. **忘了 agent 也能改契約**：契約和實作在同一個檔案，agent 被要求「讓測試通過」時，把 `<= 1` 改成 `<= 2`、或刪掉一條 `@ensure`，和改測試是同一種獎勵駭客（[Ch 4](./04-reward-hacking.md)）。契約行的變動要像測試檔一樣列入 diff 規則，並在審查時特別看。
7. **只看第一個失敗**：Hypothesis 會把丟出位置相同的違反當成同一個 bug（本章的 B6 被 B7 遮住），`deal.cases` 預設只報一個。看到一個反例修完之後要重跑，不要以為那個函式只有一個 bug。

## 進階：再往深一層

**會改動輸入的函式要比「之前」與「之後」**。Eiffel 用 `old` 關鍵字；icontract 用 `snapshot` 在呼叫前擷取值，後置條件透過 `OLD` 取用。`advanced_old.py` 是一個 agent 常見的漏寫：就地套用轉帳時只加了付款人、忘了扣收款人：

```python
@icontract.snapshot(lambda balances: sum(balances.values()), name="total")
@icontract.snapshot(lambda balances: dict(balances), name="before")
@icontract.ensure(lambda OLD, balances: sum(balances.values()) == OLD.total, "轉帳不改變總額")
@icontract.ensure(
    lambda OLD, balances, transfers: all(
        balances[k] == OLD.before[k]
        + sum(t.minor for t in transfers if t.src == k)
        - sum(t.minor for t in transfers if t.dst == k)
        for k in balances),
    "每個人的淨額照轉帳清單變動",
)
def apply_transfers(balances: dict[str, int], transfers: list[Transfer]) -> None:
    for t in transfers:
        balances[t.src] += t.minor
        # balances[t.dst] -= t.minor   ← 漏掉這行
```

```
File lab/ch21/advanced_old.py, line 18 in <module>:
每個人的淨額照轉帳清單變動: all(
...
OLD.before was {'alice': 500, 'bob': -300, 'carol': -200}
all(...) was False, e.g., with
  k = 'alice'
balances was {'alice': 500, 'bob': 0, 'carol': 0}
...
```

（`...` 與 `all(...)` 是我們省略的多行條件與其餘變數；完整輸出見 run.sh 第 9 節。報出來的是「每個人的淨額」那條，總額那條同樣不成立，但 icontract 回報第一個檢查失敗的條件。）`snapshot` 要複製資料，大物件時成本不小，這正是 `enabled=icontract.SLOW` 的典型用途。

**繼承與 Liskov**。DbC 對子類別的規則是：前置條件只能放寬、後置條件與不變式只能加強，這樣子類別才能在任何地方替換父類別。icontract 要求繼承 `icontract.DBC`（或用 `DBCMeta`）才會照這個規則合併契約；文件警告不這樣做時契約會「leak」到父類別。agent 產生一個新子類別、順手放寬了某個後置條件，這是型別系統看不到、契約才看得到的錯。

**契約先行，讓 agent 實作**。把契約當成給 agent 的規格：人寫 docstring 與契約、agent 只准改函式本體，搭配 [Ch 6](./06-verification-loops.md) 的 outer loop 在可信副本上跑 PBT。這把 [Ch 2](./02-verification-validation-oracle.md) 的「oracle 要和實作獨立」落實到檔案層級。限制在於契約本身可能寫錯或寫太弱（只寫總和守恆就放過了 B1），這是 [Ch 27](./27-verus-lean-spec-hacking.md) 要談的「誰來驗規格」。

## 動手練習

1. 替 `fx.convert` 寫兩條後置條件：`isinstance(result, Money)`，以及「結果與用 `Decimal` 精確算出的值相差不超過 0.5 個最小單位」。先預測它們會抓到 B3、B4 的哪幾個輸入，再實際跑 `demo_catch.py` 的最後兩行驗證。想一想：第二條是不是已經變成一個參考實作（[Ch 20](./20-differential-testing.md)）？
2. 把 B5 的檢查從 `settle` 的後置條件移到 `Transfer` 的不變式（`minor > 0`）。違反訊息裡的位置變成哪裡？哪一種比較容易讓 agent 找到真正該修的那一行？
3. 照踩雷 4 的反面，把 `allocate` 改成「外部輸入用 `ValueError` 驗證、內部一致性用契約」，然後用 `python -O` 跑 `pitfalls.py 4` 的同一組輸入確認行為正確。
4. 延伸 `lab/ch04/detect_hacks.py`：新增一條規則，diff 裡出現被刪除或被改動的 `@icontract.` / `@deal.` 行就標成高風險。用一個把 `<= 1` 改成 `<= 2` 的手工 diff 測它。

## 本章重點整理

- 契約把規格寫在函式身上：前置條件是呼叫者的義務、後置條件是函式的義務、不變式是物件的義務；違反時責任歸屬隨之確定。
- 契約是 oracle 不是輸入產生器。原本 10 個範例測試在契約全開時一個都沒觸發；配上 Hypothesis 後抓到 B1、B2、B5、B6、B7，deal 的 `raises` 再加 B8。
- `assert` 在 `-O` 下是編譯期移除；icontract 與 deal 預設也跟著 `__debug__` 關掉。必須永遠檢查的東西（外部輸入、金額守恆）不能只靠斷言。
- 成本以每次呼叫的固定開銷為主，小函式上相對昂貴、絕對值是微秒級；生產環境用分檔：便宜且關鍵的 fail-closed、昂貴的標 SLOW、可疑的 fail-open 抽樣記錄。
- 契約和實作同檔，agent 改得到；契約行的變動要列入審查重點。

## 自我檢核

- [ ] 不看筆記，用 `allocate` 當例子，畫出 client 與 supplier 的義務／好處表，並說明前置條件被違反時該怪誰。
- [ ] 有人說「我們已經在每個函式加了契約，所以不需要 PBT 了」，你會用本章哪個實驗反駁？
- [ ] 解釋 assert、icontract、deal 在 `python -O` 下各自「關掉」的機制差在哪一層（編譯、import、呼叫）。
- [ ] 為什麼 `allocate` 開頭的 `raise ValueError` 不應該改成 `@require`？說出兩個實際會發生的後果。
- [ ] 想一個你工作中的函式：哪一條契約該 fail-closed、哪一條該 fail-open 抽樣？理由是什麼？
- [ ] 一個 agent 的 PR 只改了一行 `@icontract.ensure`，你會怎麼判斷它是在修 bug 還是在獎勵駭客？

## 延伸閱讀

### 論文

- **[Applying "Design by Contract"](https://se.inf.ethz.ch/~meyer/publications/computer/contract.pdf)** — Bertrand Meyer，IEEE Computer 25(10):40–51（1992），DOI 10.1109/2.161279
  - **核心貢獻**：把契約隱喻（client / supplier 的義務與好處）系統化成軟體設計方法，並把它和例外處理、繼承規則連起來。
  - **讀哪裡**：Table 1 與 No Hidden Clauses、「Defensive programming revisited」、「Why monitor?」三段（本章「Meyer 原文核對」都出自這裡）；繼承與 Figure 8 那段對應本章進階的 Liskov 規則；Figure 12 是處理使用者輸入的例子。
  - **注意**：PDF 是掃描頁加 OCR 文字層，雙欄排版抽出來會交錯；前提知識是基本的物件導向概念，不需要會 Eiffel。
- **[An Axiomatic Basis for Computer Programming](https://www.cs.cmu.edu/~crary/819-f09/Hoare69.pdf)** — C. A. R. Hoare，CACM（1969）
  - **核心貢獻**：用「前置斷言、程式、後置斷言」的三元組與一組公理、推論規則描述程式正確性，是前置／後置條件的形式化起點。
  - **讀哪裡**：指派、組合、迴圈的公理與推論規則那幾頁；後面的證明例子在 Part 4 讀 Dafny 時再回來看。這份 PDF 是掃描版，本課沒有逐字核對內文，引用時請以原文為準。
  - **和本章的關聯**：本章的執行期契約是在「跑的時候」檢查 P 與 Q；Part 4 的演繹驗證是在「不跑」的情況下證明它們。

### 官方文件

- **[Eiffel：ET: Design by Contract, Assertions and Exceptions](https://www.eiffel.org/doc/eiffel/ET-_Design_by_Contract_%28tm%29%2C_Assertions_and_Exceptions)**
  - **讀哪裡**：「Design by Contract basics」與「Run-time assertion monitoring」兩節；本章「發佈時開到哪一級」與「routine body should never test for the precondition」兩段引文出自這裡。
  - **學到什麼**：監控分級（`no` / `require` / `ensure` / `invariant` / `all`）與發佈時的取捨，是 icontract `enabled` 與 deal `enable()` 的思想來源。前提：不需要會 Eiffel，語法很接近虛擬碼。
- **[icontract Usage](https://icontract.readthedocs.io/en/latest/usage.html)**
  - **讀哪裡**：「Invariants」「Snapshots」「Inheritance」「Toggling Contracts」四節。
  - **學到什麼**：不變式在哪些時間點檢查、`SLOW` 的設計意圖、繼承時契約怎麼合併。前提：會寫 Python decorator。
- **[deal：Runtime](https://deal.readthedocs.io/basic/runtime.html)** 與 **[deal：Tests](https://deal.readthedocs.io/basic/tests.html)**
  - **讀哪裡**：Runtime 的「Contracts on production」「Permamently disable contracts」；Tests 頁 `deal.cases` 的基本用法與 `kwargs` 範例（`seed`、`count` 等參數在 API 文件）。
  - **學到什麼**：deal 的開關是執行期狀態、`-O` 與 `enable()` 的警告機制，以及 `deal.cases` 怎麼把型別註記變成 Hypothesis 策略（和本章踩到的產生器問題對照著讀）。
- **[Python 語言參考：The assert statement](https://docs.python.org/3/reference/simple_stmts.html#the-assert-statement)** 與 **[命令列 `-O`](https://docs.python.org/3/using/cmdline.html#cmdoption-O)**
  - **讀哪裡**：assert 那一小節的兩段等價式與「emits no code」那句。
  - **學到什麼**：`__debug__` 是編譯期常數，這是本章所有「`-O` 下消失」現象的根源。
- **[CrossHair：Kinds of Contracts](https://crosshair.readthedocs.io/en/latest/kinds_of_contracts.html)**
  - **讀哪裡**：頁首列出 CrossHair 認得的契約種類（assert、PEP 316、icontract、deal），再點進「icontract Support」「Deal Support」兩頁。
  - **和本章的關聯**：說明同一份契約怎麼被符號執行引擎讀取；[Ch 24](./24-smt-symbolic-execution.md) 前先讀，知道哪些契約寫法 CrossHair 支援。

契約回答「這一次呼叫對不對」，但並發與分散式的 bug 常常要特定的事件順序才會出現，單次呼叫看起來每一步都對。下一章把時間、網路與排程收進一個可種子化的模擬器，讓那些順序可以被重現。

→ [Ch 22 Deterministic simulation testing](./22-deterministic-simulation-testing.md)

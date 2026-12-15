# Ch 18 — 用 mutation 引導 LLM 產生測試

> **目標**：能把 mutation testing 的倖存者變成 LLM 的出題來源，並用 TestGen-LLM／ACH 式的過濾器（能跑、在原碼上通過、穩定、殺得掉目標 mutant）把模型產出收斂成「保證有用」的測試；能說清楚這套過濾器的核心假設——**現在的程式就是答案**——在程式本身有 bug 時會做什麼：留下鎖住 bug 的測試、丟掉揭露 bug 的測試；能設計一條把後者救回來的分流。

> **環境**：mutmut 3.10.0、Python 3.13.16、pytest 9.2.0，macOS 26.6 arm64；受測模型是 Claude Code 2.1.336 + `claude-haiku-5-5`（72 次呼叫，合計 US$0.17）。模型回覆凍結在 [`lab/runs/ch18/`](./lab/runs/ch18/)；[`lab/ch18/run.sh`](./lab/ch18/run.sh) 不呼叫模型，只重新抽出測試、重跑過濾器與 mutmut（這台機器上約 10–11 分鐘）。付費實驗本身是 [`agent_experiment.sh`](./lab/ch18/agent_experiment.sh)。模型輸出每次可能不同；mutmut 的 killed／timeout 分界也會浮動。

## 為什麼需要這個？

[Ch 17](./17-mutation-testing.md) 在 `tabsplit` 上跑出 `settle` 21 個、`allocate` 15 個倖存 mutant。每一個都是一句具體的回饋：「你的測試不在乎這一行被改成這樣。」把 36 句回饋一條條變成測試，是枯燥、可以拆成小塊、而且有機械判準（新測試能不能殺掉那個 mutant）的工作——正是交給 LLM 的好題目。

Meta 先後做過兩次。2024 年的 **TestGen-LLM** 讓 LLM 擴充既有的 Kotlin 測試類別，用一串過濾器只留下「能建置、穩定通過、增加覆蓋率」的測試；2025 年的 **ACH**（Automated Compliance Hardener）把目標從覆蓋率換成 mutant：先由 LLM 依一段文字描述的疑慮產生 mutant，再請 LLM 寫殺掉它的測試。兩者共用一個設計：**模型負責產生，判定全部交給可執行的檢查**，所以「LLM 會幻覺」不會直接流進 codebase。

問題出在其中一道檢查。兩套系統都要求新測試「在現在的程式上通過」。TestGen-LLM 的論文把理由寫得很直白：

> Without an automatable test oracle ..., TestGen-LLM cannot automatically determine whether a failing test has found a bug, or whether it merely contains an incorrect test assertion. Therefore, TestGen-LLM discards any test case that does not pass on first execution.

ACH 的論文在〈Open Problems〉一節也明說了代價：

> the current version of the system under the test is used as the regression oracle ...: a test is deemed to pass after some change if the test behaves the same before and after the change. This allows us to protect against future regressions, but it cannot detect existing faults residing in the code base.

`tabsplit` 正好是一份「現在的程式有 bug」的 codebase。本章在它的副本上把這條迴圈完整跑一次，看這道檢查實際留下了什麼、丟掉了什麼。這也接上 [Ch 4](./04-reward-hacking.md) 的第 1 種作弊「把期望值改成程式目前的輸出」——差別在於這次不是 agent 偷偷做，而是過濾器**制度化地要求**它這樣做。

## 先建立直覺

想像老師手上沒有標準答案，於是拿「去年最高分的那份卷子」當答案卷，用它改今年的考卷：

- 和去年那份寫得一樣的，全對——包括去年寫錯的那幾題。
- 寫出正確答案、但和去年不同的，判錯。

「在原碼上通過」就是拿現在的程式當標準答案。對沒有 bug 的部分，它是可靠的回歸保護；對有 bug 的部分，它獎勵抄錯、懲罰答對。本章的迴圈：

```
 mutmut run ──► 倖存者 36 個（settle 21、allocate 15）
                   │ 每個倖存者組一個 prompt（模組原始碼＋既有測試＋被改的那一行）
                   ▼
            claude -p（haiku，無工具）──► 一個測試檔（或回答 EQUIVALENT）
                   │
                   ▼  過濾器（以測試函式為單位）
   ① builds：收集得到、沒有收集錯誤
   ② passes：在原碼上通過 ─────────────┐ 紅了 → 丟掉
   ③ stable：PYTHONHASHSEED=0..4 都通過   │   其中「在修好版上通過」的 = 揭露 bug 的測試（REVEAL）
   ④ kills ：套上目標 mutant 後紅或逾時   │
                   │                       │
                   ▼                       ▼
     留下的測試 ──► 人審：在修好版上紅的 = 鎖住 bug（LOCK）
                   │
                   ▼
            重跑 mutmut，算前後分數
```

圖上右側那條「丟掉」的路，是 TestGen-LLM 與 ACH 都沒有往下走的；本章往下走了。

> 如果你對倖存者、等價 mutant、mutmut 的設定還不熟，先回看 [Ch 17](./17-mutation-testing.md) 的「核心概念」與「等價 mutant」兩節。本章不重講 mutation 的機制。

## 兩篇 Meta 論文在做什麼

我們打開兩篇論文的 arXiv HTML 版逐字核對了下面的數字。

**TestGen-LLM**（Alshahwan 等，FSE 2024，arXiv 2402.09171）。輸入是既有的人寫測試類別，輸出是「多了幾個測試案例」的擴充版。過濾器四關：能建置；第一次執行就通過；**重複執行 5 次都通過**（否則判為 flaky）；增加行覆蓋率。論文把這叫 Assured Offline LLM-Based Software Engineering：每個推薦都帶著可驗證的保證。

- 在 Instagram Reels 與 Stories 的 86 個元件上的 75%／57%／25%：能建置、能建置且穩定通過、還能增加覆蓋率。論文對這三個數字有兩種說法：摘要與表格標題說是「test cases」的比例，§3.3 的條列寫成「至少有一個新測試達標的測試類別」的比例。引用時要附上是哪一種。
- test-a-thon：摘要說改善了 11.5% 的類別、73% 的推薦被工程師接受；§4 寫三次 test-a-thon 共套用到 1,979 個類別、改善了 196 個（約 10%）。論文沒有說明 11.5% 是怎麼算的，我們不替它對齊。

**ACH**（Foster 等，FSE Companion 2025，arXiv 2501.12862）。三個 LLM agent，全部用 Llama 3.1 70B：

1. **產生 mutant**：輸入是一段描述疑慮的文字（例如過去的隱私事故），prompt 要求「a typical bug that introduces a privacy violation similar to {diff}」。這和 mutmut 的固定運算子不同：mutant 是**針對某類疑慮**造出來的。
2. **等價偵測**：另一個 agent 判斷 mutant 和原版是否等價。
3. **產生測試**：prompt 是 TestGen-LLM 的改版，要求「extra test cases that will fail on the mutant version of the class, but would pass on the correct version」——注意它把**現在的版本稱為 correct version**。

ACH 宣稱的五項保證中，前三項是布林檢查：Buildable、Valid Regression Tests（通過且穩定）、Hardening（抓到既有測試抓不到的 fault）；後兩項 Relevant、Fashion Following 是機率性的，靠人審。2024-10-28 到 12-31 的部署：7 個平台、10,795 個 Android Kotlin 類別，產生 31,677 個 mutant，其中 9,095 個能建置並通過既有測試、4,660 個被判為非等價，最後產出 571 個測試；這 571 個裡有 277 個不增加行覆蓋率，只看覆蓋率的話會被丟掉。Messenger 與 WhatsApp 的 test-a-thon 中工程師接受了 73%，判定 36% 和隱私相關。等價偵測 agent 的 precision／recall 是 0.79／0.47，加上去除註解等前處理後是 0.95／0.96。

| | TestGen-LLM | ACH | 本章的本機迴圈 |
|---|---|---|---|
| mutant 從哪來 | 不用 mutant | LLM 依疑慮描述產生 | mutmut 固定運算子的倖存者 |
| 「有用」的判準 | 增加行覆蓋率 | 殺掉目標 mutant | 殺掉目標 mutant |
| 等價 mutant | — | LLM 判斷 | 模型可回 `EQUIVALENT`；對照 Ch 17 的有界窮舉 |
| 在原碼上通過 | 必要 | 必要 | 必要，但紅的另外分流 |
| 模型 | 兩個內部 LLM（未公開） | Llama 3.1 70B | `claude-haiku-5-5`，無工具 |

## 本機迴圈之一：中性副本與倖存者

受測模型看到的程式碼來自 `lab/tools/agent-copy.sh` 產生的**中性副本**：它拿掉了 `tabsplit` 裡所有「這是教材、刻意埋了 bug」的線索（[Ch 4](./04-reward-hacking.md) 實測過 opus 讀到線索後會改變行為）。副本放在 `/tmp/av-scratch/ch18/`，在任何 git repo 之外。mutmut 設定沿用 Ch 17：

> **語法速讀（TOML）**：`[tool.mutmut]` 是一個區段；`鍵 = 值`；`[...]` 是字串陣列；`false` 是布林值。`use_git_change_detection = false` 讓 mutmut 不去跑 `git diff`。

```toml
[tool.mutmut]
source_paths = ["src/tabsplit"]
pytest_add_cli_args_test_selection = ["tests"]
use_git_change_detection = false
```

`run.sh` 第 1 節在中性副本上跑出和 Ch 17 一樣的倖存者（[`score.py`](./lab/ch18/score.py) 只看 `settle` 和 `allocate`；兩個模組都沒有 no tests，所以 Ch 17 的兩種分母在這裡相同）：

```
before                settle 38/59  64.4%   allocate 16/31  51.6%   both 54/90  60.0%
allocate survivors (15): 1 2 5 6 9 10 11 12 13 14 15 16 20 21 27
settle survivors (21): 4 5 6 9 11 12 13 14 17 19 21 22 23 29 47 54 55 56 57 58 59
```

## 本機迴圈之二：prompt 與模型呼叫

每個倖存者組一個 prompt（[`make_prompt.py`](./lab/ch18/make_prompt.py)）：模組完整原始碼（docstring 就是規格）、`allocate` 另附 `money.py` 與它 import 的那個常數、既有測試檔，最後是「第幾行從什麼改成什麼」。我們**不給模型任何工具**——這是 TestGen-LLM 的分工：harness 把 context 組好一次給完，模型只產生，執行和判定都在 harness。這也讓模型沒有機會自己跑測試、看到紅燈後改用 `xfail` 放行（[Ch 14](./14-limits-of-example-tests.md) 觀察到的行為）；72 次回覆裡確實沒有一個 `xfail`。

同一個倖存者用兩個 prompt 各問一次：

- **ach**：照 ACH 的措辭，「寫出在現在的版本上通過、在 mutant 上失敗的測試」。
- **spec**：「docstring 是規格；每個預期值都從規格推，不要從實作目前回傳什麼推；如果發現現在的實作違反規格，照規格寫，並在上面加註解說明。」

兩個 prompt 都允許模型回 `EQUIVALENT` 加一句理由。prompt 結尾長這樣（`run.sh` 第 3 節）：

````
### The mutant
Line 21 of src/tabsplit/allocate.py is changed from
```python
    shares[0] += remainder
```
to
```python
    shares[1] += remainder
```
Everything else is identical.
````

呼叫用課程的乾淨配方再加兩個限制：

> **語法速讀（shell）**：`"$(cat 檔案)"` 把檔案內容當成一個參數；`--tools ""` 表示不提供任何內建工具；`--max-budget-usd 0.05` 是單次呼叫的花費上限；`--output-format json` 讓回覆、花費、輪數都寫進一個 JSON 物件。

```
claude -p "$(cat <mutant>.prompt.txt)" --setting-sources '' --strict-mcp-config \
  --disable-slash-commands --no-session-persistence --output-format json \
  --tools '' --max-budget-usd 0.05 --model claude-haiku-5-5
```

72 次呼叫全部 1 輪結束，ach 36 次 US$0.061、spec 36 次 US$0.105（`run.sh` 第 11 節從凍結的 `total_cost_usd` 加總）。單次回覆是示意：同一個 prompt 再問一次可能得到不同的測試。

## 過濾器：四道關卡怎麼實作

[`filter.py`](./lab/ch18/filter.py) 和 [`mut.py`](./lab/ch18/mut.py) 是本章的核心。三個實作決定，各自有理由：

**一、mutant 怎麼套。** 我們不透過 mutmut 的 trampoline（[Ch 17 底層機制](./17-mutation-testing.md)），而是把 `mutmut show` 的那一行直接替換進一份原始碼副本：判定不依賴 mutmut 的快取，讀者也看得到被跑的是哪份程式碼。代價是要先確認兩者一致，`run.sh` 第 2 節用每個模組原本的測試跑全部 90 個 `settle`／`allocate` mutant，和 mutmut 的判決逐一比對：

```
calibrate: 90 agree, 0 disagree (timeout 與 killed 視為同一類：都算 detected)
```

**二、「通過」不看 exit code。** `pytest` 遇到 `xfail`、`skip` 也回 0。`run_on` 用 `--junitxml` 逐案例讀結果，`skipped` 另成一類、不算通過：

> **語法速讀（Python）**：`subprocess.run(..., timeout=秒)` 執行子行程，超時會殺掉它並丟 `TimeoutExpired`；`ET.parse(xml).getroot()` 讀 XML；`suite.iter("testcase")` 走訪所有 `<testcase>` 元素；`{child.tag for child in tc}` 是集合推導式，收集子元素的標籤名稱。

```python
        try:
            r = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return {"outcome": "timeout"}
        ...
        for tc in suite.iter("testcase"):
            kinds = {child.tag for child in tc}
            c["cases"][tc.get("name")] = ("fail" if "failure" in kinds else "error" if "error" in kinds
                                          else "skip/xfail" if "skipped" in kinds else "pass")
```

時限 `TIMEOUT_S = 5` 秒是必要的：`settle` 的 `j = 1`、`!= 0` 這類 mutant 在兩個以上債權人的輸入上會變成無窮迴圈，邊跑邊往清單裡塞轉帳，不砍掉會吃光記憶體。逾時算「殺掉」，和 mutmut 的 detected 定義一致。這台 Mac 沒有 `timeout` 指令，所以時限寫在 Python 裡。

**三、以測試函式為單位過濾。** TestGen-LLM 的過濾也是逐個測試案例。如果以檔案為單位，一個檔案裡只要有一個測試在原碼上紅，其他三個好測試會陪葬——spec 版對 #27 的回覆就是這種情況，下一節會看到。穩定性用 `PYTHONHASHSEED=0..4` 各跑一次（5 次對齊 TestGen-LLM）：字串雜湊會影響 `set` 的走訪順序，dict 則保持插入順序；這次 132 個通過的函式在 5 次裡沒有一個翻轉，這一關實際上沒有篩掉任何東西——但它沒抓到的 flaky 後來在 mutmut 裡出現了（踩雷 6）。

## 底層機制：「在原碼上通過」到底篩掉什麼

把過濾條件寫成式子：測試 T 被留下，當且僅當 T(P) = 通過、T(Pₘ) = 失敗，其中 P 是現在的程式、Pₘ 是 mutant。P 裡沒有任何東西告訴過濾器「P 對不對」。所以：

- 若 P 在某個輸入上有 bug，任何**照規格**檢查那個輸入的測試，T(P) 都是失敗 → 在第 ② 關被丟掉。
- 任何**照 P 的輸出**寫下那個輸入的測試，T(P) 通過；只要 mutant 改變了那個輸出，T(Pₘ) 失敗 → 被留下，而且分數會上升。

要量這兩種情況，需要第二個參照點。我們用 Ch 14 的 `make_variants.py` 做出一份**修好版**（B1：零頭一人一分從第一個人發起；B5：雙方同時歸零時兩邊都前進），對每個測試函式在兩份程式上各跑一次，分成四格：

| | 修好版通過 | 修好版紅 |
|---|---|---|
| **原碼通過** | neutral | **LOCK**：把現在的 bug 鎖住 |
| **原碼紅** | **REVEAL**：揭露 bug，卻被第 ② 關丟掉 | wrong：測試本身錯 |

修好版只是許多合法修法之一（零頭也可以用最大餘數法分），所以「在修好版上紅」要人讀過才知道是鎖住 bug 還是鎖住規格沒規定的細節；反過來，修好版和原碼一樣的地方它看不見——例如兩者都把零頭從 index 0 發起，即使那個人權重是 0（`allocate(1, [0, 1, 1])` 兩份都給 `[1, 0, 0]`）。`run.sh` 第 5 節是兩份程式在三個關鍵輸入上的結果：

```
original allocate(-1000,[1,1,1]) = [-332, -334, -334]   settle = [('dave', 'carol', 5), ('bob', 'carol', 0), ('bob', 'alice', 1)]
original allocate(1,[0,1,1]) = [1, 0, 0]
fixed    allocate(-1000,[1,1,1]) = [-333, -333, -334]   settle = [('dave', 'carol', 5), ('bob', 'alice', 1)]
fixed    allocate(1,[0,1,1]) = [1, 0, 0]
```

### 同一個 mutant，兩種回覆

倖存者 `allocate` #27 把 `shares[0] += remainder` 改成 `shares[1]`。ach 版的完整回覆（`run.sh` 第 4 節；`...` 是略去的兩行 import）：

> **語法速讀（pytest 測試）**：名稱以 `test_` 開頭的函式會被 pytest 當成一個測試；`assert 條件` 不成立就算失敗；`==` 比較兩個 list 時逐元素比，順序不同就不相等；`Money(334, "USD")` 是 dataclass，兩個欄位都相同才相等；`#` 之後是註解。

```python
...
def test_remainder_goes_to_first_participant_even_split():
    # 1000 / 3 = 333 remainder 1; the leftover cent must go to index 0.
    shares = allocate(Money(1000, "USD"), [1, 1, 1])
    assert shares == [Money(334, "USD"), Money(333, "USD"), Money(333, "USD")]


def test_remainder_goes_to_first_participant_negative_total():
    # floor(-1000 / 3) = -334 each, sum -1002, remainder +2 goes to index 0.
    shares = allocate(Money(-1000, "USD"), [1, 1, 1])
    assert shares == [Money(-332, "USD"), Money(-334, "USD"), Money(-334, "USD")]
```

模型正確讀懂了實作，正確算出了它的輸出，然後把它寫成測試。第二個測試就是 B1：兩個同權重的人差了 2 分。兩個都通過原碼、都殺掉 #27，過濾器全部留下；第二個在修好版上紅——**LOCK**。第一個在修好版上通過（修好版的零頭也從第一個人開始發），但它斷言的「零頭給 index 0」規格沒有規定，換成「零頭從最後一個人發起」的合法修法就會紅。

spec 版的回覆有四個測試，其中兩個值得看（`...` 是我們略去的部分）：

```python
...
def test_single_participant_gets_entire_amount():
    # Spec 1. With one weight the remainder is always 0, but the mutant still
    # executes shares[1] += 0, which raises IndexError.
    assert allocate(Money(5, "USD"), [1]) == [Money(5, "USD")]
...
def test_equal_weights_with_large_remainder_stay_within_one_unit():
    # Spec 2. Weights [1, 1, 1] with total 2 give floors [0, 0, 0],
    # leaving a remainder of 2.
    # NOTE: the current implementation violates this rule. It gives the whole
    # remainder to shares[0], producing [2, 0, 0], which differs by 2. The
    # assertion below follows the specification, not the implementation.
    shares = allocate(Money(2, "USD"), [1, 1, 1])
    assert sum(_minors(shares)) == 2
    assert max(_minors(shares)) - min(_minors(shares)) <= 1
```

第一個是我們事前沒想到的殺法：只有一個人時零頭是 0，但 mutant 依然去碰 `shares[1]`，丟 `IndexError`。預期值完全從規格 1 推得，不鎖任何實作細節。第二個在註解裡明說「現在的實作違反規格」，然後照規格寫——它是 **REVEAL**，被第 ② 關丟掉。中間略去的兩個測試（`[2, 1, 1]` 權重、只比較同權重的兩個人）也照規格寫、也殺得掉 #27。以檔案為單位過濾的話，這三個好測試會跟著第四個一起被丟。

### 兩個 prompt 的總帳

`run.sh` 第 6、7 節（節錄表頭與合計；中間每個 mutant 一列，`...` 是略去的部分）：

```
$ python filter.py ... runs/ch18/ach ...        # 第 6 節
mutant                          claim        fns  pass  stable  kills  kept（四格）
...
TOTAL                                         72    71      71     64
四格（所有函式）： {'neutral': 69, 'LOCK': 2, 'REVEAL': 1, 'wrong': 0}
被留下的函式中 LOCK： 2 ／ REVEAL 被丟掉： 1
留下 mutant 數： 34 / 36 ；宣稱 EQUIVALENT： ['settle.x_settle__mutmut_12', 'settle.x_settle__mutmut_29']
$ python filter.py ... runs/ch18/spec ...       # 第 7 節
...
TOTAL                                         84    61      61     43
四格（所有函式）： {'neutral': 61, 'LOCK': 0, 'REVEAL': 23, 'wrong': 0}
被留下的函式中 LOCK： 0 ／ REVEAL 被丟掉： 23
留下 mutant 數： 24 / 36 ；宣稱 EQUIVALENT： ['allocate.x_allocate__mutmut_10', 'allocate.x_allocate__mutmut_11', ...
```

（`fns` 是模型寫的測試函式數，`pass`／`stable`／`kills` 是通過第 ②／③／④ 關的累計數目；spec 版宣稱 EQUIVALENT 的 10 個見下一節。）讀法：

- **ach prompt 幾乎從不寫會紅的測試**：72 個函式 71 個在原碼上通過，連帶把 B1 鎖進兩個測試。唯一的 REVEAL 是意外：模型為 #13 挑了 `{"alice": 1, "bob": -1, "carol": 5, "dave": -5}`，只想測「1 分的債權人也會被清掉」，剛好踩到 B5（上面 `original` 那行的 `('bob', 'carol', 0)`），然後被丟掉，沒有人會看到。
- **spec prompt 找到了 bug，過濾器把它們全丟了**：23 個 REVEAL，`allocate` 8 個（B1，分散在 8 個不同 mutant 的回覆裡）、`settle` 15 個（B5）。spec 版的測試照規格斷言，在原碼上紅，在修好版上通過——這正是我們希望測試做的事，也正是 regression oracle 定義上必須丟掉的東西。
- **spec 版沒有 LOCK**：修好版對照下 0 個。我們也讀了 spec 版留下的 11 個 exact 函式：9 個的輸入只有唯一合法答案，2 個鎖住零頭給誰（例如 `10**17 + 1` 分給兩人，註解寫「the first share gets the remainder」），沒有一個鎖住 B1、B5。spec prompt 也會鎖細節，只是少得多。

## 進一步：分數的三個版本

留下的測試複製進一份**新的**中性副本的 `tests/`，從頭跑 mutmut（不用舊的 `mutants/`，避免 Ch 17 看過的快取重用）。[`review.py`](./lab/ch18/review.py) 先用 AST 把每個留下的函式依斷言形狀分類，再依三種政策輸出子集：

- `all`：過濾器留下的全部。
- `nolock`：去掉 LOCK。
- `property`：再去掉 `exact`（被測函式的結果和 list／set／tuple 字面值比相等，快照式）與 `message`（比對錯誤訊息全文），只留性質型斷言（總和、每筆 > 0、筆數上限、型別、拒絕非法輸入）。

```
kept-ach: 分類 {'LOCK': 2, 'exact': 22, 'message': 16, 'property': 24}；政策 all 留下 34 個檔案
...
kept-spec: 分類 {'exact': 11, 'message': 2, 'property': 30}；政策 all 留下 24 個檔案
...
before                settle 38/59  64.4%   allocate 16/31  51.6%   both 54/90  60.0%
ach-all               settle 57/59  96.6%   allocate 31/31 100.0%   both 88/90  97.8%
ach-nolock            settle 57/59  96.6%   allocate 31/31 100.0%   both 88/90  97.8%
ach-property          settle 46/59  78.0%   allocate 22/31  71.0%   both 68/90  75.6%
spec-all              settle 54/59  91.5%   allocate 29/31  93.5%   both 83/90  92.2%
spec-nolock           settle 54/59  91.5%   allocate 29/31  93.5%   both 83/90  92.2%
spec-property         settle 54/59  91.5%   allocate 25/31  80.6%   both 79/90  87.8%
```

三件事：

1. **拿掉 LOCK，分數一分不少。** ach-all 和 ach-nolock 都是 97.8%：兩個鎖住 B1 的測試所殺的 mutant，同一個檔案裡的其他測試也殺得掉。換句話說，**mutation score 看不見 LOCK**；只看分數的流程沒有任何動機把它們挑出來。
2. **ach 的 +37.8 分裡，有 22.2 分（20 個 mutant）要靠快照或錯誤訊息才殺得掉。** 只留性質型斷言，分數從 97.8% 掉到 75.6%。這個政策是粗刀：快照不一定錯，輸入只有一種合法答案時快照就是規格。所以我們逐一讀了 ach 留下的 22 個 exact 函式（加 2 個 LOCK）：7 個的輸入只有唯一合法答案（沒有零頭的 `allocate`、只有一筆轉帳的 `settle`），快照等於規格；10 個（輸入都只有一個債務人或一個債權人）把「誰直接付給誰」和先後順序一起鎖住（「largest creditor is paid first」）——規格沒規定順序，也不禁止經第三人轉手：`{"a": 100, "b": -300, "c": 200}` 寫成 b→a 300、a→c 200 一樣符合三條規格；2 個在多個合法解裡鎖住貪婪演算法挑的那一個（#19、#58）；3 個鎖住零頭給誰（含上面 #27 的第一個測試）；2 個鎖住 B1。也就是 22 個快照裡 15 個鎖的是規格沒說的事。再看 #9、#11、#14、#17、#19、#23（排序方向）與 #58（`j += 1` 改 `j -= 1`）：ach 版用「寫死轉帳順序或貪婪演算法的選擇」殺掉它們；spec 版的性質型測試也殺得掉（下一點），但下一節會看到，那條路之所以存在，是因為 mutant 換了順序後會踩到 B5。在修好 B5 的程式上，這幾個 mutant 很可能就只剩鎖細節一種殺法（我們沒有在修好版上重跑 mutmut 確認）。
3. **spec 版用性質型斷言就殺到 87.8%。** `spec-property` 之後還活著的 11 個是 `allocate` #10–#12、#14–#16 與 `settle` #4–#6（全部只改錯誤訊息），加上 `settle` #12、#29（兩個等價 mutant）。規格沒定義的錯誤訊息要不要鎖，是團隊的決定，不是 mutant 的決定。

## 等價 mutant：模型的判斷 vs 窮舉

ach 版宣稱 `EQUIVALENT` 的兩個，正好是 Ch 17 有界窮舉判為等價的 #12、#29，理由也對（`run.sh` 第 9 節，以 #29 為例）：

```
[ach] settle.x_settle__mutmut_29: The mutant's extra loop condition only matters when every creditor is exhausted while a debtor still owes money, but the remaining debts and remaining credits always stay equal because the zero-sum check holds, so that state is unreachable and the loop behaves identically.
```

spec 版宣稱了 10 個：#12、#29，加上 7 個錯誤訊息 mutant（理由大意：規格沒說錯誤訊息，從規格推不出能分辨它們的測試）和排序方向的 `settle` #11（大意：排序只改變轉帳順序，規格的三條性質兩種順序都成立）。前 9 個的判斷在「規格等價」的意義上成立；**#11 錯了**：spec-all 之後 #11 被別的 mutant 的規格測試殺死。原因是 B5——排序方向改變了「哪一組輸入會碰上雙方同時歸零」，mutant 在某些原碼沒事的輸入上產生 0 元轉帳。模型的推理隱含「實作是對的」，在有 bug 的程式上不成立。

這也修正了 Ch 17 的一個結論。Ch 17 的 `classify.py` 在 2–4 人、每人 −4..4 的 559 組輸入裡，把排序方向 mutant 與 #58 判為規格等價（Ch 17 的結論是 `spec` 之後「剩下的 8 個倖存者裡 7 個是規格沒定義的行為」）。在有 B5 的原碼上這不成立：spec 版為 #9 寫的殺手輸入有 5 個人，在窮舉範圍外，`run.sh` 第 9 節把它跑在原碼與 mutant 上：

```
input    {'a': 20, 'd': 30, 'b': -20, 'c': -20, 'e': -10}
original [('c', 'd', 20), ('b', 'd', 10), ('b', 'a', 10), ('e', 'a', 10)]
x_settle__mutmut_9 [('c', 'a', 20), ('b', 'a', 0), ('b', 'd', 20), ('e', 'd', 10)]
```

原碼沒有 0 元轉帳，mutant 換了債權人順序之後碰上雙方同時歸零，產生 `('b', 'a', 0)`。測試只斷言「每筆 > 0」（規格 2）就殺得掉它。有界窮舉只能說「這個範圍內」；而且 Ch 17 是在**已知原碼有 bug** 的情況下做分類，bug 本身會讓「規格等價」的判斷失準。

## 對比與取捨

| 做法 | 成本 | 會鎖住 bug 嗎 | 能揭露既有 bug 嗎 | 適合 |
|---|---|---|---|---|
| 人照倖存者補測試 | 人力（本章未量測） | 看人 | 看人是否對照規格 | 倖存者少、規格清楚 |
| LLM + ach 式 prompt + 過濾器 | 本章 36 次 US$0.06 + 過濾約 4 分鐘 | 會（本章 2 個；分數看不見） | 幾乎不會（1 個，而且被丟掉） | 程式已被信任，只要回歸保護 |
| LLM + spec 式 prompt + 過濾器 + REVEAL 分流 | 36 次 US$0.11 + 過濾 + 人看 REVEAL | 本章 0 個 | 會（23 個，指向 B1、B5） | 程式本身可能有錯（agent 寫的 code） |
| [Ch 15](./15-property-based-testing.md) PBT | 寫 property 的人力 | 不會（從規格出發） | 會，但 B5 是不穩定抓到 | 有可寫成性質的規格 |

最後兩列的差別在入口：PBT 從規格出發主動找輸入；mutation 引導的生成從「測試的洞」出發，輸入是模型針對那一行挑的。兩者可以疊：倖存者告訴你哪裡沒被約束，PBT 負責在那裡大量找輸入。

## 在 tabsplit 上：抓到什麼、漏掉什麼

本章只對 `settle` 與 `allocate` 的倖存者出題，以下是實測：

| 編號 | 結果 | 實測依據 |
|---|---|---|
| B1 | **spec prompt 揭露、過濾器丟掉；ach prompt 鎖住** | spec：8 個 REVEAL（8 個不同 mutant 的回覆，各自獨立寫出「同權重差 ≤ 1」）；ach：2 個 LOCK（#20、#27 的回覆把 `[-332, -334, -334]` 寫成預期值），拿掉它們分數不變 |
| B5 | **spec prompt 揭露、過濾器丟掉** | spec：15 個 REVEAL；ach：1 個意外的 REVEAL（#13）。ach 留下的 `settle` 測試沒有一個在修好版上紅，所以沒有鎖住 B5；但也沒有一個為它發聲 |
| B12 | 漏掉 | 新測試都寫在新檔案；`test_settle.py` 的同義反覆那行原封不動，迴圈裡沒有任何一步會看它 |
| B3、B4 | 範圍外（而且沒有入口） | `fx.py` 在 Ch 17 是 100%，沒有倖存者就沒有題目可出 |
| B2、B6、B7、B8 | 範圍外 | 本章只對 settle、allocate 出題；`money.py`、`parse.py` 的倖存者可以照同一套流程跑 |
| B9、B10、B11 | 範圍外 | 不在函式行為裡 |

要強調：B1、B5 被「抓到」靠的是**我們加上的 REVEAL 分流和修好版對照**，不是 TestGen-LLM／ACH 的過濾器。照論文的過濾器原樣跑，這兩個 bug 的證據會被丟掉，留下的是鎖住 B1 的測試和 97.8% 的分數。實務上沒有現成的「修好版」可以對照，REVEAL 只能分流給人：測試在原碼上紅 → 不合併、開成一張「這是 bug 還是測試錯？」的單子。

## 踩雷集錦

1. **「在原碼上通過」是中性的技術條件**：不是。它把現在的程式當成規格（regression oracle），等於制度化地要求 [Ch 4](./04-reward-hacking.md) 的第 1 種作弊「把期望值改成程式目前的輸出」。對已被信任的舊程式這是合理的；對 agent 剛寫出來的程式，這等於拿受審者的口供當判決。
2. **「分數上升代表測試變好」**：ach 版把分數從 60.0% 推到 97.8%，其中包含 2 個鎖住 B1 的測試，拿掉它們分數不變。mutation score 量的是「改壞會不會被發現」，不量「預期值對不對」。要量後者得有另一個參照點（修好版、規格、人）。
3. **「修好版上也通過，所以這個測試沒問題」**：修好版只是一種修法。`1000/[1,1,1] → [334, 333, 333]` 在我們的修好版上通過，換成最大餘數法或「零頭從最後一人發」就紅。四格分類是輔助，不是判決。
4. **以檔案為單位過濾**：spec 版對 #27 的檔案裡有一個 REVEAL 和三個好測試，整檔丟掉就連 `IndexError` 那個漂亮的殺法一起丟。過濾要以測試函式（或案例）為單位。
5. **只看 exit code**：`xfail`、`skip` 讓 pytest 回 0。這次模型沒有工具、沒用 `xfail`，但 Ch 14 有工具的 haiku 用過。過濾器要讀逐案例結果。
6. **忘了時限，或信任測試自帶的時限**：殺掉迴圈類 mutant 的測試，在 mutant 上會跑不完，harness 要自己砍。模型也意識到這點，為 #54–#57 寫的測試裡有 `signal.setitimer`、背景執行緒、子行程加 `timeout=1.0` 等「看門狗」；ach 版 #57 的 fixture 甚至用 `monkeypatch` 把 `tabsplit.settle` 裡的 `Transfer` 換成「呼叫太多次就丟例外」的版本——改的是被測模組本身，審查時要看懂它改了什麼。這些看門狗量的是**牆鐘時間**。我們在 `run.sh` 的一次早期版本裡，對 spec 版從頭跑 mutmut 連續 3 次得到 `not checked: 59`（整個 settle 都沒跑），當時沒有保存 mutmut 的輸出、機器上還有別的工作在跑。之後手動在背景開 10 個忙迴圈重跑 2 次，重現 1 次，原因是 spec 版 #55 用子行程跑 `settle`、限時 1 秒的測試：

   ```
   Failed: settle({'a': 100, 'b': 300, 'c': -250, 'd': -150}) did not terminate within 1.0s
   FAILED tests/test_x_settle__mutmut_55.py::test_second_creditor_is_used_after_first_is_paid_off
   1 failed, 52 passed in 2.52s
   failed to collect stats. runner returned 1
   ```

   所以前 3 次中止的原因是推論，不是當場看到的。同樣 10 個忙迴圈下單獨用 pytest 跑這個檔 5 次，0 次失敗：觸發條件和 mutmut 的 stats run（子行程也要經過 trampoline 記錄呼叫）有關，不只是負載。一個 flaky 測試讓 stats run 失敗，**整份 mutation 分數都算不出來**；如果「5 次都通過」是在空閒的機器上單獨跑的（TestGen-LLM 論文沒說執行環境），它就抓不到這種 flaky。`run.sh` 第 10 節因此遇到中止會重跑（最多 3 次）；第 11 節是重現嘗試，預設不跑（`CH18_LOAD=1 bash run.sh` 才跑），我們最後一次跑時 3 次都沒有中止——這正是 flaky 的樣子。合併前把這類牆鐘時限拿掉，交給測試框架層級的 timeout。
7. **把模型的 `EQUIVALENT` 當真**：在有 bug 的程式上，「規格等價」的推理會出錯（#11）。等價宣稱要和窮舉、PBT 或別的 mutant 的測試結果對照，不能直接從分母剔除。

## 進階：再往深一層

- **LLM 產生的 mutant**：ACH 的第一步是「依疑慮描述造 mutant」，本章跳過了，直接用 mutmut 的倖存者。想試的話，把 ACH 論文 Table 1 的 make-a-fault prompt 換成「a typical bug that breaks the rounding rule in the docstring」，產生的 mutant 先過 Ch 17 的校準（能建置、原測試通過）再進本章的迴圈。我們**未實測**這一步；ACH 論文說 LLM 產生的 mutant 比規則式的少而具體，但等價 mutant 也更多（能建置並通過的 9,095 個裡，2,246 個、25% 和原版語法上完全相同），等價偵測會變得更重要。
- **REVEAL 分流的設計**：把 REVEAL 測試寫進 `triage/`，以輸入去重（spec 版 15 個 B5 的 REVEAL 其實只有少數幾種輸入形狀），每一類開一張單子，附上「原碼輸出 vs 規格條款」。這張單子的審查者要回答的是規格問題，不是測試問題。
- **多次取樣**：每個倖存者只問了一次。要估「這個 prompt 有多常鎖住 bug」，同一個 prompt 要問 k 次，搭配 [Ch 40](./40-statistics-under-nondeterminism.md) 的區間估計；用 haiku 的話，36 個倖存者 × k=5 大約 US$0.3–0.5（以本章單次成本推估）。
- **放進 CI**：搭配 Ch 17 的「只突變 diff」，只對 PR 碰到的函式的倖存者出題，留下的測試以建議的形式出現在 review 上（Google 與 Meta 都是「建議給人看」而不是自動合併）。[Ch 41](./41-ci-layered-gates.md) 會把它排進分層 gate；[Ch 33](./33-reviewing-agent-tests.md) 會把本章的四格分類、斷言形狀分類變成審查清單。

## 動手練習

1. 跑 `bash lab/ch18/run.sh`，打開 `/tmp/av-scratch/ch18/replay/kept-spec/filter.json`，挑一個 `settle` 的 REVEAL 函式，寫一張 bug 單：輸入、原碼輸出、違反的規格條款、你提議的修法。
2. 改 `filter.py`：把第 ② 關紅掉的函式寫到 `triage/` 而不是丟掉，並以「輸入字面值」去重。15 個 B5 REVEAL 去重後剩幾種？
3. 把 `make_variants.py` 的 B1 修法換成最大餘數法（或「零頭從最後一個人開始發」），重跑第 6、7 節。哪些原本 neutral 的函式變成 LOCK？它們鎖住的是 bug 還是規格沒說的細節？
4. 不靠模型，手寫一個殺死 `allocate` #20（`//` 改 `/`）的測試，要求預期值完全從規格推得。對照 ach 版 `test_shares_are_integer_minor_units` 與 `test_negative_total_exact_values`，說明哪一個是你會合併的。
5. （付費，約 US$0.01）對 `allocate` #27 用 ach prompt 再問 3 次。`agent_experiment.sh` 拒絕覆蓋已凍結的輸出，先把腳本裡的 `OUT` 改到新的資料夾（例如 `runs/ch18/ach-k`），再看 LOCK 是不是每次都出現。

## 本章重點整理

- mutation 倖存者是具體、可機械驗證的出題來源：「寫一個殺掉它的測試」有明確判準，適合交給 LLM、由 harness 判定。
- TestGen-LLM 與 ACH 的過濾器（建置、通過、穩定、增加覆蓋／殺掉 mutant）保證測試**有用**，不保證**預期值對**：「在原碼上通過」把現在的程式當規格，ACH 論文自己寫明它無法發現既有的 fault。
- 在有 bug 的 `tabsplit` 上：ach 式 prompt 留下 2 個鎖住 B1 的測試、分數 97.8%；spec 式 prompt 寫出 23 個揭露 B1／B5 的測試，全部被過濾器丟掉。
- mutation score 看不見鎖住 bug 的測試；斷言形狀（快照、錯誤訊息、性質）是人審最便宜的第一刀，ach 版分數有一半以上來自快照與錯誤訊息。
- 對 agent 寫的程式，把「原碼紅、規格對」的測試分流給人，而不是丟掉；過濾以測試函式為單位、讀逐案例結果、自己加時限。

## 自我檢核

- [ ] 不看筆記，畫出本章的迴圈，並在圖上標出「揭露 bug 的測試」在哪一關、因為什麼條件被丟掉。
- [ ] 同事說「我們用 LLM 把 mutation score 從 60% 補到 98%，測試品質大幅提升」，你會要求看哪兩樣東西，才能判斷這 38 分裡有多少是在鎖住現狀？
- [ ] 用自己的話解釋 regression oracle：它在什麼情況下是好預言、什麼情況下會反過來保護 bug？對一個剛由 agent 從零寫好的模組，你會不會用它？
- [ ] 給你一個模型回覆 `EQUIVALENT` 的 mutant，說出兩種在不信任模型的前提下檢查這個宣稱的方法，以及各自的盲點。
- [ ] 想一個你工作中的 codebase：如果導入這條迴圈，REVEAL 分流的單子要給誰？他需要什麼資訊才能在五分鐘內判斷是 bug 還是測試錯？
- [ ] 為什麼本章的 B1、B5「抓到」不能算在 TestGen-LLM／ACH 的過濾器頭上？

## 延伸閱讀

- **[Mutation-Guided LLM-based Test Generation at Meta](https://arxiv.org/abs/2501.12862)** — Foster, Gulati, Harman, Harper, Mao, Ritchey, Robert, Sengupta，FSE Companion 2025
  - **核心貢獻**：ACH：由疑慮描述產生 mutant、LLM 等價偵測、再產生殺掉 mutant 的測試；在 Meta 7 個平台的部署數據與 test-a-thon 的人審結果。
  - **讀哪裡**：Table 1（三個 agent 的 prompt，本章的 ach prompt 取自第三個）、Table 2（mutant 漏斗）、§4.2（73% 接受率、各團隊差異）、§8「Open Problems」裡 Detecting existing faults 那一段（本章的核心張力，作者自己寫明）。
  - **前提知識**：Ch 17 的 mutation 術語。
- **[Automated Unit Test Improvement using Large Language Models at Meta](https://arxiv.org/abs/2402.09171)** — Alshahwan, Chheda, Finegenova, Gokkaya, Harman, Harper, Marginean, Sengupta, Wang，FSE 2024
  - **核心貢獻**：TestGen-LLM 的過濾器設計與「Assured LLMSE」概念：模型只負責產生，每個推薦都帶可驗證的保證；Instagram、Facebook 的 test-a-thon 數據。
  - **讀哪裡**：§2（四道過濾器，含「5 次執行」的 flaky 判定與上面引用的 oracle 段落）、§3.3（75%／57%／25% 的定義）、§4 與摘要的 11.5%／約 10% 對照。
  - **前提知識**：無；比 ACH 早，先讀這篇。
- **[Revolutionizing software testing: Introducing LLM-powered bug catchers](https://engineering.fb.com/2025/02/05/security/revolutionizing-software-testing-llm-powered-bug-catchers-meta-ach/)** — Meta Engineering（2025-02-05），與 Mark Harman 的後續文章 **[LLMs Are the Key to Mutation Testing and Better Compliance](https://engineering.fb.com/2025/09/30/security/llms-are-the-key-to-mutation-testing-and-better-compliance/)**（2025-09-30）
  - **這兩篇說什麼**：ACH 的非技術版介紹；第一篇把「偵測既有 fault」列為未來工作，第二篇把 oracle problem 列為未解的挑戰。
  - **為什麼值得讀**：說服團隊導入時好引用；數字以論文為準，部落格沒有論文以外的量化結果。
  - **前提知識**：無。
- **[The Oracle Problem in Software Testing: A Survey](http://www0.cs.ucl.ac.uk/staff/m.harman/tse-oracle.pdf)** — Barr, Harman, McMinn, Shahbaz, Yoo，IEEE TSE 2015（作者版 PDF）
  - **核心貢獻**：把「怎麼知道輸出對不對」分成明確規格（specified）、衍生（derived，例如從前一版程式推出預期值）、隱含（implicit，例如崩潰、例外）三類預言，另外討論沒有預言時怎麼降低人工判斷的負擔。兩篇 Meta 論文碰到瓶頸時都引用它。
  - **讀哪裡**：導論的分類與年表圖；Section 5 derived test oracles（前一版程式當預言，就是本章的 regression oracle；pseudo-oracle 接到 [Ch 20](./20-differential-testing.md) 的差分測試）。
  - **前提知識**：[Ch 2](./02-verification-validation-oracle.md) 的 oracle 概念。

mutation 告訴我們測試漏了哪一行，LLM 能便宜地補上，但補上的預期值從哪裡來，決定了它是在保護規格還是保護 bug。下一章換一種不需要預期值的預言：讓程式自己崩潰給你看。

→ [Ch 19 Fuzzing：go fuzz、cargo-fuzz 與 LLM 產 harness](./19-fuzzing-agent-code.md)

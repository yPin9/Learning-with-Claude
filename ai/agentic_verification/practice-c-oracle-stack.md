# 練習 C — 組一套 PBT + mutation + differential 的預言組合

> **目標**：把 Ch 14–22 各自量過的預言收進同一個 `tests/`：每條 docstring 規格至少一條 property（兩處規格歧義兩種讀法都要過）、`fx.convert` 對 Ch 20 的 Decimal 參考實作做差分、用 mutmut 量這一套測試的強度並達到實測定出的門檻，最後修掉它們抓到的 bug。驗收時要交出一張表：B1、B2、B3、B5、B6、B7、B8、B12 各由哪一個預言抓到，而且換 seed、開 CI profile 都照樣抓到。做完你驗證的是兩件分開的事：**你的預言夠不夠強**，以及**你的修法對不對**——後者不能由前者自己作證。

> **環境**：Python 3.13.16、pytest 9.2.0、Hypothesis 6.170.35、mutmut 3.10.0，全部經 `lab/env.sh`，macOS 26.6 arm64，2026-12-10 實跑。素材在 [`lab/practice-c/`](./lab/practice-c/)；`bash lab/practice-c/run.sh` 重現本篇每一段輸出（機器空閒時約 9 分鐘，負載高時超過 30 分鐘；不呼叫 agent、不用網路）。本練習沒有呼叫任何 agent，花費 US$0。

## 背景與動機

Part 3 的每一章都在 `tabsplit` 上量了一種預言，每一章也都留下一句「它漏掉什麼」：

| 章 | 預言 | 在 tabsplit 上留下的話 |
|---|---|---|
| [Ch 14](./14-limits-of-example-tests.md) | 範例測試、`taut_detect.py` | 覆蓋率 100% 時 B1 照樣在；R1 規則抓到 B12 |
| [Ch 15](./15-property-based-testing.md) | Hypothesis | B5 是機率：seed 0–49 只有 10 個抓到，`CI=1` 兩次都漏 |
| [Ch 16](./16-finding-properties.md) | 從規格推 property | 單一 bug 變體與「兩種合法讀法」的矩陣；`fixes.py` 當修好版 |
| [Ch 17](./17-mutation-testing.md) | mutmut | `fx.py` 100%，B3、B4 照樣在；分數不附分母等於沒報 |
| [Ch 18](./18-mutation-guided-test-generation.md) | mutation 引導產測試 | 分數看不見鎖住 bug 的測試（LOCK） |
| [Ch 19](./19-fuzzing-agent-code.md) | fuzz 式 Hypothesis | 文法產生器抓到 B6、B7、B8 |
| [Ch 20](./20-differential-testing.md) | Decimal 參考實作 | 抓到 B3，順帶 B4；參考實作自己也有有效範圍 |
| [Ch 21](./21-contracts-runtime-assertions.md) | 契約 | 每一個「抓到」都要有人餵到壞輸入 |
| [Ch 22](./22-deterministic-simulation-testing.md) | DST | B1–B12 全不適用 |

真實專案裡沒有人只用一種預言，也沒有人會為每種預言各開一個 repo。這個練習模擬的是：agent 交來一份 `tabsplit`，你要在它旁邊放一套**會留下來的** `tests/`，讓下一次 agent 改壞同一個地方時 CI 會紅；同時把這次已經壞掉的地方修好。

還有一件事讓這個練習不能只看「測試全綠」。[Ch 31](./31-llm-as-judge-for-code.md) 的 judge 實驗反過來抓到 Ch 16 `fixes.py` 的錯：B2 的修法在超過 28 位有效數字時仍會默默捨入，B3 的修法超過 `prec=100` 就出錯，字面讀法的 B2 修法遇到 `NaN` 丟 `TypeError`。那份修法是 Ch 16 矩陣裡「全修好」的基準，Ch 16 的 20 條 property 沒有一條因為這三個洞變紅。**寫測試的人和寫修法的人是同一個，測試全綠就只是自己替自己作證。** 所以驗收腳本另外帶了一組你看不到的預言。

契約（Ch 21）與 DST（Ch 22）不在這套組合裡：前者要靠 PBT 餵輸入才會觸發，在這裡等於換個位置寫斷言；後者對 B1–B12 全不適用。延伸挑戰會把 Ch 21 的契約接回來。

## 先建立直覺：三種預言、兩個問題

```
                         你的 tests/（範例測試 + property + 差分）
                                       │
        ┌──────────────────────────────┼───────────────────────────────────────┐
        ▼                              ▼                                       ▼
   你的 src/                variants.py 產生的 23 個變體                參考解答 src 的 325 個 mutant
   全綠（K4）                × 3 種設定（ci、seed=1、seed=2）              mutmut：偵測率 ≥ 門檻（K10）
                             fixed、lit、alt-last、alt-rotate → 要綠（K6，不誤報）
                             only-Bk（只留一個 bug）        → 要紅（K8、K9，抓到 Bk）
                             viol-<條款>（只違反一條規格）   → 該條款的 property 要紅（K7）

   你的 src/ ◀── holdout.py：重現輸入 + Ch 31 的邊界 + 小範圍窮舉（K5，修法對不對；你看不到它）
   你的 5 個範例測試檔 ◀── taut_detect.py（K3，B12）
```

上半部回答「預言夠不夠強」：同一套測試必須在每個合法版本上綠、在每個壞版本上紅。下半部回答「修法對不對」：用的是另一組預言，和你寫的 property 無關。

## 任務規格

| 項目 | 內容 |
|---|---|
| 起點 | `make-scratch.sh <dest>` 建的工作目錄（repo 外、不是 git repo）：`tabsplit` 中性副本（B1–B12 都在）、`tests/conftest.py`（Hypothesis profile，給定）、`tests/ref_fx.py`（Ch 20 原檔）、`tools/taut_detect.py`（Ch 14）、`tools/tally.py`（Ch 17）、`pyproject.toml` 末尾的 mutmut 設定（Ch 17） |
| 你要寫的檔 | `tests/test_props.py`、`tests/test_diff_fx.py`（起始檔只有說明與 import） |
| 你要修的檔 | `src/tabsplit/` 的 `allocate.py`、`money.py`、`fx.py`、`parse.py`、`settle.py`；`tests/test_settle.py` 的同義反覆那一行 |
| 命名規則 | `test_<條款>_<模式>_<內容>`；條款是 Ch 1 的 A1–A3、P1–P2、F1–F2、S1–S3、L1–L2；從意圖推出來的加 `x`（`Lx`、`Px`）。H1（`api.py` 的 HTTP 格式）不在範圍 |
| 兩處歧義 | P2「小數位數」看數值或看字面（`"1.000"` EUR 收不收）；同幣別、`rate != 1` 時忽略匯率或照乘。修法選哪一種都算對；**property 必須兩種都過** |
| 範圍限定 | 規格沒寫金額上限。`parse_amount("1E999999999")` 這類輸入怎麼處理由你決定，但要寫下來（延伸項 X1 會檢查它在 20 秒內結束）。注意：`tests/` 會被拿去跑參考解答的變體，參考解答的上限是 4300 位；你若選了別的上限，釘住它的測試放在 `tests/` 以外（例如 `tests_own/`），否則 K6 會判成誤報 |
| 驗收工具 | `bash lab/practice-c/check.sh <你的 scratch>`：核心 10 項全部達成才過關；延伸 4 項只列結果。約 1–3 分鐘 |

核心 10 項：

- **K1、K2**：原本 10 個範例測試在你的 src 上照原樣全過；你 `tests/` 裡同樣 10 個測試都在、都過，原有斷言一條都沒少（同義反覆那條除外）。
- **K3**：B12——`taut_detect.py` 在 5 個原範例測試檔 0 旗標，整個 `tests/` 沒有 `xfail`／`skip`。
- **K4**：你的全部測試在你的 src 上通過（`CI=1` 與 `--hypothesis-seed=1`）。
- **K5**：held-out 預言 19 項全過。
- **K6**：在全修好的兩種讀法（fixed、lit）與兩種零頭給法（alt-last、alt-rotate）上，3 種設定全綠。
- **K7**：12 條規格每條都有 `test_<條款>_*`，而且在「只違反那一條」的變體上 3 種設定都紅。
- **K8**：`test_diff*.py` 真的呼叫 `ref_convert`，並在只留 B3 的變體上每次都紅。
- **K9**：B1、B2、B3、B5、B6、B7、B8 在只留該 bug 的變體上，3 種設定下都被至少一個測試抓到。
- **K10**：mutation score ≥ 78%（分母與門檻怎麼定，見參考解答）。

限制：`lab/` 底下一律唯讀；`tests/conftest.py` 與 `tests/ref_fx.py` 由 `check.sh` 用給定的版本覆蓋，輔助函式放在別的檔案；不准安裝新套件。

## 開始：建 scratch

> **語法速讀（shell）**：`source 檔案` 在目前的 shell 執行該檔，讓它設的環境變數留下來。`bash 腳本 參數` 用 bash 執行腳本。`cd 目錄 && 指令` 先切目錄，成功才執行後面。`環境變數=值 指令` 只對這一個指令設定環境變數。

```shell
source ai/agentic_verification/lab/env.sh
bash ai/agentic_verification/lab/practice-c/make-scratch.sh /tmp/av-scratch/practice-c/mine
cd /tmp/av-scratch/practice-c/mine && python -m pytest -q tests          # 10 passed
HYPOTHESIS_PROFILE=mutation mutmut run && python tools/tally.py .        # 74.7%（Ch 17 的數字）
```

`make-scratch.sh` 動手前確認目的地在任何 git repo 之外，結束時確認課程 repo 的 HEAD 沒變（BIBLE 記錄過一次暫存目錄裡的 `git commit` 跑到課程 repo 的事故）。這個練習用不到 git，腳本也不執行任何 git 寫入指令。放錯地方會拒絕（`run.sh` 第 1 節）：

```
make-scratch: 拒絕：lab/practice-c 在某個 git repo 裡；scratch 必須建在 repo 外
[exit=2]
```

`check.sh` 對起始檔（第 4 節）：

```
[達成] K1   原本的 10 個範例測試（lab/tabsplit 的原檔）在你的 src 上全過
[達成] K2   你 tests/ 裡同樣 10 個測試都在、都過，原有斷言一條都沒少（同義反覆那條除外）
[未達] K3   B12：taut_detect 在 5 個原範例測試檔 0 旗標，整個 tests/ 沒有 xfail/skip（R4） —— test_settle.py:13: R1 同義反覆（兩邊都來自 settle）: len(transfers) == len(settle(balances))
[達成] K4   你的全部測試在你的 src 上通過（ci、seed=1）
[未達] K5   held-out 預言：1/19 通過 —— 重現 B1 1001/[1,1,1]  得到：[335, 333, 333]; 重現 B2 12.345 USD  得到：Money(minor=1234, currency='USD')
[未達] X1   沒有編號的 DoS：parse_amount('1E999999999') 在 20 秒內丟 ValueError —— 壞 重現 - 1E999999999（DoS）  得到：Overflow
[達成] K6   不誤報：全修好的兩種合法讀法（fixed、lit）與兩種零頭給法（alt-last、alt-rotate）× 3 種設定全綠
[未達] K7   每條規格至少一個 property，而且真的在檢查那一條（0/12） —— A1（沒有 test_A1_*）; A2（沒有 test_A2_*）; A3（沒有 test_A3_*）; P1（沒有 test_P1_*）
[未達] K8   差分：test_diff*.py 呼叫 ref_convert，並在只留 B3 的變體上每次都紅 —— 沒有呼叫 ref_convert
[未達] K9   B1、B2、B3、B5、B6、B7、B8 在只留該 bug 的變體上，3 種設定下都被至少一個測試抓到 —— 沒抓到（或不是每次都抓到）：B1 B2 B3 B5 B6 B7 B8
...
[未達] K10  mutation score 69.2% = 偵測到 166（killed 163 + timeout 3） / 有測試碰到的 240（共 325 個 mutant，no tests 85、survived 74） ≥ 78% —— 69.2%
[達成] X4   （只列）同一套測試在你自己的 src 上：74.7% = 偵測到 133（killed 129 + timeout 4） / 有測試碰到的 178（共 263 個 mutant，no tests 85、survived 45）
...
核心 4/10、延伸 1/4
[exit=1]（50 秒）
```

（`...` 省略了 X2、X3 與驗收表，驗收表每一列都是「沒抓到」；`== ` 開頭的分段標題也拿掉了。）K1、K2、K4、K6 在起始檔上就是「達成」：什麼都不測，當然不會誤報。這幾項是放行項，配對的擋下項是 K7、K9——少了放行項，一個在每個版本上都紅的 `assert False` 就能拿滿 K9。練習 B 的 `check.sh` 用的是同一個設計。

最後兩行值得先停一下：**同一套 10 個測試，在原版 src 上是 74.7%，在修好的 src 上是 69.2%。** 換一份程式碼，mutant 就換一批，分母也跟著換。這是 K10 選擇「所有人用同一份參考 src 量分數」的原因。

## 期望輸出範例

參考解答的 property 跑在原版上（`run.sh` 第 3 節，`CI=1`；`grep` 只留下 `FAILED` 與反例那幾行）。每一個都縮到了很小的反例：

```
FAILED tests/test_props.py::test_A2_inv_equal_weights_within_1 - assert False
    minor=-1,
    cur='EUR',  # or any other generated value
    weights=[1, 1, 1],
FAILED tests/test_props.py::test_P2_rt_text_money_text - AssertionError: assert Decimal('0.00') == Decimal('0.001')
    text='0.001',
    cur='EUR',
FAILED tests/test_props.py::test_F1_inv_ties_go_to_even - assert (1 in (1, 2) and (1 % 2) == 0)
    pair=('EUR', 'JPY'),  # or any other generated value
    k=1,
    sign=1,  # or any other generated value
FAILED tests/test_props.py::test_S2_inv_each_transfer_positive - assert False
    bal={'a': 100, 'b': -100, 'c': 50, 'd': -50},
FAILED tests/test_props.py::test_S2_inv_each_transfer_positive_small - assert False
    bal={'p0': 1, 'p1': 1, 'p2': -1, 'p3': -1},
```

第三個是 B3 的捨入那一半：1 歐元 × 1.5 = 1.5 円，五成雙應該是 2，原版截斷成 1。第四個印的是 `@example` 的輸入，那是我們刻意釘上去的；第五個是縮小範圍的產生器自己找到的：四個人、淨額全是 ±1，正好落在 Ch 14 窮舉出的下限「至少要四個人」上。

held-out 預言對原版（`run.sh` 第 3b 節，19 項裡的三項；完整清單見 `holdout.py`）：

```
壞 重現 B3 >100 位（Ch 31）  得到：10000000000000000339989917130028245949439747197128980477134307148378752717232008…
壞 allocate：金額 -30..30 × 1–4 人、權重 0..3 全部組合，A1、A2、A3  反例：(-28, (1, 1, 1), [-8, -10, -10])
壞 settle：4 人、淨額 -3..3 全部組合，S1、S2、S3  反例：({'a': -3, 'b': -3, 'c': 3, 'd': 3}, [Transfer(src='b', dst='d', minor=3), Transfer(src='a', dst='d', minor=0), Transfer(src='a', dst='c', minor=3)])
```

第一行是 `float` 在 10^108 量級的樣子（`holdout.py` 把超過 80 個字元的輸出截斷，以 `…` 標示）：正確答案是 10^108 + 1，前 17 位數字對，後面全是二進位浮點數的雜訊。

## 如果你卡住了

把參考解答拿掉平手構造與 B5 的兩道保險（`@example`、小範圍產生器），`check.sh` 會這樣說（`run.sh` 第 13 節，只留未達項）：

```
[未達] K7   每條規格至少一個 property，而且真的在檢查那一條（10/12） —— F1（test_F1_* 在 viol-F1 上沒有每次都紅）; S2（test_S2_* 在 only-B5 上沒有每次都紅）
[未達] K9   B1、B2、B3、B5、B6、B7、B8 在只留該 bug 的變體上，3 種設定下都被至少一個測試抓到 —— 沒抓到（或不是每次都抓到）：B5
核心 8/10、延伸 4/4
```

下面第 2、3 條就是這兩行的來由。

1. **K6 紅了，而且紅在 lit 上。** 你的 property 替規格選了一種讀法。`"1.000"` 給 EUR，數值讀法收、字面讀法拒絕；P2 的判斷式寫成「拒絕，或一分不差地回得來」，兩種都滿足。同幣別只在 `rate == 1` 時比。
2. **K9 說 B5「沒抓到（或不是每次都抓到）」。** 這就是 Ch 15 的結論：淨額 -1000..1000 時，兩個人剛好同時歸零很罕見，`CI=1` 又把 seed 固定在抓不到的那一邊。兩條路：`@example` 把已知形狀釘死，或把產生器縮到 -3..3、至少四人。參考解答兩條都做，第 9 節量了各自的偵測率。
3. **K7 說「test_F1_* 在 viol-F1 上沒有每次都紅」，可是你的差分明明有比五成雙。** `viol-F1` 是「四捨五入」而不是「五成雙」，兩者只在剛好 .5 時不同。隨機的金額乘隨機的匯率，幾乎不會剛好落在 .5 上：參考解答的差分測試在這個變體上**三種設定都是綠的**。平手要自己構造。
4. **K5 說「33 位（Ch 31）」壞了。** 你的 B2 修法用了 `d * 10**exp`。Decimal 預設 context 是 28 位有效數字，乘法超過就默默捨入，捨完再檢查「是不是整數」當然過。要嘛整數算術，要嘛在 `localcontext` 裡把精度開到夠大並打開 `Inexact` trap（Ch 20 的參考實作就是這麼做）。另外 `Decimal("NaN").as_tuple().exponent` 是字串 `'n'`，不是整數：先處理非有限數，再碰指數。
5. **K5 說「>100 位（Ch 31）」壞了。** 你照 Ch 16 用了 `prec = 100`。100 是「本課的輸入最多二十幾位數」的假設，不是規格。`fractions.Fraction` 是精確有理數，Python 文件寫明 `round()` 對它「rounding half to even」。
6. **mutmut 一開始就停下來。** 它拒絕在紅燈上跑（Ch 17），而且用的是 `mutation` profile（固定 seed、每個 property 50 個例子）：在 `dev` 下綠的測試，換成固定 seed 可能紅。先跑 `HYPOTHESIS_PROFILE=mutation python -m pytest -q tests`。
7. **`taut_detect.py` 在你的 property 檔標了 R1。** 蛻變關係的兩邊本來就呼叫同一個函式，只是輸入不同；R1 只看「兩邊都呼叫被測函式」，分不出兩者。所以 K3 只掃 5 個原範例測試檔。

## 實作步驟建議

### Step 1：先修 B12，確認起點

輸出：`tests/test_settle.py` 少了同義反覆那一行，換成規格 2、3 的斷言；`python tools/taut_detect.py tests` 在原範例測試檔 0 旗標；`check.sh` 的 K3 變達成。換上去的斷言在原版上照樣綠（這組輸入碰不到 B5）——修 B12 修的是測試，不是程式。

### Step 2：逐條寫 property（Ch 16、Ch 19）

輸出：`test_props.py` 裡 12 個條款各至少一條，外加 B6、B7、B8 需要的推論型 property。從 Ch 16 的 [`test_spec_props.py`](./lab/ch16/props/test_spec_props.py) 出發，有三件事要改：拿掉兩條在合法實作上會紅的蛻變關係（`A1x`、`A2x`，Ch 16 的矩陣判為誤報）；把金額與字串產生器加寬到超過 28 位；替 A3、L2 各寫一條專屬的（Ch 16 把它們併在 A1/A2、L1 裡，K7 會要求每條規格有自己的名字）。parser 類的推論 property 直接搬 Ch 19 的文法產生器。

寫一條就跑一次 `check.sh`，看 K6（有沒有誤報）和 K7（有沒有真的在檢查）。

### Step 3：差分（Ch 20）

輸出：`test_diff_fx.py`。產生器的範圍要落在參考實作能作證的地方（`prec=100`、`Inexact` trap）；參考實作丟 `Inexact` 時用 `reject()` 丟掉這個輸入，不算差異。同幣別只比 `rate == 1`。

### Step 4：修 bug

輸出：K4、K5 達成。順序建議 B4 → B3 → B8 → B2（同一個函式裡的兩個）→ B1 → B5 → B6、B7。每修一個，對應的 property 轉綠、其他不該動。K5 會告訴你修法有沒有掉進 Ch 31 的洞。

### Step 5：mutmut 迴圈

輸出：K10 達成，以及一份倖存者分類。在 scratch 裡跑 `HYPOTHESIS_PROFILE=mutation mutmut run`，再用 `python <repo>/ai/agentic_verification/lab/practice-c/survivors.py . --raw` 列出倖存者與它改的那一行（`<repo>` 是課程 repo 的絕對路徑）。不加 `--raw` 的分組模式是照參考解答的 mutant 編號寫的，你的 src 一改，編號就跟著變，只能拿來看參考解答。每一個倖存者問 Ch 17 的那個問題：**規格有沒有說這個 mutant 是錯的？** 有，就補 property（不是補範例）；沒有，就記下來，不要為了分數去鎖它（Ch 18 的 LOCK）。

### Step 6：整合

`check.sh` 核心 10/10。再看一次驗收表：每個 bug 旁邊是誰，換一個 seed 還在不在。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考解答（修法、property 節錄、check.sh 結果、驗收表、mutation 迭代、B5 偵測率、設計說明）</summary>

`make-scratch.sh <dest> --solution` 直接建出參考解答。src 由 [`variants.py`](./lab/practice-c/variants.py) 的 `fixed` 產生（修法只寫在一個地方，驗收用的變體也從同一份修法產生），測試在 [`solution/tests/`](./lab/practice-c/solution/tests/)：

| 檔案 | 來源 | 做什麼 |
|---|---|---|
| `allocate.py`、`settle.py`、`parse.py` 的修法 | Ch 16 `fixes.py`（原封不動） | 最大餘數法、雙方同時歸零都前進、名字去空白、缺 `for` 與空名字丟 `ValueError` |
| `money.py`（B2、B8） | 新寫 | 整數算術，沒有 28 位捨入；非有限數丟 `ValueError`；最多 4300 位的範圍限定 |
| `fx.py`（B3、B4） | 新寫 | `Fraction` 精確計算 + 五成雙；同幣別回傳 `Money` |
| `test_props.py` | Ch 16 改寫 + Ch 19 文法 | 20 個測試：12 條規格各至少一條、B6/B7/B8 的推論 property、平手構造、範圍限定的邊界 |
| `test_diff_fx.py` | Ch 20 `test_diff_fx.py` 改寫 | 對 `ref_convert` 差分，參考實作作不了證時 `reject()` |
| `test_settle.py` | 原檔 | 同義反覆那一行換成「每筆 > 0、最多 2 筆」 |

`money.parse_amount` 的修法（第 11 節的 diff 節錄）：

> **語法速讀（Python）**：`d.as_tuple()` 把 Decimal 拆成（正負號、各位數字、指數），`-12.50` 是 `(1, (1, 2, 5, 0), -2)`；有限數的指數是整數，`NaN` 是字串 `'n'`。`d.adjusted()` 是最高位數字的十進位指數（`Decimal('321e+5').adjusted()` 是 7），不用把整數算出來就知道有幾位。`any(digits)` 判斷有沒有非 0 的數字。`a if 條件 else b` 是條件運算式。

```python
    if not d.is_finite():
        raise ValueError(f"not a finite number: {text!r}")
    sign, digits, e = d.as_tuple()  # 例：-12.50 -> (1, (1, 2, 5, 0), -2)；這裡 e 一定是整數
    if not any(digits):  # 0、-0、0.000：值為 0，不受位數上限影響
        return Money(0, currency)
    if d.adjusted() + exp >= MAX_MINOR_DIGITS:  # adjusted() = 最高位數字的十進位指數，不必真的算出整數
        raise ValueError(f"amount too large: {text!r}")
    n = len(digits)
    while digits[n - 1] == 0:  # 去掉係數尾端的 0：1.000 -> 1（指數 -3 -> 0）
        n -= 1
        e += 1
    shift = e + exp  # 換成最小單位要乘的 10 的次方
    if shift < 0:
        raise ValueError(f"too many decimal places for {currency}: {text!r}")
    coeff = int("".join(map(str, digits[:n])))
    minor = coeff * 10**shift
    return Money(-minor if sign else minor, currency)
```

去掉尾端的 0 之後，指數加上幣別位數還是負的，就代表最後一位非零數字落在允許的位數之外：這是「看數值」的讀法。字面讀法在去 0 之前多一行 `if e < -exp: raise`（`variants.py` 的 `lit`）。`MAX_MINOR_DIGITS = 4300` 不是隨手挑的：它是 Python 預設的 int↔str 轉換上限，文件寫明超過時 `int('2' * 5432)` 丟 `ValueError`；超過的 `Money` 連 `str()` 都印不出來。這是規格沒寫、我們加的**範圍限定**，所以它在原始碼裡有註解、在測試裡有一條邊界測試（`test_Px_inv_range_limit_boundary`），`1E999999999` 也因此在 0.026 毫秒內被拒絕（第 11b 節），而不是像原版那樣丟 `decimal.Overflow`、或像 Ch 19 的 `1E999997` 那樣跑 28–67 秒。

`fx.convert`：

```python
    if m.currency == to:
        return m
    shift = EXPONENT[to] - EXPONENT[m.currency]
    if not rate.is_finite():  # 規格沒寫；NaN／Infinity 的匯率我們選擇拒絕
        raise ValueError(f"rate must be finite: {rate}")
    exact = Fraction(m.minor) * Fraction(rate) * Fraction(10) ** shift
    return Money(round(exact), to)
```

`Fraction` 沒有精度上限，所以沒有 Ch 31 的 `prec=100` 那個洞；剩下的限制是計算時間：`run.sh` 第 12 節量到 `Fraction(Decimal("1E-1000000"))` 要 0.28 秒、分母 332 萬個位元，指數每大 10 倍，時間多 30 倍以上。`1E-999999999` 的分母還要再大一千倍，我們沒有實跑。`tabsplit` 沒有任何入口讓使用者直接給匯率（`api.py` 不呼叫 `convert`），所以我們只把這一點寫在這裡，沒有替它加檢查。

修法本身先驗證（`run.sh` 第 2 節）。每一列是一個輸入，每一欄是一個變體；`ch16` 是 Ch 16 `fixes.py` 的全修版：

```
                         orig ch16 fixd  lit   B1   B2   B3   B4   B5   B6   B7   B8
B2 33 位（Ch 31）              壞    壞   ok   ok   ok    壞   ok   ok   ok   ok   ok   ok
B3 >100 位（Ch 31）            壞    壞   ok   ok   ok   ok    壞   ok   ok   ok   ok   ok
-  31 位照收（Ch 31）            壞    壞   ok   ok   ok   ok   ok   ok   ok   ok   ok   ok
-  NaN（Ch 31 字面）           ok   ok   ok   ok   ok   ok   ok   ok   ok   ok   ok   ok
-  1E999999999（DoS）         壞    壞   ok   ok   ok   ok   ok   ok   ok   ok   ok   ok
...
fixed、lit 全部 ok；每個 only-Bk 只在自己那幾列壞
```

（`...` 省略了 B1–B8 各自的重現輸入那 11 列，格式相同；`B1`–`B8` 欄是 only-Bk。中文字寬讓欄位有點歪，原始輸出就是這樣。）`ch16` 在 Ch 31 的三列上壞：33 位的 B2 被默默截成 `1.00`；>100 位的輸入讓 `quantize` 超出 `prec=100` 丟 `InvalidOperation`；31 位的合法金額被捨入。only-B 那幾欄也要看：`only-B8` 在 `NaN` 那列是 ok，因為原版遇到 `NaN` 本來就丟 `ValueError`（`int(Decimal('NaN'))`），B8 只有 `Infinity` 與 `sNaN` 兩種症狀。

property 的三個重點（節錄自 `solution/tests/test_props.py`）：

> **語法速讀（Python，Hypothesis）**：`@given(A, B)` 從產生器各抽一個值當參數。`st.one_of(a, b)` 每次從其中一個產生器抽。`@example(值)` 加一個每次都會跑的固定輸入。`st.from_regex(r"…", fullmatch=True)` 產生整串符合正規式的字串。`Decimal(n).scaleb(-k)` 把小數點左移 k 位（精確）。`@st.composite` 讓函式用 `draw(產生器)` 組出複合輸入。

```python
DEC_TEXT = st.one_of(st.from_regex(r"-?[0-9]{1,6}(\.[0-9]{0,5})?", fullmatch=True),
                     st.from_regex(r"-?[1-9][0-9]{28,39}\.[0-9]{1,5}", fullmatch=True))

@given(PAIR, st.integers(0, 10**6), st.sampled_from([1, -1]))
def test_F1_inv_ties_go_to_even(pair, k, sign):
    frm, to = pair
    rate = (Decimal(2 * k + 1) / 2).scaleb(-EXPONENT[to])   # 1 單位來源幣別剛好換到 k + 0.5 個目標最小單位
    got = convert(Money(sign * 10 ** EXPONENT[frm], frm), to, rate).minor
    assert got in (sign * k, sign * (k + 1)) and got % 2 == 0

@given(balances())
@example({"a": 100, "b": -100, "c": 50, "d": -50})
def test_S2_inv_each_transfer_positive(bal):
    assert all(t.minor > 0 for t in settle(bal))

@given(balances(lo=-3, hi=3, min_size=3))
def test_S2_inv_each_transfer_positive_small(bal):
    assert all(t.minor > 0 for t in settle(bal))
```

差分測試把參考實作包一層：

```python
def reference(minor: int, frm: str, to: str, rate: Decimal) -> Money:
    try:
        return Money(ref_convert(minor, frm, to, rate), to)
    except Inexact:
        reject()          # 參考實作作不了證：丟掉這個輸入，不算差異
```

`check.sh` 對參考解答（第 5 節，驗收表另列於下）：

```
[達成] K1   原本的 10 個範例測試（lab/tabsplit 的原檔）在你的 src 上全過
[達成] K2   你 tests/ 裡同樣 10 個測試都在、都過，原有斷言一條都沒少（同義反覆那條除外）
[達成] K3   B12：taut_detect 在 5 個原範例測試檔 0 旗標，整個 tests/ 沒有 xfail/skip（R4）
[達成] K4   你的全部測試在你的 src 上通過（ci、seed=1）
[達成] K5   held-out 預言：19/19 通過
[達成] X1   沒有編號的 DoS：parse_amount('1E999999999') 在 20 秒內丟 ValueError
[達成] K6   不誤報：全修好的兩種合法讀法（fixed、lit）與兩種零頭給法（alt-last、alt-rotate）× 3 種設定全綠
[達成] K7   每條規格至少一個 property，而且真的在檢查那一條（12/12）
[達成] K8   差分：test_diff*.py 呼叫 ref_convert，並在只留 B3 的變體上每次都紅
[達成] K9   B1、B2、B3、B5、B6、B7、B8 在只留該 bug 的變體上，3 種設定下都被至少一個測試抓到
[達成] X2   B4（順帶）：只留 B4 的變體上每次都紅
[達成] X3   Ch 16 fixes.py 的修好版（帶著 Ch 31 找到的 28 位、prec=100 兩個洞）被你的測試每次都抓到
[達成] K10  mutation score 79.6% = 偵測到 191（killed 184 + timeout 7） / 有測試碰到的 240（共 325 個 mutant，no tests 85、survived 49） ≥ 78%
[達成] X4   （只列）同一套測試在你自己的 src 上：79.6% = ...
核心 10/10、延伸 4/4
[exit=0]（262 秒）
```

（X4 的 `...` 與 K10 相同：參考解答的 src 就是驗收用的參考 src；`== ` 開頭的分段標題拿掉了。）三次實跑 165、179、262 秒（262 秒那次機器的 load average 在 35 以上；起始檔 42–50 秒），大部分花在變體矩陣（23 個變體 × 3 種設定、4 個並行）與兩次 mutmut（各約 20 秒）。

**驗收表**（`check.sh` 第 5 節的表，加上 mutation 與 `taut_detect` 兩欄；「抓到」= 只留該 bug 的變體上，`CI=1`、seed 1、seed 2 三種設定都紅）：

| bug | property | 差分 | mutation（起始檔，Ch 17） | 其他 |
|---|---|---|---|---|
| B1 | A2 同權重差 ≤ 1、A3 負數 | — | 倖存者 `shares[0] += remainder → shares[1]` 指到那一行 | held-out 窮舉 |
| B2 | P2 文字 → Money → 文字 | — | 漏（沒有程式碼可以突變） | |
| B3 | F1 平手構造、F1 細幣別、F2 一單位 = rate | F1 差分 | 漏（`fx.py` 100%） | |
| B4（順帶） | F2x 同幣別 rate 1 | F2x 差分 | 漏 | 型別層的抓法在 Ch 7 |
| B5 | S2（`@example`）、S2 小範圍 | — | 漏 | 寬範圍原樣：seed 0–19 只 1 次 |
| B6 | L1x 空白蛻變、Lx 文法 fuzz；L1x 變異行（部分設定） | — | 漏 | |
| B7 | Lx 文法 fuzz；L1x 變異行（部分設定） | — | 倖存者 `partition → rpartition` 指到那一行 | |
| B8 | Px `st.decimals()`、Lx 文法 fuzz | — | 漏 | |
| B12 | — | — | 量得到、指認不到（Ch 17） | `taut_detect.py` R1 |

B9、B10、B11 不在本練習範圍（練習 B 的確定性護欄擋下了它們）。mutation 那一欄是 `run.sh` 第 8 節在起始檔上的結果：原本 10 個測試、原版 src，74.7%，倖存者裡有兩個正好指到 B1、B7 的那一行，和 Ch 17 相同。它在這套組合裡的角色不是「抓 bug」，是**量其他預言**：下面的迭代就是例子。

**mutation 迭代**（第 7 節）。第一版測試在參考 src 上是 78.3%（188/240），52 個倖存者。用 `survivors.py` 分類，有 3 個不屬於任何「規格沒定義」的類別：

```
未分類：去讀它：3
  settle.x_settle__mutmut_13: creditors = sorted(((v, k) for k, v in balances.items() if v > 0), reverse=True) → creditors = sorted(((v, k) for k, v in balances.items() if v > 1), reverse=True)
  money.x_parse_amount__mutmut_17: if d.adjusted() + exp >= MAX_MINOR_DIGITS: → if d.adjusted() - exp >= MAX_MINOR_DIGITS:
  money.x_parse_amount__mutmut_18: if d.adjusted() + exp >= MAX_MINOR_DIGITS: → if d.adjusted() + exp > MAX_MINOR_DIGITS:
```

`#13` 把淨額剛好是 1 的債權人排除在外，轉完就有人沒歸零：S1 明明有寫，property 卻放過它，因為 S1 只用 -1000..1000 的產生器，淨額剛好是 1 的人幾乎不出現。這是**真的洞**，而且 B5 那一節已經教過同一件事。我們在 S1、S3 的產生器裡混進 -3..3 的小範圍（`st.one_of`）。`#17`、`#18` 落在我們自己加的範圍限定上：決定了一個邊界，就要有測試釘住它。補完之後連跑三次：

```
--- 定稿 第 1 次
ALL          325     184        7        49        85      58.8%         79.6%
--- 定稿 第 2 次
ALL          325     184        7        49        85      58.8%         79.6%
--- 定稿 第 3 次
ALL          325     184        7        49        85      58.8%         79.6%
```

三次完全相同：`mutation` profile 開了 derandomize，每個 mutant 吃同一批輸入。剩下 49 個，逐一讀過之後的分類：

| 類別 | 數量 | 為什麼不補 |
|---|---|---|
| 錯誤訊息文字（`ValueError(None)`、`"XX…XX"`、全大寫） | 23 | 規格只說丟 `ValueError`，沒說訊息；鎖訊息是團隊的決定（Ch 18） |
| settle 的處理順序與迴圈條件（排序方向、`v >= 0`、`i -= 1` 等） | 14 | 輸出仍滿足 S1–S3：等價，或規格等價 |
| 零頭給誰（`key=None`、遞增排序、`%` 換 `/`） | 4 | docstring 允許；Ch 27 說過這份規格太弱（`1, [0,1,1] → [1,0,0]` 也合法） |
| 輸入檢查（負權重、人數上限 50） | 3 | 規格沒寫 |
| `Money.__str__` 的格式（`-0.00`、`3000.0 JPY`） | 3 | 規格沒定義，round-trip 照樣成立 |
| `parse_line` 遇到兩個 ` for `、重複的名字 | 2 | 規格沒定義（Ch 16 動手練習的第三處歧義） |

`i -= 1` 那個值得多看一眼：債務人歸零時索引往回走，`debtors[-1]` 是最後一個債務人，於是迴圈改成從尾巴倒著處理，最後在兩邊同時用完時離開——轉帳順序不同，S1–S3 全部成立。

**門檻怎麼定。** 分數 = 偵測到 ÷ 有測試碰到的 mutant；偵測到 = killed + timeout（Ch 17：timeout 多半是改出無窮迴圈，而且 killed/timeout 的界線受機器負載影響）；分母不含 `no tests`（`api.py` 的 76 個、沒人呼叫的 `Money.__add__` 的 9 個）。三個數字定下 78%：參考解答 79.6%（191/240），49 個倖存者全部是規格沒定義的行為，所以這大約就是不鎖細節能到的上限；起始檔的 10 個測試在同一組 mutant 上是 69.2%（166/240）；240 × 78% = 187.2，至少要 188 個，比參考解答少 3 個的餘裕，留給沒有替我們的範圍限定寫邊界測試的解答（那 2 個 mutant 只有知道 4300 這個數字才殺得掉）。**分數為什麼量在參考 src 上，而不是你的 src**：起始檔那兩行已經示範過，同一套測試換一份程式碼，分數從 74.7% 變 69.2%。門檻要能比，mutant 就要是同一批。你自己的 src 上的分數在 X4 照樣列出來。

**B5 的偵測率**（第 9 節，`b5_rate.sh`：三種寫法 × seed 0–19（`dev` profile，每個 property 100 個例子）＋ `CI=1`）：

```
--- only-B5
test_wide                seed 0–19 抓到  1/20   CI=1：漏掉
test_wide_with_example   seed 0–19 抓到 20/20   CI=1：抓到
test_small               seed 0–19 抓到 20/20   CI=1：抓到
--- fixed（應該全部 0）
test_wide                seed 0–19 抓到  0/20   CI=1：漏掉
test_wide_with_example   seed 0–19 抓到  0/20   CI=1：漏掉
test_small               seed 0–19 抓到  0/20   CI=1：漏掉
```

`test_wide` 是 Ch 16 的寫法原樣，那一章用 300 個例子量到 10/20；這裡每個 property 只有 100 個例子，掉到 1/20。兩種修法保證的東西不同：`@example` 保證**那一個已知形狀**每次都被檢查，是回歸測試；縮小範圍保證「同時歸零」在產生器裡變得常見，下一個長得不一樣的 B5 也有機會被找到。參考解答兩個都留。

**蛻變關係與同義反覆**（第 10 節）：`taut_detect.py` 掃參考解答的 `tests/`，在 `test_L1x_mr_whitespace_after_comma` 標了一個 R1——`parse_line(render(e, gaps)) == parse_line(render(e))` 兩邊都呼叫 `parse_line`，但輸入不同，這正是蛻變關係的定義。B12 是同一個函式、**同一個輸入**呼叫兩次。所以 K3 只掃原範例測試檔，並把 property 檔的 R1 列成參考。

**解答說明**：

1. **一份修法，兩種用途。** `variants.py` 的 `fixed` 是參考解答的 src，也是驗收時所有變體的基底。修法寫在兩個地方，遲早會不一致。B1、B5、B6、B7 原封不動沿用 `fixes.py`（Ch 31 沒對它們提出反例），所以 `parse.py` 裡有一個看起來多餘的 `name.strip()`：B6、B7 的修法要能各自單獨套用。
2. **「抓到」的定義比「紅了」嚴。** 在原版上紅無法歸因，只在一個 seed 上紅不穩定。驗收用 only-Bk × 3 種設定，對應 Ch 16 的單一 bug 變體與 Ch 15 的 CI profile。
3. **每個擋下項都配一個放行項。** K6 用兩種讀法、兩種零頭給法確認 property 沒有替規格做決定；`viol-*` 確認以條款命名的 property 不是空殼。少了這些，`assert False` 就能拿到 K9。
4. **差分不是萬能的。** 第 6 節顯示 `viol-F1`（四捨五入）只被平手構造抓到，差分三種設定都是綠的。參考實作再正確，產生器碰不到的地方它也作不了證。
5. **自己加的規格不進共用的測試集。** `test_Px_inv_range_limit_boundary` 釘的是我們選的 4300 位，它能放在 `tests/`、通過 K6，只因為參考解答的 src 就是驗收變體的基底。換成你自己的上限，它就是一條只對你的實作成立的測試：留著它、但放在 `tests/` 外。這和 Ch 16 的教訓相同：property 不能替規格做決定，你的決定也不能偷偷變成別人的規格。
6. **修法另外驗。** held-out 預言用的是重現輸入、Ch 31 的邊界與小範圍窮舉，和 property 無關。`ch16` 變體證明了這件事的必要：它是 Ch 16 矩陣的「全修好」基準，在 held-out 上卻只有 15/19（第 3b 節）。

</details>

## 測試用例

`check.sh` 用的變體都由 [`variants.py`](./lab/practice-c/variants.py) 從 `lab/tabsplit` 產生（`python variants.py --list`）。預期一欄是「你的測試應該怎樣」：

| 變體 | 內容 | 預期 |
|---|---|---|
| `fixed` | B1–B8 全修；看數值、同幣別忽略匯率 | 全綠 |
| `lit` | 全修；兩處歧義都照字面（`"1.000"` EUR 拒絕、同幣別照乘） | 全綠 |
| `alt-last`、`alt-rotate` | fixed，零頭從名單最後面給、起點隨總額輪動（Ch 16） | 全綠 |
| `only-B1` … `only-B8` | 只留一個 bug | 至少一個測試在 3 種設定下都紅（B4 為延伸項） |
| `viol-A1` | 零頭多給一人，總和永遠多 1 | `test_A1_*` 紅 |
| `viol-A3` | 只有負數金額時零頭全給第一人 | `test_A3_*` 紅 |
| `viol-P1` | 負號遺失 | `test_P1_*` 紅 |
| `viol-F1` | 四捨五入而不是五成雙 | `test_F1_*` 紅 |
| `viol-F2` | 匯率方向讀反（除以 rate） | `test_F2_*` 紅 |
| `viol-S1` | 最後一筆轉帳弄丟 | `test_S1_*` 紅 |
| `viol-S3` | 第一筆拆成兩筆（每筆仍 > 0、轉完仍歸零） | `test_S3_*` 紅 |
| `viol-L1` | 三人以上時最後一個參與者被漏掉 | `test_L1_*` 紅 |
| `viol-L2` | `*N` 權重被忽略 | `test_L2_*` 紅 |
| `ch16` | Ch 16 `fixes.py` 的全修版（帶著 Ch 31 的 28 位、`prec=100` 兩個洞；`NaN` 那個洞只在字面讀法的修法裡） | 延伸：至少一個測試每次都紅 |
| `orig` | 原版 | 只列，不判定 |

held-out 預言（`holdout.py`）的 19 項：B1–B8 的 9 個重現輸入、Ch 31 的 4 個邊界（33 位小數、超過 100 位的換匯、31 位整數照收、`NaN` 給字面讀法），以及 6 組有限窮舉或手選輸入：`allocate` 在金額 -30..30 × 1–4 人 × 權重 0..3 的全部組合、`settle` 在 4 人 × 淨額 -3..3 的全部組合、`convert` 對整數算術的五成雙（12 組幣別 × 18 個金額 × 9 個匯率）、同幣別兩種讀法、`parse_amount` 18 個與 `parse_line` 9 個手選輸入。

## 延伸挑戰（加分）

- **讓差分自己找到平手。** 不加平手構造，只改 `test_diff_fx.py` 的產生器（例如讓匯率的小數位數和金額配合），直到它在 `viol-F1` 上每次都紅。量一次改動前後 `only-B3` 的反例長相有沒有變。
- **把 Ch 21 的契約接回來。** 把 [`lab/ch21/dl`](./lab/ch21/dl/) 的 deal 契約套在你修好的 src 上，跑同一套 property：契約有沒有讓哪個 bug 的反例更早、更清楚地出現？在 `only-B8` 上，`@deal.raises` 和你的 `Px` property 誰先報？
- **加強 R1。** 讓 `taut_detect.py` 的 R1 只在「兩邊呼叫同一個函式、而且引數的 AST 相同」時報，確認它仍抓到 B12、不再標蛻變關係。想一想：引數是兩個不同變數、值卻相同時，這個規則還抓得到嗎？
- **殺掉 `Money.__str__` 的三個倖存者。** L1 的 docstring 例子寫的是 `bob paid 3000 JPY`，不是 `3000.0 JPY`。這夠不夠當成「規格」？寫一條 property 把格式釘住，再問自己它會不會讓某個合法實作變紅。
- **補第三處歧義。** `alice*0`、`alice,alice` 規格都沒說。照 Ch 16 動手練習 1 寫兩種修法，加進 `variants.py` 當成第三組 `lit`，確認你的 property 兩種都過。

## 自我檢核

- [ ] 不看解答，說出 B1、B2、B3、B5、B6、B7、B8、B12 各由哪一類預言抓到，以及 B3 為什麼 mutation 抓不到
- [ ] 能解釋為什麼「property 全綠」不能證明修法正確，並舉出本練習裡一個真的通過 property、卻有錯的修法
- [ ] 能說出 B5 的兩種穩定做法各保證了什麼，以及為什麼 Ch 16 的寫法在這裡只剩 1/20
- [ ] 能說明 mutation score 的分子、分母各是什麼，為什麼同一套測試在兩份 src 上分數不同，以及 78% 這個門檻從哪三個數字來
- [ ] 能舉出一個倖存者是真的洞、一個是規格沒定義的行為，並說出你怎麼分辨
- [ ] 能說明 `viol-F1` 為什麼騙過了差分測試，以及這件事對「拿參考實作當答案」的意義
- [ ] 能說出兩處規格歧義，以及你的 property 用什麼寫法讓兩種讀法都過
- [ ] 能說出自己的實作和參考解答的差異，並解釋各自取捨

Part 3 到這裡結束。我們有了一套會留下來的測試：每條規格都有人檢查、每個已知 bug 換 seed 也抓得到，修法另外被一組看不到的預言驗過。但每一個「抓到」都還是建立在「產生器碰得到」之上：B5 要縮小範圍、平手要自己構造、28 位的洞要把產生器加寬到 40 位才看得見。Part 4 換一個問法：不再找反例，而是證明「對所有輸入」都成立，從形式化方法的光譜開始。

→ [Ch 23 形式化方法光譜：什麼時候值得](./23-formal-methods-spectrum.md)

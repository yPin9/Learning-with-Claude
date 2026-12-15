# Ch 17 — Mutation testing：mutmut、Stryker、cargo-mutants

> **目標**：能解釋 mutant、killed/survived、等價 mutant、mutation score 各是什麼，以及 mutation score 為什麼量的是「測試會不會察覺程式被改壞」而不是「程式對不對」；能在 Python、TypeScript、Rust 各跑一次 mutation testing、讀懂倖存者、判斷它是測試的洞還是等價 mutant；能說出 Google 用「只突變 diff」讓它在 monorepo 可行的做法，以及這個做法漏掉什麼。

> **環境**：mutmut 3.10.0（Python 3.13.16、pytest 9.2.0）、Stryker 10.1.1 + `@stryker-mutator/vitest-runner` 10.1.1（vitest 5.1.2、Node 26.11.0）、cargo-mutants 27.1.0（Rust 1.100.1），macOS 26.6 arm64。所有分數與輸出由 [`lab/ch17/run.sh`](./lab/ch17/run.sh) 在 2026-12-09 重現；mutmut 和 cargo-mutants 的 timeout 判定與耗時每次可能不同。

## 為什麼需要這個？

[Ch 1](./01-verification-bottleneck.md) 量過 `tabsplit`：`settle.py` 行覆蓋 88%，三條規格卻只有一條被測到。[Ch 14](./14-limits-of-example-tests.md) 看的是同一件事的另一面：覆蓋率只說「這行被執行過」，不說「這行寫錯時，有沒有任何斷言會失敗」。agent 寫的測試特別容易落在這個縫裡——它看著實作寫期望值，斷言和程式同源，跑起來全綠、覆蓋率漂亮，卻什麼都不擋。

要量「測試擋不擋得住錯」，最直接的方法是**真的把程式改錯，看測試有沒有紅**。這個想法很早就有了：Jia 與 Harman 的綜述把源頭追到 Richard Lipton 1971 年的一份學生報告，以及 1970 年代末 DeMillo、Lipton、Sayward（IEEE Computer, 1978）和 Hamlet（TSE, 1977）的論文。兩個支撐它的假設也來自 DeMillo 等人（下面的表述引自 Jia & Harman，我們沒取得 1978 年原文）：

- **稱職程式設計師假設（competent programmer hypothesis）**：真實程式通常「接近正確」，錯誤多半是小的語法層級偏差。
- **耦合效應（coupling effect）**：能分辨所有「簡單錯誤版本」的測試資料，也會隱含地分辨更複雜的錯誤。

它長年停留在研究圈、少見於日常開發，一個主要原因是貴：每個「改錯的版本」都要重跑一次測試。今天它重新變得重要有兩個理由。第一，硬體與工具（下面會看到的 mutant schemata、只跑相關測試、只突變 diff）把成本壓到 CI 可以接受。第二，agent 讓「測試是誰寫的、從哪裡推的期望值」變得不可信，我們需要一個**不依賴測試作者誠實**的量尺。

> **橋接**：[ai_bdd Ch 19](../ai_bdd/19-tdd-by-hand.md) 手做過一次突變（刪掉房間條件看誰喊痛），[ai_bdd Ch 32](../ai_bdd/32-brownfield-bdd.md) 用手工突變驗證重構前後的測試一樣牢，[pstack Ch 14](../pstack/14-verification-principles.md) 的「Break the behavior」是同一個原則。那邊教的是「為什麼要故意改壞」；這裡接著做工具化：三種語言、真實分數、倖存者怎麼讀、等價 mutant 怎麼判、怎麼塞進 diff 流程。[Ch 2](./02-verification-validation-oracle.md) 用「修好的版本」當對照組、[Ch 3](./03-agent-defect-taxonomy.md) 手寫的突變體，都是本章的手工迷你版。

## 先建立直覺

把測試套件想成煙霧偵測器。你不會因為「偵測器裝在每個房間」（覆蓋率）就相信它會響；你會在每個房間點一根煙，看它響不響。mutation testing 就是自動點煙：

```
          原始程式 P（測試全綠）
                 │  mutation operator：把 < 換成 <=、+ 換成 -、刪掉一段……
    ┌────────────┼────────────┬────────────┐
    ▼            ▼            ▼            ▼
  P₁: a<=b     P₂: a-b      P₃: return []  … Pₙ        ← 每個 Pᵢ 叫一個 mutant
    │            │            │
    ▼            ▼            ▼                          對每個 mutant 重跑測試
  測試紅了     測試全綠      跑太久被砍
  killed       survived      timeout
  （偵測器響） （沒響：洞或等價） （算偵測到）

  mutation score = 偵測到的 mutant 數 / 參與計分的 mutant 數
```

這個類比的邊界要講清楚：真的煙一定是火警，但有些 mutant **改了程式卻沒改行為**（等價 mutant），偵測器不響是對的。本章有一整節在處理這件事。

還有一個常被搞混的方向：**被測的是測試，不是程式**。mutation score 100% 的程式照樣可以有 bug——`tabsplit` 的 `fx.py` 就是例子，後面會看到。

## 核心概念：狀態與分數

| 術語 | 意思 | mutmut | Stryker | cargo-mutants |
|---|---|---|---|---|
| mutant | 對原始碼做一處小改動後的版本 | mutant | Mutant | mutant |
| killed | 至少一個測試失敗 | killed | Killed | caught |
| survived | 所有相關測試都過 | survived | Survived | MISSED |
| timeout | 測試跑超過時限（多半是改出無窮迴圈），通常算偵測到 | timeout | Timeout | TIMEOUT |
| 沒有測試碰到 | 沒有任何測試執行到這個 mutant 所在位置 | no tests | NoCoverage | 不分這類：每個 mutant 都跑測試，沒測試碰到就是 MISSED |
| 不能編譯 | mutant 本身編不過，不計分 | — | CompileError | unviable |
| 等價 mutant | 改了語法、沒改任何輸入下的行為；任何測試都殺不死 | 工具不會標，要人判斷 | 同左 | 同左 |

**mutation score 的分母，每個工具不一樣**，這是讀分數時的第一個坑。Stryker 文件寫得最清楚：detected = killed + timeout，undetected = survived + no coverage，score = detected / (detected + undetected)；另有一個 covered 分數，分母只算有被測試碰到的 mutant。mutmut 的 `badge` 指令用 (killed + timeout) / (total − skipped)，**no tests 留在分母**。cargo-mutants 不印分數，只印各類計數；本章自己算的時候用 (caught + timeout) / (total − unviable)。

## mutmut：在 tabsplit 副本上跑

我們把 `lab/tabsplit` 複製到 `lab/ch17/py/tabsplit/`（凍結的原版不動），在副本的 `pyproject.toml` 末尾加上 mutmut 的設定：

> **語法速讀（TOML）**：`[tool.mutmut]` 是一個區段，底下每行 `鍵 = 值`；`[...]` 是字串陣列；`false` 是布林值。mutmut 3.10 優先讀 `pyproject.toml` 的 `[tool.mutmut]`，找不到才讀 `setup.cfg` 的 `[mutmut]`。

```toml
[tool.mutmut]
source_paths = ["src/tabsplit"]
pytest_add_cli_args_test_selection = ["tests"]
use_git_change_detection = false
```

`source_paths` 是要突變的程式碼；不設的話 mutmut 會猜 `lib/`、`src/`、或和目錄同名的資料夾，猜不到就連 `mutmut --version` 都會丟 `FileNotFoundError: Could not figure out where the code to mutate is.`（設定在 import 時就載入）。`use_git_change_detection = false` 關掉 3.x 的 git 變更偵測（它會在專案根目錄跑 `git diff --name-only` 與 `git ls-files`）——副本放在課程 repo 裡，我們不想讓它掃整個 repo。

> **語法速讀（shell）**：`cd 目錄` 切換目錄；`mutmut run` 執行全部 mutant；`python ../tally.py` 用上一層目錄的 Python 腳本；`...` 是我們截掉的輸出，不是指令的一部分。

```
$ cd lab/ch17/py/tabsplit && mutmut run
...
11.11 mutations/second
$ python ../tally.py
module     total  killed  timeout  survived  no tests  score/all  score/tested
allocate      31      16        0        15         0      51.6%         51.6%
api           76       0        0         0        76       0.0%            - 
fx            14      14        0         0         0     100.0%        100.0%
money         45      30        0         6         9      66.7%         83.3%
parse         38      35        0         3         0      92.1%         92.1%
settle        59      34        4        21         0      64.4%         64.4%
ALL          263     129        4        45        85      50.6%         74.7%
```

`tally.py`（[`lab/ch17/py/tally.py`](./lab/ch17/py/tally.py)）讀 mutmut 寫在 `mutants/**/*.py.meta` 的結果，用 mutmut 自己的狀態碼對照表逐模組統計，並用兩種分母算分數。263 個 mutant 在這台機器上跑了 17–19 秒（三次執行，耗時每次不同）。同一份結果，**分數可以是 50.6% 也可以是 74.7%**，差別只在 `api.py` 那 76 個「no tests」算不算進分母。報分數時不附分母，等於沒報。

讀這張表的三個重點：

- `api.py` 76 個 mutant 全部 no tests：整個 HTTP 層沒有任何測試碰到。這和覆蓋率說的一樣，mutation 在這裡沒有額外資訊。
- `fx.py` 100%：14 個 mutant 全被殺。但 `fx.py` 裡有兩個 bug（float 運算加無條件捨去、同幣別回傳 int）。這是本章最重要的反例，「在 tabsplit 上」一節細談。
- `settle.py` 64.4%：21 個倖存者。用 `mutmut show` 看其中兩個：

> **語法速讀（unified diff 與 grep）**：`-` 開頭是原始碼、`+` 開頭是 mutant 改成的樣子；`# 名稱: 狀態` 是 mutmut 印的標頭；完整 diff 還有 `---`/`+++` 檔頭與 `@@ -起,行數 +起,行數 @@` 區段標頭。`a | grep -E 'regex'` 把 a 的輸出交給 grep，只留符合正規表示式的行。

```
$ mutmut show tabsplit.settle.x_settle__mutmut_47 | grep -E '^(#|[-+] )'
# tabsplit.settle.x_settle__mutmut_47: survived
-        creditors[j] = (due - amt, c)
+        creditors[j] = (due + amt, c)
$ mutmut show tabsplit.settle.x_settle__mutmut_54 | grep -E '^(#|[-+] )'
# tabsplit.settle.x_settle__mutmut_54: survived
-        elif creditors[j][0] == 0:
+        elif creditors[j][1] == 0:
```

（`grep` 濾掉了 diff 的檔頭與前後文行。）債權人的餘額**加**回去而不是扣掉，測試照樣全綠；「債權人歸零就換下一個」的判斷改成比對名字，也全綠。原因是 `test_settle.py` 唯一的輸入 `{"alice": 500, "bob": -300, "carol": -200}` 只有一個債權人：債權人那一側的邏輯從頭到尾沒有被任何斷言約束過。

## 底層機制：mutmut 3.10 怎麼把 263 個 mutant 跑完

天真的做法是「改一處 → 寫回檔案 → 重新 import → 跑全部測試」，乘上 263 次。mutmut 3.x 用了兩個加速，都看得到實物：

**一、mutant schemata：所有 mutant 編在同一份檔案裡。** 打開 `mutants/src/tabsplit/settle.py`：

> **語法速讀（Python）**：`def f(...):` 定義函式；`@decorator` 放在 `def` 上一行，表示把函式交給 decorator 包一層；`x: T = {}` 是帶型別註記的變數宣告；`d['k'] = v` 是字典賦值。

```python
10:from mutmut.mutation.trampoline import wrap_in_trampoline as _mutmut_mutated, MutantDict
21:mutants_x_settle__mutmut: MutantDict = {}  # type: ignore # mutmut generated
24:@_mutmut_mutated(mutants_x_settle__mutmut)
25:def settle(balances: dict[str, int]) -> list[Transfer]:
46:def x_settle__mutmut_orig(balances: dict[str, int]) -> list[Transfer]:
67:def x_settle__mutmut_1(balances: dict[str, int]) -> list[Transfer]:
...
1285:def x_settle__mutmut_59(balances: dict[str, int]) -> list[Transfer]:
...
1364:mutants_x_settle__mutmut['x_settle__mutmut_59'] = x_settle__mutmut_59 # type: ignore # mutmut generated
```

原本 20 行的 `settle.py` 變成 1364 行：原版複製成 `x_settle__mutmut_orig`，59 個 mutant 各自是一個完整函式，全部登記進一個字典。對外的 `settle` 被 `wrap_in_trampoline` 包住，每次被呼叫時讀一個模組層級變數（由環境變數 `MUTANT_UNDER_TEST` 初始化），決定轉給原版還是第幾號 mutant。這個「一次編好所有變體、執行時切換」的技術叫 mutant schemata，Jia & Harman 把它歸功於 Untch、Offutt、Harrold（ISSTA 1993）；Stryker 叫它 mutation switching，是同一個想法。

**二、只跑碰得到的測試。** 流程：

```
 產生 mutants/（schemata）
      │
      ▼
 stats run：MUTANT_UNDER_TEST=stats，跑全部測試，記錄「哪個測試呼叫了哪個函式」→ mutants/mutmut-stats.json
      │
      ▼
 clean run：不啟用任何 mutant，全部測試必須綠  ← 紅了就停（下面會故意觸發）
      │
      ▼
 forced-fail 檢查：MUTANT_UNDER_TEST=fail，trampoline 直接丟例外，確認測試真的經過 trampoline
      │
      ▼
 對每個 mutant：fork 一個子行程，設定 MUTANT_UNDER_TEST=<名字>，只跑 stats 記錄到的那些測試
   逾時上限 = (估計測試時間 + 1 s) × 15      ← timeout_constant、timeout_multiplier 的預設值
```

這也解釋了「no tests」的粒度：它是**函式層級**的——stats run 裡沒有任何測試呼叫到這個函式。`money.py` 的 9 個 no tests 全在 `Money.__add__`：沒有測試做過金額相加。它比行覆蓋粗，但對「哪些 mutant 根本不必跑」夠用。

cargo-mutants 走另一條路：它把整棵原始碼樹複製到暫存目錄（`--in-place` 可以改成就地），每個 mutant 實際改檔、重新 `cargo build` 再 `cargo test`（`mutants.out/outcomes.json` 裡每個 mutant 都有 Build 與 Test 兩個階段）。直覺會以為「每個 mutant 重新編譯」是成本大頭，實測不是。[`durations.py`](./lab/ch17/durations.py) 把每種結果的時間加總：

```
$ python durations.py mutmut lab/ch17/py/tabsplit        # 平行執行，合計大於牆鐘時間
outcome          n  build s   test s
timeout          4      0.0     60.2
killed         129      0.0     12.8
survived        45      0.0      3.9
no tests        85      0.0      0.0
$ python durations.py cargo /tmp/av-scratch/ch17/rs-weak/mutants.out
outcome          n  build s   test s
Timeout          2      0.6     40.0
CaughtMutant    16      4.0      6.6
MissedMutant     8      1.6      6.2
...
```

兩個工具都一樣：**幾個 timeout 吃掉大部分時間**。mutmut 的 4 個 timeout 各自等到 `(估計時間 + 1 s) × 15` 才被砍；cargo-mutants 的 2 個 timeout 合計 40 秒，27 次增量編譯合計不到 8 秒。cargo-mutants 預設一次跑一個 mutant（`-j` 可以平行），牆鐘時間約等於合計，所以 27 個 mutant 要 63–91 秒（多次執行），mutmut 平行跑 263 個是 17–19 秒。想加速，先處理 timeout（調 `timeout_multiplier`、`--timeout`），再談平行。

mutmut 的第二個成本優化是快取：不刪 `mutants/` 再跑一次，263 個結果全部重用，2 秒內結束；改過的函式（以函式內容雜湊判斷）才會重跑。

## 進一步：拆解 settle 的分數——斷言、輸入，還是兩者？

B12 是 `test_settle.py` 最後那行 `assert len(transfers) == len(settle(balances))`：拿被測函式自己的輸出當預期值，永遠成立。直覺上「把它刪掉，分數應該不變；換成真斷言，分數應該上升」。我們實際做了四個變體，每個都用同一份 mutants、只換 `tests/test_settle.py`：

| 變體（`lab/ch17/py/variants/`） | 改了什麼 | settle 分數 | 相對原版變了幾個 mutant |
|---|---|---|---|
| 原版 | — | 64.4%（21 survived） | — |
| `no_tautology` | 刪掉同義反覆那行 | 64.4% | 0 |
| `honest` | 同一組輸入，換成規格 2、3 的真斷言 | 64.4% | 0 |
| `inputs_only` | 換成 6 組輸入，但只留規格 1 的斷言 | 76.3% | 8–9（同上，timeout 分界） |
| `spec` | 6 組輸入 + 三條規格斷言 + 拒絕非零和輸入 | 83.1%（10 survived） | 12–13（#50 有時 killed、有時 timeout） |

前兩列證實了 B12：那行斷言的殺傷力是 **0 個 mutant**。但第三列更值得注意：**把它換成誠實的規格斷言，也是 0**。在只有一個債權人的輸入上，債權人那一側的 mutant 怎麼改都不會讓「每筆 > 0」或「筆數 ≤ 2」失敗。所以 mutation testing 告訴我們的不是「這行斷言是假的」——它分不出假斷言和打不到的真斷言——而是「這個測試整體只約束了一件事」。要把 B12 單獨指認出來，靠的是上面這種刪掉重跑的對照實驗，或是 [Ch 33](./33-reviewing-agent-tests.md) 的測試審查。

`spec` 變體的主體（完整檔案在 [`test_settle_spec.py`](./lab/ch17/py/variants/test_settle_spec.py)）：

> **語法速讀（Python）**：`@pytest.mark.parametrize("balances", CASES)` 讓同一個測試函式對 `CASES` 的每個元素各跑一次；`all(條件 for t in xs)` 是「xs 每個元素都滿足」；`with pytest.raises(ValueError, match="...")` 斷言區塊內會丟出該例外，且訊息**含有**（regex search）那段文字。

```python
CASES = [
    {"alice": 500, "bob": -300, "carol": -200},            # 原本那組：一個債權人
    {"a": 700, "b": 300, "c": -600, "d": -400},            # 兩個債權人：會走到 elif 分支
    {"a": 1, "b": 2, "c": -3},                              # 金額 1：抓 `> 0` 改成 `> 1` 這類邊界
    {"a": -1, "b": 1},
    {"a": 5, "z": 0, "b": -5},                              # 淨額為 0 的人：不該出現在任何轉帳裡
    {"a": 5, "b": 4, "c": 3, "d": -12},                     # 三個債權人：j 要一路走到底
]

def check_spec(balances: dict[str, int]) -> None:
    transfers = settle(balances)
    ...                                                               # 套用轉帳
    assert all(v == 0 for v in after.values())                       # 規格 1
    assert all(t.minor > 0 for t in transfers)                        # 規格 2
    nonzero = sum(1 for v in balances.values() if v != 0)
    assert len(transfers) <= max(nonzero - 1, 0)                      # 規格 3
```

`inputs_only → spec` 多殺的 4 個 mutant 很有教育意義：兩個是 `v < 0` 改成 `v <= 0`（淨額 0 的人被當成債務人，產生一筆 0 元轉帳），**需要「淨額 0 的人」這組輸入加上規格 2 的斷言才殺得死**，少一樣都不行；另兩個是錯誤訊息被改掉，靠 `match="sum to zero"` 殺死。

### 測試先紅了，mutation 就不能跑

註解裡那句「刻意避開雙方同時歸零的輸入」是有原因的。把 `{"a": 300, "b": 300, "c": -300, "d": -300}` 加進去（`test_settle_b5.py`）：

```
$ mutmut run "tabsplit.settle*"
...
AssertionError: [Transfer(src='d', dst='b', minor=300), Transfer(src='c', dst='b', minor=0), Transfer(src='c', dst='a', minor=300)]
FAILED tests/test_settle_b5.py::test_settle_simultaneous_zero - AssertionErro...
1 failed, 16 passed in 0.11s
failed to collect stats. runner returned 1
[exit=1]
```

這是 B5 的 0 元轉帳。mutation testing 的前提是「原版全綠」：它量的是測試對**改動**的敏感度，原版本身就紅，「改了之後有沒有變紅」就沒有意義。實務上的順序因此是：測試抓到真 bug → 先修 bug（或把這個案例標成預期失敗）→ 再跑 mutation。也要誠實記一筆：這組輸入是我們**已知** B5 才加的，不是 mutation 帶我們找到的。

## 等價 mutant：倖存者不一定是洞

`spec` 之後還有 10 個倖存者。逐一判斷「能不能寫出殺死它的測試」是 mutation testing 最花人力的部分；一般情況下這個問題不可判定（它等於判斷兩支程式是否等價）。小函式可以用有界窮舉近似：[`classify.py`](./lab/ch17/py/classify.py) 直接呼叫 mutmut 產生的 `x_settle__mutmut_N` 函式，對 2–4 人、每人淨額 −4..4、總和為 0 的全部 559 組輸入和原版比較：

```
$ python classify.py /tmp/av-scratch/ch17/py-spec 9 11 12 14 17 19 23 29 58
559 inputs
    9: spec-equivalent
   11: spec-equivalent
   12: equivalent
...
   29: equivalent
   58: spec-equivalent
```

三種倖存者，處理方式不同：

1. **等價（equivalent）**：559 組輸入的輸出完全相同。#29 把迴圈條件 `j < len(creditors)` 改成 `j <= len(creditors)`——因為函式開頭已經檢查總和為 0，債務還沒付完時債權人不可能先用完，多出來的那個比較永遠不會是決定性的。#12 讓淨額 0 的人進入債權人清單，但排序後它在最後，迴圈到不了。這類 mutant 寫不出殺死它的測試，**應該排除出分母**。
2. **規格等價（spec-equivalent）**：輸出不同，但原版符合規格的每組輸入，mutant 也符合。#9、#11、#14、#17、#19、#23 把排序方向反過來——轉帳順序變了，規格沒規定順序。#58 把 `j += 1` 改成 `j -= 1`：Python 的負索引讓它從最後一個債權人往回走，照樣把每個人走一遍。這類 mutant 告訴你的是**規格沒說的事**：如果你在乎轉帳順序（例如「大額先付」），把它寫進規格與測試；如果不在乎，排除它。**但這個判斷只在我們窮舉的 2–4 人輸入內成立**：[Ch 18](./18-mutation-guided-test-generation.md) 後來發現，在**有 bug 的原版**上，5 個人的輸入能讓這幾個排序 mutant 改變債權人順序、進而觸發 B5（0 元轉帳），只靠規格斷言就殺得死——「規格等價」要在修掉 B5 之後才真的成立。
3. **斷言太鬆**：#5 把錯誤訊息改成 `"XXbalances must sum to zeroXX"`，因為 `match=` 是子字串搜尋，照樣通過。這是測試的洞，雖然多半無害。

所以 `settle` 的「有效分數」是 49 / (59 − 2 個等價) ≈ 86%；剩下的 8 個倖存者裡 7 個在 2–4 人的範圍內是規格沒定義的行為（範圍放大後不一定，見上）。**不先分類就追 100%，會逼你寫出鎖死實作細節的測試**——那正是 agent 最愛寫、也最該避免的那種。

> 有界窮舉只能說「在這個範圍內等價」。範圍外的反例要靠 [Ch 15](./15-property-based-testing.md) 的 PBT 或 [Part 4](./23-formal-methods-spectrum.md) 的形式化方法。

## Stryker：TypeScript 版 allocate

[`lab/ch17/ts/allocate.ts`](./lab/ch17/ts/allocate.ts) 把 `allocate` 移植成 TypeScript，並把 B1 修好（零頭一次發 1 分、輪流發）：

> **語法速讀（TypeScript）**：`export function f(total: number, weights: number[]): number[]` 宣告參數與回傳型別；`(w) => 運算式` 是箭頭函式；`xs.reduce((a, b) => a + b, 0)` 從 0 開始累加；`xs.some(f)` 有任一元素滿足就是 true；`for (初始化; 條件; 每輪結束時)` 是 C 風格迴圈；`%` 是取餘數。

```typescript
  const shares = weights.map((w) => Math.floor((total * w) / wsum));
  let remainder = total - shares.reduce((a, b) => a + b, 0);
  for (let i = 0; remainder > 0; i = (i + 1) % weights.length) {
    if (weights[i] > 0) {
      shares[i] += 1;
      remainder -= 1;
    }
  }
```

Stryker 的設定是 JSON：

> **語法速讀（JSON）**：`{ "鍵": 值 }` 是物件，值可以是字串、數字、陣列 `[...]` 或巢狀物件；JSON 不允許註解與尾逗號。`$schema` 只給編輯器做自動完成，Stryker 不讀它。

```json
{
  "$schema": "../../node_modules/@stryker-mutator/core/schema/stryker-schema.json",
  "testRunner": "vitest",
  "vitest": { "configFile": "vitest.weak.config.ts" },
  "mutate": ["allocate.ts"],
  "reporters": ["clear-text", "json"],
  "jsonReporter": { "fileName": "reports/weak.json" },
  "coverageAnalysis": "perTest",
  "concurrency": 4
}
```

`coverageAnalysis: "perTest"` 對應 mutmut 的 stats run：先記錄每個測試碰到哪些 mutant，之後每個 mutant 只跑相關測試。弱測試（`allocate.weak.test.ts`）模仿 agent 的典型產出：`900/[1,1,1]` 平分一個案例、`1000/[1,1,1]` 只驗總和：

```
$ stryker run stryker.weak.json
...
File         |  total | covered | # killed | # timeout | # survived | # no cov | # errors |
All files    |  57.14 |   61.54 |       18 |         6 |         15 |        3 |        0 |
$ node summarize.mjs reports/weak.json
NoCoverage allocate.ts:3:58 StringLiteral          "\"\""  <- if (!Number.isSafeInteger(total)) throw new RangeError("total must be an integer");
...
Survived   allocate.ts:5:41 ArithmeticOperator     "a - b"  <- const wsum = weights.reduce((a, b) => a + b, 0);
Survived   allocate.ts:10:39 ArithmeticOperator     "i - 1"  <- for (let i = 0; remainder > 0; i = (i + 1) % weights.length) {
Survived   allocate.ts:11:9 ConditionalExpression  "true"  <- if (weights[i] > 0) {
...
```

（`summarize.mjs` 讀 JSON 報告、列出沒被殺的 mutant；`...` 是我們略去的行。）分數驗算：detected = 18 + 6 = 24，total 分母 42 → 57.14%；covered 分母扣掉 3 個 NoCoverage = 39 → 61.54%。

最有意思的倖存者是 `wsum` 的 `a + b` 改成 `a - b`：權重總和變成負的，每份先算出負數——但零頭迴圈會一分一分補回來，補到總和正確為止。這個實作**在結構上就保證總和守恆**，所以「只驗總和」的測試幾乎殺不死任何東西。測試驗的不變量恰好是實作自己強制的不變量時，它和 B12 的同義反覆只差一步。

補上依規格寫的測試（公平性 `1001/[1,1,1] → [334,334,333]`、權重 0 的人一分都拿不到、負數金額、三種拒絕輸入）之後：

```
$ stryker run stryker.strong.json
...
All files    | 100.00 |  100.00 |       35 |         7 |          0 |        0 |        0 |
```

100%。但別把它讀成「allocate 正確」：權重不等時零頭該給誰（`10/[1,2]` 這個實作給 `[4,6]`，最大餘數法給 `[3,7]`），規格根本沒說，mutant 也不會替你想到。還有一個工具差異：Stryker 10.1.1 的 mutator 清單（`instrumenter/dist/src/mutators/`）**沒有數字常數 mutator**，mutmut 有——前面 mutmut 在 `allocate.py` 留下的倖存者 `shares[0] += remainder → shares[1]`，Stryker 根本不會產生。

## cargo-mutants：Rust 版 settle

[`lab/ch17/rs/`](./lab/ch17/rs/src/lib.rs) 把 `settle` 移植成 Rust 並修好 B5。弱測試照抄 `tabsplit` 的（一組輸入、只驗歸零、加一行同義反覆），規格測試放在 `tests/spec.rs`，只有 `--features strong` 才編譯。

> **語法速讀（Rust）**：`while 條件 { ... }` 迴圈；`debtors[i].0` 取 tuple 的第 0 個欄位；`a.min(b)` 取較小值；`-=`、`+=` 複合賦值；`Vec<T>` 是可變長陣列；`#![cfg(feature = "strong")]` 寫在檔案開頭，表示整個檔案只有開了 `strong` feature 才編譯。

```rust
    while i < debtors.len() && j < creditors.len() {
        let amt = debtors[i].0.min(creditors[j].0);
        out.push(Transfer { src: debtors[i].1.into(), dst: creditors[j].1.into(), minor: amt });
        debtors[i].0 -= amt;
        creditors[j].0 -= amt;
        if debtors[i].0 == 0 {
            i += 1;
        }
        if creditors[j].0 == 0 {
            j += 1;
        }
    }
```

cargo-mutants 產生兩類 mutant：把整個函式本體換成「型別對的猜測值」（`replace settle -> Result<Vec<Transfer>, String> with Ok(vec![])`），以及運算子替換。`--list` 列出 27 個：

```
$ cargo mutants --list
src/lib.rs:12:5: replace settle -> Result<Vec<Transfer>, String> with Ok(vec![])
src/lib.rs:12:5: replace settle -> Result<Vec<Transfer>, String> with Ok(vec![Default::default()])
src/lib.rs:12:53: replace != with == in settle
...
src/lib.rs:32:15: replace += with *= in settle
$ cargo mutants --no-times -o /tmp/av-scratch/ch17/rs-weak
...
MISSED   src/lib.rs:27:24: replace -= with += in settle
MISSED   src/lib.rs:32:15: replace += with *= in settle
27 mutants tested: 8 missed, 16 caught, 1 unviable, 2 timeouts
$ cargo mutants --no-times --features strong -o /tmp/av-scratch/ch17/rs-strong
...
27 mutants tested: 5 missed, 18 caught, 1 unviable, 3 timeouts
```

`Ok(vec![Default::default()])` 是 unviable：`Transfer` 沒實作 `Default`，編不過。`27:24` 又是「債權人餘額加回去」——和 mutmut 在 Python 版找到的 #47 是同一個洞，兩個工具、兩種語言，指向同一行邏輯。照本章的公式：弱測試 (16 + 2) / 26 = 69.2%，規格測試 (18 + 3) / 26 = 80.8%。規格測試之後剩下的 5 個 MISSED，用 [`classify.sh`](./lab/ch17/rs/classify.sh) 套上 cargo-mutants 寫在 `mutants.out/diff/` 的 diff、跑同一套 559 組窮舉，**5 個全部是 equivalent**（迴圈條件的 `<` 改 `<=`、`&&` 改 `||`、零淨額的人進清單——修好 B5 之後雙方同時前進，這些分支都到不了）。扣掉等價 mutant，有效分數是 21/21。

## 只突變 diff：Google 的做法

對整個 repo 跑 mutation，在大型 codebase 上不可行。Petrović、Ivanković、Fraser、Just 的〈Practical Mutation Testing at Scale: A view from Google〉（IEEE TSE，2021 線上發表）描述了 Google 的解法，我們核對過作者版 PDF 的原文：

- **只突變變更**：在 code review 時對 changelist 裡「新增或修改、且有測試覆蓋」的行產生 mutant，倖存者以 review 註解的形式出現在 Critique 裡。
- **每行最多一個 mutant**：理由是同一行的 mutant 傾向「全部存活或全部被殺」。
- **arid node**：「突變了會產生沒用 mutant 的 AST 節點」（例如 `std::vector::reserve`、寫 stdout 的呼叫），在產生 mutant **之前**就標記跳過；規則來自開發者按「Not useful」的回饋，累積超過一百條。
- **報告上限**：每個 changelist 最多回報「檔案數 × 7」個倖存者。
- **規模**：超過 24,000 名開發者、1,000 多個專案；資料集涵蓋 776,740 個 changelist，產生 16,935,148 個 mutant、回報 2,110,489 個，其中 66,798 個收到開發者明確回饋。
- **成效**：有回饋的 mutant 中 82% 被標為 productive（「Please fix」）；這是全期間的匯總。另一組數字是時間序列：初期的抑制規則讓 productive 比例從約 15% 升到 80%，之後的規則再推到 89%。每個 changelist 產生的 mutant 中位數：傳統做法 820、每行一個 77、加上 arid 過濾後 7。
- **運算子**：只用五個（AOR、LCR、ROR、UOI、SBR——算術、邏輯連接、關係運算子替換、一元運算子插入、敘述區塊刪除），其中 SBR 佔產生量的 68.0%。

同一組作者在 ICSE 2021 的〈Does mutation testing improve testing practices?〉（arXiv 2103.07189）報告：接觸 mutation testing 越多的開發者，傾向寫越多測試；在 1,502 個保留下來的真實 bug 裡，有 1,043 個（70%）在當初的 changelist 上會有一個「與該 bug 耦合」的 mutant 被回報。

三個工具都有本機版的「只看 diff」：

> **語法速讀（shell）**：`--in-diff 檔案` 只突變 diff 碰到的程式碼；`--mutate "檔案:起-迄"` 只突變指定行範圍；`patch -R -p1 < x.diff` 把 diff 反向套用（還原成修改前）。

```
$ cargo mutants --no-times --in-diff b5-fix.diff -v      # diff：把 `} else if creditors…` 拆成兩個 if（修 B5）
caught   src/lib.rs:12:5: replace settle -> Result<Vec<Transfer>, String> with Ok(vec![])
caught   src/lib.rs:29:15: replace += with -= in settle
TIMEOUT  src/lib.rs:29:15: replace += with *= in settle
caught   src/lib.rs:31:27: replace == with != in settle
5 mutants tested: 3 caught, 1 unviable, 1 timeouts
$ stryker run stryker.weak.json --mutate "allocate.ts:10-14"
INFO Instrumenter Instrumented 1 source file(s) with 12 mutant(s)
All files    |  66.67 |   66.67 |        3 |         5 |          4 |        0 |        0 |
$ stryker run stryker.weak.json --incremental --incrementalFile reports/inc.json   # 第二次
	Result:		42 of 42 mutant result(s) are reused.
```

cargo-mutants 的 `--in-diff` 結果是一片綠：diff 碰到的 mutant 全被**弱測試**殺死。但同一份弱測試跑在修之前的 `else if` 版本上：

```
$ patch -R -p1 < b5-fix.diff && grep -n "else if" src/lib.rs     # 在 /tmp 的副本裡還原成修之前
30:        } else if creditors[j].0 == 0 {
$ cargo test -q                      # 弱測試
test result: ok. 1 passed; 0 failed; ...
$ cargo test -q --features strong    # 規格測試
...
thread 'spec_holds' panicked at tests/spec.rs:12:5:
test result: FAILED. 1 passed; 1 failed; ...
```

弱測試在 bug 版本上也是綠的，只有規格測試會紅。也就是說：**「diff 上的 mutant 都被殺了」不等於「這個修正有回歸測試」**。mutation operator 會把 `==` 換成 `!=`，不會把「拆開的 if」改回 `else if`——它不知道你修的是什麼。要確認修正被測到，得把新測試跑在修改前的版本上、確認它會紅（SWE-bench 的 instance 裡 `FAIL_TO_PASS` 欄位就是這個概念，[Ch 36](./36-reading-coding-benchmarks.md) 解析 instance 時會看到）。mutation 量的是「這幾行被改壞會不會被發現」，fail-to-pass 量的是「這個 bug 回來會不會被發現」，兩者互補。

## 對比與取捨

| | mutmut 3.10 | Stryker 10.1 | cargo-mutants 27.1 |
|---|---|---|---|
| 本章受測對象 | tabsplit 原版（含 bug），263 mutants | TS allocate（B1 已修），42 | Rust settle（B5 已修），27 |
| 執行模型 | schemata + trampoline，fork 子行程 | mutation switching，perTest 覆蓋 | 複製原始碼樹，每個 mutant 增量編譯，預設一次一個 |
| 本機耗時（每次不同） | 17–19 s | 2–5 s | 63–91 s |
| 數字常數 mutator | 有（`0 → 1`） | 沒有 | 沒有（以函式回傳值替換代替） |
| 分數輸出 | 計數；`badge` 指令給分數（no tests 在分母） | total 與 covered 兩種 | 只有計數 |
| 只看變更 | `mutants/` 快取，只重跑改過的函式 | `--incremental`、`--mutate 檔:行` | `--in-diff`、`--iterate` |

三個受測對象不同（一個帶 bug、兩個已修），這張表的分數**不能拿來比工具好壞**，只能比機制與成本。和其他預言的比較：覆蓋率最便宜但只量「執行過」；mutation 量「改壞會不會紅」，成本是 mutant 數 × 相關測試時間；[Ch 15](./15-property-based-testing.md) 的 PBT 會主動找輸入，mutation 不找輸入、只檢驗你已有的輸入與斷言夠不夠。

## 在 tabsplit 上：抓到什麼、漏掉什麼

mutation testing 不直接找程式的 bug，它找**測試的洞**。下表是 mutmut 跑在 tabsplit 副本上的實測結果：

| 編號 | 結果 | 實測依據 |
|---|---|---|
| B12 | **量化到了，但沒有單獨指認** | 刪掉同義反覆那行：0/59 個 mutant 改變狀態；但換成誠實斷言也是 0。mutation 指出「settle 測試只約束轉完歸零」，要指認那一行得靠刪除對照實驗或讀測試 |
| B1 | **指到位置** | 倖存者 `shares[0] += remainder → shares[1]`：沒有任何測試約束零頭給誰。它不會說「全給第一個人是錯的」，但把你帶到 B1 那一行 |
| B5 | 漏掉 | 沒有 mutant 指向它；我們依已知 B5 加的輸入讓原版先紅，mutmut 拒絕執行 |
| B3、B4 | **漏掉（fx.py 100%）** | 唯一的測試 USD→JPY 殺死了全部 14 個 mutant。mutmut 不會把 `int(value)` 改成四捨五入、也不會把 float 換成 Decimal——bug 是「設計錯」，不是「離正確版本差一個運算子」 |
| B2、B8 | 漏掉 | `money.py` 的 6 個倖存者只有錯誤訊息、`__str__` 的符號邊界（`< 0` 改 `<= 0`、`< 1`）與小數點分支（`exp` 改 `exp or True`）；拒絕多餘小數、`Infinity` 的行為根本沒寫，沒有程式碼可以突變 |
| B7 | **指到位置** | `parse.py` 的倖存者 `line.partition(" for ") → line.rpartition(" for ")`：在沒有 for 子句的 `"alice paid 12.50 USD"` 上，原版回傳 `{'': 1}`（B7），mutant 反而丟 `ValueError`。它活著，是因為沒有任何測試餵過缺 for 子句的行——正好是 B7 的輸入 |
| B6 | 漏掉 | `parse.py` 另外兩個倖存者（錯誤訊息、`weights.get(None, 0)`）和名字沒 strip 無關 |
| B9 | 範圍外 | `api.py` 76 個 mutant 全是 no tests，只告訴你整個檔案沒測試 |
| B10、B11 | 範圍外 | 結構與依賴問題，不在任何函式的行為裡 |

B3 的結果和課程答案表「mutation 可抓 B3」的預期不同，以實測為準：**mutation 只能發現「離現有程式一個運算子遠」的錯誤**，而缺少的行為（沒有 Decimal、沒有拒絕）不在任何 mutant 的可達範圍內。這正好呼應 Just 等人（FSE 2014）的實測：357 個真實 bug 中 73% 和常見運算子產生的 mutant 耦合，其餘的需要更強的運算子或根本耦合不到。

## 踩雷集錦

1. **「mutation score 100% 就代表程式對了」**：錯。它代表「現有測試對現有程式的小改動很敏感」。`fx.py` 100% 帶著兩個 bug；TS 版 allocate 100% 但權重不等時的零頭政策沒人定義過。分數量測試，不量規格。
2. **「分數就是分數」**：同一次 mutmut 結果可以報 50.6% 或 74.7%；Stryker 同時給 57.14 和 61.54。報分數一定附分母定義，跨工具比較前先換算成同一個公式。
3. **「看到倖存者就補測試」**：先分類。等價 mutant 補不出測試；規格等價的 mutant 若硬補，你會寫出「轉帳必須依金額由大到小」這種把實作細節鎖死的測試——要求 agent「把 mutation score 衝到 100%」時，最該防的就是這種測試（[Ch 18](./18-mutation-guided-test-generation.md) 把倖存者交給 agent 時會面對它）。
4. **「timeout 是工具壞了」**：多半是 mutant 改出無窮迴圈（`j += 1 → j = 1`），算偵測到。但 timeout 和 killed 的界線受機器負載影響：我們兩次執行 `spec` 變體，分別得到 43 killed + 6 timeout 與 42 + 7，分數相同、分類不同。CI 門檻要用 detected，不要用 killed。
5. **「測試紅著也可以先跑 mutation 看看」**：不行，mutmut 直接回 `failed to collect stats`。先修 bug 或把案例標成預期失敗。
6. **cargo-mutants 會突變不是 `#[cfg(test)]` 的測試程式碼**：我們第一版把測試用的輔助函式寫在一般區塊、規格測試放在 `#[cfg(all(test, feature = "strong"))]` 模組裡，結果它們都被當成產品程式碼突變。最小重現在 [`rs/pitfall/cfg_gate.rs`](./lab/ch17/rs/pitfall/cfg_gate.rs)：`cargo mutants --Zmutate-file pitfall/cfg_gate.rs` 列出 `replace all_zero -> bool with true`（一般區塊的輔助函式）與 `replace gated_tests::helper -> bool with true`（`cfg(all(test, …))` 模組），`#[cfg(test)] mod plain_tests` 裡的同名函式則沒有出現。前者最危險：判斷「全部歸零」的預言被換成 `true`，測試一定過，MISSED 看起來像產品程式碼的洞，其實是預言本身。測試程式碼放進 `#[cfg(test)]` 模組或 `tests/` 目錄。

## 進階：再往深一層

- **把型別檢查當前置過濾**：mutmut 3.10 的設定有 `type_check_command`，被型別檢查器擋下的 mutant 會標成「caught by type check」而不必跑測試（狀態碼 37，見 `mutmut/stats.py`）。我們讀了原始碼但**未實測**；搭配 [Ch 7](./07-type-systems-as-guardrails.md) 的 pyright strict 應該能省掉一批 `None` 替換類的 mutant。
- **CI 門檻怎麼設**：與其設全域分數門檻（會被等價 mutant 與 no tests 扭曲），不如學 Google：只對 diff 跑、只回報少量倖存者、讓 reviewer 決定。mutmut 的 `export-cicd-stats` 會寫 `mutants/mutmut-cicd-stats.json`，Stryker 有 `thresholds.break`，cargo-mutants 有 `--in-diff` 與 GitHub annotations；[Ch 41](./41-ci-layered-gates.md) 會把它們排進分層 gate。
- **等價 mutant 的系統化處理**：Papadakis、Jia、Harman、Le Traon 的 Trivial Compiler Equivalence（ICSE 2015）把 mutant 與原版都交給最佳化編譯器，產出的機器碼相同就判為等價；我們沒能取得論文全文核對它的偵測率數字，這裡不引用。本章的有界窮舉是另一種近似。面試常問「怎麼處理 equivalent mutant problem」，好的回答是：承認不可判定 → 用便宜的近似（編譯比對、窮舉、PBT）縮小 → 剩下的人工判斷並記錄成規格決策。
- **mutant 當 agent 的訓練訊號**：倖存者是具體、可執行的「你的測試漏了這個」回饋，正適合餵給 agent 補測試——同時也是 reward hacking（[Ch 4](./04-reward-hacking.md)）的新入口。這是下一章的主題。

## 動手練習

1. 在 `lab/ch17/py/tabsplit` 的 `tests/test_allocate.py` 加一個測試，殺死 `x_allocate__mutmut_27`（`shares[0] → shares[1]`）。最直覺的殺法是斷言「零頭給第一個人」——那等於把 B1 寫成規格。停下來想：正確的測試應該斷言什麼？（提示：規格 2）寫出來之後它在原版上會紅嗎？另外試試只有一個人的輸入（例如 `allocate(5, [1])`）：[Ch 18](./18-mutation-guided-test-generation.md) 的實驗發現它不必斷言零頭歸誰，就能讓這個 mutant 因索引越界而失敗。
2. 用 `classify.py` 的同一套窮舉，替 `spec` 變體的 #5（錯誤訊息）寫一個會殺死它的斷言，然後說服自己值不值得。
3. 把 `lab/ch17/ts/allocate.ts` 的零頭迴圈改成最大餘數法，先跑 `stryker.strong.json`，看哪些原本的測試紅了、哪些 mutant 的狀態變了。
4. 自己寫一個 diff，把 Rust 版 `settle` 的 `creditors[j].0 -= amt;` 改壞成 `+=`，用 `cargo mutants --in-diff` 跑弱測試，對照本章 B5 修正的結果。

## 本章重點整理

- mutation testing 被測的是**測試**：把程式改壞，看測試有沒有紅；倖存者是「這個改動沒有任何斷言在乎」。
- 分數的分母各工具不同（no coverage、unviable、timeout 怎麼算），報分數必附定義；三個受測對象不同時不能拿分數比工具。
- 底層靠 mutant schemata（mutmut、Stryker）把 N 次編譯變成一次、靠 per-test 覆蓋只跑相關測試；實測的成本大頭是少數 timeout mutant，不是編譯。
- 倖存者要先分類：等價（排除）、規格等價（決定規格要不要說）、真的洞（補測試）。
- B12 的同義反覆殺傷力為 0，但同一組輸入上的誠實斷言也是 0——輸入的多樣性和斷言一樣重要。
- mutation 只發現「離現有程式一個運算子遠」的錯；缺少的行為（B2、B3、B8）、規格沒定義的行為，它看不到。
- 只突變 diff 讓它可擴展（Google：中位數 820 → 7 個 mutant/changelist），但「diff 上全殺」不等於「修正有回歸測試」，還要 fail-to-pass 檢查。

## 自我檢核

- [ ] 不看筆記，用一個你自己專案的例子解釋：為什麼一個 100% 行覆蓋的測試，mutation score 可能只有 50%？反過來，mutation score 100% 的程式為什麼還可能有 bug？
- [ ] 同事貼出「mutation score 74.7%」，你會追問哪兩個問題才能判斷這個數字的意義？
- [ ] 畫出 mutmut 從 `mutmut run` 到產生每個 mutant 判決的流程，並說明「no tests」是什麼粒度、為什麼 trampoline 能避免重複 import。
- [ ] 給你三個倖存 mutant（排序方向反轉、迴圈上限 `<` 改 `<=`、錯誤訊息被改），你會各自怎麼處理？依據是什麼？
- [ ] 有人主張「agent 的 PR 只要 diff 上的 mutant 全被殺就可以合併」，用本章 B5 修正的實驗反駁或補強這個主張。
- [ ] 想一個你工作中的模組：它的 bug 比較可能是「離正確版本一個運算子遠」還是「缺了一段行為」？mutation testing 對它值得嗎？

## 延伸閱讀

- **[Practical Mutation Testing at Scale: A view from Google](https://homes.cs.washington.edu/~rjust/publ/practical_mutation_testing_tse_2021.pdf)** — Petrović, Ivanković, Fraser, Just，IEEE TSE（2021 線上發表；[arXiv 2102.11378](https://arxiv.org/abs/2102.11378)）
  - **核心貢獻**：把 mutation testing 搬進 code review：只突變 changelist、每行一個 mutant、用 arid node 規則在產生前就過濾掉沒用的 mutant，並用開發者回饋迭代規則。
  - **讀哪裡**：Section 3（系統設計、arid node 的定義與例子）、Section 5.2 與 Table 4–5（抑制效果、各運算子比例）；Section 2.4 講 Critique 上的「Please fix / Not useful」回饋機制。
  - **前提知識**：本章的術語即可；對 AST 有基本概念會更好讀。
- **[Are Mutants a Valid Substitute for Real Faults in Software Testing?](https://homes.cs.washington.edu/~rjust/publ/mutants_real_faults_fse_2014.pdf)** — Just 等人，FSE 2014
  - **核心貢獻**：用 5 個專案、357 個真實 bug 檢驗「mutant 能不能代表真 bug」：73% 的真實 bug 和常見 mutant 耦合，mutant 偵測率與真 bug 偵測率的相關性在控制覆蓋率後仍然顯著。
  - **讀哪裡**：Introduction 的貢獻清單；結果中討論那 27% 耦合不到的 bug（需要更強運算子的 10%、根本耦合不到的 17%）的段落——對照本章 B3、B8 為什麼漏掉。
  - **前提知識**：基本統計（相關、顯著性）。
- **[An Analysis and Survey of the Development of Mutation Testing](https://web.eecs.umich.edu/~weimerw/2020-481F/readings/mutation-testing.pdf)** — Jia & Harman，IEEE TSE 2011
  - **核心貢獻**：mutation testing 從 1971 年到 2010 年的完整綜述：理論假設、成本降低技術（含 mutant schemata）、等價 mutant 問題、各語言工具。
  - **讀哪裡**：理論假設（稱職程式設計師假設與耦合效應）、成本降低技術（含 mutant schemata）、等價 mutant 問題這三個部分。全文 30 頁，挑這三塊讀。
  - **前提知識**：無；是入門這個領域的地圖。
- **[Does mutation testing improve testing practices?](https://arxiv.org/abs/2103.07189)** — Petrović, Ivanković, Fraser, Just，ICSE 2021
  - **這篇說什麼**：Google 的長期資料：接觸 mutation 越多的開發者寫越多測試；1,502 個真實 bug 中 70% 在當初的 changelist 上會有耦合的 mutant。
  - **讀哪裡**：RQ 的結論段與 fault coupling 那一節（1,502 個 bug 的篩選過程值得細看）。
  - **為什麼值得讀**：它回答「花錢跑 mutation 到底有沒有改變行為」，是說服團隊導入時最有用的一篇。
  - **前提知識**：先讀上一篇 TSE 論文的系統設計，才知道「回報 mutant」在 Google 的流程裡長什麼樣。
- **[Stryker：Mutant states and metrics](https://stryker-mutator.io/docs/mutation-testing-elements/mutant-states-and-metrics/)**、**[cargo-mutants：Using the results](https://mutants.rs/using-results.html)** 與 **[`--in-diff`](https://mutants.rs/in-diff.html)**、**[mutmut 文件](https://mutmut.readthedocs.io/en/latest/)**
  - **讀哪裡**：Stryker 那頁的分數公式（本章分母比較的出處）；cargo-mutants 的 in-diff 頁明說「diff 只比對被測程式碼、不比對測試程式碼」且「不能取代完整執行」；mutmut 文件的設定段落；文件和你裝的版本行為不一致時，以 `mutmut/configuration.py` 原始碼為準（本章的設定鍵都是從 3.10.0 的原始碼核對的）。
  - **前提知識**：無。

mutation 給了我們一個不依賴測試作者誠實的量尺；下一章把倖存者直接交給 agent，看它能不能據此補出好測試——還是學會鑽這把量尺的漏洞。

→ [Ch 18 用 mutation 引導 LLM 產生測試](./18-mutation-guided-test-generation.md)

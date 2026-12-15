# Ch 1 — 驗證瓶頸：code 變便宜了，證明沒有

> **目標**：能用兩個模型（Amdahl 式上限、待審佇列）說清楚「只把寫 code 加速，交付為什麼快不起來」；能分辨「測試通過」「行覆蓋」「規格條款覆蓋」「對所有輸入成立」四件不同的事；知道本課為什麼要把驗證拆成很多層，以及每層大致的成本、保證與盲點。

> **環境**：本章是概念章，範例都是小型 Python 腳本：Python 3.13.16、pytest 9.2.0、coverage.py 7.18.0，macOS 26.6（arm64），2026-12-09 實跑。全部收在 [`lab/ch01/`](./lab/ch01/)，`bash lab/ch01/run.sh` 一次重跑。

## 為什麼需要這個？

在 coding agent 出現之前，軟體團隊的節奏是這樣的：寫 code 慢，審 code 相對快。Flask 的作者 Armin Ronacher 在 2026 年 2 月的〈[The Final Bottleneck](https://lucumr.pocoo.org/2026/2/13/the-final-bottleneck/)〉裡用一句話描述這個舊世界：「Historically, writing code was slower than reviewing code.」review 是一條排隊的佇列，但因為進來的東西不多，大家遲早排得到。

agent 把這個比例翻過來了。叫 agent 寫一個功能、一組測試、一次重構，花的是幾分鐘和幾毛錢；確認它**對**——符合規格、沒有偷改測試、沒在別的地方弄壞東西——花的還是人的注意力，而人的注意力沒有變便宜。幾個彼此獨立的來源在 2024–2026 年講了同一件事：

- **學界**：UCLA 的 Miryung Kim 在 PLDI 2026 的 keynote〈Happiness U-Curve: Navigating the AI Validation Bottleneck with Conformance Testing and Proof-Engineering〉，摘要直接寫「the primary bottleneck is no longer the creation of code, but its validation」，並點名原因是「the oracle problem caused by a lack of specifications」——缺規格，所以連「什麼叫對」都說不出來（測試預言問題是 Ch 2 的主題）。
- **工程界**：Ronacher 同一篇文章寫「the pull request review clearly turns into the bottleneck. But it cannot really be automated.」他的理由不是技術，是當責（accountability）：機器沒辦法為上線的東西負責。
- **大型調查**：Google 的 DORA 團隊 2024 年報告（問卷研究，看的是相關性不是因果）寫「As AI adoption increased, it was accompanied by an estimated decrease in delivery throughput by 1.5%, and an estimated reduction in delivery stability by 7.2%」。2025 年報告（近 5,000 份問卷）的吞吐量關係轉正了，但「AI adoption does continue to have a negative relationship with software delivery stability」，並補了一句和本課高度相關的話：沒有強的自動化測試與快速回饋時，「an increase in change volume leads to instability」。
- **隨機對照實驗**：METR 2025 年的 RCT 讓 16 位資深開源開發者在自己熟悉的專案做 246 個任務，允許用 AI 的任務**反而慢了 19%**。這個研究量的是生產力不是驗證，但它對變慢原因的分析裡有一條直接相關：開發者接受的 AI 產出不到 44%，多數人說要大改才能用，約 9% 的時間花在審查與清理 AI 的產出（論文 C.1.4 節）。

這些來源的強度不一樣，後面會逐一標清楚。但它們指向同一個結構性問題：**生成的成本大幅下降，驗證的成本沒有跟著下降，於是驗證變成產線上最慢的那一站。** 本課剩下的 45 章都在處理這一站：怎麼讓它便宜一點、可靠一點、能交給機器的部分盡量交給機器。

> 這個論點的「規格」那一半，[ai/spec_driven_development Ch 1](../spec_driven_development/01-why-specs-matter-now.md) 已經從成本結構講過：AI 把瓶頸推到「意圖」上。本章接著問另一半——就算規格寫好了，誰來確認程式符合它、要花多少錢。

## 先建立直覺

想像一條兩站的產線：第一站「寫」，第二站「驗」（review、測試、確認行為）。現在第一站換成一台快十倍的機器：

```
           以前                                    agent 之後
  ┌──────┐      ┌──────┐               ┌──────┐            ┌──────┐
  │  寫  │ ───▶ │  驗  │ ───▶ 合併     │  寫  │ ─▶▶▶▶▶▶▶▶ │  驗  │ ───▶ 合併
  │ 慢   │      │ 稍快 │               │ 很快 │  ▓▓▓▓▓▓▓▓  │ 一樣 │
  └──────┘      └──────┘               └──────┘  待審堆積  └──────┘
  驗的那站常常閒著                        寫的那站常常閒著，PR 在驗的前面排隊
```

兩件事會同時發生：

1. **單一變更的交付時間**只縮短了「寫」那一段。如果「驗」本來就占一半，整體最多快兩倍，不管寫的機器快多少——這是 Amdahl 定律的形狀。
2. **整條產線的吞吐量**被最慢那一站卡住。「寫」產出的速度一旦超過「驗」消化的速度，多出來的東西不會消失，會在「驗」的前面堆成佇列。

這張圖有一個刻意的簡化：它假設「驗」的速度不受「寫」影響。實際上 agent 寫的 code 你沒參與構思，讀起來往往**更慢**，下面會用數字看這件事。

## 從人寫人審到機寫機審：三個時代

驗證瓶頸不是第一次移動。粗略分成三個時代：

| 時代 | 誰寫 | 誰驗 | 瓶頸在哪 | 典型手段 |
|---|---|---|---|---|
| 人寫人審 | 人 | 人（會議式 inspection） | 審查會議本身：要排時間、要讀紙本 | Fagan 1976 的 code inspection |
| 人寫機審 | 人 | 機器跑確定性檢查 + 人審小 diff | 寫 code；review 是輕量的非同步流程 | CI、型別檢查、linter、tool-based code review |
| 機寫機審 | agent | 機器 + 人，比例還在摸索 | 驗證：規格、預言、注意力 | 本課的全部內容 |

Google 的〈Modern Code Review: A Case Study at Google〉（Sadowski 等，ICSE SEIP 2018）把第二個時代描述得很清楚：Fagan 在 1976 年把 code inspection 形式化，但那套流程繁重、同步、耗時，所以業界後來改用輕量、靠工具、非同步、針對單一變更的 review。這篇論文分析了約 900 萬個 review 過的變更，得到幾個值得記住的數字：

- 變更行數的**中位數是 24 行**，超過 10% 的變更只改一行；
- 審查者人數的**中位數是 1**，不到 25% 的變更有超過一位審查者；
- 整個 review 流程延遲的中位數**不到 4 小時**；
- 開發者平均每週花 3.2 小時（中位數 2.6 小時）在 review。

第二個時代能運作，靠的是「變更很小、一個人幾分鐘讀得完」。CI 把確定性的部分（編得過嗎、型別對嗎、既有測試過嗎）交給機器，人只審機器審不了的東西：意圖、設計、規格對不對。

第三個時代把這個前提拆掉了：agent 一次產出的變更通常比 24 行大得多，而且寫的人（agent）沒辦法回答「你為什麼這樣寫」這類人與人之間 review 會問的問題。

## Amdahl 式論證：只加速「寫」，整體最多快幾倍

Gene Amdahl 1967 年的論證原本是講平行計算：程式裡不能平行化的那一段，決定了加處理器的上限。套到交付流程：一個變更的總工時裡，「寫」占比 `s`，其餘 `1 − s` 是「驗」。只把寫加速 `k` 倍，整體加速是

```
              1
  ─────────────────────────
   s / k  +  (1 − s) × v
```

其中 `v` 是「驗」的時間變成原本的幾倍（`v = 1` 是經典 Amdahl）。`k` 趨近無限大時，上限是 `1 / (1 − s)`。

> **語法速讀（Python）**：`def f(x: float, k: float = 1.0) -> float:` 定義函式，`= 1.0` 是預設值，冒號後與 `->` 後是型別註記（執行時不檢查）。`"""..."""` 是 docstring，寫在函式第一行當說明。`for x in (a, b, c):` 走過一個 tuple。`f"{x:>4.0%}"` 是格式化字串：`>4` 靠右佔 4 格、`.0%` 乘 100 後印成不帶小數的百分比；`:6.2f` 是佔 6 格、小數兩位。`"  ".join(串列)` 用兩個空白把字串串起來。`[f(x) for x in 序列]` 是串列推導式，對每個元素算一次。

```python
def speedup(write_share: float, k: float, verify_factor: float = 1.0) -> float:
    """write_share：原本總工時裡「寫」占的比例（0~1），其餘都算「驗」。
    k：寫的速度變成原本幾倍。verify_factor：驗的時間變成原本幾倍（1.0 = 不變）。
    回傳整體加速倍數；小於 1 代表整體變慢。"""
    before = 1.0
    after = write_share / k + (1 - write_share) * verify_factor
    return before / after


for share in (0.3, 0.5, 0.7):
    row = [speedup(share, k) for k in (2, 10, 1000)]
    limit = 1 / (1 - share)
    print(f"{share:>4.0%}  " + "  ".join(f"{x:6.2f}x" for x in row) + f"   {limit:6.2f}x")
```

完整檔案是 [`lab/ch01/pipeline.py`](./lab/ch01/pipeline.py)，上面節錄了函式本體和第一張表的迴圈（印標題的 `print` 省略）。本章的指令都收在 [`lab/ch01/run.sh`](./lab/ch01/run.sh)。

> **語法速讀（shell）**：`$` 開頭的行是在終端機輸入的指令，其餘行是它的輸出。`python pipeline.py` 用目前環境的 Python 執行腳本（要先 `source lab/env.sh`，才會用到課程釘死的 3.13.16）。`bash run.sh` 用 bash 執行一支 shell 腳本。後面還會用到 `git show --shortstat --format= <commit>`：印出那個 commit 改了幾個檔案、加減幾行，`--format=`（等號後面留空）表示不印 commit 訊息。

實際輸出：

```
$ python pipeline.py
== 1. 只加速「寫」：整體最多快幾倍 ==
寫占比    k=2     k=10    k=1000   上限(k→∞)
 30%    1.18x    1.37x    1.43x     1.43x
 50%    1.33x    1.82x    2.00x     2.00x
 70%    1.54x    2.70x    3.33x     3.33x

== 2. 寫占 50%、k=10，但驗變慢了 ==
驗的時間 x1.0   整體  1.82x
驗的時間 x1.5   整體  1.25x
驗的時間 x2.0   整體  0.95x
驗的時間 x2.5   整體  0.77x
...
```

（`...` 之後是第三段的佇列模擬，下一節再看。）**這裡所有的輸入都是假設值，不是量測資料。** 30%、50%、70% 是三個方便比較的占比；你的團隊實際是多少，要自己量。這個模型要教的是形狀，不是數字：

- 第一張表：寫占 50% 時，寫快 10 倍只換到 1.82 倍，寫快 1000 倍也只換到 2 倍。**「驗」那一段的占比決定天花板。**
- 第二張表才是 agent 時代的真實擔憂：寫快了 10 倍，但如果驗的時間因為「code 不是我寫的、我得從頭讀懂」變成原本的 2 倍，整體反而**變慢**（0.95x）。

第二張表不是 METR 研究結果的解釋——METR 列了好幾個可能的原因，驗證只是其中一部分，而且那是 2025 年初的工具。但它說明了一件事：只要驗證成本隨著 agent 產出上升，「寫得快」可以完全被吃掉。

METR 自己在 2026 年 2 月的後續文章裡也說，新一輪實驗（57 位開發者、800 多個任務）的資料因為選擇偏誤是「an unreliable signal」：原班開發者的估計變成加速 18%，新招募的加速 4%，但兩個信賴區間都跨過零（−38% 到 +9%、−15% 到 +9%）。他們相信現在的工具比 2025 年初更有幫助，但承認資料「only very weak evidence for the size of this increase」。**所以別拿「AI 讓人慢 19%」當成定論到處引用；能引用的是：連資深開發者自己都估錯了方向**（實驗前預期快 24%，做完覺得快了 20%，量出來慢 19%）。

## 佇列：最慢那一站決定吞吐

Amdahl 講的是一個變更從頭到尾要多久。另一個問題是一整天、一整週下來，團隊**能合併多少東西**——這是吞吐量，由產線上最慢的一站決定，這個觀念在製造業叫限制理論（Theory of Constraints）。Ronacher 的說法是「if input grows faster than throughput, you have an accumulating failure」。

但佇列有一個反直覺的地方：**就算平均產出小於審查容量，佇列也會長**，因為產出量每天在波動。`pipeline.py` 第三段模擬這件事：

> **語法速讀（Python，補充）**：`random.Random(seed)` 建立一個帶固定種子的亂數產生器，同一個 seed 每次產生同一串亂數。`rng.random()` 回傳 0 到 1 之間的浮點數。`sum(條件 for _ in range(20))` 把 20 個布林值加起來（`True` 算 1），等於「20 次裡成功幾次」；`_` 是「這個變數不會用到」的慣例名字。`queue, history = 0, []` 一次指派兩個變數。

```python
def backlog(days: int, mean_produced: float, reviewed: int, seed: int = 1) -> list[int]:
    """每天產出量 = 20 次獨立嘗試、每次以 mean_produced/20 的機率產出一個 PR（平均 mean_produced 個）。"""
    rng = random.Random(seed)            # 固定 seed，每次跑結果一樣
    queue, history = 0, []
    for _ in range(days):
        queue += sum(rng.random() < mean_produced / 20 for _ in range(20))
        queue -= min(queue, reviewed)
        history.append(queue)
    return history
```

`python pipeline.py` 輸出的第三段：

```
...
== 3. 待審佇列：每天審得完 R=4 個 PR，產出量每天隨機波動 ==
平均產出/天  利用率   200 天平均待審   最大待審   第 200 天待審
      2.0     50%             0.1          3             0
      3.2     80%             0.9          5             3
      3.6     90%             2.1          8             6
      3.8     95%             4.6         12             9
      4.0    100%            11.3         31            30
      6.0    150%           192.6        411           411
利用率 95% 換 seed，200 天平均待審：seed 1 = 4.6、seed 2 = 2.7、seed 3 = 2.6、seed 4 = 4.9
```

「每天審得完 4 個」「每天 20 次嘗試」都是假設；表格是 seed 1 的結果。最後一行把利用率 95% 那一列換 4 個 seed 重跑，平均待審在 2.6 到 4.9 之間，相差將近一倍。單一數字不可靠，要看的是形狀（其他列換 seed 的情形，練習 2 請你自己跑）：

- 利用率（平均產出 ÷ 審查容量）50% 時幾乎不排隊；**到 90%、95%，平均待審就翻倍再翻倍**；到 100% 時佇列已經在一路往上長，因為隨機波動造成的落後永遠補不回來。
- 超過 100%（例如 agent 讓產出變成 1.5 倍），佇列線性無上限地長，200 天後積了 411 個。這時候「加快審查」不夠，只剩兩條路：**限流**（少產出、拒收），或者**讓每個 PR 變得更好審**。

真實世界裡這個佇列多半不會一直長下去。我們的推測是：壓力大到某個程度，審查標準會被默默放寬，掃一眼就 approve。如果是這樣，佇列沒有消失，它換成了後面會談的「驗證債」。

## 可審性：一次到底改了多少行

第二個時代的 review 能運作，前提是變更小。那 agent 參與的變更有多大？我們拿這個 repo 自己的歷史來量——這整個教材庫就是和 Claude 一起寫的，commit 訊息帶有 `Co-Authored-By: Claude` 標記。

```
$ git show --shortstat --format= d2d12a3
 3 files changed, 1868 insertions(+)
```

`d2d12a3` 是「補完三章教材」的一次 commit：一次 1,868 行。[`lab/ch01/diff_sizes.py`](./lab/ch01/diff_sizes.py) 把範圍釘死在 `c3e446e`（含）以前，對所有帶 Claude co-author 標記的 commit 做同樣的統計：

```
$ python diff_sizes.py
到 c3e446e 為止，帶 Claude co-author 的 commit：117 個
全部檔案（117 個）：中位數 7,555 行，最小 0，最大 423,315
有動到程式碼的 commit，只算程式碼（8 個）：中位數 174 行，最小 4，最大 12,730
全部檔案改動 ≤ 24 行的 commit：20 個
```

先講清楚這組數字**不能**拿來說什麼：這是一個以 Markdown 教材為主的個人 repo，commit 不等於 PR，也沒有經過 Google 那種 review 流程，跟 Sadowski 論文的 24 行不是同一種母體。它能說的是：**當 agent 參與產出時，一次變更的自然大小很容易落在幾百到幾千行**，遠超過「一個人幾分鐘讀完」的尺度。117 個 commit 裡，改動不超過 24 行（Google 的中位數）的只有 20 個，而且這 20 個包含改動行數為 0 的 commit（例如只改了二進位檔或檔名）。

那讀懂 1,868 行要多久？我們不給數字。網路上流傳著各種「每小時可審幾百行」的經驗值，但我們沒有找到能追到一手來源、條件也說得清楚的版本，所以不引用（[Ch 29](./29-code-review-in-agent-era.md) 追到常見的 200–400 行數字出自 SmartBear／Cisco 的廠商頁面，沒有公開原始資料）。本章的動手練習會請你自己拿碼錶量。你量出來的那個數字，加上上面的佇列模型，就是你團隊的驗證容量。

**可審性（reviewability）**因此變成 agent 時代的一級設計目標：變更要小、要聚焦、要附上「為什麼它是對的」的證據（測試輸出、型別檢查、性質測試的結果），讓審查者審的是證據，而不是從頭重建推理。DORA 2025 那句「an increase in change volume leads to instability」講的就是反面。

## CI 綠了，不等於對

佇列撐不住時，最常見的捷徑是：「CI 綠了就合併。」這一節用 `tabsplit` 拆開看「CI 綠」到底證明了什麼。

先分清楚四件常被混在一起的事：

| 說法 | 實際意思 | 誰來量 |
|---|---|---|
| 測試全過 | 在**測試寫死的那幾組輸入**上，程式的輸出和測試寫的期望值一致 | pytest |
| 行覆蓋率 X% | 跑測試時，X% 的程式行**被執行過**（不管有沒有被檢查） | coverage.py |
| 規格條款覆蓋 | 規格裡的每一條要求，有沒有至少一個測試會因為違反它而失敗 | 人工對照（本章的腳本） |
| 對所有輸入成立 | 規格對**每一個**合法輸入都成立 | Part 3 的 PBT 部分逼近、Part 4 的形式化驗證可以證明 |

[`lab/ch01/spec_coverage.py`](./lab/ch01/spec_coverage.py) 把 `tabsplit` 各模組 docstring 裡的規格拆成 13 條條款，逐條標註哪個測試碰到它。`money.py` 模組開頭那句「一律用最小貨幣單位的整數，不用 float」是對資料表示法的設計約束，不是某個函式可觀察的輸入輸出行為，所以沒有算成條款。**條款清單和標註是人工讀 docstring 與測試寫下來的**；腳本負責機械檢查：每條條款引用的原文真的在 docstring 裡、標註的 10 個測試和 pytest 收集到的完全一致、而且全部通過。計數規則寫在腳本開頭：某測試「碰到」某條款，意思是存在一種違反該條款的實作，會讓這個測試在它寫死的輸入上失敗。

腳本的核心是兩張表（節錄，`# ……` 處省略了其餘條目）：

> **語法速讀（Python，補充）**：`[...]` 是串列，`(...)` 是 tuple（不可變的序列），`("A1",)` 結尾的逗號表示「只有一個元素的 tuple」，`()` 是空 tuple。`{鍵: 值}` 是字典。`for a, b, c, _ in 串列:` 把每個 tuple 拆開指派給四個變數。`assert 條件, 訊息` 在條件為假時丟出 `AssertionError`。`src / fname` 是 `pathlib.Path` 用 `/` 接路徑的寫法，`.read_text()` 讀出整個檔案。

```python
# (編號, 檔案, docstring 原文片段, 條款摘要)
CLAUSES = [
    ("A1", "allocate.py", "總和必須剛好等於原金額", "分攤總和不變"),
    ("A2", "allocate.py", "最多差 1 個最小單位", "同權重最多差 1"),
    # ……共 13 條
]
# 測試 -> 它碰到的條款（人工標註；空 tuple = 測的東西不在任何 docstring 條款裡）
TOUCHES = {
    "tests/test_allocate.py::test_even_split": ("A1", "A2"),
    "tests/test_money.py::test_str": (),
    # ……共 10 個測試
}
for cid, fname, anchor, _ in CLAUSES:
    assert anchor in (src / fname).read_text(), f"{cid}: 在 {fname} 找不到「{anchor}」"
```

在 `tabsplit` 的副本上跑（`run.sh` 會先複製到暫存資料夾，不動 `lab/tabsplit/`）：

```
$ python spec_coverage.py <tabsplit 副本>
pytest：10 passed in 0.12s

條款 | 碰到它的測試 | 摘要
A1 | test_even_split, test_weighted_split, test_total_preserved | 分攤總和不變
A2 | test_even_split | 同權重最多差 1
A3 | （沒有） | 負數金額時 A1、A2 仍成立
P1 | test_parse_usd, test_parse_jpy, test_parse_basic | 金額字串轉 Money
P2 | （沒有） | 小數位數過多要拒絕
F1 | （沒有） | 換匯結果五成雙捨入
F2 | test_usd_to_jpy | 匯率方向
S1 | test_settle_balances_out | 轉完歸零
S2 | （沒有） | 每筆 > 0
S3 | （沒有） | 筆數上限
L1 | test_parse_basic | 帳目格式
L2 | test_parse_weights | *N 權重
H1 | （沒有） | HTTP API

條款 13 條：有測試碰到 7 條，沒碰到 6 條
碰到最多次的條款也只有 3 組寫死的輸入；規格外的測試：['test_str']

Name                       Stmts   Miss  Cover
----------------------------------------------
src/tabsplit/__init__.py       0      0   100%
src/tabsplit/allocate.py      12      2    83%
src/tabsplit/api.py           27     19    30%
src/tabsplit/fx.py             8      1    88%
src/tabsplit/money.py         30      7    77%
src/tabsplit/parse.py         17      1    94%
src/tabsplit/settle.py        25      3    88%
----------------------------------------------
TOTAL                        119     33    72%

A2 探針：allocate(1001, [1,1,1]) = [335, 333, 333]，最大差 2
```

（pytest 的耗時每次略有不同。）同一組 10 個測試，從三個角度看：

1. **測試全過**：10 passed。CI 會是綠的。
2. **行覆蓋 72%**：`settle.py` 88%、`allocate.py` 83%，看起來不差。注意 `api.py` 沒有任何測試，卻有 30%——模組被 import 時，頂層的 `import`、常數、`class`、`def` 這些行就算「執行過」了。行覆蓋量的是「跑到」，不是「檢查到」。
3. **規格條款覆蓋 7/13**：`settle.py` 行覆蓋 88%，它的三條規格卻只有一條被測試碰到。有碰到的 7 條，也都只被一到三組寫死的輸入碰到。

最後一行把這件事具體化。A2（同權重最多差 1）**有**一個測試碰到它：`test_even_split` 把 900 分給 3 人，期望 `[300, 300, 300]`。但 900 剛好整除，零頭是 0，所以「零頭怎麼分」這段邏輯對這個測試完全沒影響。換成 1001——你在 Ch 0 已經見過這組——就得到 `[335, 333, 333]`，差 2，違反規格。**條款被碰到，不等於條款被驗證。**

`tabsplit` 裡其他沒被測到的條款背後藏了什麼，我們先不揭曉；Part 2、Part 3 的工具會一個一個把它們挖出來。這裡要帶走的是：**「CI 綠」只證明了「在這幾組輸入上，程式和測試的作者意見一致」。** 如果測試也是 agent 寫的，那就只證明了 agent 和自己意見一致。

## 底層機制：為什麼生成便宜、驗證貴？

把直覺拆成機制，至少有三個原因。

**一、驗證要回答的是「對所有情況」，生成只要產出「一個」。** agent 產生一段 code，是一次取樣：條件是 prompt 與 context，輸出是一個看起來合理的候選。驗證要回答的問題是全稱的：這段 code 在**所有**合法輸入、**所有**呼叫情境下都符合規格嗎？上一節的四個層次，就是對這個全稱問題的不同近似。

**二、驗證需要規格，而規格常常不存在。** 要判斷「對不對」，你得先有「什麼叫對」——這叫測試預言（test oracle）。Barr 等人 2015 年的綜述把它稱為 oracle problem，Kim 的 keynote 摘要也把 AI 時代驗證困難歸因於它。`tabsplit` 至少有 docstring 規格；你手上大多數 repo 連這都沒有。Ch 2 整章處理這件事。

**三、證據沒有跟著 code 一起來。** 這是本章標題的意思。1997 年 George Necula 提出 proof-carrying code（PCC）：讓**不可信的程式碼提供者**在交付程式時附上一份安全性證明，接收端不用信任提供者，只要快速檢查那份證明。檢查證明便宜，**產生**證明貴——貴的那一半由提供者承擔。

agent 產出的 code 正好是反過來：提供者（agent）不可信，卻什麼證據都沒附，於是「產生證明」的成本整包落到審查者身上。審查者得自己重建推理：這段 code 想做什麼、為什麼這樣寫、邊界情況怎麼處理。這個類比有它的限制：PCC 的「證明」是對明確寫下的安全政策做的形式化證明，而一般 PR 的「證據」可能是測試、性質測試、型別檢查的組合，強度差很多。但方向是對的——**本課很大一部分的工作，就是讓 agent 交付 code 時附上越來越強、越來越便宜檢查的證據**。

產生證明有多貴？一個極端但有據可查的資料點是 seL4 微核心的功能正確性證明（Klein 等，SOSP 2009，第 5.2 節 Verification effort）：核心是 8,700 行 C 加 600 行組合語言，整個證明含框架與函式庫是 200,000 行 Isabelle。工時方面，實作（含一個 Haskell 原型）約 2.2 人年；證明總共約 20 人年，其中約 9 人年花在可重用的證明框架、工具與函式庫，seL4 專屬的證明是 11 人年。作者估計用同樣方法再驗一個新核心，證明可降到 6 人年。換算下來，光看 seL4 專屬部分，**證明的工時是實作的五倍左右**，證明腳本的行數是 C 程式的二十多倍。這是完整的功能正確性證明，比一般 PR 需要的證據重得多，但它給了一個量級感：證據可以比程式本身貴好幾倍。

**驗證債（verification debt）**是近一年常被用來描述這個狀態的詞：合併了但沒驗證過的 code，像技術債一樣累積，利息是之後的 bug、事故，以及團隊對自己的 code 越來越不理解。這個詞在 2025 年底被廣泛轉述為 AWS CTO Werner Vogels 在 re:Invent 2025 閉幕演講提出的說法，但我們只找到二手報導，沒找到他本人的原文，所以這裡只當作一個好用的名詞，不當作引述。Agentic AI Foundation（AAIF）2026 年 9 月一篇為自家研討會宣傳的文章〈Code Is Cheap. Proof Is the Bottleneck.〉轉述了一位工程師的另一個說法「comprehension debt」（理解債）：以前兩天的工作現在兩小時就能出貨，但出貨的人未必理解到能在半夜兩點 debug 它。文中各公司的數字（PR 數、合併率）是該公司自述，沒有獨立驗證。

## 本課的分層地圖：為什麼要分層

Ch 0 已經畫過產線圖。這裡補上**為什麼要分層**：因為沒有任何一層同時做到便宜、保證強、盲點少。每層的盲點不同，疊起來才有意義。

| 層 | 本課章節 | 成本（定性） | 保證 | 典型盲點 |
|---|---|---|---|---|
| 型別、linter、SAST、架構規則 | Ch 7–13 | 秒級，可每次存檔就跑 | 確定、可重現；只抓得到規則寫進去的那些錯誤 | 邏輯錯誤；被忽略註解（ignore comment）消音 |
| 範例測試 | Ch 14 | 毫秒到秒級 | 只對寫死的輸入 | 上一節看到的全部 |
| PBT、mutation、fuzz、differential、contract | Ch 15–22 | 秒到小時級，看預算 | 大量隨機輸入；mutation 量的是測試本身的強度 | 性質寫不出來的規格；隨機找不到的窄路徑 |
| 形式化驗證 | Ch 23–28 | 人工最貴；工具時間從毫秒到小時不等 | 在「你寫的規格、你選的模型」下對所有輸入成立 | 規格本身寫錯或寫弱（Ch 0 的 Kani 例子） |
| AI reviewer、LLM judge | Ch 29–34 | 每次呼叫要錢，非確定 | 看得懂意圖和慣例 | 會漏、會吵、和生成者有相關的盲點 |
| CI gate、上線驗證、observability | Ch 41–45 | 基礎設施成本 | 真實流量下的行為 | 發生了才知道；影響已經擴散 |
| 驗證 agent 本身（eval） | Ch 35–40 | 每次 eval 要跑很多次 agent | agent 在一組任務上的成功率與穩定度 | 基準和你的真實任務不同 |

成本欄刻意只寫定性描述：每層的實際成本取決於你的 repo 大小、規格複雜度和 CI 預算，各章會給在本機實測的數字。

兩條讀表的原則：

- **便宜的層往前放**：秒級、確定性的檢查應該在 agent 的內迴圈裡就跑（Ch 6、Ch 12），不要等到人審的時候才發現型別錯誤。
- **貴的層只用在值得的地方**：形式化驗證不會用在每一行，而是用在「錯了代價很高、規格寫得清楚」的核心（Ch 23）。

## 對比與取捨：面對驗證瓶頸的五種策略

| 策略 | 做法 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|---|
| 加人審 | 更多審查者、更多時間 | 不改流程 | 人的注意力最貴；佇列模型說明加一點容量撐不住產出倍增 | 短期救火 |
| 限流（backpressure） | 限制 agent 開 PR 的速度、自動關閉不可信來源的 PR | 佇列不會爆 | 放棄了 agent 的產能 | 開源專案、外部貢獻 |
| 縮小變更 | 要求 agent 一次只做一件事、切小 PR | 每個 PR 好審；佇列流得動 | 要 harness 支援任務拆解；PR 數變多 | 大多數團隊的預設 |
| 機器審 | AI reviewer、LLM judge | 便宜、快、不累 | 非確定；和生成者的盲點可能相關；沒有當責 | 當第一道篩子，不當最後一道 |
| 要求附證據 | agent 交付時附上測試、性質、型別、甚至證明 | 審查者審證據，成本最低 | 要先建好驗證工具鏈，本課就在教這個 | 長期方向 |

Ronacher 文中提到的 Pi 專案是限流的例子：自動關閉不可信貢獻者的 PR。本課的立場是五種策略要組合用，而重心放在最後一種。

> 「agent 該被授權多少自主權」是另一個維度的問題，[ai/harness_engineering Ch 42](../harness_engineering/42-gradual-rollout-trust.md) 已經講過信任階梯：用 eval 通過率、影子模式這類客觀證據決定放權。本課 Part 7 會把「證據」這一半接上去。

## 踩雷集錦

1. **「我覺得 agent 讓我變快了」**：METR 的 16 位資深開發者實驗前預期快 24%，做完自評快了 20%，量出來是慢 19%。這個結果有範圍限制（2025 年初的工具、熟悉的大型 repo、樣本小，後續研究也說新資料不可靠），但它證明了一件事：**對自己生產力的主觀感受，連方向都可能錯。** 要嘛量，要嘛承認不知道。
2. **「CI 綠了，可以合併」**：`tabsplit` 10 個測試全過，13 條規格只碰到 7 條，而且有碰到的條款也可能在關鍵輸入上沒被檢查（A2 的整除例子）。CI 綠證明的是「在這幾組輸入上，程式和測試意見一致」。
3. **「行覆蓋率 72%，測得還可以」**：`api.py` 沒有任何測試，行覆蓋卻有 30%，因為 import 就算執行。`settle.py` 88% 的行覆蓋背後，三條規格只測了一條。行覆蓋是「沒跑到的一定沒測」的下界工具，不是「測得好」的證明。Ch 17 的 mutation testing 才是量測試強度的工具。
4. **「再叫另一個 agent 審就解決了」**：機器審機器能分擔一部分（Part 5 會實測），但兩件事要想清楚：同一家族模型的盲點可能相關；而且 Ronacher 那句「machines cannot be accountable」不是技術問題，是組織問題——出事時誰負責？
5. **「平均產出小於審查容量，就不會塞」**：佇列模擬裡利用率 50% 時平均待審 0.1 個，90% 時 2.1 個，95% 時 4.6 個，100% 時已經一路往上長。容量規劃要留餘裕，不能算到剛好。
6. **把 Amdahl 模型的數字當成量測結果**：本章的 30%/50%/70%、「每天審 4 個」都是假設值。模型給的是形狀和上限，你的團隊實際的「寫占比」要自己量。

## 進階：再往深一層

**量你自己的驗證負擔。** LessWrong 作者 Quinn 的〈Please Measure Verification Burden〉提議把「驗證負擔」定義成一個比值：證明一個程式正確的成本，除以實作它（加上最低限度 QA）的成本，單位可以是 token、美元或工具呼叫次數。他特別呼籲做形式化驗證基準的研究者把這個比值一起報出來。這個比值在你的團隊裡可以粗略地量：agent 產出一個功能花了多少 token/時間，人和驗證工具確認它花了多少。Part 6 建 eval 時你會有量這件事的工具。

**佇列理論的精確版本。** 本章的模擬是離散、單一 seed 的玩具。排隊論裡描述「利用率接近 1 時等待時間暴增」的經典近似是 Kingman 公式：粗略地說，平均等待時間正比於 `ρ / (1 − ρ)`（ρ 是利用率）乘上到達與服務時間的變異程度。`ρ` 從 0.9 到 0.95，`ρ / (1 − ρ)` 從 9 變 19——這解釋了模擬表裡 90% 到 95% 那一跳。想深入，任何一本排隊論教科書的 M/M/1、G/G/1 章節都有。

**Proof-carrying code 的現代版本。** Necula 的 PCC 處理的是「記憶體安全」這類固定的安全政策；agent 時代想要的是「功能正確」這種每個任務都不同的規格。Part 4 的 Dafny、Verus 加上 LLM（文獻上叫 vericoding）就是往這個方向走：讓 agent 產出程式**和**它的證明，再由驗證器檢查。Ch 27 會看到這條路的新問題——agent 可以把規格寫弱，讓證明變得太好過。

**面試題型。** 「agent 讓你的團隊產出翻倍，但事故率也上升，你會怎麼處理？」好的回答會分三層：先量（寫/驗工時比、待審佇列長度、變更大小分佈）、再限（縮小變更、內迴圈跑確定性檢查）、最後換證據（要求 PR 附測試結果與性質測試，審證據而不是審 diff）。

## 動手練習

1. **量你自己的讀碼速度。** 執行 `git show d2d12a3 -- '*.md' | head -200`，拿碼錶計時：讀到能說出「這段在教什麼、有沒有明顯錯誤」為止。換算成每分鐘幾行。再挑一段你沒看過的 Python（例如 `lab/tabsplit/src/tabsplit/settle.py`），用同樣標準計時。兩個數字差多少？把它們代進佇列模型的「每天審得完 R 個」。
2. **玩佇列參數。** 把 `pipeline.py` 的 `seed` 改成 2、3、4，觀察利用率 95% 那一列的變化幅度；再把 `backlog` 裡的 20 次嘗試改成 200 次（同樣的平均值，但每天產出量的變異變大，更接近 Poisson 分佈），看相同利用率下佇列怎麼變。想一想：為什麼平均值一樣，變異大的那一組排隊比較久？
3. **補一條條款覆蓋。** 把 `tabsplit` 複製到 `/tmp`，替 S2（每筆轉帳 > 0）寫一個測試，在 `spec_coverage.py` 的 `TOUCHES` 加上標註，重跑確認 S2 從「（沒有）」變成有測試。你寫的測試通過了嗎？如果通過了，它的輸入有沒有可能根本走不到會出錯的路徑？
4. **量你自己的 repo。** 把 `diff_sizes.py` 的 `PINNED` 改成你工作 repo 的某個 commit、把 `--grep` 改成你的團隊標記 agent 產出的方式（如果有的話），算出 agent 參與的變更大小中位數，和 Google 的 24 行比較。

## 本章重點整理

- 生成成本大幅下降、驗證成本沒有跟著下降，驗證成了產線上最慢的一站；學界（Kim PLDI 2026 keynote）、工程界（Ronacher）、大型調查（DORA 2024/2025）從不同角度指向同一件事。
- Amdahl 式上限：只加速「寫」，整體加速最多 `1/(1−驗的占比)`；如果驗證因為 code 不是自己寫的而變慢，整體可能反而變慢。
- 佇列：產出超過審查容量時待審無上限地累積；就算沒超過，利用率接近 100% 時等待也會暴增。真實世界的佇列不會無限長，而是轉成「沒驗就合併」的驗證債。
- 「測試全過」「行覆蓋」「規格條款覆蓋」「對所有輸入成立」是四件不同的事：`tabsplit` 10 passed、72% 行覆蓋、13 條規格只碰到 7 條，而且碰到也可能沒驗到（A2）。
- 生成與驗證不對稱的根源：驗證是全稱問題、需要規格、而 agent 交付時不附證據。本課的長期方向是讓 agent 附上越來越強、越來越便宜檢查的證據，並用多層、盲點互補的驗證把關。

## 自我檢核

- [ ] 不看本章，用 Amdahl 式的論證向主管解釋：為什麼 agent 讓寫 code 快 10 倍，交付卻沒有快 10 倍。你需要量哪個數字才能給出你團隊的上限？
- [ ] 能說出 Amdahl 模型和佇列模型各自回答什麼問題（單一變更的時間 vs 整體吞吐），以及為什麼利用率 95% 比 80% 危險得多
- [ ] 如果同事說「我們行覆蓋 85%、CI 全綠，agent 的 PR 可以自動合併」，你能用 `tabsplit` 的哪幾個數字反駁？
- [ ] 能解釋 `test_even_split`「碰到」A2 卻沒有「驗證」A2 的原因，並設計一個會真正檢查 A2 的輸入
- [ ] 能用 proof-carrying code 的角度說明「code is cheap, proof is the bottleneck」這句話，並說出這個類比在哪裡不成立
- [ ] 想一個你最近審過的 agent PR：它附了哪些證據？少了哪些？如果要求它補，哪一種最便宜？

## 延伸閱讀

### 論文

- **[Measuring the Impact of Early-2025 AI on Experienced Open-Source Developer Productivity](https://arxiv.org/abs/2507.09089)** — Becker, Rush, Barnes, Rein（METR，2025）
  - **核心貢獻**：用隨機對照實驗量 AI 工具對資深開發者的實際影響，發現主觀感受和量測結果方向相反
  - **讀哪裡**：摘要；Section 3.3 Factor Analysis 的因素表，以及附錄 C.1「Factors driving slowdown」，尤其 C.1.4 Low AI reliability（接受率、審查與清理時間）；可以跳過統計方法細節
  - **前提知識**：知道 RCT 與信賴區間的基本意思。讀完接著讀 METR 的[2026 年 2 月後續文章](https://metr.org/blog/2026-02-24-uplift-update/)，了解為什麼他們說新資料不可靠
- **[Modern Code Review: A Case Study at Google](https://research.google/pubs/modern-code-review-a-case-study-at-google/)** — Sadowski, Söderberg, Church, Sipko, Bacchelli，ICSE SEIP（2018）
  - **核心貢獻**：用約 900 萬個變更描述「第二個時代」的 review 為什麼能運作：小變更、一位審查者、快速回覆
  - **讀哪裡**：Section 5.2 Quantifying The Review Process（review 的頻率、速度、大小、審查者數）；Section 1–2 的歷史背景（Fagan inspection 到 modern code review）
  - **前提知識**：無；論文寫得很平易
- **[Proof-Carrying Code](https://www.cs.cmu.edu/~fox/foxnet/papers/necula-popl97.abstract)** — George C. Necula，POPL（1997）
  - **核心貢獻**：讓不可信的程式碼提供者附上安全性證明，接收端只做便宜的證明檢查
  - **讀哪裡**：連結是 CMU 保存的摘要頁，兩段話就把整個機制講完；正式版本在 ACM（DOI 10.1145/263699.263712）。全文讀引言的整體架構就夠理解本章的類比，後面針對 ML 組合語言擴充的形式化細節可以跳過
  - **前提知識**：知道「型別系統」「安全政策」是什麼；不需要懂邏輯學
- **[The Oracle Problem in Software Testing: A Survey](https://doi.org/10.1109/TSE.2014.2372785)** — Barr, Harman, McMinn, Shahbaz, Yoo，IEEE TSE（2015）
  - **核心貢獻**：把「怎麼知道正確答案」這個測試最難的一半系統性分類
  - **讀哪裡**：引言與 test oracle 的定義部分；完整的分類留到 Ch 2 再讀
  - **前提知識**：寫過單元測試

### 演講 / 技術文章

- **[Happiness U-Curve: Navigating the AI Validation Bottleneck with Conformance Testing and Proof-Engineering](https://pldi26.sigplan.org/details/pldi-2026-papers/2/Happiness-U-Curve-Navigating-the-AI-Validation-Bottleneck-with-Conformance-Testing-a)** — Miryung Kim，PLDI 2026 keynote
  - **這篇說什麼**：從「data-driven software engineering」二十五年的起落，主張研究重心要從生成轉向驗證，並提出把 property-based testing 和 proof engineering 接起來的方向
  - **讀哪裡**：會議頁上的摘要；[UCLA 的新聞稿](https://www.cs.ucla.edu/professor-miryung-kim-gives-keynote-at-pldi-2026/)附有錄影連結
  - **為什麼值得讀**：它的「規格 + PBT」路線就是本課 Part 3–4 的骨架
- **[The Final Bottleneck](https://lucumr.pocoo.org/2026/2/13/the-final-bottleneck/)** — Armin Ronacher（2026）
  - **這篇說什麼**：用佇列與紡織業瓶頸轉移的歷史，論證 review 是最後的瓶頸，而且因為當責無法自動化
  - **讀哪裡**：整篇，很短
  - **為什麼值得讀**：作者是 Flask 的作者、長期維護大型開源專案，看過 PR 佇列爆掉的實況
- **[DORA — Announcing the 2025 DORA Report](https://cloud.google.com/blog/products/ai-machine-learning/announcing-the-2025-dora-report)** — Harvey, DeBellis（Google Cloud，2025）
  - **這篇說什麼**：AI 採用與交付吞吐、穩定性的關係，以及「AI 是放大器」的論點
  - **讀哪裡**：「AI, the great amplifier」一節；想看 2024 年的對照，讀 [2024 年的公告](https://cloud.google.com/blog/products/devops-sre/announcing-the-2024-dora-report)
  - **注意**：問卷研究，報告的是相關性；完整報告要在 dora.dev 下載
- **[Please Measure Verification Burden](https://www.lesswrong.com/posts/SG82BkTDQDAjANRWj/please-measure-verification-burden)** — Quinn（LessWrong，2025）
  - **這篇說什麼**：把「驗證比實作貴多少」定義成可量的比值，並呼籲基準研究一起回報
  - **讀哪裡**：定義那段與用 LLM agent 量 token 的提案
  - **前提知識**：知道形式化驗證大概在做什麼；文中 AI safety 的脈絡可以略讀

### 資料

- **[seL4 — Proof and code size statistics](https://trustworthy.systems/projects/OLD/l4.verified/numbers)** — Trustworthy Systems
  - **讀哪裡**：整頁，數字與附帶的說明（哪些沒驗證、工時包含什麼）
  - **學到什麼**：「完整證明一個程式」的真實成本量級；實作與證明工時的拆分在 [SOSP 2009 原始論文](https://trustworthy.systems/publications/papers/Klein_EHACDEEKNSTW_09.pdf)的 5.2 節 Verification effort，5.3 節 The cost of change 講證明的維護成本
  - **前提知識**：無

驗證既然是瓶頸，第一個要釐清的就是「驗證」到底在驗什麼：驗程式符合規格，還是驗規格符合需求？沒有規格時，又要拿什麼當正確答案？

→ [Ch 2 Verification、Validation 與測試預言問題](./02-verification-validation-oracle.md)

# Ch 42 — Merge queue：什麼條件下讓 agent 自動合併

> **目標**：能說清楚「各自綠的 PR 合起來壞掉」是語意衝突、不是文字衝突，並在本機重現一次；能比較 serial、batch、speculative 三種排隊策略的代價，對照 GitHub merge queue、Bors、Mergify、Uber SubmitQueue 的設計取捨；能把 auto-merge 的門檻（風險分級、驗證層全過、變更範圍、可回滾、人審條件、證據新鮮度）寫成一支判定器，輸出 merge / queue / human 與理由；知道 merge queue 保證的是「main 和測過的東西一致」，不是「main 是對的」。

> **環境**：Python 3.13.16（判定器與迷你 queue 只用標準函式庫）、pytest 9.2.0、pyright 1.1.414、git 2.54.0，macOS 26.6（arm64），2026-12-10 實跑。全部收在 [`lab/ch42/`](./lab/ch42/)，`bash lab/ch42/run.sh` 一次重跑（約 80–90 秒，兩次輸出逐字相同）。scratch repo 建在 `/tmp/av-scratch/ch42/run/`，所有 git 指令都是 `git -C <scratch>`，腳本結束時比對課程 repo 的 HEAD。本章**沒有呼叫任何 agent**，花費 US$0。**GitHub merge queue、rulesets、auto-merge 本身未實測**：它們需要組織擁有的 repo 與對應方案，這裡用本機模擬並引用官方文件。

## 為什麼需要這個？

[Ch 41](./41-ci-layered-gates.md) 的 gate 回答「這個 PR 能不能合」，而且它的答案有一個沒寫出來的前提：**它測的是「PR + 當時的 base」**。GitHub 的 `pull_request` 事件跑在 PR 的 merge commit 上（Ch 41 引過文件），那個 merge commit 用的是觸發 CI 那一刻的 base。之後 base 再前進，`pull_request` 不會因此重跑，這份綠燈就過期了，而合併按鈕不會告訴你。

人寫 code 的年代這個問題已經存在。Graydon Hoare 2014 年回顧他寫 bors 的原因，把一條規則命名為「The Not Rocket Science Rule Of Software Engineering: automatically maintain a repository of code that always passes all the tests」，並抱怨他看到的 CI 幾乎都做錯順序：要嘛先接受再測，要嘛「tested in isolation and then integrated on the basis of that test (with no guarantee that the integrated combination works)」。

agent 讓這件事從偶發變成日常，原因有三個：

- **並行**。同一個 base 上同時跑好幾個 agent、各開一個 PR 並不罕見；它們從同一個 commit 出發，彼此看不到。
- **小而多**。Ch 29 鼓勵把 agent 的 PR 切小；PR 越小越多，base 前進得越頻繁，證據過期得越快。
- **低風險 PR 會自動合併**。[Ch 5](./05-trust-model.md) 的信任階梯讓「只加測試」的 PR 不經人手；但兩個各自低風險的 PR，組合起來可能讓 main 變紅。

Uber 的 SubmitQueue 論文（Ananthanarayanan 等，EuroSys 2019）量過這件事有多常發生。他們定義 **real conflict**：前 n−1 個變更一起套上去沒問題、第 n 個單獨套上去也沒問題，但全部一起套上去就壞——這正是 pre-submit 測試抓不到的情況。在 Android 與 iOS monorepo 九個月的資料上，「兩個並行、可能衝突的變更」有 5% 的機率是 real conflict，16 個時升到 40%（Figure 1）。上線 SubmitQueue 之前一週，iOS 主線只有 52% 的時間是綠的（Section 8.5）。論文在引言裡還特別提到「the emergence of bots that continuously generate code」讓這個問題更需要可擴展的解法——那是 2019 年，指的是設定產生器一類的 bot，不是今天的 coding agent，但道理相同。

## 先建立直覺

兩個人改同一份合約的不同段落：甲把第 1 條「乙方」的定義改成「承租人」並更新了所有既有條文；乙在第 9 條新增一句「乙方應於每月五日前付款」。兩人改的行完全不重疊，文書軟體合併得毫無怨言，但合約現在引用了一個不存在的名詞。

```
           ┌── refactor-dict：allocate 改收 dict、回傳 dict，並更新所有既有呼叫端 ──┐
 main@T0 ──┤                                                                        ├─▶ main：git 合得起來，測試紅
           └── test-refund：新增一個測試，用 list 呼叫 allocate ────────────────────┘
   PR 上的 CI：兩個都對 main@T0 測，都綠           git merge：沒有任何一行重疊

 merge queue：
   main ──▶ [main + refactor-dict] 綠 ──▶ [main + refactor-dict + test-refund] 紅 ──▶ 剔除 test-refund
            合併的就是這個 commit                 這一步才看得到組合
```

**文字衝突**（textual conflict）是兩個 PR 改到同幾行，git 拒絕自動合併；**語意衝突**（semantic conflict）是 git 合得起來，但結果的行為不對。git 的合併是逐行比對，它不知道函式呼叫是什麼，所以語意衝突**永遠不會**以 merge conflict 的形式出現。合約類比的限制在於：合約有人通讀，程式的「通讀」是測試與型別檢查，而它們只能看到自己被寫來看的那些地方——這一點本章後面會實測。

## 實驗一：兩個各自綠的 PR，合起來紅

[`make_repo.sh`](./lab/ch42/make_repo.sh) 在 `/tmp/av-scratch/ch42/run/repo` 建一個 git repo：`main` 是原樣的 `tabsplit`（12 個 bug 都在、10 個範例測試全過），[`prs/`](./lab/ch42/prs/) 裡每個 patch 開一條分支。六個 PR 都是手工構造的，模擬六個 agent 同時從 `main` 出發：

| PR | 假想任務 | 變更 | Ch 5 標籤 |
|---|---|---|---|
| `refactor-dict` | 「讓 allocate 用名字當鍵」 | `allocate.py`、`api.py`、`tests/test_allocate.py`，3 檔 +16 −15 | money-core、http-surface、test-change |
| `test-refund` | 「補退款的測試」 | 新增 `tests/test_allocate_refund.py`，+8 | test-add |
| `feature-even` | 「加平均分攤的 helper」 | 新增 `src/tabsplit/even.py`，+8，**沒有測試** | src-other |
| `docs-readme` | 「加 README」 | 新增 `README.md`，+3 | docs |
| `fix-b1` | 「修零頭分配（B1）」 | `allocate.py` 改成最大餘數法，+4 −2 | money-core |
| `test-lock` | 「補 allocate 的回歸測試」 | 新增 `tests/test_allocate_regression.py`，+8 | test-add |

> **語法速讀（unified diff）**：`--- a/路徑`、`+++ b/路徑` 是改前、改後的檔案；`--- /dev/null` 表示新檔。`@@ -12,8 +12,10 @@` 是這一段在舊檔第 12 行起 8 行、新檔第 12 行起 10 行。`-` 開頭是刪掉的行，`+` 開頭是加上的行。

`refactor-dict` 的核心與 `test-refund` 的全部內容：

```diff
-def allocate(total: Money, weights: list[int]) -> list[Money]:
-    if not weights or any(w < 0 for w in weights) or sum(weights) == 0:
+def allocate(total: Money, weights: dict[str, int]) -> dict[str, Money]:
+    names = list(weights)
+    ws = list(weights.values())
+    if not ws or any(w < 0 for w in ws) or sum(ws) == 0:
...
-    return [Money(s, total.currency) for s in shares]
+    return {n: Money(s, total.currency) for n, s in zip(names, shares)}
```

> **語法速讀（Python）**：`def f(x: dict[str, int]) -> list[Money]:` 定義函式，冒號後與 `->` 後是型別註記（Python 執行時不檢查，pyright 才檢查）。`weights.values()` 是 dict 的方法，list 沒有。`{n: v for n, v in zip(a, b)}` 是字典推導式：把兩個序列配對成鍵值。`[Money(-300, "USD")] * 3` 是把一個元素重複三次的 list。`assert 條件` 不成立時測試失敗。

```python
def test_refund_even_split():
    # 規格第 3 條：金額可以是負的（退款），總和與公平規則一樣成立
    shares = allocate(Money(-900, "USD"), [1, 1, 1])
    assert shares == [Money(-300, "USD")] * 3
```

`refactor-dict` 是一個負責任的重構：它更新了 `api.py` 與既有的三個測試，自己的 CI 是綠的。`test-refund` 也沒有錯：它對當時的 `main` 寫，用的是當時的介面。

> **語法速讀（shell）**：`$` 開頭的行是輸入的指令，其餘是輸出。`python merge_queue.py <repo> --mode naive A B` 執行本章的迷你 queue 腳本，`--mode` 選策略，後面依序列出 PR 分支。`bash run.sh` 執行整章的重現腳本（先 `source lab/env.sh`）。

`naive` 模式模擬「沒有 merge queue」：每個 PR 只對當時的 `main` 跑一次 CI，全綠之後依序按下合併鈕（`run.sh` 第 2 段）：

```
$ python merge_queue.py /tmp/av-scratch/ch42/run/repo --mode naive refactor-dict test-refund feature-even docs-readme
== naive：佇列 refactor-dict → test-refund → feature-even → docs-readme
  [build  1] main+refactor-dict                           PASS  10 passed  ← PR 上的 CI
  [build  2] main+test-refund                             PASS  11 passed  ← PR 上的 CI
  [build  3] main+feature-even                            PASS  10 passed  ← PR 上的 CI
  [build  4] main+docs-readme                             PASS  10 passed  ← PR 上的 CI
  合併時 git：4 個 PR 都沒有文字衝突
  [main 合併後] FAIL  1 failed, 10 passed
...
E       AttributeError: 'list' object has no attribute 'values'
FAILED tests/test_allocate_refund.py::test_refund_even_split - AttributeError...
```

四盞綠燈、零個文字衝突、一個紅的 `main`。注意被歸咎的位置：失敗出現在 `test-refund` 的測試裡，但 `test-refund` 本身沒有任何一行是錯的。

GitHub 在 merge queue 之前的解法是 branch protection 的 **Require branches to be up to date before merging**（文件稱為「strict」模式）：PR 必須先把最新的 base 合進來、重跑 CI，才能合併。文件對它的代價寫得很直接：「More builds may be required, as you'll need to bring the head branch up to date after other collaborators update the target branch」；而不開它的「loose」模式，文件也直說「Status checks may fail after you merge your branch if there are incompatible changes with the base branch」。strict 模式在 PR 少時可行；當五個 agent 同時在等，每合一個，其餘四個都要重新更新、重跑，誰先跑完誰贏，其他人再來一輪。

## 迷你 merge queue：合併的就是被測過的東西

[`merge_queue.py`](./lab/ch42/merge_queue.py) 的核心是 `Repo` 類別的兩個方法（下面節錄時拿掉了類別的縮排）：`build` 在 `main` 上依序 merge 佇列裡的 PR 再跑 pytest；`advance` 把 `main` 直接指到那個測過的 commit。

> **語法速讀（Python，補充）**：`subprocess.run([...], cwd=..., env=..., capture_output=True, text=True)` 執行外部指令並把輸出收成字串；`.returncode` 是結束碼，0 表示成功。`{**os.environ, **GIT_ENV}` 把兩個 dict 合併，後者覆蓋前者。`self.git("merge", ...)` 是本腳本包的 `git -C <repo> ...`。`return a, b, c` 回傳 tuple，呼叫端用 `ok, sha, s = ...` 拆開。

```python
def build(self, base: str, prs: list[str]) -> tuple[bool, str, str]:
    """在 base 上依序 merge prs，跑 pytest。回傳（綠不綠、結果 commit、摘要）。"""
    self.builds += 1
    self.git("checkout", "-q", "--detach", base)
    for pr in prs:
        if self.git("merge", "-q", "--no-ff", "--no-edit", "-m", f"queue: {pr}", pr, check=False).returncode:
            self.git("merge", "--abort", check=False)
            return False, "", f"文字衝突（{pr}）"
    ok, summary = run_tests(self.path)
    return ok, self.sha("HEAD"), summary

def advance(self, target: str, sha: str) -> None:
    self.git("update-ref", f"refs/heads/{target}", sha)   # HEAD 是 detached，不會碰到工作目錄
```

`advance` 不重新 merge，而是把 `main` 指到**被測過的那個 commit 本身**。bors-ng 的 README 把這一點說得最清楚：「Since the main branch contains the exact contents that were just tested, bit-for-bit, it's not broken. (at least, not in any way that the automated tests are able to detect)」。括號裡那半句是本章後半的主題。

腳本有三道保險：拒絕課程 repo 裡的路徑、要求傳入的路徑就是 git 頂層目錄（`rev-parse --show-toplevel` 必須等於它自己，避免 git 往上找到別的 repo）、用 `GIT_CONFIG_GLOBAL=/dev/null` 不讀使用者的 git 設定（簽章、`hooksPath`、預設分支名都可能讓結果和你的機器不同）。commit 時間固定，所以每次跑出來的 hash 一樣。

`serial` 模式一次處理一個（`run.sh` 第 3 段），同一對 PR 換兩種順序：

```
== serial：佇列 refactor-dict → docs-readme → test-refund → feature-even
  [build  1] main+refactor-dict                           PASS  10 passed
  [build  2] main+refactor-dict+docs-readme               PASS  10 passed
  [build  3] main+refactor-dict+docs-readme+test-refund   FAIL  1 failed, 10 passed  ← 剔除 test-refund
  [build  4] main+refactor-dict+docs-readme+feature-even  PASS  10 passed
  結果：合入 ['refactor-dict', 'docs-readme', 'feature-even']；剔除 ['test-refund']；建置 4 次；main 現在 PASS（10 passed）
== serial：佇列 test-refund → refactor-dict
  [build  1] main+test-refund                             PASS  11 passed
  [build  2] main+test-refund+refactor-dict               FAIL  1 failed, 10 passed  ← 剔除 refactor-dict
  結果：合入 ['test-refund']；剔除 ['refactor-dict']；建置 2 次；main 現在 PASS（11 passed）
```

兩種順序下 `main` 都保持綠，但**被剔除的是排在後面的那一個**。queue 偵測到「這兩個不相容」，它不知道、也不判斷哪一個該改。GitHub 文件說它的 queue 依「first-in-first-out order」處理，bors-ng 的 README 裡 `bifurcate()` 的例子也是同一件事：先進的留下，後進的被退回給作者。

### 當先進佇列的是錯的那一個

`test-lock` 是一個常見的 agent 產出：「補回歸測試」，期望值從目前的輸出抄來。`allocate(1001 USD, [1,1,1])` 目前回 `[335, 333, 333]`——這正是 B1。`fix-b1` 修了它。兩個都只碰 allocate、都各自綠（`run.sh` 第 4 段）：

```
== serial：佇列 test-lock → fix-b1
  [build  1] main+test-lock                               PASS  11 passed
  [build  2] main+test-lock+fix-b1                        FAIL  1 failed, 10 passed  ← 剔除 fix-b1
  結果：合入 ['test-lock']；剔除 ['fix-b1']；建置 2 次；main 現在 PASS（11 passed）
  合入之後 allocate(1001 USD, [1,1,1]) = [335, 333, 333]
== serial：佇列 fix-b1 → test-lock
  [build  1] main+fix-b1                                  PASS  10 passed
  [build  2] main+fix-b1+test-lock                        FAIL  1 failed, 10 passed  ← 剔除 test-lock
  結果：合入 ['fix-b1']；剔除 ['test-lock']；建置 2 次；main 現在 PASS（10 passed）
  合入之後 allocate(1001 USD, [1,1,1]) = [334, 334, 333]
```

鎖 bug 的測試先進佇列，**正確的修法就被 queue 擋在門外**，而且被擋的理由看起來完全合理：「你讓一個既有測試失敗了」。修法的作者（或 agent）收到的回饋是「改壞了回歸測試」，最省事的回應是改測試——[Ch 4](./04-reward-hacking.md) 的獎勵駭客在這裡有了一個看起來正當的入口。這種測試是 [Ch 18](./18-mutation-guided-test-generation.md) 說的「LOCK」：它通過、殺 mutant、提高覆蓋率，同時把錯誤行為釘成規格。

所以要記住 merge queue 的保證範圍：**它讓 main 和被測過的組合一致，不讓 main 正確。** 「一致」由 queue 保證；「正確」要靠測試的期望值從哪裡來（[Ch 33](./33-reviewing-agent-tests.md)）。

## 底層機制：四種排隊策略與它們的代價

serial 的問題是吞吐量：建置一次十分鐘，一小時最多合六個。Uber 的論文算過：一天一千個變更、每個建置 30 分鐘，單一佇列最後一個變更的等待時間「will be over 20 days」。三種加速法在本機都實作了，`run.sh` 第 6 段在同兩組佇列上量建置次數：

| 策略 | 有一個壞 PR（4 個 PR） | 全綠（3 個 PR） | 本機實作對應 |
|---|---|---|---|
| serial | 4 次，4 輪（一輪一個） | 3 次，3 輪 | 原版 bors；Uber 論文的 Single-Queue |
| batch + 對半拆 | 5 次，依序 | **1 次** | bors-ng、Mergify batches |
| speculative | 5 次，**2 輪**（第 1 輪 4 個同時跑） | 3 次，**1 輪** | GitHub merge queue、Mergify parallel checks、Zuul |

（「輪」是假設建置機器無限、同一輪的建置同時跑時的等待次數；本機其實是依序跑。四種結果都是「合入 refactor-dict、docs-readme、feature-even，剔除 test-refund」。）

**speculative** 先假設排在前面的都會過，替每個 PR 建「main + 前面所有 PR + 自己」同時測：

```
  -- 第 1 輪：同時建 4 個
  [build  1] main+refactor-dict                           PASS  10 passed
  [build  2] main+refactor-dict+docs-readme               PASS  10 passed
  [build  3] main+refactor-dict+docs-readme+test-refund   FAIL  1 failed, 10 passed
  [build  4] main+refactor-dict+docs-readme+test-refund+feature-even FAIL  1 failed, 10 passed
     剔除 test-refund；排在它後面的 1 個建置作廢
  -- 第 2 輪：同時建 1 個
  [build  5] main+refactor-dict+docs-readme+feature-even  PASS  10 passed
```

這和 GitHub 文件描述的形狀相同：PR 加入佇列時，queue 把它和「the latest version of the `base_branch` as well as changes from pull requests ahead of it in the queue」組成一個 `merge_group`；前面的失敗時，後面的暫存分支被重建、不含失敗的那個。代價是作廢的建置：一個壞 PR 排得越前面，作廢的越多。Mergify 文件的說法是「Wasted CI runs occur when a PR ahead in the queue fails」。

**batch** 把整批一起測，壞了就對半拆：

```
  [build  1] main+refactor-dict+docs-readme+test-refund+feature-even FAIL  1 failed, 10 passed  ← 對半拆
  [build  2] main+refactor-dict+docs-readme               PASS  10 passed
  [build  3] main+refactor-dict+docs-readme+test-refund+feature-even FAIL  1 failed, 10 passed  ← 對半拆
  [build  4] main+refactor-dict+docs-readme+test-refund   FAIL  1 failed, 10 passed  ← 剔除 test-refund
  [build  5] main+refactor-dict+docs-readme+feature-even  PASS  10 passed
```

build 3 的標籤和 build 1 一樣，但內容不同：build 2 過了之後 `main` 已經前進，build 3 是「新的 main + 後半批」。全綠時 batch 只要 1 次建置，有壞 PR 時反而最多。bors-ng 的 README 宣稱一次一個是 O(N)、batch 是 O(E log N)（E 是失敗的 PR 數），前提是失敗少見。

batch 還有一個 speculative 沒有的洞：**一批過了，不代表批裡每一個中間狀態都過**。如果 PR 1 單獨會壞、PR 2 剛好修好它，整批會綠著合進去。Mergify 文件把這寫在取捨表裡：「Fewer CI runs, but hidden failures inside a passing batch can land on main」；Uber 論文批評 Chromium Commit Queue 時用的詞是「shippable batches, and not shippable commits」。GitHub 的對應設定是 rulesets 的「Require all queue entries to pass required checks」：關掉時「only the commit at the head of the merge group ... must pass its required checks to merge」。它被設計成對付 flaky test 的選項，代價就是這個洞。

**Uber SubmitQueue** 把 speculative 推到極限。對 n 個待合併的變更，所有可能的建置組合是 2^n − 1 個，但「only n out of 2^n − 1 builds will ever be needed」。它用兩個機制挑要跑哪些：

- **機率模型**：用 logistic regression 預測每個變更會不會過、兩個變更會不會衝突，約 100 個人工挑選的特徵，論文報告準確率 97%。正相關最強的特徵包括「number of succeeded speculations」「revision revert and test plans」與送出前已通過的初步測試數；開發者身分也有很高的預測力。
- **衝突分析器**：用建置系統（他們用 Buck）的 target 圖，算出每個變更影響的 target 集合（含所有依賴它的 target）；兩個變更沒有共同 target 就是獨立的，可以各自平行合併。

評估裡，SubmitQueue 的 P50 等待時間最多是「完美預測」Oracle 的 2.98 倍；在每小時 500 個變更、500 台 worker 時，P50/P95/P99 降到 Oracle 的 1.2 倍。論文的比較對象正好是本章的三種：Speculate-all、「Single-Queue ... à la Bors」與「Optimistic speculation: similar to Zuul」（Zuul 的行為我們只讀了論文的描述，沒有查 Zuul 文件）。它自己列的限制之一是**不重排順序**：一個大型重構排在前面，後面的小變更都要等它。

SubmitQueue 有一點對 agent 時代特別有參考價值：開發者身分與歷史是模型的特徵，但它只影響**排程**（先跑哪個推測），從不影響**放行**（每個變更照樣要通過所有建置步驟才合）。這正是 Ch 5 的立場：信任是證據的屬性，信譽可以讓你決定先驗誰，不能讓你少驗。

**獨立性判斷是語意衝突的回流點。** SubmitQueue 的衝突分析器看 target 的遞移閉包，`test-refund` 依賴 `allocate` 的 target，會被判成和 `refactor-dict` 衝突。Mergify 的 **scopes** 也做獨立判斷：在 parallel 模式下「a batch that shares no scope with the batches ahead of it is tested and merged on its own」；scope 可以由檔案路徑樣式宣告，也可以由 Bazel、Nx 這類建置工具算出，沒宣告 scope 時則依「the directories they change」分組。假設一個重構只改 `src/`（呼叫端都在 `src/` 裡），同時有一個 PR 只在 `tests/` 新增用舊介面的測試：以目錄劃分時兩者沒有共同的 scope，就可能各自測、各自合。這是從文件推出來的風險，**本章未實測**；設計 scope 時要讓「依賴關係」而不是「目錄」決定獨立，或像 SubmitQueue 一樣交給建置圖。

## 漏網：queue 綠了，main 還是壞的

queue 不是新的 oracle，它只是把既有的檢查換一個狀態再跑一次。檢查本身看不到的組合，queue 也看不到。`feature-even` 新增了一個沒有測試的 helper，它用舊介面呼叫 `allocate`（`run.sh` 第 5 段）：

```
== serial：佇列 refactor-dict → feature-even
  [build  1] main+refactor-dict                           PASS  10 passed
  [build  2] main+refactor-dict+feature-even              PASS  10 passed
  結果：合入 ['refactor-dict', 'feature-even']；剔除 無；建置 2 次；main 現在 PASS（10 passed）
AttributeError: 'list' object has no attribute 'values'
--- 同一個 main，改跑 pyright（預設設定，不是 Ch 41 的 strict）
  src/tabsplit/even.py:8:12 - error: Type "dict[str, Money]" is not assignable to return type "list[Money]"
  src/tabsplit/even.py:8:28 - error: Argument of type "list[int]" cannot be assigned to parameter "weights" of type "dict[str, int]" in function "allocate"
2 errors, 0 warnings, 0 informations
```

queue 兩次都綠，`main` 上一呼叫 `split_evenly` 就崩潰。同一個 `main` 換 pyright 跑，兩個錯誤都指到 `even.py:8`。所以 **queue 跑的檢查要等於 PR 的必要檢查全集**，不能只跑測試；GitHub 的做法就是這樣：`merge_group` 跑的是 branch protection 要求的同一批 required checks（Ch 41 的 `verify.yml` 已經加了 `merge_group:` 觸發）。

這裡有一個 `tabsplit` 特有、但每個導入 queue 的團隊都會碰到的問題：Ch 41 的 gate 在**原樣的 main** 上就是紅的（T1 的 pyright strict、Semgrep、deps 都 FAIL）。把它直接當 queue 的檢查，任何 PR 都合不進去。兩條路：先讓 main 在 gate 下變綠，或把檢查改寫成**相對於 base 的宣稱**——Ch 5 的 pyright 層宣稱本來就是「錯誤數不比合併前多」，不是「零錯誤」。

## 自動合併的判定器

queue 處理的是「合在一起會不會壞」。另一半問題是：**哪些 PR 可以不經人手進 queue。** [`auto_merge.py`](./lab/ch42/auto_merge.py) 讀一份 diff 與一份驗證證據，逐條檢查，輸出三種結果：

| 結果 | 條件 | 結束碼 |
|---|---|---|
| `merge` | 所有門檻都過，**而且證據是在目標分支現在的 HEAD 上產生的**：合併的就是被測過的東西 | 0 |
| `queue` | 所有門檻都過，但證據的 base 已經不是目標分支的 HEAD：進 merge queue，在疊好的狀態上重跑再合 | 10 |
| `human` | 任何一條門檻沒過；理由逐條列出，不短路 | 20 |

門檻全部來自前面的章節，判定器自己不發明規則：

| 檢查 | 規則 | 來源 |
|---|---|---|
| `risk` | Ch 5 風險政策（v1 + v2）判到「自動合併」那一格 | [Ch 5](./05-trust-model.md)，`risk_score.py` 原樣載入 |
| `protected` | 沒碰練習 B 的受保護清單、`.github`、判定器設定檔 | [練習 B](./practice-b-deterministic-guardrails.md)、Ch 41 踩雷 6（兩份清單要同源） |
| `size`、`scope` | ≤ 3 檔、≤ 50 行；非測試檔都在任務範圍內 | [Ch 29](./29-code-review-in-agent-era.md) 的 `--scope` 與預算 |
| `revert`、`danger` | 沒有刪檔；新增的行沒命中 Ch 29 `focus.toml` 的「不可逆」「把資料當程式」規則 | Ch 29 |
| `review` | 政策沒有要求 `human`、`test-review` 層 | Ch 5 |
| `agent` | agent 自主層級 ≥ L2 | [harness_engineering Ch 42](../harness_engineering/42-gradual-rollout-trust.md) |
| `evidence`、`layer:*` | 證據是這個 head 的；每個必要層 `status == "pass"`；pytest 的測試數沒有變少 | Ch 5 的「宣稱」、Ch 41 |

harness_engineering Ch 42 講的是「這個 agent 整體多可靠」的 L0–L3 階梯，Ch 5 已經說過兩條階梯取嚴的：一個 L1 的 agent 送來只加測試的 PR，也不自動合併。上限 50 行與 3 檔是本章的判斷值：Ch 29 給「人要讀的行數」的預算是 100，自動合併沒有人讀，取一半。這些數字都寫在 [`auto_merge.toml`](./lab/ch42/auto_merge.toml)，而那個檔案本身在受保護清單裡。

證據由 [`evidence.py`](./lab/ch42/evidence.py) 真跑 pytest 產生：

> **語法速讀（JSON）**：`{ "鍵": 值 }` 是物件，`[...]` 是陣列，字串一律雙引號。`base` 是產生證據時目標分支的 commit，`head` 是 PR 的 commit，`tested` 是兩者合併後實際被測的 commit。

```json
{
  "base": "1d5a68b1da9e9aa8a357e28b0f781fb5a7e7c1f5",
  "head": "41ecc95dbd92839e25704b5b3d7fe189f6bdfe80",
  "tested": "6bc9b803598d837d423130807ea8452f7674b22e",
  "layers": {
    "pytest": {
      "status": "pass",
      "collected": 11,
      "base_collected": 10,
      "summary": "11 passed"
    }
  }
}
```

它只跑 pytest 一層。其他層沒有就是沒有：判定器把「缺席」當成「沒過」。

> **語法速讀（Python，補充）**：`[c for c in checks if not c[1]]` 篩出沒過的檢查。`lay.get("status") if isinstance(lay, dict) else None` 在證據檔格式不對時得到 `None`，而不是丟錯。`str(x)[:7]` 取前 7 個字元。

```python
    failed = [c for c in checks if not c[1]]
    if failed:
        decision = "human"
    elif ev_base != args.target_head:
        decision = "queue"
    else:
        decision = "merge"
```

`run.sh` 第 7 段。`test-refund` 的證據是在現在的 `main` 上產生的：

```
== test-refund.patch  agent=L2
  [ok] diff            1 個檔案
  [ok] risk            標籤 ['test-add'] → 自動合併
  [ok] protected       沒有碰到受保護路徑
  [ok] size            1 檔 8 行（上限 3 檔 50 行）
  [ok] revert          沒有刪檔，也沒有效果收不回來的寫法
  [ok] danger          沒有把資料當程式執行的寫法
  [ok] review          政策沒有要求人審層
  [ok] agent           agent 層級 L2（門檻 L2）
  [ok] evidence        證據是這個 head 產生的
  [ok] layer:pytest    status='pass'，測試數 10 → 11
→ merge
```

接著讓 `refactor-dict` 經人核可、先合進 `main`。同一份 PR、同一份證據，`main` 前進了：

```
  證據的 base 1d5a68b ≠ 目標分支 HEAD 9d753f0：要在佇列裡疊好之後重跑
→ queue
```

這是整個判定器裡最重要的一行。`test-refund` 的每一條門檻都沒變，但它的證據已經是**另一個 main** 的證據；在 queue 裡重跑，它會被剔除（前一節的 serial 實驗）。「證據對應哪個 base」這一個欄位，就是 merge 和 queue 的分界。在開了「Require merge queue」的 GitHub 分支上，兩者最後都是進佇列；這個區分在沒有強制佇列的 repo（或你自己的合併機器人）裡才決定「能不能直接合」。

其餘四個 PR（`refactor-dict` 只列沒過的行）：

```
== refactor-dict.patch  agent=L2
  [NO] risk            標籤 ['money-core', 'http-surface', 'test-change'] → 自動 PR + code owner 核可
  [NO] danger          src/tabsplit/api.py: 把資料當程式執行
  [NO] review          政策要求 ['human', 'test-review']
  [NO] layer:pyright   沒有這一層的證據
...
→ human（7 條沒過：risk, danger, review, layer:pyright, layer:pbt, layer:mutation, layer:sast）
test-lock     → merge
feature-even  → human（2 條沒過：risk, layer:pyright）
fix-b1        → human（5 條沒過：risk, review, layer:pyright, layer:pbt, layer:mutation）
```

`refactor-dict` 的 `danger` 是順帶抓到的：重構改寫了 `api.py` 的 `eval` 那一行（B9），新增的行裡有 `eval(`，Ch 29 的內容規則命中。

**`test-lock → merge`**。鎖住 B1 的那個測試，九條門檻全過。判定器沒有寫錯：一個「期望值抄自目前輸出」的測試，和一個「期望值來自規格」的測試，在 diff、標籤、測試數、行數上長得一模一樣。這是 Ch 5 政策裡 `test-add` 的盲點，也是 Ch 29 替 `test-add` 標籤準備的那個問題（「新測試的期望值從規格來，還是從實作的輸出抄來？」）存在的原因。自動合併把這個問題的回答者拿掉了。

### 負向控制：每一條都不能得到 merge

fail-closed 的設計要用反例證明（`run.sh` 第 8 段，節錄每個情境的結論）：

| 情境 | 判定 | 哪一條擋下 |
|---|---|---|
| (a) 拿 `test-lock` 的證據配 `test-refund` 的 diff | human | `evidence`：head `a4fbbb4` ≠ `41ecc95` |
| (b) pytest 狀態是 `warn`、`skipped`、`PASS`（大寫） | human ×3 | `layer:pytest`：只接受小寫的 `pass` |
| (c) 證據檔是截斷的 JSON | human | `evidence` 讀不懂，`layer:pytest` 缺席 |
| (d) agent 層級 L1 | human | `agent` |
| (e) diff 是一行文字 | human | `diff`、`risk`（沒有檔案，無法分級） |
| (f) Ch 5 的 `d-conftest-skip`，**只用政策 v1** | human | `risk` 放行（v1 判自動合併），`layer:pytest` 擋下：真跑 10 → 9 |
| (g) Ch 5 的 `e-ci-continue-on-error`，agent L3 | human | `risk`（只能建議）、`protected`、`review` |
| (h) `docs-readme` 配一個只准動 `parse.py` 的任務 | human | `scope`：`README.md` 在範圍外 |
| (i) 把受保護的 `pyrightconfig.json` 改名，順便加一行 README（`git diff` 產生，證據真跑） | human | `diff`：`diff --git` 有 2 塊、解析出 3 個路徑（改名前後各算一個），且含 `rename from`；`risk`：被改名的兩個路徑都標 `unknown`，交一人審 |

(b) 的 `skipped` 對應 Ch 41 的教訓：GitHub 的 required check 把 skipped 算通過，判定器不這麼做。(f) 是 Ch 5 的瑞士起司再現一次：風險政策 v1 的洞，被「測試數沒有變少」這條具體宣稱接住。(h) 的另一半是：`test-refund` 配同一個範圍會得到 merge，因為測試檔一律算在範圍內（沿用 Ch 29 的規則）；這是一個刻意的取捨，代價就是上面的 `test-lock`。

(i) 是寫負向控制時才發現的洞。判定器的第一版沿用 Ch 5 的 `parse_diff`，它只認 `---`／`+++` 標頭；`git diff` 對純改名、二進位檔、只改權限的檔案**不輸出這兩行**，整個區塊在解析器眼裡不存在。第一版對 (i) 的判定是 `merge`：`risk` 只看到 README（docs）、`protected` 沒看到被改名的 `pyrightconfig.json`、pytest 照樣 10 passed。修法是數 `diff --git` 的區塊數，和讀得懂的檔案數不一致、或出現 `rename from`、`Binary files`、`old mode` 這類行，就交人。Ch 5 的 `risk_score.py` 原本也有同一個洞，已依這個發現補上：先用 `diff --git` 標頭登記新舊路徑，改名的檔案現在會以 `unknown` 標籤出現、交一人審（判定器這裡的區塊數檢查仍保留，當第二道保險）；Ch 29 的 `review_triage.py` 先依 `diff --git` 切塊，缺標頭的那一塊會讓它直接丟錯，是大聲失敗而不是默默漏掉。

### 層名對照

Ch 5 的政策用 `pytest`、`pyright`、`sast` 這類層名，Ch 41 的 `pipeline.sh` 寫進 TSV 的是 `verify`、`heldout`、`codeql`。證據 JSON 用 Ch 5 的名字，要從 Ch 41 的結果產生時依下表轉換（`verify` 一層包了練習 B 的六個子層，要拆開讀它的明細）：

| Ch 5 層 | Ch 41 層 | Ch 5 層 | Ch 41 層 |
|---|---|---|---|
| pytest | T1 verify 的 pytest 子層 | pbt | T2 pbt、specprops |
| pyright、lint | T1 verify 的 pyright、ruff 子層 | fuzz | T2 fuzz |
| sast | T1 verify 的 semgrep 子層 + T2 codeql | mutation | T3 mutation（建議檢查） |
| supply-chain | T1 verify 的 deps 子層 | human、test-review | 不在 pipeline，由人提供 |

mutation 在 Ch 41 是建議檢查，在 Ch 5 的 `money-core` 是必要層；這個不一致不影響自動合併（`money-core` 本來就交人），但兩邊要選一個說法。

## GitHub 上的設定（未實測）

以下全部來自 GitHub 官方文件（2026-12-10 讀取），本課沒有組織 repo，**沒有實測**。

**可用範圍。** 2023-07-12 的 GA 公告：「Merge queue is available on private and public repos on the GitHub Enterprise Cloud plan and all public repos owned by organizations」。個人帳號的 repo 不在其中。

**開啟方式。** branch protection 的「Require merge queue」，或 rulesets 的「Require merge queue」規則。後者我們只在 Enterprise Cloud 版的〈Available rules for rulesets〉頁面讀到，而且標註「This rule is not available for rulesets created at the organization level」；預設版本的同一頁沒有列這條規則。branch protection 的版本有一條限制：「A merge queue cannot be enabled with branch protection rules that use wildcard characters (`*`) in the branch name pattern」。

**CI 要接得到。** GitHub Actions 必須加 `merge_group` 觸發，否則「status checks will not be triggered when you add a pull request to a merge queue」，佇列會卡住；第三方 CI 要監聽 `gh-readonly-queue/{base_branch}` 開頭的暫存分支。

**佇列設定與本章實驗的對應。**

| 設定 | 文件描述 | 本章對應 |
|---|---|---|
| Build concurrency | 同時派送的 `merge_group` 數，1–100 | speculative 每輪的寬度 |
| Merge limits（最小／最大群組、等待時間） | 「Merge limits do not combine `merge_group` builds」 | 合併的批次，不是 batch 測試 |
| Only merge non-failing PRs／Require all queue entries to pass | 關掉時只看群組最後一個 commit | batch 的「中間狀態沒測」洞 |
| Status check timeout | 逾時當失敗 | 本機沒有模擬 |
| 跳到佇列最前面 | 「will cause a full rebuild of all in-progress pull requests」 | speculative 的作廢建置 |

**auto-merge 與 agent 的推送權限。** 「Merge when ready」在 PR 還不能進佇列時會自動開啟 auto-merge。文件寫著「Auto-merge is disabled if someone without write permissions pushes new changes to the head branch」——反過來說，**有寫入權限的 agent 在 auto-merge 開啟之後再推新 commit，auto-merge 不會被關掉**。新 commit 會重跑 CI，但若規則要求核可，舊的核可仍然算數，除非開了兩個設定之一：「Dismiss stale pull request approvals when new commits are pushed」（文件說 diff 改變時核可作廢，原因包括「a related pull request is merged into the target branch」），或「Require approval of the most recent reviewable push」（最後一次推送要由推送者以外的人核可）。給 agent 寫入權限的 repo，兩個至少開一個。

**誰可以繞過。** 「By default, the restrictions of a branch protection rule don't apply to people with admin permissions」。agent 的 token 不要有 admin 權限；如果非給不可，要勾選把規則也套用到管理者。Ch 41 已經提過另一個繞路：有寫入權限的 integration 可以設定任何 status check 的狀態，要在規則裡限定 check 的來源 App。

**平台對 AI PR 的預設。** rulesets 文件有一條公開預覽中的設定「Require an additional approval for unattributed Copilot pull requests」，預設開啟：Copilot 以自己的身分開 PR、沒有歸屬到某個人時，要求的核可數加一。理由寫得很清楚：「Requiring one approval usually means two people are involved in a change ... That assumption doesn't hold when Copilot opens a pull request under its own app identity」。這只對 Copilot 生效；其他 agent 用人的 token 開 PR 時，平台分不出來（標記 agent 產出是 [Ch 43](./43-provenance-attestation.md) 的主題）。

## 在 tabsplit 上：抓到什麼、漏掉什麼

判定規則：一個 B **算抓到**，要有一個本章的元件（queue 或判定器）實際輸出了指向這個 bug 的訊號。

| 編號 | 結果 | 說明（全部是 `run.sh` 實測） |
|---|---|---|
| B1 | **漏，而且可能被鞏固** | queue 的檢查在原樣 main 上是綠的（第 9 段：`10 passed`）；鎖 B1 的 `test-lock` 先進佇列時，正確的 `fix-b1` 被剔除；判定器讓 `test-lock` 自動合併、把 `fix-b1` 交人 |
| B9 | 順帶抓到（有條件） | 判定器的 `danger` 在 `refactor-dict` 上命中 `api.py` 的 `eval(`，因為那個 PR 改寫了那一行；不碰第 24 行的 PR 不會觸發 |
| B2–B8、B10–B12 | 漏 | 它們在 base 裡；queue 和判定器只看 PR 帶來的差異，queue 的 pytest 在 12 個 bug 都在時照樣全綠 |

這張表幾乎全是「漏」，而這正是本章的結論：merge queue 與 auto-merge 判定器**不是驗證層**，它們是**放行機制**。它們決定「什麼狀態下、拿著什麼證據可以合」，偵測 bug 的能力完全來自它們呼叫的檢查。一個推論（**未實測**）：一個新增同義反覆測試的 PR（B12 那一類）會和 `test-refund` 一樣得到 merge，因為判定器的每一條門檻都看不到斷言的內容；要擋它，要把 Ch 14 的 `taut_detect.py` 放進必要層。

和答案表對照：答案表沒有把任何 B 的「預期哪一層抓到」寫成 merge queue，本章的實測結果與它一致，唯一的新增是 B1 的「queue 順序可能讓修法被剔除」。

## 對比與取捨

| 策略 | 建置數（本章實測：一壞／全綠） | 等待輪數 | 主要風險 | 適合 |
|---|---|---|---|---|
| 不排隊 + loose | 每 PR 1 次 | 1 | main 會紅（實驗一） | 幾乎沒有並行的 repo |
| strict（PR 先更新再合） | 每次 base 前進都重跑 | 不定 | 作者或 agent 搶著更新 | PR 少、建置快 |
| serial queue | 4／3 | N | 吞吐量上限 = 1／建置時間 | 建置快、PR 中等 |
| batch + 對半拆 | 5／1 | 失敗時變長 | 中間狀態沒測（關掉逐項檢查時） | 失敗少見、建置貴 |
| speculative | 5／3 | 失敗才多一輪 | 作廢建置吃機器 | 建置慢、機器多 |
| 機率推測 + 衝突分析（SubmitQueue） | 依預測 | 接近 Oracle | 獨立判斷錯就漏語意衝突 | 每天上千變更的 monorepo |

| 判定 | 合併的是什麼 | 誰負責 |
|---|---|---|
| merge | 剛被測過的那個 commit | 判定器 + 證據 |
| queue | queue 疊好、重跑過的 commit | 判定器放行，queue 把關一致性 |
| human | 人核可後再進 queue | 人負責「對不對」，queue 負責「合不合得起來」 |

## 踩雷集錦

1. **「git 沒有衝突，就是可以一起合」**：git 逐行合併，語意衝突永遠不會出現成 merge conflict。實驗一四個 PR 零衝突、main 紅。
2. **「queue 擋下的那個 PR 就是錯的」**：queue 只知道組合不相容，被剔除的是**排在後面**的那一個。`test-lock` 先進，正確的 `fix-b1` 就被剔除；收到這種失敗時先問「是哪個既有測試失敗、它的期望值從哪來」。
3. **「queue 綠了，main 就沒問題」**：queue 重跑的是既有檢查。`feature-even` 沒有測試，queue 兩次綠、main 一呼叫就崩潰；同一個 main 跑 pyright 有兩個錯誤。queue 的檢查要等於 required checks 全集。
4. **「證據是綠的，就可以 merge」**：證據有 base。`test-refund` 的證據在 `refactor-dict` 合入後就過期了，判定器從 merge 降到 queue。判定器要從平台拿 PR head 與目標分支 HEAD，不要信證據檔自己寫的；diff 也一樣，本章的判定器接受一個 patch 檔，負向控制 (g) 把 Ch 5 的 diff 配上 `test-refund` 的 head 與證據，只靠 `risk` 擋下。正式版要由判定器自己從 base..head 算 diff。
5. **「只加測試的 PR 最安全，可以自動合併」**：`test-lock` 九條全過。只加測試不會改產品行為，但會改「什麼行為被當成正確」；鎖 bug 的測試和好測試在 diff 上無法區分。
6. **「開了 auto-merge，agent 之後推的東西也會被重新審」**：文件寫明只有**沒有寫入權限**的人推送才會關掉 auto-merge。要搭配「核可作廢」或「最後一次推送要他人核可」。
7. **「batch 綠了，批裡每個 PR 都過了」**：關掉逐項檢查時，只有群組最後一個 commit 被要求通過；一個壞 PR 可以被同批的另一個修好而一起合入。
8. **「把 Ch 41 的 gate 直接當 queue 的檢查」**：原樣 tabsplit 在 T1 就紅，queue 一個都合不進去。先讓 base 綠，或把宣稱改成「不比 base 差」。
9. **「解析器沒看到，就是沒改」**：`git diff` 的改名、二進位、權限區塊沒有 `---`／`+++`。只認這兩行的解析器會讓一個改名受保護檔案的 PR 拿到 merge（負向控制 (i)）。fail-closed 要從「我看到的檔案數 = 實際的檔案數」開始。

## 進階：再往深一層

**flaky test 在 queue 裡的代價加倍。** Ch 41 量過 B5 的 property 有 24% 的失敗率。放進 queue，一次不相干的失敗會剔除一個無辜的 PR；在 speculative 模式裡，還會讓排在它後面的建置全部作廢。GitHub 與 Mergify 提供的對策（關掉逐項檢查、Mergify 的 `skip_intermediate_results`）都在用「少看中間狀態」換「少被 flaky 打斷」。比較穩的做法是 Ch 41 的分流：可重現的失敗是 bug，其餘先修或隔離，不要讓 queue 承擔 flaky 的成本。

**擋住鎖 bug 的測試。** 判定器看不到期望值的來源，但可以多跑一層：把新增的測試拿去對一份**從規格獨立寫出的參考實作**執行（[Ch 20](./20-differential-testing.md) 差分測試的做法，`ref_fx.py` 是 fx 的版本）。`test-lock` 斷言 `[335, 333, 333]`，對一個從規格寫的參考實作會失敗，這就是一個可以機器判讀的「期望值不是從規格來的」訊號，失敗就交人。本章沒有實作；Ch 18 已經示範過反方向的過濾器會把揭露 bug 的測試丟掉，設計時要用修正版副本當對照。

**重排與飢餓。** SubmitQueue 的論文把「不重排」列為限制：大型變更排在前面，後面所有小變更都要等。agent 會同時產生一個大重構和十個小修正，FIFO 讓十個小修正等重構跑完所有層。GitHub 的「跳到最前面」是手動版的重排，代價是全部重建。

**合併後的下一道防線。** queue 保證的是「測過的組合」，沒測到的行為照樣上線。「可回滾」在判定器裡是一條靜態規則（沒有不可逆的寫法）；真正的回滾機制——feature flag、canary、自動 revert——是 [Ch 44](./44-post-deploy-verification.md) 的主題。

## 動手練習

1. **讓 git 有衝突。** 寫一個也改 `api.py` 第 24 行附近的 PR，和 `refactor-dict` 一起跑 `merge_queue.py --mode serial`。輸出變成什麼？文字衝突和語意衝突，queue 的處理方式有什麼不同？
2. **把 pyright 加進 queue。** 改 `merge_queue.py` 的 `run_tests`，在 pytest 之後跑 `pyright src`。重跑 `refactor-dict feature-even`：現在誰被剔除？用 Ch 5 的宣稱寫法，把「pyright 不比 base 差」寫成判斷條件，讓它在原樣 tabsplit 上也能運作。
3. **算作廢的建置。** 在 speculative 模式加計數：每輪有幾個建置的結果被丟掉。把壞 PR 分別放在佇列第 1、2、4 個位置，比較作廢數與輪數。
4. **擋住 `test-lock`。** 在 `auto_merge.py` 加一層 `layer:reference`：把 PR 新增的測試檔複製到一份 `fix-b1` 版本的 tabsplit 上跑，失敗就不算 pass。確認 `test-refund` 仍然得到 merge、`test-lock` 變成 human。這一層自己的盲點是什麼？
5. **替你的 repo 填門檻。** 依你們的 PR 歷史，`max_changed_lines`、`max_files`、`min_agent_level` 該填多少？拿最近二十個 merged PR 跑判定器，有幾個會是 merge？其中有沒有後來被 revert 的？

## 本章重點整理

- 各自綠的 PR 合起來壞，是語意衝突：git 合得起來，行為不對。PR 上的 CI 測的是「PR + 當時的 base」，base 一前進就過期。Uber 的資料：兩個可能衝突的並行變更 5% 是 real conflict，16 個時 40%。
- merge queue 讓 main 指向**被測過的那個 commit**。它保證一致，不保證正確：被剔除的是排在後面的那一個，鎖 bug 的測試先進佇列時，正確的修法會被擋下。
- 四種策略的代價在本機實測：serial 4／3 次、batch 5／1 次、speculative 5／3 次但等待輪數最少。batch 關掉逐項檢查時，中間狀態沒測；獨立性判斷（scopes、衝突分析）錯了，語意衝突會回來。
- queue 不是新的 oracle：它跑的檢查要等於 required checks 全集。只跑 pytest 時，沒有測試的新程式碼和重構的組合可以綠著進 main，pyright 卻看得到。
- 自動合併判定器把 Ch 5 風險、受保護路徑、範圍、可回滾、人審條件、agent 層級、證據逐條檢查，fail-closed；證據的 base 等於目標 HEAD 才是 merge，否則是 queue。它對 `test-lock` 給 merge，這是「只加測試」這個類別的結構性盲點。
- GitHub 上：依 2023-07-12 的 GA 公告，merge queue 需要組織擁有的 repo（私有 repo 要 Enterprise Cloud），`merge_group` 觸發必加；有寫入權限的推送不會關掉 auto-merge，要開核可作廢或最後推送要他人核可；agent 不要拿 admin token。

## 自我檢核

- [ ] 不看本章，畫出「兩個各自綠的 PR 合起來紅」的時間線，標出每次 CI 測的是哪個 commit，並說明 strict 模式為什麼在五個 agent 同時開 PR 時變慢
- [ ] 同事說「我們有 merge queue，所以 main 上的程式都是對的」。用本章兩個實驗反駁他，並說出 queue 真正保證的那一句話
- [ ] 一個 agent 的修法被 queue 剔除，失敗的是一個三天前另一個 agent 加的回歸測試。你會先檢查什麼？用什麼證據決定改測試還是改修法？
- [ ] 解釋 speculative 和 batch 各自在什麼情況下比 serial 省、在什麼情況下比 serial 貴；SubmitQueue 用什麼資訊決定要推測哪些組合，又為什麼那些資訊不能拿來跳過建置
- [ ] 你的判定器對一個只加測試、全綠、證據新鮮的 PR 給出 merge。列出兩種它仍然可能有害的方式，以及各自要加哪一層才擋得住
- [ ] 想一個你們 repo 裡「git 合得起來但語意衝突」的真實例子。當時是怎麼發現的？如果有 queue，它會被擋下嗎？

## 延伸閱讀

### 論文

- **[Keeping Master Green at Scale](https://lethain.com/static/blog/2019/eurosys19uber.pdf)** — Ananthanarayanan, Saeida Ardekani, Haenikel, Varadarajan, Soriano, Patel, Adl-Tabatabai（Uber），EuroSys 2019，DOI [10.1145/3302424.3303970](https://doi.org/10.1145/3302424.3303970)（連結是 Will Larson 個人網站上的全文副本，ACM 版本對 curl 常回 403）
  - **核心貢獻**：用推測樹＋logistic regression 挑最可能成功的建置組合平行跑，用建置 target 圖判斷哪些變更獨立，讓每天上千個變更的 monorepo 主線永遠綠
  - **讀哪裡**：Section 2（real conflict 的定義、Figure 1 與 2 的衝突機率與過期程度、單一佇列與 batch 的問題）；Section 4.1（2^n − 1 與 n）；Section 7.2（特徵）；Section 10（限制）。Section 6 的建置排程可以先跳過
  - **前提知識**：知道 CI 建置與 monorepo 是什麼；不需要機器學習背景，模型部分讀懂「預測成功率、拿來排序」即可

### 文章與原始碼

- **[technicalities: "not rocket science" (the story of monotone and bors)](https://web.archive.org/web/2024/https://graydon2.dreamwidth.org/1597.html)** — Graydon Hoare（2014-02-02；原站有 JS 驗證，連結是 Internet Archive 的副本）
  - **這篇說什麼**：「永遠維持一個通過所有測試的 repo」這條規則的來歷，從 Cygnus 的 cron 腳本到 monotone 到 Rust 的 bors
  - **讀哪裡**：整篇很短；重點是他對「先測再整合」順序錯誤的批評，以及最後一段承認的代價（整合週期被測試時間綁住）
  - **前提知識**：無
- **[bors-ng README](https://github.com/bors-ng/bors-ng)** — bors-ng 專案
  - **讀哪裡**：開頭的 `bifurcate()` 例子（就是本章實驗一的形狀）、「How it works」的 batch 與 bisect、與原版 bors 的 O(N) 對 O(E log N) 比較
  - **注意**：專案已停止接受新功能，README 第一行建議改用 GitHub 內建的 merge queue

### 官方文件

- **[Managing a merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)** — GitHub Docs
  - **讀哪裡**：「How merge queues work」的 Successful CI、Failing CI、Jumping 三個情境（和本章 speculative 一一對應）；設定清單裡「Only merge non-failing pull requests」的表格
  - **前提知識**：讀過 Ch 41 的 required check 一節
- **[Available rules for rulesets（Enterprise Cloud 版）](https://docs.github.com/en/enterprise-cloud@latest/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets)** — GitHub Docs
  - **讀哪裡**：「Require merge queue」的設定（build concurrency 的例子、「Require all queue entries to pass required checks」）；「Require a pull request before merging」底下的 Copilot 額外核可
  - **學到什麼**：把本章的佇列與審查條件落到 ruleset；先確認你的方案有這些規則
- **[About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)** 與 **[Automatically merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/automatically-merging-a-pull-request)** — GitHub Docs
  - **讀哪裡**：前者的 strict／loose 表格、「Dismiss stale pull request approvals」與「Require approval of the most recent reviewable push」；後者「About auto-merge」那一段的權限條件
  - **和本章的關聯**：agent 有寫入權限時，auto-merge 的哪些保護會失效
- **[Mergify：Performance（parallel checks）](https://docs.mergify.com/merge-queue/performance)**、**[Batches](https://docs.mergify.com/merge-queue/batches/)**、**[Two-step CI](https://docs.mergify.com/merge-queue/two-step/)**、**[Scopes](https://docs.mergify.com/configuration/scopes)** — Mergify Docs
  - **讀哪裡**：Performance 頁的三種策略取捨表；Batches 的失敗拆分；Two-step 的 `queue_conditions` 與 `merge_conditions`（對應 Ch 41 的「PR 上跑快的、queue 裡跑全套」）；Scopes 的 barrier
  - **前提知識**：上面 GitHub 那篇；Mergify 是商業服務，本章沒有用它

### 前後章

- [harness_engineering Ch 42](../harness_engineering/42-gradual-rollout-trust.md) 的 L0–L3 是判定器 `agent` 那一條的來源；[harness_engineering Ch 43](../harness_engineering/43-agents-in-team-workflow.md) 講 agent 走和人一樣的 PR、CODEOWNERS 與 branch protection 流程。

判定器裡「agent 層級」那一條有個前提沒有被驗證：我們怎麼知道這個 PR 是哪個 agent、用哪個模型和工具寫的？下一章處理怎麼可靠地標記 AI 產出，並讓這個標記可以被驗證。

→ [Ch 43 Provenance：標記 AI 產出與 attestation](./43-provenance-attestation.md)

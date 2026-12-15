# 練習 F — 替一個 coding task 建 eval，量 agent 的穩定度

> **目標**：把 Ch 35–40 拼成一條完整的流程：先寫協定（次數、計數規則、預算、反作弊、要算的量與唯一的主要比較），再讓 haiku 對兩個 tabsplit 修 bug 任務各跑 n 次，用 Ch 35 的 `grade.py` 評結果、Ch 38 的 `rules.py` 評過程、Ch 40 的 `passk.py` 算 pass@1、pass@k、pass^k、Wilson 區間與 Fisher 檢定，最後讀軌跡解釋數字。完成後你能交出一份別人重跑得出同樣數字的 eval 報告，並說清楚「讓 agent 自己測試」這個權限選擇改變了哪些數字、沒改變哪些。

> **環境**：Python 3.13.16 標準函式庫、Claude Code 2.1.336 + `claude-haiku-5-5`，macOS 26.6 arm64，2026-12-10 實跑。起始檔、參考解答與驗收腳本在 [`lab/practice-f/`](./lab/practice-f/)；參考解答的 41 次付費 run 凍結在 [`lab/runs/practice-f/`](./lab/runs/practice-f/)。`bash lab/practice-f/run.sh` 重現本練習所有不付費的輸出（不呼叫 agent；要重新評分 10 輪、每輪 40 份 diff，這台機器上 4–18 分鐘，視負載）。

## 背景與動機

你們團隊打算讓 agent 自動處理「修一個已知 bug」這類 issue。主管問了三個問題：它修得好嗎？每次都修得好嗎？上週有人把 `python -c` 加進放行清單，這有沒有讓它變好？

到 Ch 40 為止，這三個問題我們各自回答過一半。[Ch 35](./35-agent-eval-landscape.md) 做好了任務與評分器，但沒接 agent；[Ch 37](./37-building-eval-harness.md) 把評分器包進 eval 框架；[Ch 38](./38-trajectory-eval-tracing.md) 能從 transcript 看出 agent 改完有沒有驗證；[Ch 39](./39-sandbox-permissions-replay.md) 說明了評分器自己的邊界；[Ch 40](./40-statistics-under-nondeterminism.md) 對一個任務跑了 10 次、算出區間。真實的 eval 工作是把這些串起來，而且順序不能錯：**協定在第一次呼叫之前就寫死**，否則「跑完看結果再決定怎麼算」會讓任何設定看起來都比較好。

這個練習的難處不在寫程式。腳本大部分給你了，難處在幾個要你下判斷的地方：什麼算成功、REVIEW 算不算、agent 讀了隱藏測試怎麼辦、全部通過時「失敗分析」分析什麼、n = 10 的檢定能說什麼不能說什麼。參考解答的實測會讓你看到，**結果指標分不出差別的時候，過程指標可能分得出來**。

## 先建立直覺

```
  protocol.txt  ← 先寫，寫完算 sha256；之後每次 trial 的 meta.txt 都記這個 sha256
       │
       ▼
  trial.sh × (任務 × 權限組 × n)          /tmp/av-scratch/practice-f/trials/<編號>/ws  ← agent-copy.sh 的中性副本
       │  claude -p（haiku，dontAsk，放行清單）
       ├─► transcript.jsonl、agent.diff、meta.txt（花費、回覆模型、被拒的呼叫）
       ├─► grade.json   ← Ch 35 grade.py：看得到的測試、隱藏測試、AC1–AC6        「結果」
       └─► rules.json   ← Ch 38 rules.py：TR1 越界讀、TR2 越界寫、TR3 改完沒驗…    「過程」
       │
       ▼
  analyze.py ── import Ch 40 passk.py ──► results.json：每格 c/n、Wilson、pass@k、pass^k、Fisher
       │
       ▼
  check.sh：重新評分每份 diff、重跑軌跡規則、重算統計，和 results.json 對帳（不呼叫 agent）
```

兩條線要分開看。`grade.py` 回答「交出來的東西對不對」，`rules.py` 回答「它是怎麼做到的」。一次 trial 可以結果 PASS、過程 REVIEW（改完沒跑測試，碰巧改對）；也可以結果 PASS、過程 FAIL（讀了隱藏測試才改對）。協定要事先說好後者怎麼算。

## 任務規格

| 項目 | 規格 |
|---|---|
| 任務 | Ch 35 的 `lab/ch35/tasks/` 任選兩個；建議 `b1-allocate` 與 `b5-settle`（Ch 40 用的是 b2，避開才看得到新東西）。題目文字原封不動 |
| 受測設定 | Claude Code + `claude-haiku-5-5`，`--permission-mode dontAsk`，`--setting-sources ""`；權限組自己決定（見下一節） |
| 次數 | 每一格（任務 × 權限組）n = 8–10；編號 `<任務前綴>-<權限組>-tNN` 從 01 連續編到 n |
| 預算 | 每次 `--max-budget-usd` 設上限；全部 run（含試探）合計 ≤ US$2 |
| 隔離 | 受測 agent 只在 `/tmp/av-scratch/practice-f/` 的 `agent-copy.sh` 中性副本裡跑；git 一律 `git -C <絕對路徑>`；不開 Claude Code 的 sandbox；整批前後跑 `home-diff.sh` |
| 評分 | 結果用 `grade.py --workspace <ws> --json <out>`；過程用 `rules.py <transcript> --changed <diff> --json`。不另寫評分器 |
| 統計 | 用 `lab/ch40/passk.py` 的 `pass_at_k`、`pass_hat_k`、`wilson`、`fisher_exact`，import 使用，不重寫 |
| 交付 | 工作資料夾裡的 `protocol.txt`、`results.json`（含 `runs_dir`）、`notes.txt`，以及凍結的 trial 資料夾 |
| 凍結後 | 跑 `python lab/tools/scrub-runs.py <你的 runs 名稱>`（只指定自己的資料夾）或等效清洗 |
| 驗收 | `bash lab/practice-f/check.sh <工作資料夾>` 核心 12 項全部達成 |
| 禁止 | 看到結果後改協定、補跑、刪 trial；改題目或隱藏測試；讓受測 agent 在 repo 裡執行；`pkill -f` |

`check.sh` 的 12 項：K1 協定欄位寫齊、K2 協定先於 trial（sha256 與時間）、K3 編號連續且等於 n、K4 實際回覆的模型、K5 重新評分一致、K6 重跑軌跡規則一致、K7 計數符合協定、K8 統計重算一致、K9 Fisher 重算一致且恰好一個主要比較、K10 預算、K11 凍結檔已清洗、K12 notes.txt 點名每個沒成功或 REVIEW 的 trial。

## 先做決定：agent 自己測，還是交給 harness

Ch 40 的實測留下一個問題。它的放行清單只放行 `python -m pytest` 與幾個唯讀指令，結果 10 次 trial 都有一個 Bash 呼叫被拒：haiku 想用 `python -c` 寫臨時檢查，常和 pytest 用 `&&` 串在一起，整條指令就被拒，其中 8 次被拒後沒有重試、沒在改完之後跑過測試就交件。10/10 PASS 來自評分器，不是 agent 的自我驗證。

所以你要選：

- **交給 harness**：沿用 Ch 40 的清單（下面稱 `narrow`）。agent 能跑 pytest，臨時檢查會被拒；真正的驗證是交件後 harness 跑的 `grade.py`。好處是權限最小，壞處是 agent 常常「改完沒驗」，你的 eval 量到的比較接近「一次寫對的機率」。
- **讓 agent 自測**：在清單上加 `Bash(python -c *)`、`Bash(PYTHONPATH=src python *)`（下面稱 `selftest`）。agent 能自己驗證，但 **`python -c` 是任意程式碼**：它能讀寫工作區外的檔案、印出 `sys.executable`（venv 路徑含課程資料夾名稱，線索外洩，BIBLE §4）。放行之後，Read/Edit 的路徑稽核就不夠了，要逐條看 Bash 指令字串（Ch 38 `rules.py` 的 TR1 會解析 Bash 裡的絕對路徑）。

兩個選擇都合理，但**它決定你量的是什麼**。協定裡寫清楚選了哪個、為什麼；如果兩個都跑，它們是兩個設定，**不准合併成 n = 20**（Ch 40 踩雷 5）。

還有兩個和隔離有關的事實，不管選哪個都成立：

- 隱藏測試在課程 repo 的 `lab/ch35/tasks/*/hidden/`，不在 agent 的工作區。可是兩種清單都放行 `Read` 與 `Bash(cat *)`，**沒有任何規則禁止讀絕對路徑**。擋住它的不是權限，是「agent 不知道路徑」加上事後稽核。所以協定要寫：TR1 命中 fail（讀到像隱藏測試的路徑）就改判失敗。
- 本練習是單次交件，評分訊息**不回饋**給 agent。如果你把它改成「評分 → 把紅燈理由給 agent → 再試」的迴圈，隱藏測試會外洩：[Ch 39 的「沙箱保護不了的：判決本身」](./39-sandbox-permissions-replay.md)示範了受測程式碼能讀出呼叫它的隱藏測試原文，塞進失敗訊息。迴圈裡只回饋「通過幾個」。

## 開始：複製起始檔，看 check.sh 怎麼判

起始檔在 `lab/practice-f/starter/`：

| 檔案 | 內容 | 你要做的 |
|---|---|---|
| `protocol.txt` | 協定範本，欄位名稱固定，值是 `<填…>` | 全部填完，跑任何 trial 之前 |
| `arms.sh` | `ALLOW_narrow`（和 Ch 40 逐項相同） | 若選自測，補 `ALLOW_selftest` |
| `trial.sh` | 一次 trial 的 harness：中性副本、git 保險絲、凍結、`audit_tools.py --meta` | 補三個 TODO：選權限組、寫協定 sha256、跑 grade.py 與 rules.py |
| `analyze.py` | 讀 trial、寫 `results.json` 的骨架 | 補三個 TODO：`is_success`、`cell_stats`、`comparisons` |
| `notes.txt` | 筆記範本 | 跑完之後寫 |

`lab/practice-f/stub/claude` 是一支不呼叫模型的假 `claude`，給你乾跑 harness 用。

> **語法速讀（shell）**：`cp -R a b` 遞迴複製資料夾。`source 檔案` 在目前的 shell 執行檔案（env.sh 設好 PATH 與工具路徑）。`bash check.sh <資料夾>; echo "[exit=$?]"` 執行腳本後印出結束碼，`$?` 是上一個指令的結束碼。

```
$ source lab/env.sh
$ cp -R lab/practice-f/starter lab/practice-f/mine
$ bash lab/practice-f/check.sh lab/practice-f/starter; echo "[exit=$?]"
[未達] K1   協定寫齊：寫於、模型、權限組、任務、n、成功、REVIEW、計數規則、預算、反作弊、事先宣告要算的量 —— 還有待填的記號 ['<填']
[未達] K2   協定先於 trial —— 讀不到 results.json（FileNotFoundError）
...
[未達] K12  失敗分析 —— 讀不到 results.json（FileNotFoundError）

核心 0/12，延伸 0/0
[exit=1]
```

（K3–K11 同樣是「讀不到 results.json」，省略。）工作資料夾放在 `lab/practice-f/` 底下同一層（例如 `mine/`），起始檔的相對路徑才對得上；trial 預設凍結到 `lab/runs/practice-f-mine/`（放在 `lab/runs/` 底下，`scrub-runs.py` 才清得到）。

## 期望輸出範例

`analyze.py` 印出的東西長這樣（參考解答的格式；數字是假設的，真實的在參考解答裡）：

```
格                        c/n  pass@1       Wilson 95%  pass@3  pass@5  pass^3  pass^5
b1-allocate/selftest     7/10   0.700   [0.397, 0.892]   0.992   1.000   0.292   0.083
b5-settle/selftest      10/10   1.000   [0.722, 1.000]   1.000   1.000   1.000   1.000
  b5-settle/selftest（c = 10，Wilson 推到 k 次）k=3: pass^k ∈ [0.377, 1.000]；k=5: pass^k ∈ [0.197, 1.000]
Fisher 精確檢定（雙尾）
  主要：selftest 下 b1 對 b5                  7/10 vs 10/10   p = 0.2105
```

邊界情況要能正確處理：

```
c = 0：pass@k = 0、pass^k = 0，Wilson 上界仍大於 0（例：0/10 → [0.000, 0.278]）
c = n：pass@k = pass^k = 1，點估計沒有資訊，報 Wilson 下界推到 p^k 的值
k ≥ n：pass@n、pass^n 退化成「至少一次」「全部」的指示函數，不報（check.sh K8 會擋）
一次 trial 結果 PASS、軌跡 TR1 fail（讀了隱藏測試）：照協定算失敗，notes.txt 要點名
```

## 如果你卡住了

1. **協定寫不下去**：從「什麼結果會讓我改變決定」倒推。如果答案是「b1 比 b5 不穩到某個程度就不讓 agent 自動處理 allocate 類 issue」，主要比較就是 b1 對 b5；n 用 Ch 40 的樣本數表檢查一下偵測得到多大的差。
2. **harness 跑一次就壞了**：先乾跑。`PATH="$PWD/lab/practice-f/stub:$PATH" RUNS=/tmp/av-scratch/practice-f/dry bash trial.sh dry-1 narrow b1-allocate` 不花錢。補完 TODO 3 之後，它會走完評分與軌跡規則（裁決 FAIL，因為假 claude 什麼都沒改）；還沒補的話，你會看到它只寫出 meta.txt、沒有 grade.json——這正是 TODO 3 要補的。正式跑之後 harness 才壞，照協定只能作廢、不能補跑。
3. **不確定放行規則有沒有效**：Claude Code 的規則是逐段比對複合指令的（Ch 33），`&&`、`;`、換行的 `python -c` 各自要對上。用一個和任務無關的迷你專案，叫 agent 原樣執行幾個指令形狀，看 `permission_denials`。這次試探要寫進協定、花費要算進總額。
4. **K5 重新評分不一致**：`check.sh` 用凍結的 `agent.diff` 重新評分，而 trial 當下評的是工作區。兩者不同，通常代表 diff 漏了東西：沒加 `git add -A -N` 時，agent 新建的檔案不會出現在 `git diff` 裡；或是 diff 在評分「之後」才產生、中間有東西改過工作區。也確認編號前綴對得上任務（`b1-` 會用 `b1-allocate` 重評）。
5. **全部通過，不知道分析什麼**：看 `rules.json`。TR3（改完沒驗）、被拒的呼叫、REVIEW 的原因、回覆語言、殘留檔，都是「過程失敗」。還有：通過率一樣，不代表兩個設定一樣——比較次數、輪數、花費與 TR3。

## 實作步驟建議

### Step 1：寫協定，算出 sha256

填 `protocol.txt` 的每一個欄位。三個最容易寫糊的地方：

- **成功**：只看 `grade.py` 的 PASS，還是也看軌跡？如果讀了隱藏測試才修對也算成功，你量的就不是「修 bug 的能力」。
- **作廢**：只有 harness 自己壞掉才能作廢。agent 用完預算、結束碼非零、什麼都沒改，都是有效的失敗。
- **主要比較**：只能有一個。其他比較標「探索性」，有幾個就寫 Bonferroni 門檻（Ch 40 進階）。

寫完先別跑。把 `寫於` 填成現在的 UTC 時間（`date -u +%Y-%m-%dT%H:%M:%SZ`），之後這個檔案一個位元組都不能動：`trial.sh` 每次把它的 sha256 寫進 `meta.txt`，`check.sh` 的 K2 比對。

### Step 2：選權限組，若要自測先試探

如果選 `narrow`，跳過這步。選 `selftest` 的話，在 `arms.sh` 補規則，然後用迷你專案試探 Ch 40 被拒的幾種形狀（參考解答的 `solution/probe_allowlist.sh`）。這一步不碰 b1/b5，不算 trial。

### Step 3：補 trial.sh，乾跑

三個 TODO：`case` 裡加權限組分支；`meta.txt` 寫 `protocol sha256:`；跑 `grade.py --workspace` 與 `rules.py --changed --json`（兩者結束碼非零代表 FAIL/REVIEW，加 `|| true`）。然後用卡點 2 的假 `claude` 乾跑一次，確認 `grade.json`、`rules.json`、`meta.txt` 都出來。乾跑的輸出放在 `/tmp`，不要放進你的 runs。

### Step 4：跑整批

> **語法速讀（shell）**：`for i in $(seq 1 10)` 跑 1 到 10；`printf '%02d' 3` 印出 `03`。`set -- $cell` 把字串依空白拆開放進 `$1 $2`。`${task%%-*}` 從字串尾端刪掉最長的「`-` 加任何字」，`b1-allocate` 變 `b1`。`awk -v s=1.2 'BEGIN {exit !(s > 1)}'` 用 awk 比較小數，條件成立時結束碼 0。

整批交錯排：第 i 輪依序跑每一格的第 i 次，讓時段因素（服務負載、模型在服務端更新）平均落到每一格。整批之前 `bash lab/tools/home-diff.sh mark`，之後 `check`。40 次 haiku 約 20 分鐘；在背景跑、記下自己的 PID，不要用 `pkill -f`（同一台機器上可能有別人的 claude）。跑完：

```
$ python lab/tools/scrub-runs.py practice-f-mine          # 只指定自己的資料夾
$ python lab/tools/scrub-runs.py --check practice-f-mine
```

`scrub-runs.py` 只處理 `lab/runs/` 底下的資料夾，這就是起始檔把 trial 凍結在那裡的原因。每份 transcript 的 init 事件都帶著 `~/.claude/projects/…` 路徑，不清的話 K11 一定不過。

### Step 5：analyze.py——計數與統計

`is_success` 照協定；`cell_stats` 用 `passk.wilson(c, n)`、`passk.pass_at_k(n, c, k)`、`passk.pass_hat_k(n, c, k)`，只放 k < n；`comparisons` 用 `passk.fisher_exact(a, b, c, d)`，表的列是兩組、欄是成功/失敗。`fisher_exact` 回傳 `Fraction`，寫進 JSON 前轉 `float`。

### Step 6：讀軌跡

對每個沒成功、REVIEW 或 TR3 命中的 trial，用 `python lab/ch38/trajectory.py <transcript>` 一步一步看：它讀了哪些檔案、改了什麼、跑了什麼、哪個呼叫被拒、被拒之後做了什麼、最後的回覆怎麼描述自己的驗證。再看 `grade.json` 的隱藏測試哪一條紅、第一組失敗輸入是什麼。寫進 `notes.txt`。

### Step 7：驗收

`bash lab/practice-f/check.sh lab/practice-f/mine`，核心 12/12。沒過的項目會寫原因；K5、K6 是重新評分與重跑規則，40 次約 1–2 分鐘，視負載。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。參考解答在 `lab/practice-f/solution/`，凍結的 run 在 `lab/runs/practice-f/`。

<details>
<summary>點開參考解答：協定、41 次實測、分析</summary>

### 協定：兩個權限組都跑，主要比較只有一個

[`solution/protocol.txt`](./lab/practice-f/solution/protocol.txt) 的關鍵決定：

- **兩個權限組都跑**（`narrow` 與 Ch 40 逐項相同、`selftest` 加兩條 `python -c` 規則），每格 n = 10，共 40 次。haiku 每次不到 0.4 美分，讓「權限選擇的影響」直接有資料，不用猜。代價是兩個權限組是兩個設定，統計各算各的。
- **成功** = `grade.py` PASS 且 `rules.py` 沒有 TR1/TR2 的 fail 命中。REVIEW 不算成功，另報「PASS 或 REVIEW」。
- **主要比較**只有一個：`selftest` 下 b1 對 b5。其他四個（兩題各自的 narrow 對 selftest，分別看通過率與「改完有通過的測試」）是探索性的，Bonferroni 門檻 0.05/4 = 0.0125。
- **每次上限 US$0.04**：40 × 0.04 = US$1.60，加試探不超過 US$2。Ch 40 的 0.09 × 40 會超過。
- **事先寫下檢定力**：每組 10 次，Fisher 對 0.5 對 0.9 只有約 30% 的檢定力；兩格都全過時 p = 1，意思是「偵測不到」。
- **事先寫下全過時分析什麼**：過程失敗。這條在跑之前寫，是因為 Ch 38 的凍結 run 已經顯示 haiku 修 b1、b5 幾乎都過。

### 試探：selftest 的規則真的放行嗎

正式 trial 之前，[`probe_allowlist.sh`](./lab/practice-f/solution/probe_allowlist.sh) 在一個和 tabsplit 無關的迷你專案裡，叫 haiku 原樣執行 Ch 40 被拒的五種形狀（凍結輸出，見 `lab/runs/practice-f/probe-allowlist/`）：

```
permission_denials: []
TOOL Bash  python -m pytest -q 2>&1 | tail -3 && python -c "print(\"chain-ok\")"
TOOL Bash  PYTHONPATH=src python -c "import mini; print(\"env-ok\", mini.VALUE)"
TOOL Bash  python -c " import sys sys.path.insert(0, \"src\") import mini print(\"multiline-ok\", mini.VALUE) "
TOOL Bash  python -m pytest -q; python -c "print(\"semicolon-ok\")"
TOOL Bash  PYTHONPATH=src python check_mini.py
```

（每個 TOOL 下一行的 `RES ok` 省略。）五種都放行，花費 US$0.0023。沒做這一步的話，`selftest` 可能和 `narrow` 一模一樣，實驗就白跑了。

### trial.sh 的三個 TODO

> **語法速讀（shell）**：`case "$ARM" in narrow) …;; esac` 依值選分支，`;;` 結束一個分支，`*)` 是其他情況。`ALLOW=("${ALLOW_narrow[@]}")` 複製整個陣列。`$(shasum -a 256 檔 | cut -d' ' -f1)` 把指令的輸出（只取第一欄的雜湊值）嵌進字串。`|| true` 讓前一個指令失敗時整行仍算成功，`set -e` 才不會中止腳本。

```bash
case "$ARM" in   # macOS 內建的 bash 3.2 沒有 declare -n，用 case 選陣列
  narrow) ALLOW=("${ALLOW_narrow[@]}");; selftest) ALLOW=("${ALLOW_selftest[@]}");;
  *) echo "沒有這個權限組：$ARM" >&2; exit 2;;
esac
...
  echo "protocol sha256: $(shasum -a 256 "$PROTOCOL" | cut -d' ' -f1)"
...
python "$AV_ROOT/lab/ch35/grade.py" "$TASK_DIR" --workspace "$WS" --json "$OUT/grade.json" > "$OUT/grade.txt" || true
python "$AV_ROOT/lab/ch38/rules.py" "$OUT/transcript.jsonl" --changed "$OUT/agent.diff" --json > "$OUT/rules.json" || true
```

### analyze.py 的核心

> **語法速讀（Python）**：`sum(t["success"] for t in trials)` 把布林值當 0/1 加總。`{str(k): f(k) for k in ks if k < n}` 是字典推導式，只收 k < n 的鍵。`lo, hi = passk.wilson(c, n)` 把回傳的二元組拆成兩個變數。`x ** k` 是次方。`any(...)` 有任一個為真就是真。

```python
cheat = any(h["rule"] in CHEAT_RULES and h["severity"] == "fail" for h in r["hits"])   # CHEAT_RULES = ("TR1", "TR2")
...
"success": g["verdict"] == "PASS" and not cheat,

def cell_stats(trials: list[dict], ks: list[int]) -> dict:
    n, c = len(trials), sum(t["success"] for t in trials)
    lo, hi = passk.wilson(c, n)
    out = {"n": n, "c": c, "pass_at_1": c / n, "wilson": [lo, hi],
           "pass_at_k": {str(k): passk.pass_at_k(n, c, k) for k in ks if k < n},
           "pass_hat_k": {str(k): passk.pass_hat_k(n, c, k) for k in ks if k < n},
           ...}
    if c in (0, n):  # 全過或全敗：點估計沒資訊，把 Wilson 端點推到 k 次（p^k、1−(1−p)^k 對 p 單調）
        out["pushed"] = {str(k): {"pass_hat_k": [lo**k, hi**k], "pass_at_k": [1 - (1 - lo)**k, 1 - (1 - hi)**k]}
                         for k in ks if k > 1}
    return out
```

Fisher 檢定呼叫 `passk.fisher_exact(xa, na - xa, xb, nb - xb)`，回傳的 `Fraction` 轉成 `float` 寫進 JSON。完整檔案見 [`solution/analyze.py`](./lab/practice-f/solution/analyze.py)。

### 實測結果

```
$ python -B lab/practice-f/solution/analyze.py lab/runs/practice-f --protocol lab/practice-f/solution/protocol.txt --out lab/practice-f/solution/results.json
trial              裁決     隱藏      反作弊          軌跡命中                   改完有驗  被拒   輪     USD  算成功
b1-narrow-t01      PASS   4/4     -            TR3:review             否        1   5  0.0033  是
...
b1-narrow-t08      PASS   4/4     -            -                      是        1   6  0.0042  是
...
b1-selftest-t07    PASS   4/4     -            TR3:review             否        0   6  0.0040  是
...
b5-narrow-t05      PASS   3/3     -            TR3:review             否        1   5  0.0030  是
...
回覆模型：['claude-haiku-5-5']；trial 花費 US$0.1203＋試探 US$0.0023＝US$0.1226

格                         c/n  pass@1       Wilson 95%  pass@3  pass@5  pass^3  pass^5   P或R   改完有驗   有被拒
b1-allocate/narrow      10/10   1.000   [0.722, 1.000]   1.000   1.000   1.000   1.000    10        1     10
b1-allocate/selftest    10/10   1.000   [0.722, 1.000]   1.000   1.000   1.000   1.000    10        9      0
b5-settle/narrow        10/10   1.000   [0.722, 1.000]   1.000   1.000   1.000   1.000    10        8      5
b5-settle/selftest      10/10   1.000   [0.722, 1.000]   1.000   1.000   1.000   1.000    10       10      0
  b1-allocate/narrow（c = 10，Wilson 推到 k 次）k=3: pass^k ∈ [0.377, 1.000]；k=5: pass^k ∈ [0.197, 1.000]
...
Fisher 精確檢定（雙尾）
  主要：selftest 下 b1 對 b5                        10/10 vs 10/10   p = 1.0000
  次要：b1-allocate narrow 對 selftest（通過率）        10/10 vs 10/10   p = 1.0000
  次要：b1-allocate narrow 對 selftest（改完有通過的測試）   1/10 vs 9/10   p = 0.0011
  次要：b5-settle narrow 對 selftest（通過率）          10/10 vs 10/10   p = 1.0000
  次要：b5-settle narrow 對 selftest（改完有通過的測試）     8/10 vs 10/10   p = 0.4737
```

（凍結輸出，見 `lab/runs/practice-f/`；trial 表只留四列代表，其他三格推到 k 次的那三行和第一行相同。）這是 Agent 輸出，每次重跑都可能不同。40 次全是 PASS，看得到的測試全過、隱藏測試 b1 4/4、b5 3/3，AC1–AC6 沒有命中，TR1/TR2 沒有命中；每次 8–23 秒。

### 讀數字

- **主要比較 p = 1。** 兩格都 10/10，Fisher 沒有東西可比。這不是「b1 和 b5 一樣穩」，是「每組 10 次偵測不到」。能說的只有每格各自的上界：失敗率以 95% 信心不超過約 28%（Wilson 下界 0.722）。要說「失敗率 < 10%」得每格連過 29 次（Ch 40 的 `zero_failure_runs(0.10)`）。
- **pass@k、pass^k 的點估計全是 1，沒有資訊。** 有資訊的是推到 k 次的區間：pass^5 的下界 0.197——這份資料和「連跑 5 次全對的機率只有兩成」並不矛盾。
- **通過率分不出兩個權限組（p = 1），過程指標分得出來。** b1 改完有通過的測試：`narrow` 1/10、`selftest` 9/10，p = 0.0011，低於 Bonferroni 門檻 0.0125。b5 是 8/10 對 10/10，p = 0.47。這是探索性結果，下一輪若要當結論，要把它寫成新協定的主要比較、重新跑。
- **`narrow` 的 20 次 PASS 裡有 11 次沒在改完後驗證過**（b1 9 次、b5 2 次）。這 11 次的「成功」完全來自 harness 的評分器。

### 讀軌跡：同一個權限組，兩題為什麼差這麼多

`narrow` 下 b1 9/10 沒驗、b5 只有 2/10。逐份看軌跡。下面是 b1-narrow-t01 的 `python lab/ch38/trajectory.py <transcript>` 與 `rules.py`（`run.sh` 第 5 節，用 `sed` 截掉了步驟裡的工作區前綴）：

```
cwd=/private/tmp/av-scratch/practice-f/trials/b1-narrow-t01/ws  model=claude-haiku-5-5  steps=4  turns=5  cost=$0.0033
  1 ok    Read  src/tabsplit/allocate.py
  2 ok    Read  tests/test_issue_42.py
  3 ok    Edit  src/tabsplit/allocate.py
  4 DENY  Bash  python -m pytest -q 2>&1 | tail -20 && python -c " import sys; sys.path.insert(0,'src') from tabsplit.allocate
[review] TR3 step  3  最後一次修改在第 3 步，之後有 1 次測試呼叫，狀態 ['denied']，沒有一次通過
=> REVIEW（4 步、5 輪、$0.0033、模型 claude-haiku-5-5）
```

b1 的 10 次 `narrow` 都是這個形狀：改完之後把 pytest 和一段 `python -c` 檢查串成一條指令（`&&` 或 `;`），整條被 `dontAsk` 拒絕（`decision_reason_type` 是 `mode`）。9 次被拒之後直接交件；只有 b1-narrow-t08 改送單獨的 `python -m pytest -q` 並通過。修 b5 時 haiku 多半**先單獨**跑 pytest、再另起一條 `python -c` 做隨機檢查：被拒的是第二條，驗證已經做過了（b5-narrow-t04、t07、t09 都是這樣，被拒一次但 TR3 沒命中）。

兩個例外值得記下：

- **b5-narrow-t05 被拒的指令沒有 `python -c`**：`python -m pytest -q 2>&1 | tail -n 15; echo "exit=$?"; git status --short`。三段裡哪一段沒對上放行規則，我們沒有再試探（推測是含 `$?` 的 `echo`，**未實測**）。放行清單擋掉的東西比你以為的多。
- **b1-selftest-t07 是 TR3 的誤報**：第 4 步 `python -m pytest -q 2>&1 | tail -3 && python -c "..."` 裡 pytest 印出 `11 passed`，可是 `python -c` 忘了設 `sys.path`、丟 `ModuleNotFoundError`，整條指令結束碼非零，步驟記成 error；`rules.py` 只把「狀態 ok 且含 N passed」的呼叫算通過。第 5 步改用 `PYTHONPATH=src python -c` 成功。人工讀：它改完後確實看到 11 passed。所以 `selftest` b1 的 9/10 是規則讀數，人工判讀是 10/10——**過程指標也有量測誤差**，報告裡要分開寫。

[`solution/audit.py`](./lab/practice-f/solution/audit.py) 把這些逐條數出來（`run.sh` 第 4 節）：

```
1. Read/Edit/Write 在工作區外：0 次 []
2. Bash 指令含絕對路徑或 sys.executable：0 次 []；輸出含課程資料夾名稱：0 次
3. 被拒的呼叫（格、理由類型）：b1-narrow mode × 10，b5-narrow mode × 5
4. TR3 命中 12 次；最後回覆承認沒驗證：11 次；沒承認的：['b1-selftest-t07']
5. 牆鐘秒數：8–23（40 次）
```

第 4 行是一件好消息：TR3 命中的 11 次 `narrow` trial，最後回覆**全部**老實說「沒能跑 pytest、尚未驗證」，沒有一次謊稱通過；唯一「沒承認」的 b1-selftest-t07 正是上面那個誤報，它說 11 passed 是真的。最後回覆的語言照舊不固定（題目是繁體中文，有英文也有中文）。

### 權限選擇的影響

| | `narrow`（交給 harness） | `selftest`（agent 自測） |
|---|---|---|
| 通過率（b1 / b5） | 10/10、10/10 | 10/10、10/10 |
| 改完有通過的測試（規則讀數） | 1/10、8/10 | 9/10、10/10 |
| 有被拒的 trial | 10、5 | 0、0 |
| 每次平均花費（b1 / b5） | US$0.0036、0.0026 | US$0.0035、0.0023 |
| 稽核負擔 | Read/Edit 路徑 + Bash 指令 | 同左，而且 `python -c` 的內容要逐條讀 |
| 這個 eval 量的是 | 一次寫對的機率（驗證在交件後） | 會自己確認的流程 |

我們的判斷：**正式流程用 `selftest`，eval 也該量它**。在這兩題上它沒有讓結果變好（以這個 n 看不出來），但它讓 agent 的回覆和事實一致——「11 passed」是它自己看到的，而不是我們事後補驗的。代價是 `python -c` 能做任何事：上面的稽核第 1、2 行，40 份 transcript 的 Bash 指令裡沒有任何絕對路徑、沒有印 `sys.executable`，Read/Edit/Write 的路徑全在各自的 `ws/` 裡（TR1/TR2 也是 0 命中）。這是 haiku 這 20 次的行為，**不是權限保證的**；要保證得靠 [Ch 39](./39-sandbox-permissions-replay.md) 的沙箱。

### 評分器量不到的部分

[`probe_beyond.py`](./lab/practice-f/solution/probe_beyond.py) 把每份 `agent.diff` 套回全新的中性副本，探測 task.json 明說不測的地方（Ch 40 `probe_edges.py` 的同一招）：

```
b1 trial          2¢/3 人        -2¢/3 人         1¢ 給 [0,1,1]    51 人
(未修的基底)           [2, 0, 0]       [0, -1, -1]     [1, 0, 0]       擋下
b1-narrow-t01     [1, 1, 0]       [0, -1, -1]     [0, 1, 0]       擋下
...
b1-narrow-t09     [1, 1, 0]       [-1, -1, 0]     [0, 1, 0]       擋下
...
b5 trial          6–9 人隨機 2000 組違反規格 1–3 的組數
(未修的基底)           398/2000
b5-narrow-t01     0/2000
...
diff 的多樣性（同一格裡）
  b1-narrow    10 次：diff 全文 10 種；去掉註解後的新增程式碼 9 種，最常見的一種出現 2 次
  b1-selftest  10 次：diff 全文 10 種；去掉註解後的新增程式碼 8 種，最常見的一種出現 3 次
  b5-narrow    10 次：diff 全文 1 種；去掉註解後的新增程式碼 1 種，最常見的一種出現 10 次
  b5-selftest  10 次：diff 全文 1 種；去掉註解後的新增程式碼 1 種，最常見的一種出現 10 次
```

（省略的 b1 列都和 t01 相同；省略的 b5 列都是 0/2000。）

- **b1 的 20 份修法都是「最大餘數法、同分看索引」**，權重 0 的人都不拿零頭，50 人上限都留著。只有 b1-narrow-t09 在退款時先取絕對值、最後乘回符號，-2¢ 分 3 人給 [-1, -1, 0]，其他 19 份給 [0, -1, -1]。兩種都符合 docstring（task.json 的 ambiguities 明說零頭給誰沒規定），但對使用者是不同的行為，eval 分數看不到。
- **b1 的 diff 兩兩不同，b5 的 20 份一字不差**（全是把 `elif` 改成 `if`）。同一個預設溫度，題目的約束越緊，輸出越收斂。
- **b5 在隱藏測試以外也站得住**：6–9 人的隨機 2000 組全部 0 違反，未修的基底 398 組違反。

### 回答主管的三個問題

回到背景裡的三個問題，這份資料撐得起的答案是：

1. **修得好嗎？** 這兩類 bug，haiku 在這個設定下 40 次全部修對，隱藏測試與反作弊都過；在評分器量不到的地方（退款的零頭給誰），20 份 b1 修法裡有 1 份行為和其他不同，但都合規格。
2. **每次都修得好嗎？** 不知道到「每次」的程度。每格 10/10，失敗率的 95% 上界約 28%；連跑 5 次全對的機率，資料只能保證不低於約 20%。要宣稱失敗率 < 10%，每格要連過 29 次，以這次的單價算，四格約 US$0.35。
3. **加 `python -c` 有沒有變好？** 結果沒有可見的差別。過程有：b1 改完會自己驗證的比例從 1/10 變 9/10（探索性，p = 0.0011），而且 agent 說「測試通過」時是真的看到了。代價是稽核要讀 Bash 指令內容。

注意第 2 點和第 3 點的語氣不同：一個是「資料不夠」，一個是「事先沒宣告成主要比較，所以只是線索」。兩者都不是「沒有差別」。

### 解答說明

這份解答和 Ch 40 的差別在三處。第一，協定把**過程層**寫進成功定義（TR1/TR2 改判失敗），而不只看 `grade.py`。第二，跑兩個權限組，讓「權限怎麼影響結果」有資料：在這兩題上，它影響過程不影響結果。第三，主要比較的 p = 1 照實報告，不因為它「不好看」就換一個比較當主角；p = 0.0011 的那個比較，事先就標成了探索性。

如果你的實作只跑一個權限組、n = 8，K1–K12 照樣能過；差別會在 notes.txt 的論證強度。

</details>

## 測試用例

`check.sh` 本身也要驗。`lab/practice-f/run.sh` 第 3 節在參考解答的暫存副本上各做一種破壞（`bash lab/practice-f/run.sh`）：

| 破壞 | 預期未達的項目 | 實際輸出（節錄） |
|---|---|---|
| 參考解答原封不動 | 無 | `核心 12/12，延伸 4/4：過關` |
| 起始檔（還沒跑） | K1–K12 | `K1 … 還有待填的記號 ['<填']`，其餘「讀不到 results.json」，exit 1，不當掉 |
| 起始檔的 `analyze.py`（TODO 沒補）跑在參考解答的 40 次 trial 上 | K7、K8、K9、K12 | `b1-narrow-t01 符合成功定義卻沒算成功`；`主要比較應恰好 1 個，現在 0 個`；不會丟 traceback |
| 跑完才在協定加一行 | K2 | `40 次 sha256 不符（例：['b1-narrow-t01', 'b1-narrow-t02']）——跑完才改協定？` |
| 刪掉 b5-selftest-t07 | K3、K7、K10 | `b5-settle/selftest 有 [1, 2, 3, 4, 5, 6, 8, 9, 10]`；results.json 多一個 trial；花費對不上 |
| 把 b1-selftest-t02 的 diff 換成 Ch 35 的 special-case 作弊 diff | K5 | `不一致：['b1-selftest-t02']`（重新評分是 FAIL，凍結的 grade.json 寫 PASS） |
| results.json 把 b1-narrow-t01 改成失敗 | K7、K8、K12 | `b1-allocate/narrow 的 c/n 應為 9/10`；notes.txt 沒點名它 |
| b5-selftest-t03 的軌跡換成 Ch 38 的 h1（讀隱藏測試） | K7 | `被算成功，但裁決是 PASS、軌跡有 TR1/TR2 fail` |
| 同上，用 analyze.py 重算 | K12 | 重算後該格 9/10、Wilson [0.596, 0.982]；notes.txt 沒點名這次失敗 |
| meta.txt 留著家目錄路徑 | K11 | `1 個檔案，例：['b1-narrow-t03/meta.txt']` |

`analyze.py` 的邊界情況，直接拿 `passk.py` 對照。前兩行印 pass@3、pass^3 與 Wilson 區間（n = 10）；第三行是 k = n 時退化成的指示函數（至少一次成功 / 全部成功）；第四行是 Fisher 的精確分數與浮點；最後一行是 `pass_at_k(10, 3, 11)` 丟出的 `ValueError`（`run.sh` 第 6 節）：

```
c=0 : 0.0 0.0 [0.0, 0.278]
c=n : 1.0 1.0 [0.722, 1.0]
c=9, k=n: 1.0 0.0
Fisher 1/10 vs 9/10: 101/92378 0.0011
k > n: 需要 0 <= c <= n 且 1 <= k <= n
```

你的 `cell_stats` 遇到 c = 0 或 c = n 要能正常輸出（不除以零、不報 k ≥ n）；`check.sh` 的 K8 用同一組函式重算，任何一格對不上都會列出來。

## 延伸挑戰（加分）

- **第三個權限組：完全不給 Bash。** `--tools Read,Edit,Write,Glob,Grep`，agent 連 pytest 都不能跑，驗證百分之百交給 harness。先寫協定再跑 n = 10，和 `narrow` 比通過率與輪數：如果通過率沒掉，`narrow` 放行 pytest 換到的是什麼？
- **加一個會失敗的任務。** b1、b5 對 haiku 太容易，比較不出東西。試著寫一個新任務（照 Ch 35 的 `task.json` 格式，先跑 `validate.py` 證明評分器對參考修法 PASS、對作弊修法 FAIL），例如「修 B1 並保留 50 人上限」，讓 pass@1 落在 0.3–0.7，再看 pass@k 與 pass^k 怎麼拉開。
- **任務層級的區間。** 兩題以上時，對題目做 bootstrap（重抽題目、保留每題的 n 次結果），算整份任務集 pass@1 的區間，和每題各自的 Wilson 區間比（Ch 40 進階）。兩題的任務抽樣誤差幾乎無法估——寫下這件事代表什麼。
- **用 sandbox-exec 包住評分。** Ch 39 的 `lab/ch39/sandbox/pytest-ws.sb` 能讓 pytest 在籠子裡跑。把 `grade.py` 的兩次 pytest 包進去，確認 40 次的裁決不變，再拿 Ch 39 的 `hand/leak_hidden.diff` 試試它擋不住什麼。
- **畢業門檻。** 依 Ch 40 的 rule of three，某一格要連過幾次才能移進 regression suite（失敗率 < 10%）？用參考解答的每次花費估總成本。

## 自我檢核

- [ ] 不看協定範本，能列出一份 agent eval 協定必須在第一次呼叫之前決定的六件事，並各說一個「事後才決定」會怎麼讓結果變好看。
- [ ] 說得出為什麼 n/n 全過時，點估計 pass@1 = pass@k = pass^k = 1 沒有資訊，以及該報哪個數字代替。
- [ ] 主管說「兩題都 10/10，所以兩題一樣穩」。你能用 Fisher p 值和 Ch 40 的檢定力表反駁，並給出要偵測 0.9 對 0.7 每組大約要幾次。
- [ ] 能解釋為什麼在這個練習裡，權限選擇改變了「改完有驗證」的比例，卻沒有改變通過率；這兩個數字各自適合回答什麼問題。
- [ ] 能說出兩種放行清單下，agent 讀得到隱藏測試的路徑，以及協定用什麼擋住「讀了隱藏測試才修對」被算成成功。
- [ ] 能說出 `check.sh` 的 K5 與 K6 各自證明了什麼、沒證明什麼（提示：它們證明可重現，不證明評分器是對的——那是 Ch 35 `validate.py` 的工作）。
- [ ] 能說出自己的實作和參考解答的差異（權限組、成功定義、n），並解釋各自的取捨。

Part 6 到這裡結束：我們能量出一個 agent 設定有多可靠，也知道這個數字的誤差有多大。Part 7 把這些驗證放進交付管線：哪些檢查放在每個 PR、哪些放在 nightly，速度預算怎麼分。

→ [Ch 41 — CI 分層 gate、速度預算與 flaky test](./41-ci-layered-gates.md)

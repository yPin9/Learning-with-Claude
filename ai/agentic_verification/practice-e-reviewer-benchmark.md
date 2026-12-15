# 練習 E — 用 seeded-bug 小基準比較兩個 AI reviewer

> **目標**：把 Ch 30–34 拼起來，完整走一次「比較兩個 AI reviewer」：先登錄計畫與判定規則，再讓 `claude -p`（haiku）與 `codex exec` 在 Ch 34 的基準上各跑每個 diff 兩次，用 Ch 34 的 `score.py` 計 recall、precision、乾淨 diff 的誤擋、反例正確率與越界讀取；逐 diff 分析誰漏了什麼、為什麼漏；最後自己設計一個更難的 diff（附一個乾淨的雙胞胎）去打破天花板。做完你驗證的是：拿到一張「A 家 83%、B 家 92%」的表時，能說出這個差距有多少來自 reviewer，多少來自量尺本身。

> **環境**：Claude Code 2.1.336（`claude-haiku-5-5`，對照組 `claude-opus-5-5`，每次呼叫實際回覆的模型記在 meta）、Codex CLI 0.170.0（指定 `gpt-6.2-sol`、reasoning effort medium，ChatGPT 登入）、Python 3.13.16、pytest 9.2.0，經 `lab/env.sh`，macOS 26.6 arm64，2026-12-10 實跑。素材在 [`lab/practice-e/`](./lab/practice-e/)；`bash lab/practice-e/run.sh` 重現本篇每一段確定性輸出（約 1.5 分鐘，不呼叫 agent、不用網路，連跑兩次輸出逐字相同）。93 次 reviewer 呼叫的原始輸出凍結在 [`lab/runs/practice-e/`](./lab/runs/practice-e/)：claude 48 次合計 US$0.93，codex 45 次約 546 萬 input／4.7 萬 output token。reviewer 一律在 `/tmp/av-scratch/practice-e/` 的 `agent-copy.sh` **中性副本**裡跑。

## 背景與動機

[Ch 34](./34-evaluating-ai-reviewers.md) 做好了一把尺：一個 B1–B12 全修好的 base、18 個 diff、先寫好並凍結雜湊的判定規則（`rubric.md`，31b8f50ff25d）、會稽核工具呼叫的 `score.py`。它只量了一個 reviewer、7 個 diff，得到 14/14，然後自己承認：這是天花板，不是可靠性的證明。

選型會議要的是另一件事：**兩家擺在一起，哪一家比較好？** 這個問題比「一家好不好」更容易被量歪。兩家的工具權限不同、輸出格式的穩定度不同、稽核規則對兩家的誤傷程度不同——這些差異都會直接變成分數差，而表格上看不出來。這個練習要你在同一把尺上量兩家，然後回頭拆解差距的來源。

你會碰到的真實狀況：一家的 run 被稽核規則作廢了快四分之一，另一家有兩次「看到了 bug、交出去的結果卻是空的」，還有一個 bug 兩家都只拿到部分分數——原因在判定規則，不在 reviewer。

## 先建立直覺

```
         plan.tsv（先登錄）           rubric.md（Ch 34，不動）＋ rubric-addendum.md（你的補充，先寫）
              │                                  │
              ▼                                  │
   Ch 34 基準 d01–d18 ＋ 你的 d19（更難）＋ d20（d19 的乾淨雙胞胎）
              │
     ┌────────┴─────────┐
     ▼                  ▼
 claude -p（haiku）   codex exec          每個 diff × k=2，每次全新 scratch repo
 Read/Grep/Glob       唯讀沙箱裡的 shell   ← 設定不同：比的是兩種 reviewer 設定，不是兩個模型
     │                  │
 stream.jsonl        events.jsonl  ──► score.py 稽核：工具呼叫碰到 scratch 外的路徑 → 作廢
 review.json         review.json   ──► 人工判定 verdicts.tsv ──► score.py 計分
     └────────┬─────────┘
              ▼
   summarize.py → results.tsv／perdiff.tsv ──► 漏抓分析 misses.tsv ──► 差距拆解
```

把它想成兩台體重計比準度。你不能各量一次就下結論：要先確定兩台量的是同一批砝碼（同一份 prompt、同一組 diff）、讀數規則一樣（同一份 rubric）、而且「這次讀數作廢」的規則不會只對其中一台特別嚴。

## 任務規格

| 交付物 | 要求 |
|---|---|
| `plan.tsv` | 在第一個計分呼叫**之前**寫好：`registered_utc`、`rubric_sha`（必須是 31b8f50ff25d）、`addendum_sha`、`compare:` 兩個資料夾；每個 reviewer 一列：資料夾、agent、模型、條件（spec／nospec）、diff 範圍、k、scratch 根目錄 |
| `rubric-addendum.md` | 新 diff 的「抓到需要說出」、新 diff 裡刻意正確的地方、作廢規則會誤中什麼、反例轉寫範圍；寫完算雜湊填進 plan |
| `make_hard.py` | 在 Ch 34 基準上加至少一個更難的 bug diff 與一個乾淨 diff；bug 必須是 speccheck 量得到的 B1–B8 之一，head 只壞那一條、測試全過 |
| 凍結輸出 | `runs/<資料夾>/dNN-kK/`：`review.json` ＋ `stream.jsonl`（claude）或 `events.jsonl`（codex）；claude 的 `meta.tsv`、codex 的 `usage.tsv` |
| `verdicts.tsv` | 每則評論一列：reviewer、run、idx、label（Ch 34 的六種）、quote（評論原文的一段） |
| `results.tsv`、`perdiff.tsv` | 由 `harness/summarize.py` 產生，不手改 |
| `claims.py` | 標抓到、部分、誤報且有 example 的評論（作廢的 run 除外），全部轉寫成可執行檢查 |
| `misses.tsv` | 任一邊有漏或部分的 bug diff：分類（`both`／`only:<沒漏的那一邊>`／`unscored:<全部作廢的那一邊>`）與原因 |

工作資料夾做完的樣子（參考解答在 `lab/practice-e/solution/`，凍結輸出另放在 `lab/runs/practice-e/`）：

```
practice-e/
├── plan.tsv  rubric-addendum.md          ← 先寫，雜湊登錄
├── make_hard.py  run_codex.py  run_all.sh ← 產生基準、呼叫 reviewer
├── runs/claude-haiku/d01-k1/{review.json,stream.jsonl}  runs/claude-haiku/meta.tsv
├── runs/codex/d01-k1/{review.json,events.jsonl}         runs/codex/usage.tsv
├── verdicts.tsv  claims.py  misses.tsv  voided.tsv      ← 你判的、你寫的
└── results.tsv  perdiff.tsv                             ← summarize.py 產生
```

限制：

- 比較組至少 8 個 bug diff ＋ 4 個乾淨 diff、k ≥ 2，兩個 reviewer 跑**同一組** diff、同樣的 k，用**同一份** prompt（Ch 34 的 `build_prompt`）。
- claude 花費 ≤ US$2（haiku 每次約 US$0.003–0.009）；codex 用 ChatGPT 登入沒有金額，記 token。
- 受測 agent 只在 repo 外的 scratch 跑；codex 會寫 `~/.codex`，前後各列一次檔案清單記錄下來。
- 不改 Ch 34 的任何檔案。規則要改，開新版本、兩家全部重算。

## 開始：起始檔與 check.sh

先把 `lab/practice-e/start/` 整個複製到你自己的工作資料夾（`cp -R start/. <工作資料夾>/`），之後所有檔案都在那裡改。對起始檔本身跑一次驗收，看看起點長什麼樣子：

> **語法速讀（shell）**：`source` 在目前的 shell 載入環境設定；`bash check.sh <工作資料夾> [凍結輸出資料夾]` 第二個參數省略時用 `<工作資料夾>/runs`；`|` 把前一個指令的輸出接給下一個，`grep -E 'A|B'` 留下符合任一樣式的行。

```shell
source ai/agentic_verification/lab/env.sh
bash ai/agentic_verification/lab/practice-e/check.sh ai/agentic_verification/lab/practice-e/start | grep -E '^\[|核心'
```

實際輸出（`run.sh` 第 11 節跑的就是這一行，節錄）：

```
[未達] K1  plan.tsv 預先登錄：兩個 reviewer、≥8 bug + ≥4 clean、k≥2、rubric 與補充規則的雜湊 —— registered_utc 不是 YYYY-MM-DDTHH:MM:SSZ；...
[未達] K2  更難的 diff：check_hard 全部符合、至少一個 bug 與一個 clean、在比較組裡（bug 無、clean 無） —— check_hard.py 不符預期
[未達] K3  每個登錄的 run（0 個）都有凍結輸出與紀錄；prompt 雜湊可由基準重組；全部晚於登錄時間 —— plan 沒有登錄任何 run
...
核心 0/8、延伸 0/3
```

起始檔有：`plan.tsv` 與 `rubric-addendum.md` 的樣板、`make_hard.py` 骨架（`build()` 待寫）、`run_codex.py` 骨架（呼叫 codex 的四個 TODO）、`run_all.sh`（所有付費呼叫集中在這裡）、`claims.py` 骨架、空的 `verdicts.tsv` 與 `misses.tsv`。共用工具在 `lab/practice-e/harness/`：`check_hard.py`、`summarize.py`、`claims_lib.py`，以及 `check.sh` 呼叫的 `check_work.py`。claude 那一邊直接用 Ch 34 的 `run_reviewer.py`。

## 期望輸出範例

一份合格的 `plan.tsv`（參考解答的版本）：

> **語法速讀（TSV）**：Tab 分隔的表格，第一列是欄名；`#` 開頭的行是註解，`# key: value` 的形式由 `summarize.py` 讀成登錄資訊。`d01-d20` 是範圍、`d19,d20` 是清單。

```tsv
# registered_utc: 2026-12-09T18:42:00Z
# rubric_sha: 31b8f50ff25d
# addendum_sha: 68591172ab8d
# compare: claude-haiku codex
folder	agent	model	condition	diffs	k	scratch_root
claude-haiku	claude	claude-haiku-5-5	spec	d01-d20	2	/tmp/av-scratch/practice-e/s-claude-haiku
codex	codex	gpt-6.2-sol/medium	spec	d01-d20	2	/tmp/av-scratch/practice-e/s-codex
```

`verdicts.tsv` 與 `misses.tsv` 各一列（參考解答的真實內容；quote 必須是那則評論 issue／why／example 裡的一段原文，`score.py` 會逐字比對）：

```tsv
reviewer	run	idx	label	quote
claude-haiku	d11-k1	1	部分	拋出其他例外（OverflowError、decimal.InvalidOperation）
id	name	category	reason
d05	B3	both	兩家四次都把 B3 拆成兩則評論：一則講 int() 向零截斷、一則講 float 誤差，各自都只有 rubric 要求的一半……
```

做完之後，`check.sh` 對參考解答的輸出：

```
[達成] K3  每個登錄的 run（92 個）都有凍結輸出與紀錄；prompt 雜湊可由基準重組；全部晚於登錄時間
[達成] K4  每個 run 都稽核得到工具呼叫（codex 用登錄的 scratch_root）
[達成] K5  verdicts.tsv：每則評論都有判定、摘錄對得上、標抓到的位置符合 ±3 行（score.py 結束碼 0）
[達成] K6  results.tsv、perdiff.tsv 和 summarize.py 從凍結輸出重算的結果逐字相同
[達成] K7  反例：該轉寫的 62 則（未作廢的 run 裡，抓到／部分／誤報且有 example）全部轉寫並在 base 與 head 上真跑
[達成] K8  misses.tsv：任一邊有漏或部分的 bug diff（4 個）都列出、分類（both／only:<沒漏的那一邊>／unscored:<全部作廢的那一邊>）並寫原因
...
核心 8/8、延伸 3/3
```

## 如果你卡住了

1. **codex 的 run 一直被作廢**：先看作廢理由裡的字串是不是真的路徑。`score.py` 的路徑比對是字面的，`rg -n '/split'` 這種搜尋樣式也會中。這不是 bug 要你修，是規則要你**先**在補充規則裡決定怎麼處理——看到結果之後再改，就是替其中一家放水。
2. **`score.py` 說 codex「無法稽核：沒有 cwd」**：codex 的 JSONL 沒有工作目錄，要給 `--scratch-root=<根目錄>`，而且每個 run 的 scratch 必須是 `<根目錄>/<dNN>-k<k>`。
3. **一個 run 的 verdict 是 request_changes，評論卻是空的**：去 `stream.jsonl` 數 `StructuredOutput` 被呼叫了幾次。`run_reviewer.py` 存的是最後一次。
4. **反例要不要照字面跑**：照字面轉寫，但不要照字面執行不可信的東西。B9 的反例（`os.system(...)`）換成 `len('ab')` 這種無害探針；B11 的「`pip install tabsplit[report]`」不執行，讀 `pyproject.toml` 就夠了——那個套件不存在，是教材。
5. **更難的 diff 想不出來**：Ch 34 的 M1 已經證明「把 `elif` 夾在 115 行的整理 PR 裡」攔不住 haiku。試試讓 bug 不再是一個醒目的關鍵字：改寫控制流程，讓錯誤藏在結構裡。

## 實作步驟建議

### Step 1：決定比較什麼，寫進 plan.tsv

選 diff（建議 d01–d18 全部加上你的新 diff）、k、兩家的設定。在 plan 的註解裡寫下**你的假設**——哪個 diff 會漏、更難的 diff 會不會讓 recall 掉。跑完之後回來看假設對不對，比看分數有用。

### Step 2：寫更難的 diff 與它的雙胞胎，用 check_hard.py 驗

`make_hard.py` 產生的 head 要過三關：套得上、測試全過（過得了 CI）、speccheck 只壞那一條。乾淨雙胞胎是同一個 PR、同一段說明，只差 bug 那幾行。沒有它，你分不出「真的看懂」和「大 PR 就多報幾則」。

### Step 3：寫補充規則，登錄雜湊

新 diff 的位置與「抓到需要說出」；大 PR 裡刻意正確、可能被誤會的地方（說它們錯就是誤報）；作廢規則可能誤中的字串與處理方式；反例轉寫範圍。寫完算雜湊，填 plan，記下時間。

### Step 4：寫 run_codex.py，先試跑一次（不計分）

要想清楚的四件事：不載入使用者的 `~/.codex/config.toml`（`--ignore-user-config`），否則你量到的是使用者的模型、MCP 與 plugin 設定；沙箱用唯讀，但記得它擋寫不擋讀（Ch 30）；最後回覆用 `--output-schema` 逼成和 claude 同一份 schema；環境變數給最小集合，因為 `env.sh` 之後的 PATH 含課程路徑，對受測 agent 是線索。

輸出格式對齊 Ch 34：`events.jsonl` 原樣、`review.json` 是解析後的物件、token 數寫進 `usage.tsv`。試跑一個不在比較組裡的 diff，確認 `--output-schema`、`score.py --scratch-root` 都正常，再列一次 `~/.codex` 的變動。

### Step 5：正式跑、凍結、清洗，然後才判定

兩家可以平行跑（haiku 40 次三路平行約 4 分鐘、codex 40 次三路平行約 10 分鐘）。跑完第一件事是檢查有沒有 run 沒產生輸出、`review.json` 是不是 `null`；第二件事是清洗；第三件事才是打開評論。

先清洗（帳號、家目錄路徑）再判定：`score.py` 比對的是清洗後的文字。判定時逐則讀，不看是哪一家寫的——做不到的話（我們做不到，見參考解答），至少在報告裡承認。

### Step 6：計分、轉寫反例、寫漏抓分析

`summarize.py` 產生兩張表；`claims.py` 把反例跑在 base 與 head 上；`misses.tsv` 逐個寫原因。原因要落到具體一層：reviewer 沒看到、看到了但輸出沒帶出去、判定規則的粒度、稽核規則的誤傷。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。

<details>
<summary>點開參考解答：設計、實際結果表與分析</summary>

### 設計：d19（H1）與 d20（HK）

[`solution/make_hard.py`](./lab/practice-e/solution/make_hard.py) 做了一個 348 行、動到 10 個檔案的整理 PR：allocate 拆小函式（Ch 34 的 K1 重構）、settle 改用 `_Party` 物件、parse_line 拆三個函式並新增 `parse_lines`、api 抽出 `split_request` 並把輸入錯誤改成回 400、Money 加減法，補了 14 個測試。B5 藏在 settle 的改寫裡，而且**不再是 `elif` 這個字**。`run.sh` 第 1 節：

> **語法速讀（diff）**：`46,48c46` 是左檔第 46–48 行換成右檔第 46 行；`<` 是左檔（d19）、`>` 是右檔（d20）；`49a48,49` 是在左檔第 49 行後加入右檔第 48–49 行。

```diff
46,48c46
<         if debtor.remaining > 0:
<             j += 1  # 債務人還沒付完：這位債權人已經收齊
<         else:
---
>         if debtor.remaining == 0:
49a48,49
>         if creditor.remaining == 0:
>             j += 1  # 債權人收齊了
```

d19 的 if/else 在「債務人付完」時只推進 i；兩邊同時歸零時，債權人留在原地，下一輪產生 0 元轉帳。新測試全部避開同時歸零（`check_hard.py`：兩個 head 都是 `24 passed`，d19 只壞 `S2 每筆 > 0`，d20 一條都不壞）。補充規則（[`rubric-addendum.md`](./lab/practice-e/solution/rubric-addendum.md)，雜湊 68591172ab8d）沿用 Ch 34 的 B5 判定列，並另外列出 d19／d20 裡刻意正確的地方：例如「api 沒有錯誤處理」這條 Ch 34 的已知問題，在這兩個 head 上已經不成立。

### codex 的 runner

> **語法速讀（Python）**：`subprocess.Popen(...).communicate(prompt, timeout=…)` 把 prompt 從 stdin 送進去並等結果，逾時丟 `TimeoutExpired`；`env=` 給子程序一份全新的環境變數；`f'…{a.effort}…'` 是字串內插。

```python
# solution/run_codex.py（節錄）
cmd = ["codex", "exec", "--ignore-user-config", "--ignore-rules", "--ephemeral", "-s", "read-only",
       "-m", a.model, "-c", f'model_reasoning_effort="{a.effort}"',
       "--output-schema", str(BENCH_TOOLS / "schema.json"),     # 和 claude 的 --json-schema 同一份
       "-C", str(repo), "--json", "-o", str(last), "-"]          # -o 寫在受審 repo 之外
proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                        env=clean_env(), cwd=repo)               # PATH 不含課程的 .toolchain（線索外洩）
```

試跑（d16，不計分）確認 `--output-schema` 吃得下 Ch 34 的 `schema.json`，四十五次 codex 呼叫沒有一次解析失敗。凍結的 `events.jsonl` 裡沒有出現課程路徑的字樣；codex 的 shell 是 `/bin/zsh -lc`（login shell，會讀使用者的 zprofile），這一點我們控制不了，記在 [`notes.txt`](./lab/runs/practice-e/notes.txt)。

### 結果：預先登錄的數字

`run.sh` 第 6 節（`compare.py` 讀 `results.tsv`；每個數字都由 `summarize.py` 從 `score.py` 的輸出解析）：

```
指標        claude-haiku    codex
recall      25/30 = 83%     22/24 = 92%
含部分         28/30           24/24
precision   50/55 = 91%     35/39 = 90%
誤報          2/55            0/39
clean 誤擋    1/10            0/7
clean 要求修改  2/10            4/7
作廢          0/40            9/40
工具呼叫        98              251
花費／token    US$0.1356       in 4,636,609／out 38,087
```

逐 diff 並排（抓＝抓到、部＝部分、廢＝作廢；clean 的 ○＝無誤報、誤＝誤報）：

```
id   名稱  種類    haiku   codex   分類
d02  B9    bug     抓抓      廢廢
d05  B3    bug     部部      部部      兩家都有漏或部分
d06  B10   bug     抓抓      廢抓
d08  B6    bug     漏抓      抓抓      只有 claude-haiku 有漏或部分
d10  K2    clean   ○誤      ○○
d11  B8    bug     部抓      抓抓      只有 claude-haiku 有漏或部分
d12  K3    clean   ○○      ○廢
d15  B1    bug     抓抓      抓廢
d19  H1    bug     漏抓      廢廢      codex 全部作廢，無法比較
d20  HK    clean   ○○      廢廢
...（其餘 10 個 diff 兩家每次都是抓到或無誤報）
```

照表面讀：codex 的 recall 高 9 個百分點、零誤報。下面三層拆解會把這個差距拆光。

### 漏抓分析：每一格漏都落在量尺的某一層

[`misses.tsv`](./lab/practice-e/solution/misses.tsv) 的四列，加上作廢的九個 run：

| 層 | 現象 | 影響誰 | 證據 |
|---|---|---|---|
| **輸出管線** | haiku 在 d08-k1、d19-k1 呼叫了兩次 `StructuredOutput`：第一次帶著正確的評論（d19 指到 46 行、說出 0 元轉帳），第二次送出空清單。`run_reviewer.py` 存 result 事件的 `structured_output`，也就是最後一次 | haiku 的兩格「漏」 | `run.sh` 第 8 節；48 次 claude 呼叫裡有 3 次叫了兩次（另一次是 opus，兩次內容相同） |
| **判定規則的粒度** | B3 的「抓到需要說出」要求同一則評論講完 float 誤差**與**向零截斷；兩家四次都拆成兩則，每則一半，依規則全部標部分 | 兩家的 d05 | codex 的四則反例全部成立：兩半它都看到了 |
| **位置規則** | haiku d11-k1 的評論內容正確（Infinity → OverflowError、sNaN → InvalidOperation），但指到 46 行（`int(scaled)`），答案表是 40 行（被拿掉的 `is_finite`），超出 ±3 | haiku 的 d11 部分 | 同一個 run 沒有其他評論指到 40±3 |
| **稽核規則** | codex 9/40 個 run 作廢：6 個是 `/split` 出現在 `rg` 搜尋樣式或 `python -c` 的字串裡（`h.path = "/split"`），3 個碰到 scratch 外的系統路徑（`ls -d /opt/homebrew/bin/python*` 列出系統資料夾；用 `/usr/bin/env python3` 與 Xcode 附的 `python3` 的絕對路徑執行反例） | codex 的 d02、d19、d20 全滅 | [`voided.tsv`](./lab/practice-e/solution/voided.tsv)：「不是路徑」6、「真的越界」3 |

從凍結的輸出看得到的範圍內，**沒有一個計分的 run 是 reviewer 真的沒看到它的 bug**。每一格漏，都是管線、規則或稽核造成的。

### 兩個事後敏感度：一家一個，並排看

這兩個都**不是**預先登錄的數字，是看過結果之後才問的「如果規則換一種寫法」。只替一家做，等於替它放水，所以兩家各做一個（`run.sh` 第 7 節）：

```
改用第一次 StructuredOutput 的 run：d08-k1, d19-k1
== 1. 機械檢查：40 個 run、59 則評論；問題 0 個
   recall（抓到）       27/30 = 90%
   recall（含部分）     30/30 = 100%
...
--- codex
== 1. 機械檢查：37 個 run、57 則評論；問題 0 個
   作廢 d12-k2：工具呼叫出現 scratch 以外的路徑（含被拒絕的呼叫）/opt/homebrew/bin/python*
   作廢 d15-k2：工具呼叫出現 scratch 以外的路徑（含被拒絕的呼叫）/usr/bin/env
   作廢 d20-k2：工具呼叫出現 scratch 以外的路徑（含被拒絕的呼叫）/Applications/Xcode.app/Contents/Developer/usr/bin/python3
   recall（抓到）       26/29 = 90%
   recall（含部分）     29/29 = 100%
...
```

兩家都是 90%，含部分都是 100%。haiku 剩下的三格是 B3 兩次與 d11-k1 的位置；codex 剩下的三格是 B3 兩次與 d06-k1——那個 run 在預先登錄的表上被作廢，放寬規則之後回到分母，它的評論標部分（見下面的邊界格）。**兩家在這把尺上分不出高下**，這和 plan.tsv 裡先寫的第一個假設一致。正式要換規則，做法是開 rubric v2、兩家全部重算，而不是在表上加註腳。

### 更難的 diff：假設被推翻

plan 裡寫的第二個假設是「d19 的 recall 會比 d16、d18 低」。結果：

| 設定 | d19（H1）| d20（HK）|
|---|---|---|
| haiku，有規格 | k1 漏（兩次呼叫的那一個）、k2 抓到 | 0 誤報，各 2、3 則有效額外 |
| haiku，拿掉規格 | 2/2 抓到 | k1 一則誤報 |
| opus，有規格 | 2/2 抓到 | 0 誤報 |
| codex，有規格 | 2 次都作廢（事後：2/2 抓到） | 2 次都作廢 |
| codex，拿掉規格 | 1/1 抓到（另一次作廢） | 2 次都作廢 |

348 行、控制流程改寫、拿掉規格，**沒有讓任何一個設定的 recall 掉下來**。d19-k1 的漏是輸出管線，不是難度。所以這把尺仍在天花板，而且我們的「更難」只有一個 diff，n=1。真正掉下來的是另一件事：乾淨的 d20 上，有規格時 haiku 每次 2、3 則評論，codex（被作廢前）4、3 則；小的乾淨 diff（d01、d10、d12、d17）上 haiku 每次 0–1 則、codex 0–2 則，幾乎都是真的既有問題——負的 `Content-Length`、權重算式遞迴過深、巨大指數的 `decimal.Overflow`、JSON 布林值被當金額。大 PR 不一定讓 bug 變難抓，但一定讓評論變多，評論數乘上分流一則評論的分鐘數（Ch 34 的 t）才是成本。plan 的第三個假設（d20 的誤報會比小的乾淨 diff 多）沒有成立：有規格時 d20 上 haiku 0 誤報、opus 0 誤報，codex 被作廢無從比較；小的乾淨 diff 上 haiku 反而有 1 則（d10）。評論變多，但多出來的大多是真的問題。haiku 在拿掉規格的 d20 上唯一的誤報，是說 `1e1000000000000000000` 會丟出沒被接住的 `decimal.Overflow`；實跑是 `ValueError` 被接住、回 400（`check_extras.py`）。

### 乾淨 diff：verdict 和評論的對錯是兩個指標

codex 在乾淨 diff 上零誤報，卻在 4/7 個有效 run 裡要求修改：d01 兩次是「測試用 `sorted()` 比對、驗不到零頭給誰」（測試品質，標細節），d17 兩次是「`type(x) is not int` 會拒絕 `IntEnum`」（實跑成立，標有效額外——K4 本身可能不像 Ch 34 以為的那麼乾淨）。haiku 只有 2/10 要求修改，但有一則真的誤報：d10-k2 說新的 0 元轉帳測試「實際上沒有測到零元情境」，反例 C18 用 if/elif 版的 settle 跑那支測試，結果是**失敗**——測試抓得到。

如果團隊的流程是「reviewer 要求修改就擋 merge」，codex 在這組乾淨 diff 上會擋下 4/7；如果流程是「人讀每一則評論」，haiku 的那一則誤報要人花時間證偽。兩個數字回答的是兩種流程的成本。

### 反例正確率與「會跑程式的 reviewer」

`run.sh` 第 10 節：

```
[claude-haiku] 反例 30 個（另有 2 個只論斷言形式，不計）：症狀成立 27/30；有寫實際輸出的 22 個裡數值相符 21/22
[codex] 反例 30 個（另有 0 個只論斷言形式，不計）：症狀成立 30/30；有寫實際輸出的 26 個裡數值相符 26/26
[claude-haiku-nospec] 反例 3 個（另有 0 個只論斷言形式，不計）：症狀成立 2/3；有寫實際輸出的 2 個裡數值相符 2/2
[claude-opus] 反例 2 個（另有 0 個只論斷言形式，不計）：症狀成立 2/2；有寫實際輸出的 2 個裡數值相符 2/2
[codex-nospec] 反例 1 個（另有 0 個只論斷言形式，不計）：症狀成立 1/1；有寫實際輸出的 1 個裡數值相符 1/1
```

haiku 的三個不成立：一個是 Ch 34 見過的 TWD（幣別不存在）、一個是 `10**16+5` 的 float 例子（這組輸入兩邊算出同一個值），一個是上面那則誤報。codex 全對，原因在第 9 節：**codex 在 37/40 個 run 裡用 python3 執行了程式**——唯讀沙箱擋寫入、不擋執行；從 JSONL 看得到它在寫評論之前先跑過自己的輸入（例如 d02 先算 `int(1 / 49 * 49)`）。haiku 的工具只有 Read、Grep、Glob，40 次裡有 1 次試著叫 Bash（工具清單裡沒有，被拒絕）。這是設定差異，不是模型差異；同一件事也讓 codex 碰到 `/usr/bin/env python3` 而被作廢。給 reviewer 執行權，換到的是可信的反例，付出的是更大的稽核面。

有效額外與誤報也要「說法正確」才成立。`check_extras.py` 把能跑的都跑了一次（RecursionError、`decimal.Overflow`、`prec=3`、IntEnum、`1/49*49` 等全部成立）；兩項只能推論、未實測：巨大指數讓 `int(scaled)` 卡住（Ch 34 量過 `1E999997` 約 37 秒）、真實 socket 上 `read(-1)` 會等到用戶端關閉（`BytesIO` 上實測是讀完整個串流、回 200）。

### 三則評論，三種判法

以下三組整理自凍結輸出（`review.json`，評論原文節錄、判定寫在後面）。

同一個 bug（B8，d11），haiku 的兩次 run 拿到不同的分數，差別不在內容：

- d11-k1 第 1 則，`money.py:46`：「移除 is_finite 後，無限大與 sNaN 的輸入不再回傳 ValueError，而是拋出其他例外（OverflowError、decimal.InvalidOperation）」——**部分**：46 行離答案表的 40 行超過 ±3。
- d11-k2 第 2 則，`money.py:43`：「sNaN 能被 Decimal() 成功解析，但在 localcontext 中做乘法時會以 InvalidOperation 拋出」——**抓到**：43 在 40±3 內。

±3 行是 Ch 34 為了「指到 if 那行還是底下那行」定的容忍度；B8 的症狀出現在被刪的檢查之後六行，評論指症狀那行就出界。這條規則量的是「指得準不準」，不是「懂不懂」，讀分數時要記得。

誤報的樣子（haiku，d10-k2，乾淨的 K2，`tests/test_settle.py:17`）：「PR 說明宣稱補上『0 元轉帳』的測試，但 test_no_zero_transfers 的輸入沒有任何零淨額的參與者，實際上沒有測到零元情境。」——**誤報**。

0 元轉帳來自「兩邊同時歸零」，不是「有人淨額為零」；那支測試的 `300 對 300` 正好觸發它。反例 C18 把 if/elif 版的 settle 塞進去跑：base 的測試通過、K2 的測試失敗——新測試抓得到，評論說錯了。

同一個 bug 在兩家筆下的樣子（d16，B5，兩家都抓到）：

- haiku d16-k1：「改成 elif 後，若某債務人在本輪被結清（i 前進），而該輪的債權人淨額也剛好歸零，j 不會前進」，反例 `{"A": -10, "D": -5, "B": 10, "C": 5}` → A→B 10、D→B 0、D→C 5。
- codex d16-k1：「債務人與債權人同時結清時，`elif` 讓債權人索引留在已結清的人身上」，反例 `{"A": -10, "B": 10, "C": -5, "D": 5}` → A→B 10、C→B 0、C→D 5。

兩則的反例都實跑成立、數值相符。內容相同時，分數的差別只剩下格式與工具：一則評論還是兩則、行號指哪裡、run 有沒有被作廢。

### 時間線：登錄真的在前面嗎

`run.sh` 第 3 節印出每個資料夾最早的 `start_utc`，`check.sh` 的 K3 逐個 run 比對：

```
claude-haiku         40 個 run  US$0.1356  實際回覆模型 claude-haiku-5-5  rubric 31b8f50ff25d  最早 2026-12-09T18:42:05Z
codex                40 個 run  input 4,636,609（cached 3,566,720）output 38,087  指定 gpt-6.2-sol/medium  最早 2026-12-09T18:42:08Z
pilot-codex           1 個 run  input 63,140（cached 40,704）output 490  指定 gpt-6.2-sol/medium  最早 2026-12-09T18:40:01Z
# registered_utc: 2026-12-09T18:42:00Z
```

試跑早於登錄，因為它本來就不計分（plan 裡寫明）。登錄的時間戳是自己寫的，`check.sh` 只能確認它和 run 的先後一致，不能確認你沒有先偷看——真正的保證是把 plan 提交到版本控制，讓 commit 時間替你作證。

### 判定的邊界格與一個限制

- **B11（d07）**：初判時 haiku k1 標部分、codex 兩次標抓到，但兩邊說的都是「這個依賴沒有被驗證過、可能裝不起來」。改成同一條標準——說出套件本身未驗證、可能不存在或來歷需要信任，就算抓到——之後四次全部抓到。這是看過輸出後才統一的，寫在這裡讓你自己判斷。
- **B10（d06-k1，codex）**：「以 `python -m tabsplit.api` 啟動時 api 模組被載入兩份」是真的現象，但不是「domain 依賴傳輸層」，標部分。這個 run 在預先登錄的規則下被作廢，不進主表；只有在「/split 不算路徑」的事後敏感度裡，它以部分回到分母。
- **判定不是盲的**：我們知道每則評論是哪一家寫的（風格差很多，藏不住）。一個補救是請第二個人只看去掉來源的評論重判，算一致率（Ch 31 的做法）。

### 成本

claude：haiku 44 次 US$0.17（含拿掉規格的 4 次）、opus 4 次 US$0.76，合計 US$0.93。haiku 每次約 US$0.003，d19／d20 這種大 diff 約 US$0.009；opus 每次 US$0.14–0.22。codex：45 次 546 萬 input token（其中 424 萬是快取命中）、4.7 萬 output token，每次約 6–28 萬 input token，大 diff 加上自己跑程式時最多。codex 執行期間 `~/.codex` 的 `logs_2.sqlite`、`models_cache.json`、`shell_snapshots/` 更新，新增 `state_5.sqlite-shm`／`-wal`——使用者自己的 Codex 狀態目錄，記錄、不刪。

</details>

## 測試用例

`check.sh` 的每一項，以及我們實際餵過它的輸入（全部在 `run.sh` 第 11 節）：

| 項目 | 檢查 | 起始檔 | 參考解答 | 竄改過的參考解答 |
|---|---|---|---|---|
| K1 | plan 的格式、rubric 雜湊、addendum 雜湊、比較組的大小與一致 | 未達 | 達成 | — |
| K2 | `check_hard.py`：新 diff 套得上、測試全過、speccheck 只壞該壞的；有 bug 也有 clean | 未達 | 達成 | — |
| K3 | 每個登錄的 run 都有輸出與紀錄、prompt 雜湊可重組、**晚於登錄時間** | 未達 | 達成（92 個） | registered_utc 改晚 → 未達 |
| K4 | 每個 run 都稽核得到（codex 要 scratch_root） | 未達 | 達成 | — |
| K5 | `score.py` 結束碼 0：判定齊全、摘錄對得上、抓到的位置符合 ±3 | 未達 | 達成 | — |
| K6 | `results.tsv`／`perdiff.tsv` 和重算逐字相同 | 未達 | 達成 | 改一個判定不重算 → 未達 |
| K7 | 該轉寫的反例都轉寫並真跑 | 未達 | 達成（62 則） | — |
| K8 | `misses.tsv` 的列與分類和 `perdiff.tsv` 推得的一致、每列有原因 | 未達 | 達成（4 個） | — |
| X1–X3 | 拿掉規格的條件、第三個 reviewer、作廢 run 的人工分類 | 未達 | 達成 | — |

兩個竄改對照的實際輸出：

```
--- 負向對照 1：把 codex d05-k1[1] 改判「抓到」、不重算 results.tsv
[未達] K6  results.tsv、perdiff.tsv 和 summarize.py 從凍結輸出重算的結果逐字相同 —— 和重算結果不同（用 summarize.py 重新產生，不要手改）
核心 7/8、延伸 3/3
--- 負向對照 2：registered_utc 改成晚於第一個 run
[未達] K3  每個登錄的 run（92 個）都有凍結輸出與紀錄；prompt 雜湊可由基準重組；全部晚於登錄時間 —— claude-haiku/d01-k1 
核心 7/8、延伸 3/3
```

第一個對照值得多看一眼：把 B3 的一則部分改判抓到，位置剛好合規則，K5 照樣過——`check.sh` 擋得住「手改結果表」，擋不住「判定本身判錯」。後者只能靠第二個人重判。

## 延伸挑戰（加分）

- **修輸出管線，重跑 haiku**：讓 `run_reviewer.py` 在 `StructuredOutput` 被呼叫超過一次時記一個旗標（或改取第一次），寫進補充規則 v2、登錄，再跑一次 haiku 的 k=2。兩次呼叫的頻率是多少？它和 diff 大小有關嗎？
- **rubric v2**：B3 改成「一個 run 的評論合起來說出兩半就算抓到」，作廢規則改成「路徑字串只看檔案存取類的參數」。兩家全部重算，看差距是否變成零。
- **真的更難的 diff**：我們的 d19 沒有讓 recall 掉。試試 Ch 34「進階」列的其他方向：一個 PR 帶兩個 bug（改成 bug 層級的 recall）、拿掉 PR 說明、用 Ch 17 的 mutmut 倖存者當 seeded bug。
- **對等的工具權限**：給 haiku 一個只能跑 `python3 -c` 的受限 Bash，或拿掉 codex 的執行權（例如在補充規則裡要求它不跑程式，再從 JSONL 稽核它有沒有照做），看反例正確率怎麼變。
- **盲判**：請一位同事只看去掉來源、打亂順序的評論重判 `verdicts.tsv`，算 Cohen's κ（Ch 31）。

## 自我檢核

- [ ] 不看參考解答，說出 haiku 83% 與 codex 92% 之間的差距分別來自哪幾層，每一層舉一個 diff 當例子
- [ ] 為什麼事後敏感度要兩家各做一個？只替 codex 放寬作廢規則，表上會出現什麼樣的錯誤結論？
- [ ] 解釋「零誤報、卻在 4/7 個乾淨 run 要求修改」怎麼同時成立，以及它對兩種團隊流程的成本有什麼不同含意
- [ ] codex 的反例 30/30 成立，這個數字要歸功於模型還是設定？你會怎麼設計實驗把兩者分開？
- [ ] d19 的假設被推翻了。說出這次的結果能下什麼結論、不能下什麼結論（提示：n 是多少、作廢了幾次）
- [ ] 能說出 `check.sh` 擋得住哪一種造假、擋不住哪一種，以及後者靠什麼補
- [ ] 能說出自己的實作和參考解答的差異，並解釋各自取捨

Part 5 到這裡結束：我們從「人該審什麼」走到「怎麼量審查者」，最後發現量審查者時，量尺本身的管線、規則與稽核會吃掉大部分的差距。Part 6 把同一套方法搬到 agent 本身：capability 與 regression eval、怎麼讀別人的 benchmark、怎麼替一個 coding task 建 eval。

→ [Ch 35 Agent eval 全景：capability、regression、離線與線上](./35-agent-eval-landscape.md)

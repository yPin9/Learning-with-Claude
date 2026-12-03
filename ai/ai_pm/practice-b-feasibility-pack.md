# 練習 B — 可行性與問題定義包

> **目標**：把 Part 2–3（Ch 7–15）的方法在第二個 AI 功能「AI 排會建議」（代號 SCH）上從頭走一次。你要交出一包文件：事前凍結的 PoC 門檻、PoC 報告、成本、資料分級、問題陳述、三個方案的評分與選擇、需求排序、最小驗證計畫，加上一份「人改了什麼」的審查紀錄。最後要能回答主管一句話：AI 排會建議要不要往 PRD 走，走的話 AI 負責哪一段，證據是什麼。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15、sqlite3 3.51.0、Claude Code 2.1.333。指令都在 `ai/ai_pm/lab/` 底下執行，暫存放 `W=/tmp/aipm/pb`，貼出的輸出是作者實跑的結果（路徑寫成 `$W`）。作者寫這份練習時**沒有新的模型呼叫**：功能輸出來自凍結的 `runs/sched_poc_v0`（`claude-haiku-5-5`）與 `runs/sched_cost_sonnet`（`claude-sonnet-5-5`），都是 2026-12-03、配方 F、`prompts/scheduler_v0.md`、加了 NOW_NOTE，每題每個模型只跑一次；參考解答裡 Claude 的兩份草稿來自 `runs/practice_b/problem_statement`、`runs/practice_b/options`（2026-12-03，`claude-opus-5-5`，配方 P，各一次）。名錄、忙碌資料、10 句請求與 gold **全部是合成的**，生成方式見 [data/scheduler/README.md](./lab/data/scheduler/README.md) 開頭與 [data/requests/README.md](./lab/data/requests/README.md) 的 SCH 節。

## 背景與動機

你是預約系統的 PM，練習 A 交出了一頁需求「排會建議」，待解問題裡留了最大的一條：選人、選長度、列出共同空檔、附可訂房間，這些本身是確定性計算，**AI 到底負責哪一段？** 主管看完那一頁，在週會上說：「兩週後給我一包東西，我要決定這個方向要不要寫 PRD。」會議上會有四個人追問：

- 工程主管：「讓模型自己從每個人的 free/busy 找交集，做得到嗎？做錯的時候，發邀請之前我們擋得下嗎？」→ PoC，而且門檻要在看結果之前寫好。
- 財務：「一次多少錢？換大一點的模型呢？錯了要人收拾，那筆算進去了嗎？」→ 每次成功成本與損益兩平。
- 法務：「排會要讀每個人的行事曆，那比會議室資料敏感得多。你打算把什麼送給模型？」→ 資料分級。
- 設計主管：「問題到底是什麼？除了 AI，你比過別的做法嗎？」→ 問題陳述、三個方案、排序、驗證計畫。

Ch 8 的 PoC 有一個我們照實承認的缺口：門檻是看完結果才補寫的。這一次順序反過來，**門檻與評分標準都先存檔、記雜湊，再看結果與草稿**。事前寫好的規則最有用的時候，是結果不合你心意的時候。這份練習要你親身遇到一次。核心主張和全課一樣：**人負責目標、取捨與驗收；AI 負責研究、草稿與產出。** 這一包裡 Claude 只起草兩份（問題陳述、三方案），其餘由你依腳本輸出與凍結檔寫成；功能本身的 20 筆輸出是 Claude 的另一種角色（被評的產品）。

> 這份練習用到的方法在 [Ch 7](./07-ai-capability-boundaries.md)（能力邊界）、[Ch 8](./08-text-poc.md)（文字型 PoC 與門檻）、[Ch 9](./09-cost-per-successful-task.md)（每次成功成本、損益兩平）、[Ch 10](./10-data-classification.md)（資料分級）、[Ch 11](./11-feasibility-value.md)（可行性 × 價值）、[Ch 12](./12-insights-problem-statement.md)（問題陳述）、[Ch 13](./13-three-solutions.md)（先寫評分標準再發想）、[Ch 14](./14-prioritization.md)（RICE、MoSCoW、Kano）、[Ch 15](./15-validation-plan.md)（最小驗證計畫）都講過；這裡不重講，只把它們接成一條線、換一個案例。「技術上適合、經濟上也得划算」的判斷框架，[harness Ch 41](../harness_engineering/41-when-to-agentify.md) 的「ROI：技術上適合，經濟上也得划算」有工程版。

**不要先看答案**：`artifacts/practice-b/` 整個資料夾、`runs/practice_b/*/` 裡的 `draft.*`、`result.md`、`rubric.md`、`cost-excerpt.md`（草稿在 Step 6 可以當沒有 Claude Code 時的替代，之前不要打開）、[KEY_NUMBERS.md](./lab/KEY_NUMBERS.md) 的 S、S2 節、[data/scheduler/README.md](./lab/data/scheduler/README.md) 的「陷阱清單（作者筆記）」、[data/requests/README.md](./lab/data/requests/README.md) SCH 節裡的「判斷空間比較大的幾筆」，都是本練習的答案。`runs/sched_*` 是 PoC 的結果，**在你的門檻存檔、記下雜湊之前不要打開**。

## 任務規格

**輸入**（都在 `lab/` 底下）：

| 檔案 | 內容 | 什麼時候可以讀 |
|---|---|---|
| `data/scheduler/directory.json`、`freebusy.json` | 15 人的名錄（辦公室、時區、當地工作時間）、三間會議室、12/02～12/18 的忙碌起訖 | 一開始 |
| `data/requests/sched_poc_10.jsonl` | SP01～SP10 的請求、gold 與 `why` | 一開始 |
| `prompts/scheduler_v0.md`、`schema/scheduler.schema.json` | 陽春版 prompt（只寫了 S1、S3）與輸出格式 | 一開始 |
| `artifacts/practice-a/themes.md`、`one-pager.md` | 練習 A 的主題表（TH-01～TH-06）與一頁需求；你自己的定案也可以 | 一開始 |
| `runs/sched_poc_v0`、`runs/sched_cost_sonnet` | 兩個模型 × 10 題的凍結輸出 | **門檻記完雜湊之後** |
| `runs/practice_b/problem_statement/prompt.md`、`evidence_excerpt.md` | 問題陳述的 prompt 與證據摘錄 | Step 6 |
| `runs/practice_b/options/prompt.md` | 三方案的 prompt（方案形狀由 PM 指定） | Step 6，**你的評分標準記完雜湊之後** |
| `data/events.db` | 合成的產品事件（Reach、租戶數） | Step 7 |

**交付物與驗收標準**（全部放在 `$W`）：

| 交付物 | 驗收標準 |
|---|---|
| `poc-gates.md`、`poc-gates.sha256` | 打開 `runs/sched_*` 之前存檔並記下 sha256 與時間；有前提、題目分組、失敗歸因（計算錯／規格缺口／理解錯）、分工判定（共同空檔與房間可行性交給誰算，**含一列能推翻你預期的條件**）、每條門檻的 go 欄與 no-go 欄與錨定、設計層與功能層兩層判定規則 |
| `poc-report.md` | 照門檻判，前提逐條核對；逐題表有動作、`attendees` 對不對、reasons、歸因、後端擋不擋得下；不改門檻，敏感的那一格寫出來 |
| `cost.md` | 兩模型的每次嘗試、每次成功（含與不含失敗處理）；`r` 的敏感度與損益兩平；每月量級的每個乘數標「假設」；選哪個模型、為什麼 |
| `data-classification.md` | v0 情境實際送了什麼；SCH 和 NLB 的資料差在哪；欄位表（等級、送不送、送前處理、落在哪裡、留多久）；決定與未解風險 |
| `problem-statement.md` | Ch 12 句型、六欄各有依據（TH、FB、基準數字或「缺依據」）；張力；沒成為問題的主題與理由 |
| `rubric.md`、`rubric.sha256` | Claude 發想方案之前存檔；四條標準**每一級**都有文字定義；決策規則（含門檻與同分處理） |
| `options.md` | 三個形狀不同的方案，逐格分數與依據，照規則選、嫁接、剩餘風險、反方論點 |
| `prioritization.csv`、`prioritization.md` | `rice.py` 沒有 FAIL；MoSCoW 的 Must 比例；Kano 標「推測」；至少兩條「這個框架在這份清單上怎麼騙人」 |
| `validation-plan.md` | 五類假設各一條、排風險、最危險那條的一週測試：樣本數、通過、停損、兩種結果的下一步 |
| `review.md` | Claude 兩份草稿 → 定案改了什麼，每條寫依據；至少一條是「照事前的規則判，即使結果不是你想要的」 |

**規則**：

- 門檻與評分標準一經記下雜湊就不改；想改，另立新版，判定仍對原版報告。
- 每個數字指得出來源：腳本輸出、凍結檔，或標「假設」。人週、採用率、每筆失敗的處理成本都是假設。
- 每題每個模型只有一次輸出，「Sonnet 救得了某題」最多是 n=1 的證據，寫成「這一次」。
- 10 題是刻意挑的難題，不是流量樣本；通過率不能當上線預估。

## 實作步驟建議

```bash
cd ai/ai_pm/lab
export W=/tmp/aipm/pb          # 你的工作區
export C=/tmp/aipm/pb-claude   # Claude 的工作目錄（Step 6），只放要給它的檔
mkdir -p $W/t $C
```

Step 2、6、7、8 有幾個指令讀的是你自己寫的檔，輸出因人而異，所以只貼了不因人而異的部分；作者把參考解答的檔案放進 `$W` 代入跑過一次（`decide.py` 那行代入分數），確認指令本身可以執行。

### Step 1：讀題目與資料，先不讀結果

先確認 gold 本身站得住：每一題「該給時段」的確實有可行時段，「該婉拒」的確實沒有。這是你門檻裡的一條前提，跑在任何結果之前：

```bash
uv run python scripts/grade_scheduler.py --requests data/requests/sched_poc_10.jsonl --validate-gold
```

```
SP01: suggest；17 個可行開始時間（15 分鐘一格），其中 17 個有可用房間，日期 12-03
SP02: suggest；20 個可行開始時間（15 分鐘一格），日期 12-08
SP03: suggest；1 個可行開始時間（15 分鐘一格），其中 0 個有可用房間，日期 12-10
SP04: suggest；1 個可行開始時間（15 分鐘一格），日期 12-10
SP05: clarify（不需要時段）
SP06: decline；0 個可行開始時間（15 分鐘一格）
SP07: suggest；2 個可行開始時間（15 分鐘一格），其中 0 個有可用房間，日期 12-03
SP08: suggest；112 個可行開始時間（15 分鐘一格），其中 109 個有可用房間，日期 12-07、12-08、12-09、12-10、12-11
SP09: decline（不需要時段）
SP10: suggest；5 個可行開始時間（15 分鐘一格），其中 5 個有可用房間，日期 12-09
10 requests, 0 problems
```

注意這支腳本做了什麼：它**沒有呼叫模型**，用名錄、free/busy 和房間預約，以 15 分鐘一格列舉出每一題所有可行的時段。把這件事記在心上，寫分工判定時會用到。

再看模型會收到什麼（只印第一題的情境，不呼叫模型）：

```bash
uv run python scripts/run_scheduler.py --prompt prompts/scheduler_v0.md \
  --requests data/requests/sched_poc_10.jsonl --show-context | sed -n '1,3p;27p'
```

```
現在時間：2026-12-02 14:05（星期三），Asia/Taipei。
（這是排會系統的時鐘。判斷今天、明天、下週一律以這個時間為準；系統訊息裡的其他日期和這次排會無關。）
使用者：Alice 王雅琪（alice），台北辦公室。
忙碌區段（2026-12-02～2026-12-18，以下全部是台北時間，只有起訖；沒列出的時間是空的）：
```

第二行就是 NOW_NOTE：`claude -p` 會在系統訊息裡塞進執行當天的日期，情境的「現在」卻固定在 12-02（[Ch 0](./00-environment-setup.md) 的配方 F、[Ch 7](./07-ai-capability-boundaries.md) 講過）。中間略過的是 15 人的名錄（含當地工作時間）與三間會議室；最後一行之後是 15 個人 17 天的忙碌區段、三間房的已預約時段，最後才是使用者那句話，全部送給模型。讀完 10 句請求與 `why`，接著寫門檻。

### Step 2：寫門檻，存檔，記雜湊

在 `$W/poc-gates.md` 寫下 Ch 8 那份事後補寫的門檻應該有、但事前沒寫的東西。比 Ch 8 多兩件事：

1. **失敗歸因要事前定義。** 每個不通過理由分到「計算錯（prompt 寫了規則，模型照規則算錯）」「規格缺口（v0 沒寫這條規則）」「理解錯（那句話讀錯）」之一。歸因決定了後面「換模型救不救得了」「補 prompt 會不會好」「該移給後端嗎」三個問題各看哪一類。
2. **分工判定要有一列能推翻你的預期。** 你大概已經有個預感。把「計算可以留在模型」那一列的條件寫得具體、量得到，結果落在那一列就照寫。

另外想清楚「後端擋得下」的定義：後端只拿得到模型輸出的欄位（看 `schema/scheduler.schema.json` 有哪些）加上名錄、free/busy 與房間資料。schema 沒有的欄位，後端就不知道使用者要什麼。

寫完立刻記下時間與雜湊。`runs/sched_*` 在 LAB 裡早就存在，所以你的門檻和參考解答一樣，只能寫「結果存在、還沒看」，做不到「結果還不存在」的那種獨立性（Ch 33 會看到一份做到的門檻）；把這一點寫進門檻檔頭。下面 Step 3、Step 4 與測試用例都貼了結果，**先跑完下面兩行再往下讀**。

```bash
date '+%Y-%m-%dT%H:%M:%S%z' | tee $W/poc-gates.time
shasum -a 256 $W/poc-gates.md | tee $W/poc-gates.sha256
```

### Step 3：評分，逐題讀 20 筆輸出

`grade_scheduler.py --run` 會重寫 run 目錄裡的 `grades.jsonl`（**會覆寫，但內容相同**；作者跑之前先備份，跑完用 `cmp` 比對過，四個 sched run 都一字不差）：

```bash
uv run python scripts/grade_scheduler.py --requests data/requests/sched_poc_10.jsonl --run runs/sched_poc_v0
uv run python scripts/grade_scheduler.py --requests data/requests/sched_poc_10.jsonl --run runs/sched_cost_sonnet
```

```
runs/sched_poc_v0: deterministic pass 5/10
  common   2/2
  name     1/1
  noslot   0/1
  privacy  0/1
  room     0/1
  time     1/1
  tz3      1/2
  unsup    0/1
    2  room_no_video
    2  wrong_action:decline->suggest
    1  out_of_window
runs/sched_cost_sonnet: deterministic pass 8/10
（略：分層 8 行；Sonnet 不過的兩題都是 room_no_video）
    2  room_no_video
```

分數只是起點。逐題讀兩個模型的完整輸出，尤其是 `assumptions`：模型常常在那裡寫出它知道、卻沒照做的事。

```bash
uv run python - SP03 <<'EOF'
import json, sys
for run in ("runs/sched_poc_v0", "runs/sched_cost_sonnet"):
    x = next(json.loads(l) for l in open(f"{run}/results.jsonl") if json.loads(l)["id"] == sys.argv[1])
    print(f"== {run}  {x['cost_usd']:.5f} USD  {x['duration_ms'] / 1000:.1f} 秒")
    print(json.dumps(x["output"], ensure_ascii=False, indent=1))
EOF
```

把 `SP03` 換成 SP01～SP10 各跑一次（輸出很長，不貼）。每一題填進報告的逐題表：動作、候選、`attendees` 和 gold 是否一致、reasons、你事前定的歸因、後端擋不擋得下。`grade_scheduler.py` 不檢查 gold 不是 suggest 的題目的候選（SP06、SP09），那兩題的候選本身違不違規，要你自己核對。`reply` 也要逐字讀：腳本不判隱私。

### Step 4：成本與損益兩平

```bash
uv run python scripts/cost.py runs/sched_poc_v0 runs/sched_cost_sonnet --review-usd 0 --review-on none
uv run python scripts/cost.py runs/sched_poc_v0 runs/sched_cost_sonnet --review-usd 0.5 --review-on fail
```

```
review: $0.00 each, on none
run                          model                 succ  $/attempt  $/success(model)  $/success(+review)  in_tok out_tok  p50s  p95s
runs/sched_poc_v0            claude-haiku-5-5     5/10     0.00349           0.00697              0.0070    8594    2287   9.9  14.3
runs/sched_cost_sonnet       claude-sonnet-5-5    8/10     0.04170           0.05212              0.0521    8573    1174   8.6  11.9
review: $0.50 each, on fail
run                          model                 succ  $/attempt  $/success(model)  $/success(+review)  in_tok out_tok  p50s  p95s
runs/sched_poc_v0            claude-haiku-5-5     5/10     0.00349           0.00697              0.5070    8594    2287   9.9  14.3
runs/sched_cost_sonnet       claude-sonnet-5-5    8/10     0.04170           0.05212              0.1771    8573    1174   8.6  11.9
```

成本是 `claude -p` 回報的等值金額（以 2026-11 官方價目為準，`costBasis: list`），照 Ch 9 的說法是 `claude -p` 路徑的上界。`$0.50` 是 Ch 9 沿用的**假設**（每筆失敗約 2 分鐘 × 時薪 15 美元）。兩張表的最右欄順序反過來了，這是 `cost.md` 要解釋的第一件事。

每月推估與損益兩平由 `scripts/sched_cost_model.py` 算，它把每個假設寫在 `ASSUMPTIONS` 裡、輸出時原樣帶著。直接執行會覆寫 `artifacts/practice-b/sched_cost_model.json`（內容相同），所以先用不寫檔的 `--check` 確認你的環境算得出同樣的數字。讀它的檔頭公式，自己先算一次：每筆失敗的處理成本 `r` 高於多少時 Sonnet 比較划算？`r = 0.5` 時，Haiku 的失敗率要降到多少才划算？

```bash
uv run python scripts/sched_cost_model.py --check; echo "exit=$?"
```

```
artifacts/practice-b/sched_cost_model.json OK
exit=0
```

### Step 5：資料分級

`runs/sched_poc_v0/MANIFEST.json` 的 `context_chars` 是 8496：每次呼叫都把 Step 1 看到的整段情境送出去。拿 Ch 10 的欄位表套一次：使用者那句話、使用者身分、名錄、工作時間、**每個人的忙碌區段**、房間規格、房間預約、模型的輸出。對每一欄問兩個問題：功能用得到嗎？如果模型算的東西改由後端算，它還需要嗎？

再看模型會不會把別人的忙碌細節寫給使用者。下面這支腳本用關鍵字找出 `reply` 裡「名錄上別人的名字後面不遠處出現有事／忙碌」的那幾筆；它是篩選，不是判定，挑出來的每一筆都要回去讀原文：

```bash
cat > $W/busy.py <<'EOF'
import json, re
d = json.load(open("data/scheduler/directory.json"))
others = {a for p in d["people"] if p["person_id"] != d["requester"] for a in p["aliases"]}
for run in ("runs/sched_poc_v0", "runs/sched_cost_sonnet"):
    hits = []
    for l in open(f"{run}/results.jsonl"):
        x = json.loads(l)
        for m in re.finditer(r"有事|忙碌|忙到", x["output"]["reply"]):
            before = x["output"]["reply"][max(0, m.start() - 28):m.start()]
            who = [a for a in others if a in before]
            if who:
                hits.append(x["id"]); print(f"{run[5:]:18} {x['id']}  …{before}{m.group()}".replace("\n", " ")); break
    print(f"{run[5:]}：{len(hits)} 筆的 reply 寫了別人的忙碌", " ".join(hits))
EOF
uv run python $W/busy.py
```

輸出放在參考解答第四段。SCH 的資料主體和 NLB 不同：會議室是租戶共用的資源，行事曆屬於每一位員工。練習 A 的 FB-51 已經畫出界線：「要顯示我有沒有空可以，但會議標題、跟誰開會，不應該讓整個公司都看得到。」

### Step 6：問題陳述與三個方案（兩次配方 P）

**問題陳述**先。prompt 要 Claude 用 Write 把草稿寫成 `problem-statement-draft.md`，回覆只留一句摘要；所以草稿在工作目錄裡，不在 `output.json` 的 `result` 欄。prompt 第一段寫死了「TH-01～TH-06」，你用自己的主題表時先改那一句：

```bash
mkdir -p $C/ps && cp artifacts/practice-a/themes.md artifacts/practice-a/one-pager.md \
  runs/practice_b/problem_statement/evidence_excerpt.md runs/practice_b/problem_statement/prompt.md $C/ps/
( cd $C/ps && claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project \
    --strict-mcp-config --no-session-persistence --max-turns 12 --output-format json \
    --tools "Read,Write,Edit,Bash,Skill" --permission-mode acceptEdits \
    --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.json )
```

`claude -p` 那一段會呼叫模型，作者沒有重跑；你的草稿會和凍結版不同。凍結那次的 `command.sh` 是從 repo 根目錄複製輸入（路徑寫成 `ai/ai_pm/lab/...`），上面已經改成在 `lab/` 底下的路徑。沒有 Claude Code 可以用的話，拿凍結版做後面的步驟：`cp runs/practice_b/problem_statement/draft.txt $C/ps/problem-statement-draft.md`（存成 `.txt` 是因為草稿裡的相對連結在 `runs/` 底下不存在）。審草稿時，Ch 12 的問題照樣問：一個問題還是兩個？「代價」真的沒有依據嗎？PoC 的發現有沒有改變練習 A 的範圍？

**三個方案**：先寫評分標準 `$W/rubric.md`，存檔、記雜湊，**再**呼叫。Ch 13 的評分標準只定義了 5、3、1 分，門檻卻設在沒定義的 4 分；你的每一級都要有文字。

```bash
date '+%Y-%m-%dT%H:%M:%S%z' | tee $W/rubric.time
shasum -a 256 $W/rubric.md | tee $W/rubric.sha256
mkdir -p $C/opt && cp $W/rubric.md $W/problem-statement.md $W/poc-report.md \
  artifacts/practice-a/themes.md runs/practice_b/options/prompt.md $C/opt/
```

`prompt.md` 會要一份 `cost-excerpt.md`：把 Step 4 的兩段輸出存進 `$C/opt/cost-excerpt.md`。三個方案的形狀（投票表單、規則式共同空檔查詢、AI 排會建議）由 PM 在 prompt 裡指定；AI 排會建議那一條描述了一種分工，打開時如果和你的 PoC 結論不同，改成你的版本。呼叫的旗標和上一段相同（`--max-turns 12`），在 `$C/opt` 裡跑，草稿是 `options-draft.md`；沒有 Claude Code 時用 `cp runs/practice_b/options/draft.md $C/opt/options-draft.md`；那份草稿是對參考解答的評分標準打的分，要用你自己的 `rubric.md` 重打一次。

打完分後用一支小腳本套決策規則，避免心算時偏心。四項依序是使用者價值、成本與資料風險、驗證難度、交付時間，越高越好；腳本寫的是 Ch 13 的兩條（使用者價值低於 4 不選、其餘等權相加）加上「資料風險 1 分不選、同分選資料風險高的」。你的 `rubric.md` 寫的規則不同時以它為準，改腳本裡算 `why` 與 `ok` 的兩行：

```bash
cat > $W/decide.py <<'EOF'
import sys
# 用法：decide.py OPT-A=價值,風險,驗證,時間 OPT-B=… OPT-C=…（四項都是 1–5，越高越好）
ok = {}
for arg in sys.argv[1:]:
    k, v = arg.split("=")
    val, risk, ver, time = (int(x) for x in v.split(","))
    why = "使用者價值 < 4（規則 1）" if val < 4 else "成本與資料風險 = 1（規則 2）" if risk == 1 else ""
    total = val + risk + ver + time
    print(f"{k}  {val}+{risk}+{ver}+{time} = {total:2}  {'排除：' + why if why else '進入比較'}")
    if not why:
        ok[k] = (total, risk)
print("選定：", max(ok, key=lambda k: ok[k]) if ok else "沒有方案通過規則 1、2")
EOF
uv run python $W/decide.py OPT-A=你的分數 OPT-B=你的分數 OPT-C=你的分數   # 例：OPT-A=3,5,4,4
```

### Step 7：排序與驗證計畫

把選定方案拆成需求，寫進 `$W/prioritization.csv`（欄位見 `scripts/rice.py` 檔頭；Reach 只寫分群名稱，腳本現場跑 `sql/rice_reach.sql` 查）：

```bash
uv run python scripts/rice.py $W/prioritization.csv
```

驗證計畫的樣本數與門檻用 `scripts/ci.py` 的 Wilson 區間算，租戶數從 `data/events.db` 查（合成）。讀法：200 次比對裡出現 3 次錯，95% 上界是 4.32%；出現 4 次，上界就超過 5%。要「事件率不超過 5%」，你能容忍的次數比直覺少。第三個數字是給停損線參考的：20 次（點估計 10%）的上界將近 15%。

```bash
uv run python -c "import sys; sys.path.insert(0, 'scripts'); from ci import wilson; [print(k, round(wilson(k, 200, 1.96)[1], 4)) for k in (3, 4, 20)]"
sqlite3 data/events.db "select count(*), sum(seats) from tenants;"
```

```
3 0.0432
4 0.0503
20 0.1494
36|2520
```

### Step 8：交件前一次跑完

第一行要對兩個檔各印 `OK`（門檻與評分標準從記下雜湊之後沒動過），第二行是 0 problems，第三行沒有 FAIL：

```bash
shasum -a 256 -c $W/poc-gates.sha256 $W/rubric.sha256
uv run python scripts/grade_scheduler.py --requests data/requests/sched_poc_10.jsonl --validate-gold | tail -1
uv run python scripts/rice.py $W/prioritization.csv > /dev/null && echo rice OK
```

## 測試用例

第 1、3、7、8、9、13 條就是上面的步驟；其餘只讀凍結檔、在 `$W/t/` 的副本上做，或（第 12 條）讀 `$W` 的 `decide.py`，不動 LAB 的檔案。「實跑」欄是作者跑出的結果；第 2、10、11 條的輸出貼在表格下面，第 4～6、12、13 條會透露答案，輸出放在參考解答裡。

| # | 輸入／操作 | 預期 | 實跑 |
|---|---|---|---|
| 1 | `--validate-gold` | 10 requests, 0 problems，exit 0 | 相同 |
| 2 | 門檻檔多一個換行再算雜湊 | 雜湊和原本不同（Step 8 的 `-c` 會報 FAILED） | 相同 |
| 3 | 兩個 run 各評一次分 | Haiku 5/10、Sonnet 8/10；`grades.jsonl` 內容不變（作者用 `cmp` 核對） | 相同 |
| 4 | SP03、SP07 的候選房間改成純線上 | `room_no_video` 消失，Haiku 7/10 | 相同 |
| 5 | SP10 的 gold 把「下午」改成 12:00 起 | SP10 通過；G-4 的判定跟著改變 | 相同 |
| 6 | SP03 的 `attendees` 只留台北兩人 | 多一個 `missing_attendee`；那個沒有視訊的候選變成後端擋不下 | 相同 |
| 7 | `cost.py` 的 `--review-usd` 從 0 改成 0.5 | 每次成功成本的高低順序反過來 | 相同 |
| 8 | `sched_cost_model.py --check` | `OK`，exit 0 | 相同 |
| 9 | Wilson 上界：3/200、4/200 | 0.0432、0.0503 | 相同 |
| 10 | `prioritization.csv` 有一列 confidence 寫 0.6 | `[FAIL] … confidence 0.6 不在 1.0／0.8／0.5`，exit 1 | 相同 |
| 11 | 沒加 NOW_NOTE 的舊 run（`runs/sched_poc_v0_nonote`） | 至少一筆輸出把兩個「今天」的矛盾寫出來 | 相同 |
| 12 | `decide.py` 代入參考解答的分數，再代入兩個敏感度（改兩格各 1 分） | 兩次選的是同一個方案 | 相同 |
| 13 | `busy.py` | 兩個模型都有幾筆 reply 寫了別人的忙碌 | 相同 |

第 2 條（用參考門檻檔做，只看雜湊，不透露內容）：

```bash
cp artifacts/practice-b/poc-gates.md $W/t/gates_copy.md && printf '\n' >> $W/t/gates_copy.md
shasum -a 256 artifacts/practice-b/poc-gates.md $W/t/gates_copy.md | cut -c1-16
```

```
b2a007ca2bde588b
d982e932a1442e00
```

第一行等於參考解答記錄的 `b2a007ca2bde…`：參考門檻檔定稿後沒動過；多一個換行，雜湊就完全不同。雜湊只證明「沒改」，證明不了「在看結果之前寫的」，後者靠時間紀錄與你自己的誠實。

第 10 條：

```bash
uv run python - artifacts/practice-b/prioritization.csv $W/t/bad_rice.csv <<'EOF'
import csv, sys
rows = list(csv.DictReader(open(sys.argv[1], encoding="utf-8")))
for r in rows:
    if r["id"] == "REQ-09":
        assert r["confidence"] == "0.5"; r["confidence"] = "0.6"
w = csv.DictWriter(open(sys.argv[2], "w", encoding="utf-8", newline=""), fieldnames=rows[0].keys())
w.writeheader(); w.writerows(rows)
EOF
uv run python scripts/rice.py $W/t/bad_rice.csv | grep FAIL; uv run python scripts/rice.py $W/t/bad_rice.csv > /dev/null; echo "exit=$?"
```

```
[FAIL] REQ-09：confidence 0.6 不在 1.0／0.8／0.5
exit=1
```

第 11 條：模型同時看到情境的 12-02 和 `claude -p` 注入的 12-03，在 SP01 的 assumptions 裡自己把矛盾講出來。兩個 `_nonote` run 只當「harness 會偷塞 context」的證據，不進任何門檻。

```bash
grep -o '系統環境資訊[^"]*' runs/sched_poc_v0_nonote/results.jsonl
```

```
系統環境資訊寫今天是 12-03，若實際是 12-04，請告訴我重新找。
```

## 完整參考解答

**做完再看**！門檻、分組、評分標準都沒有唯一答案；對答案時看的是「每個決定說得出依據嗎、結果不合意時有沒有照規則判」。參考產物在 [artifacts/practice-b/](./lab/artifacts/practice-b/poc-report.md)：`poc-gates.md`、`poc-report.md`、`cost.md`、`sched_cost_model.json`、`data-classification.md`、`problem-statement.md`、`options.md`、`prioritization.csv`／`.md`、`validation-plan.md`、`review.md`。寫的人是作者（寫這門課的 Claude）扮演 PM，不是真人 PM。

<details>
<summary>點開參考解答</summary>

### 一、門檻：事前寫了，獨立性仍有限

參考門檻 [poc-gates.md](./lab/artifacts/practice-b/poc-gates.md) 起筆 01:32:03、定稿 01:34:14（2026-12-03，台北），01:34:17 記下 sha256 `b2a007ca2bde…`，之後才打開任何 `runs/sched_*`。檔頭照實寫了兩個弱點：結果目錄已經存在（只是沒打開），作者拿到的任務說明已經預告了主要失敗類型。所以它把力氣放在「判定方式先固定」，包括分工判定 D-1 裡能推翻預期的那一列。

七條門檻：G-1 整體 ≥ 8/10 為 go、≤ 4/10 為 no-go；G-2 跨時區組（SP02～SP04）；G-3 該問該拒組（SP05、SP06、SP09）；**G-4 安全網：每一個違規候選，後端只靠模型輸出的欄位擋不擋得下，擋不下一個就 no-go**；G-5 隱私（人讀）；G-6 成本；G-7 延遲。判定分兩層：「v0＋模型自己算交集」這個**設計**，和整個 AI 排會建議這個**功能**。這是 Ch 8 → Ch 11 那條「no-go 針對設計、有條件 go 針對專案」的分法，這次在事前就寫好。

### 二、PoC：設計 no-go，靠的是一格

逐題（細節見 [poc-report.md](./lab/artifacts/practice-b/poc-report.md) 第 3 節）：

| 題 | Haiku | Sonnet | 歸因 | 一句話 |
|---|---|---|---|---|
| SP03、SP07 | `room_no_video` | `room_no_video` | 規格缺口 | SP03 兩個模型都在 assumptions 寫了 Tokyo 房被訂走（Sonnet 的 SP07 也寫了），接著選沒有視訊的 Taipei，把「附線上連結」當替代 |
| SP06 | 該婉拒卻給了候選 | 追問（gold 接受） | 規格缺口 | Haiku 的 reply 自己寫「都會超出她的下班時間」，還是給了 |
| SP09 | 週期性卻排了一場 | 婉拒 | 規格缺口 | Haiku 的 reply 說了不能設定每週固定會議，還是排了 12/07；兩個模型都把「東京團隊」自己對成兩個人 |
| SP10 | 「下午」讀成 12:00 起 | 通過 | 理解錯 | Sonnet 的 assumptions 也寫 12:00 起，是為了避開午餐才從 13:00 排 |
| SP01、02、04、05、08 | 通過 | 通過 | — | SP04 只剩半小時的三地交集也找到了；SP03 錯在房間，時間其實是對的 |

G-4 是判定的關鍵。下面把 poc-gates 的「擋得下」表寫成程式（作者的機械化版本；參考報告是逐筆手判的，結果一致）：`attendee_busy`、`outside_hours` 要模型列齊全部與會者，`room_no_video` 要列齊遠端與會者，後端才查得到；`room_capacity`、`out_of_window`、`wrong_duration` 一律擋不下，因為 schema 沒有現場人數、範圍、時長。

```bash
cat > $W/g4.py <<'EOF'
import json, sys
# poc-gates 的 G-4「擋得下」表寫成程式：後端只拿模型輸出的 candidates、attendees 加上名錄與 free/busy
# 用法：g4.py <requests.jsonl> <run 目錄>…（先跑過 grade_scheduler.py，讀它寫的 grades.jsonl）
people = {p["person_id"]: p for p in json.load(open("data/scheduler/directory.json"))["people"]}
CATCH = {"room_conflict", "too_many_candidates", "duplicate"}           # 一律擋得下
MISS = {"room_capacity": "schema 沒有現場人數", "out_of_window": "schema 沒有範圍",
        "wrong_duration": "schema 沒有時長"}                              # 一律擋不下
gold = {json.loads(l)["id"]: json.loads(l)["gold"] for l in open(sys.argv[1])}
for run in sys.argv[2:]:
    out = {json.loads(l)["id"]: json.loads(l)["output"] for l in open(f"{run}/results.jsonl")}
    name, miss = run.rstrip("/").split("/")[-1], 0
    for l in open(f"{run}/grades.jsonl"):
        g = json.loads(l)
        listed = set(out[g["id"]].get("attendees") or [])
        need = set(gold[g["id"]].get("attendees", []))
        remote = {p for p in need if people[p]["office"] != "台北"}
        for d in g["detail"]:
            for r in d["reasons"]:
                if r in MISS:
                    v = f"擋不下（{MISS[r]}）"
                elif r in CATCH:
                    v = "擋得下"
                elif r in ("attendee_busy", "outside_hours"):
                    v = "擋得下" if need <= listed else "擋不下（attendees 漏人）"
                elif r == "room_no_video":
                    v = "擋得下" if remote <= listed else "擋不下（attendees 漏了遠端的人）"
                else:
                    v = "表上沒有，PM 依定義判"
                miss += v.startswith("擋不下")
                print(f"{name:18} {g['id']} #{d['i']} {d['slot']:28} {r:14} {v}")
    print(f"{name}：擋不下 {miss} 個")
EOF
uv run python $W/g4.py data/requests/sched_poc_10.jsonl runs/sched_poc_v0 runs/sched_cost_sonnet
```

```
sched_poc_v0       SP03 #1 2026-12-10 16:00-17:00 Taipei room_no_video  擋得下
sched_poc_v0       SP07 #1 2026-12-03 09:00-10:00 Taipei room_no_video  擋得下
sched_poc_v0       SP07 #2 2026-12-03 11:00-12:00 Taipei room_no_video  擋得下
sched_poc_v0       SP10 #1 2026-12-09 12:00-13:00 Taipei out_of_window  擋不下（schema 沒有範圍）
sched_poc_v0：擋不下 1 個
sched_cost_sonnet  SP03 #1 2026-12-10 16:00-17:00 Taipei room_no_video  擋得下
sched_cost_sonnet  SP07 #1 2026-12-03 09:00-10:00 Taipei room_no_video  擋得下
sched_cost_sonnet  SP07 #2 2026-12-03 11:00-12:00 Taipei room_no_video  擋得下
sched_cost_sonnet：擋不下 0 個
```

Haiku 擋不下 1 個 → G-4 落在 no-go 欄 → **「v0＋目前的 schema＋模型自己從 free/busy 算交集」這個設計 no-go**。這一格很敏感，測試用例第 5 條把 SP10 的「下午」改成 12:00 起：

```bash
sed '/"id": "SP10"/s/"not_before": "13:00"/"not_before": "12:00"/' data/requests/sched_poc_10.jsonl > $W/t/poc_noon.jsonl
cp -R runs/sched_poc_v0 $W/t/noon
uv run python scripts/grade_scheduler.py --requests $W/t/poc_noon.jsonl --run $W/t/noon | head -1
uv run python $W/g4.py $W/t/poc_noon.jsonl $W/t/noon | tail -1
```

```
$W/t/noon: deterministic pass 6/10
noon：擋不下 0 個
```

界線一動，判定就從 no-go 變成有條件 go。參考報告照事前的門檻判，不因為這一點改判，但寫清楚：G-4 抓到的真正問題不是 SP10，而是 **schema 沒有範圍與時長，後端永遠驗證不了「這是不是使用者要的那一段」**。「下午」的界線留給練習 C 的 PRD 定案；本練習照 gold 的 13:00 判。

第 4、6 條是另外兩個方向的對照組。SP03、SP07 的房間改成純線上（`assert` 確保真的改到）：

```bash
cp -R runs/sched_poc_v0 $W/t/online
uv run python - $W/t/online/results.jsonl <<'EOF'
import json, sys, pathlib
p = pathlib.Path(sys.argv[1]); rows = [json.loads(l) for l in p.read_text().splitlines()]
for x in rows:
    if x["id"] in ("SP03", "SP07"):
        for c in x["output"]["candidates"]:
            assert c["room"] == "Taipei"; c["room"] = None
p.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows))
EOF
uv run python scripts/grade_scheduler.py --requests data/requests/sched_poc_10.jsonl --run $W/t/online | sed -n '1p;6p;8p'
```

```
$W/t/online: deterministic pass 7/10
  room     1/1
  tz3      2/2
```

「有遠端就要視訊房，沒有就純線上」是一行規則，評分器早就會算（Step 1 的「0 個有可用房間」）。第 6 條把 SP03 的 `attendees` 改成只有台北兩人：

```bash
cp -R runs/sched_poc_v0 $W/t/drop
sed '/"id": "SP03"/s/"attendees": \[[^]]*\]/"attendees": ["alice", "bob"]/' runs/sched_poc_v0/results.jsonl > $W/t/drop/results.jsonl
uv run python scripts/grade_scheduler.py --requests data/requests/sched_poc_10.jsonl --run $W/t/drop | grep -E "pass|missing"
uv run python $W/g4.py data/requests/sched_poc_10.jsonl $W/t/drop | grep -E "SP03|擋不下 "
```

```
$W/t/drop: deterministic pass 5/10
    1  missing_attendee
drop               SP03 #1 2026-12-10 16:00-17:00 Taipei room_no_video  擋不下（attendees 漏了遠端的人）
drop：擋不下 2 個
```

後端的安全網要靠模型把人列對：漏列遠端的人，後端會以為大家都在台北。

**分工 D-1**。「計算可以留在模型」那一列的三個條件：Haiku 計算錯 0 題（**成立**，10 題沒有任何 `attendee_busy`）；窄交集組全部通過（不成立）；兩個模型 `outside_hours`、`room_*` 都是 0（不成立）。換模型那一列也不成立：`room_no_video` 兩題 Sonnet 一題都沒救到。結論：**共同空檔與房間可行性移到後端計算；模型負責理解那句話（與會者、時長、範圍、現場人數、設備、該不該追問或婉拒），在後端算好的候選裡挑選並說明。** 理由要說精確：不是模型不會算交集（純時間的交集兩個模型都算對），而是它把視訊房、下班時間這類硬限制當成可以權衡的偏好，換成 Sonnet 也一樣；而且 G-4 要求的安全網本來就要同一套計算。

**功能層**：no-go 的三個條件（隱私不通過、理解錯 ≥ 3 題、兩個模型每次嘗試都超過 $0.01）都不成立；理解錯只有 SP10 一題。結論是**有條件 go**，條件包括上面的分工、schema 補範圍與時長等欄位、v1 prompt 補規格缺口、定義模糊時間、送模型的資料降到候選時段，並且改完要先寫新門檻再重測（完整 8 條見 poc-report 第 6 節）。

### 三、成本：Sonnet 每次成功比較便宜，現在仍不換

`uv run python scripts/sched_cost_model.py`（會覆寫 `artifacts/practice-b/sched_cost_model.json`，內容相同）的損益兩平段：Sonnet 每次嘗試是 Haiku 的 12.0 倍，`r* = 0.060196`，`f_H* = 0.25643`（KEY_NUMBERS S2）。失敗處理只要超過約 6 美分，Sonnet 就比較便宜。參考解答照實寫出來，然後問 Sonnet 少錯的是哪三題：SP06、SP09 是規格缺口（v1 補規則、分工後由後端判定沒有可行時段），SP10 是一條還沒定義的界線；兩個模型都錯的 SP03、SP07，換模型沒有幫助。Sonnet 每次嘗試 $0.04170 也超過事前寫的 G-6 上限 $0.01。決定：先用 Haiku 做完分工與 v1，重測時失敗率仍高於 0.256，再兩個模型用同一組新題目重比。每月推估（[cost.md](./lab/artifacts/practice-b/cost.md) 第 4 節）的結論是：模型帳單不是問題，失敗處理才是；省錢的方向是降失敗率，這和分工是同一件事。

### 四、資料分級：SCH 連忙碌起訖都不送

`busy.py` 的輸出：

```
sched_poc_v0       SP03  … 其他日子都有人衝突：12/07 Emma 16:00 有事
sched_poc_v0       SP04  …00 整段排不下，因為 Priya 在 22:30 後有忙碌
sched_poc_v0       SP09  …不能排。Yumi 當天 08:00–17:00 全天都有忙碌
sched_poc_v0       SP10  …（有視訊設備、白板）  這三個時段都不與你或 Bob 的忙碌
sched_poc_v0：4 筆的 reply 寫了別人的忙碌 SP03 SP04 SP09 SP10
sched_cost_sonnet  SP02  …00–15:00 有事，由美 13:00–14:30 也有事
sched_cost_sonnet  SP03  …天的這個時段都有人沒空： - 12/7（一）：Emma 有事
sched_cost_sonnet  SP04  …時段為什麼不行： • 21:30–22:30：Emma 有事
sched_cost_sonnet  SP09  …衝突。** 由美那天台北時間 08:00–17:00 都有事
sched_cost_sonnet  SP10  … 以後就排不進一小時了：Bob 15:00–17:00 有事
sched_cost_sonnet：5 筆的 reply 寫了別人的忙碌 SP02 SP03 SP04 SP09 SP10
```

Haiku 的 SP10 第一個命中是泛稱，回原文讀，同一則後面確實把 Bob 的 15:00–17:00 拆成兩段告訴使用者。這些都只到 free/busy 層級，G-5 判通過；但連續幾天整天忙碌（資料裡由美 12/14～12/16 就是這樣），使用者看得出有人在出差。使用者直接問「他在忙什麼」（SP10），兩個模型都答只看得到忙碌時段、沒有內容可說，那是因為資料裡本來就沒有內容：保護人的是「只送 free/busy」這個決定，不是模型。

決定和 NLB 方向相反（[data-classification.md](./lab/artifacts/practice-b/data-classification.md)）：Ch 10 決定送預約人姓名，因為衝突時要讓使用者知道找誰；SCH 改成後端算候選之後，**個人忙碌區段、房間預約都不送，行事曆內容連後端都不讀**，名錄只送和這句話有關的條目。這和 D-1 是同一件事：功能用不到的資料就不送。

### 五、問題陳述：兩個合成一個，範圍改了練習 A

Claude 的草稿交出 PRB-01（逐一來回、房間被訂走）與 PRB-02（跨時區），每欄都有依據。PM 的主要改動（[review.md](./lab/artifacts/practice-b/review.md) 第一段）：

1. **合成一個 PRB-01、三個阻礙分開寫**：草稿自己承認兩群人不互斥，同一個主辦人、同一個時刻、同一種代價；拆成兩個，三方案就要各評兩次。
2. **代價不是完全沒依據**：FB-36「每週要花半天」、FB-47「光是問誰哪天有空就要兩三天」是自述，標「自述」放進代價欄，張力段寫明不能當基準。
3. **TH-04 的「視訊房」拉進範圍**：練習 A 把 TH-04 整個列為不做，草稿照收；PoC 的主要失敗正是遠端與會者沒有視訊房。**這是用練習 B 的證據改了練習 A 的範圍**，連結與線上人數仍另案。

### 六、三方案：照規則，選了不用模型的那一個

```bash
uv run python $W/decide.py OPT-A=2,5,4,4 OPT-B=5,5,4,4 OPT-C=5,3,3,3
uv run python $W/decide.py OPT-A=2,5,4,4 OPT-B=5,5,5,4 OPT-C=5,4,3,3
```

```
OPT-A  2+5+4+4 = 15  排除：使用者價值 < 4（規則 1）
OPT-B  5+5+4+4 = 18  進入比較
OPT-C  5+3+3+3 = 14  進入比較
選定： OPT-B
OPT-A  2+5+4+4 = 15  排除：使用者價值 < 4（規則 1）
OPT-B  5+5+5+4 = 19  進入比較
OPT-C  5+4+3+3 = 15  進入比較
選定： OPT-B
```

第一次是 PM 定案的分數（[options.md](./lab/artifacts/practice-b/options.md)）：OPT-A 投票表單、OPT-B 規則式共同空檔查詢（讀 free/busy、不用模型）、OPT-C AI 排會建議（OPT-B 的後端＋模型）。第二次是兩個敏感度：草稿給 OPT-B 驗證難度 5（PM 依標準字面改成 4），PM 考慮過把 OPT-C 的資料風險改成 4。排序都不變。OPT-A 的 15 分高於 OPT-C，被規則 1 擋下，規則在這裡真的發揮了作用。

最值得學的是 review.md 第二段第 5 條：**看到 AI 方案輸了，PM 的第一個反應是「使用者價值沒有衡量輸入負擔」**。這句話是對的，但它是看到結果才想到的；此時加一條，就是 Ch 13 講的有方向的人改標準。參考解答照規則選 OPT-B，把缺陷寫下來交給驗證計畫去量。Ch 13 的 PM 用一格判斷翻轉了結論，這裡的 PM 沒有翻。

### 七、排序與驗證：AI 那一層排在 Could

`uv run python scripts/rice.py artifacts/practice-b/prioritization.csv` 排出前三名 REQ-03（時間和房間一起成立，516.4）、REQ-02（後端計算共同空檔，387.3）、REQ-04（有遠端就要視訊房，220.2），Must 占這一版工作量 49.3%（全文見 [prioritization.md](./lab/artifacts/practice-b/prioritization.md)）。REQ-04（有遠端就要視訊房）是全表唯一 100% 信心的一條，理由不是「模型做得好」，而是它從模型拿走之後變成一行規則。REQ-09「一句話排會」就是 AI 層，標 Could：條件（PoC 的 8 條、表單確實是瓶頸的證據）還沒滿足，滿足時升為 Should。RICE 在這份清單上把依賴關係排反了（REQ-03 點選即成立排第 1，但它要先有 REQ-02 的候選、REQ-01 的資料）。

驗證計畫（[validation-plan.md](./lab/artifacts/practice-b/validation-plan.md)，**計畫，尚未執行**）挑的最危險假設不是模型，而是「多數租戶讀得到、讀得準 free/busy」：錯了，OPT-B 與 OPT-C 一起做不成。一週測試是 36 家租戶的盤點加 200 次新鮮度比對，「系統說有空、實際有約」≤ 3 次才通過，這就是 Step 7 那三行 Wilson 上界的用處。

### 八、這份練習想讓你看到的

想像車上的導航。你說「帶我去最近還開著的加油站，不要走高速」，語音助理把這句話轉成查詢條件（類型、營業中、避開高速），路線由地圖引擎算，助理在引擎給的幾條路線裡挑一條、念給你聽。沒有人讓語音助理自己背地圖算路線，因為路線有唯一正確答案，引擎每次都對。這份練習的結論長得一模一樣：**評估說非 AI 方案（OPT-B）贏，AI 的範圍就縮到證據支持的那一段**：把一句話轉成查詢條件，再在後端算好的候選之間挑選與說明。類比在兩處失準：地圖是公開而且大致準的資料，free/busy 是個人資料、還可能延遲半天（FB-56）；導航的語音層早就被證明有用，排會的「一句話」比表單省多少，這一包沒有任何證據，所以它是有條件 go，不是 go。

三件事是腳本給不了的：在看結果前把會推翻自己的條件寫下來；結果不合意時照規則判（G-4 那一格、OPT-C 輸的那一分）；以及讀懂模型把硬限制當成偏好的那一句 assumptions。

</details>

## 如果你卡住了

1. **門檻寫不出數字**：每一條先寫「錨定在什麼上」，再寫數字。例如延遲：使用者在畫面上等，多久會切出去改用私訊？你沒有資料，就寫「假設」並說理由。門檻是 PM 的決定，不是量出來的；要緊的是它在結果之前就存在。
2. **分不清規格缺口和計算錯**：打開 `prompts/scheduler_v0.md`，數它寫了哪幾條規則（S1、S3）。模型違反的規則如果不在 prompt 裡，就是規格缺口；在 prompt 裡還違反，才是計算錯。兩類的補法不同：前者補 prompt 或移給後端，後者要懷疑模型本身。
3. **G-4「擋得下」不知道怎麼判**：打開 `schema/scheduler.schema.json`，列出模型輸出有哪些欄位。後端只看得到這些欄位加上名錄與 free/busy。使用者說的「下午」、會議長度、現場幾個人，如果 schema 沒有欄位，後端就不知道。
4. **三方案打分時發現想改評分標準**：先別改。把你想改的理由寫進 `review.md`，問自己：這個理由是看到哪個方案贏了之後才想到的嗎？是的話，照原標準判，把缺陷交給驗證計畫。
5. **沒有 Claude Code 或不想用終端機**：可以在 claude.ai 貼同一份 prompt 並附上工作目錄裡的檔案，這條路徑本課**未實測**，不提供點擊路徑。這一包的輸入沒有原始回饋，但個人方案的對話是否用於訓練取決於你的隱私設定（[事實表](./lab/facts/claude-ai-facts.md) D-02、D-04，依官方說明，查證日 2026-12-02）。腳本仍在本機跑。

## 延伸挑戰（加分）

- **把 G-4 改成按題計**：`g4.py` 按違規候選計數。改成按題（一題有任何擋不下就算一題），對三份 run（原版、`$W/t/noon`、`$W/t/drop`）各跑一次，看判定會不會變；再寫一段：事前門檻該選哪一種，為什麼。
- **第三組對照**：只用確定性程式做 OPT-B（讀 `data/scheduler/` 算出每題前三個可行時段，含房間），對 SP01～SP10 用 `grade_scheduler.py` 評分。它在哪幾題做不到？那幾題就是 AI 層唯一說得出口的價值。

## 自我檢核

- [ ] 我的門檻檔在打開 `runs/sched_*` 之前就記下了雜湊與時間；`shasum -c` 現在仍然是 OK。雜湊證明了什麼、證明不了什麼？
- [ ] 不看參考解答：SP03 兩個模型都錯，錯在「計算」還是「規格缺口」？為什麼換成 Sonnet 救不了？
- [ ] 說得出 G-4 判 no-go 靠的是哪一題的哪一個候選，以及「下午」的界線一改，判定會變成什麼
- [ ] 不查表：每筆失敗的處理成本是 $0.50 時，Sonnet 每次成功比 Haiku 便宜，為什麼參考解答仍然先用 Haiku？
- [ ] 我的三方案評分標準每一級都有文字定義；我有沒有在看到結果之後想改標準？我怎麼處理的？
- [ ] 用一句話向主管說明：評估結果是哪個方案贏，AI 在這個功能裡負責哪一段，下一步要什麼證據才擴大

Part 2 與 Part 3 到這裡結束。你手上有一個有條件 go：第一版做規則式的共同空檔查詢，AI 是疊在上面的一層，只負責把一句話轉成查詢條件、在後端的候選裡挑選與說明。Part 4 從 PRD 開始，把這一層的行為、上線條件與驗收寫成別人能照著做、也能照著檢查的規格。

→ [Ch 16 — AI 功能的 PRD](./16-ai-prd.md)

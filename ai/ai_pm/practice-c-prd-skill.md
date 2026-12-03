# 練習 C — 寫出 pm-prd skill

> **目標**：把 Part 4–5（Ch 16–22）的方法接成一條線，用在「AI 排會建議」（代號 SCH）的 AI 層上。你要寫出自己的 pm-prd skill，讓 Claude 用它起草 PRD 兩輪（第二輪只拿得到草稿與你的審查意見），定稿時寫出 PRD 與 prompt 的逐字對應，用全新 context 冷讀一次並分三桶處理，每一次呼叫記一列 run log，最後逐版比較草稿到定稿改了什麼。交出去的 PRD 要讓下週一開工的後端工程師知道：後端先算什麼、送什麼給模型、模型回來之後擋什麼。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15、Claude Code 2.1.333。指令都在 `ai/ai_pm/lab/` 底下執行，暫存放 `W=/tmp/aipm/pc`，貼出的輸出是作者實跑的結果（路徑寫成 `$W`）。作者寫這份練習時**沒有新的模型呼叫**：參考解答的三次 PM 工作呼叫來自 `runs/practice_c/prd_round1`、`prd_round2`、`coldread`（2026-12-03，`claude-opus-5-5`，配方 P，各一次；前兩次用 `stream-json`）；功能輸出來自 `runs/sched_analysis_v1`（2026-12-03，`claude-haiku-5-5`，配方 F，`prompts/scheduler_v1.md`，加了 NOW_NOTE，40 題各一次），這一份在本練習只用來確認 v1 跑得起來，讀它是練習 E 的事。名錄、忙碌資料、請求與 gold **全部是合成的**，生成方式見 [data/scheduler/README.md](./lab/data/scheduler/README.md) 開頭與 [data/requests/README.md](./lab/data/requests/README.md) 的 SCH 節。

## 背景與動機

練習 B 交出了一個有條件 go：事前凍結的評分標準選了**不用模型**的 OPT-B（規則式共同空檔查詢）當第一版；AI 排會建議縮成疊在上面的一層（REQ-09，Could）：**模型把一句話轉成查詢條件，再在後端算好的候選時段之間挑選與說明**。主管看完那一包，在週會上說：「AI 那一層要排進下一季之前，給我一份 PRD。RD 看了要能開工，評測的人看了要知道量什麼。」會議上會有四個人追問：

- 後端工程主管：「後端要先算什麼、送給模型的情境長什麼樣子？模型回來之後，哪些錯我擋得下，哪些擋不下？」→ 呼叫方式、情境格式、重驗表。
- 評測負責人：「使用者說『下午』，你要的是幾點起？練習 B 的 SP10 就卡在這一格。gold 要改嗎？改了會不會動到練習 B 的判定？」→ 時段詞的界線與 gold 修改紀錄。
- 法務：「練習 B 決定任何人的忙碌區段都不送。PRD 守住了嗎？有沒有東西證明？」→ 送給模型的欄位與洩漏檢查。
- 主管：「這一層在什麼條件下才上線？」→ 上線條件逐條對到練習 B 的 PoC 與驗證計畫。

這一次草稿交給 Claude，而且是照**你寫的** skill 做。Ch 21 把 Ch 16–20 的方法收成了一份參考版 pm-prd；這份練習要你寫自己的版本，用它在一個沒寫過 PRD 的功能上跑兩輪，再用冷讀找它管不到的地方。核心主張和全課一樣：**人負責目標、取捨與驗收；AI 負責研究、草稿與產出。** 你會看到 skill 把段落、來源標註與「不替 PM 做決定」管得很好，取捨還是落在你身上：參考解答的 13 個決定裡，有兩個和草稿的建議相反。

> 這份練習用到的方法在 [Ch 16](./16-ai-prd.md)（PRD 只加一頁需求沒有的、PRD 與 prompt 對應表）、[Ch 17](./17-acceptance-scenarios.md)（不變條件、品質條件、降級情境）、[Ch 20](./20-cold-read.md)（冷讀與三桶）、[Ch 21](./21-workflow-to-skills.md)（skill、description、要看 stream-json）、[Ch 22](./22-run-log-versioning.md)（run log 的九欄、版本）都講過；這裡不重講，只把它們接成一條線、換一個案例。description 怎麼寫才會被觸發，[pstack Ch 28](../pstack/28-skill-authoring.md) 的「二、frontmatter：description 是觸發條件」有工程版；讓沒有上下文的 AI 找漏網例子、人再分流，[ai_bdd Ch 29](../ai_bdd/29-example-mapping.md) 的「六、AI 當 tester amigo」有實作。

**不要先看答案**：`artifacts/practice-c/` 整個資料夾、`runs/practice_c/*/` 裡的 `draft.txt`、`result.md`、`input-review-round1.md`、`prd_r0.txt`、`acceptance_r0.txt`，以及 [data/requests/GOLD_CHANGELOG.md](./lab/data/requests/GOLD_CHANGELOG.md) 的 SCH 節、[KEY_NUMBERS.md](./lab/KEY_NUMBERS.md) 的 S3 節，都是本練習的答案。`prompts/scheduler_v1.md`、`schema/scheduler_v1.schema.json`、`scripts/sched_candidates.py` 的檔頭也是（它們就是照參考 PRD 寫的），**Step 8 之前不要打開**。另外注意：LAB 現在的 `artifacts/practice-b/poc-report.md` 末尾多了一段「練習 C 補記」，會透露時段界線的決定；起草時用 `runs/practice_c/prd_round1/input-poc-report.txt`，那是當次餵給 Claude 的版本。

## 任務規格

**輸入**（都在 `lab/` 底下）：

| 檔案 | 內容 | 什麼時候可以讀 |
|---|---|---|
| `artifacts/practice-a/one-pager.md`、`themes.md` | 練習 A 的一頁需求與主題表；你自己的定案也可以 | 一開始 |
| `artifacts/practice-b/` 的 `problem-statement.md`、`options.md`、`prioritization.md`／`.csv`、`cost.md`、`data-classification.md`、`validation-plan.md` | 練習 B 的定稿；REQ 的文字以 CSV 為準 | 一開始 |
| `runs/practice_c/prd_round1/input-poc-report.txt` | 練習 B 的 PoC 報告（當次版本，沒有練習 C 補記） | 一開始 |
| `runs/practice_c/prd_round1/input-scheduler-data-README.txt` | 名錄與忙碌資料的說明，刪掉了「陷阱清單」（那是測試題的設計意圖，寫 PRD 的人不該先看到） | 一開始 |
| `runs/practice_c/prd_round1/input-nlb-prd-example.txt` | NLB 的 PRD 第 1–9 節，只當格式參考 | 一開始 |
| `schema/scheduler.schema.json`、`prompts/scheduler_v0.md` | PoC 用的輸出格式與陽春版 prompt | 一開始 |
| `skills/pm-prd/SKILL.md` | Ch 21 的參考版 pm-prd 1.0.0 | **你的 skill 寫完之後**對照 |
| `runs/practice_c/prd_round1/input-sch-rules.md` | PM 的規則草稿 S1–S8＋七個規格缺口 | **Step 2 你的缺口清單寫完之後** |
| `runs/practice_c/{prd_round1,prd_round2,coldread}/prompt.md` | 三次呼叫的任務文字 | Step 3、5、7 |
| `data/requests/sched_analysis_40.jsonl`、`runs/sched_analysis_v1` | 40 題合成請求與 v1 的凍結輸出 | Step 8 |

**交付物與驗收標準**（全部放在 `$W`）：

| 交付物 | 驗收標準 |
|---|---|
| `pm-prd/SKILL.md` | `skillcheck.py` OK；description 寫了什麼時候用、什麼時候不該觸發；PRD 十節各有一欄「檢查」；寫明輸入缺什麼就說缺什麼，不自己補 |
| `gaps.md` | 練習 B 留下、PRD 必須回答的規格缺口，每條附依據（PoC 題號或檔案與節） |
| `review-round1.md` | 對第一輪草稿的決定，每條寫理由；**至少一條和草稿的建議相反**，說得出為什麼 |
| `prd.md`、`acceptance.md` | 十節；每條 S 規則句型是「必須／不得」並標 REQ；第 4 節每條「不得」都寫了擋得下或擋不下；第 5 節沒有門檻數字；每條 REQ 至少一條 AC |
| `scheduler_v1.md` | 你的 prompt v1；`map9.py $W/prd.md $W/scheduler_v1.md` exit 0 |
| `coldread-log.md` | 冷讀的每一處分到改 PRD／待決／不做，待決附 owner 與期限，不做寫理由 |
| `run-log.md` | 每次呼叫一列，九欄；`check_runlog.py` 0 個問題 |
| `review.md` | 草稿 → 定稿改了什麼；逐版比較表；冷讀的三桶 |

**規則**：

- Claude 的工作目錄裡**不能有 gold、請求集、陷阱清單**。PRD 寫的是使用者要什麼，不是題目怎麼判。
- 第一輪的 prompt 要寫死 PM 已經決定的範圍（AI 層疊在 OPT-B 上、模型看不到任何人的忙碌區段），並要求「需要取捨的列選項與建議，不要替 PM 決定」。
- 第二輪用**新的工作目錄、新的對話**，只給草稿、審查意見與同一批輸入；你的決定照做，Claude 覺得有風險寫在回覆裡。
- 改 gold 只能改還沒被任何凍結 run 評分過的題組；改了就逐筆記錄。練習 B 用的 `sched_poc_10` 不改。

## 實作步驟建議

```bash
cd ai/ai_pm/lab
export W=/tmp/aipm/pc          # 你的工作區
export C=/tmp/aipm/pc-claude   # Claude 的工作目錄（每次呼叫一個子目錄）
export L=$PWD                  # 進子目錄跑 claude 時，用它找回 lab 裡的檔
mkdir -p $W/t $C
```

### Step 1：寫你的 pm-prd skill，先過結構檢查

在 `$W/pm-prd/SKILL.md` 寫你的版本。Ch 21 的參考版先不要看；照 Ch 16–20 的做法自己決定：PRD 要哪幾節、每節用什麼檢查判得出寫完了、AC 分哪幾種、冷讀給什麼不給什麼、回覆要寫什麼。description 要同時寫「什麼時候用」與「不該觸發」（隔壁的 pm-one-pager、pm-eval 會搶）。

寫一支只查結構的檢查。它管不了寫得好不好，但擋得下「漏了一節」「description 沒寫邊界」這類每次都可能發生的錯：

```bash
cat > $W/skillcheck.py <<'EOF'
import pathlib, re, sys
# 用法：skillcheck.py <skill 資料夾>…　只查結構，不查寫得好不好
bad = 0
for d in map(pathlib.Path, sys.argv[1:]):
    t = (d / "SKILL.md").read_text(encoding="utf-8")
    fm, body = t.split("---")[1], t.split("---", 2)[2]
    get = lambda k: (re.search(rf"^{k}: *(.+)$", fm, re.M) or [None, ""])[1]
    name, desc, ver = get("name"), get("description"), get("  version")
    probs = []
    if name != d.name: probs.append(f"name「{name}」和資料夾名不同")
    if not re.fullmatch(r"[a-z0-9-]{1,64}", name) or re.search("claude|anthropic", name): probs.append("name 不合規則")
    if "不該觸發" not in desc: probs.append("description 沒寫不該觸發")
    if not re.fullmatch(r'"\d+\.\d+\.\d+"', ver): probs.append("metadata.version 不是加引號的 x.y.z")
    rows = {int(m[1]): m[2] for m in re.finditer(r"^\| (\d+) [^|]+\|[^|]+\|([^|]*)\|$", body, re.M)}
    probs += [f"PRD 第 {n} 節不在段落表，或「檢查」欄是空的" for n in range(1, 11) if not rows.get(n, "").strip()]
    for k in ("冷讀", "待解", "（假設）"):
        if k not in body: probs.append(f"內文沒提到「{k}」")
    print(f"{d.name}: version {ver or '?'}，description {len(desc)} 字元／{len(desc.encode())} 位元組，"
          + ("OK" if not probs else "FAIL"))
    for p in probs: print("  -", p)
    bad += bool(probs)
sys.exit(1 if bad else 0)
EOF
uv run python $W/skillcheck.py $W/pm-prd skills/pm-prd; echo "exit=$?"
```

段落表的格式（`| 節 | 寫什麼 | 檢查 |`、一列一節）照參考版寫；你的格式不同就改 `rows` 那一行。位元組那一欄留給 claude.ai：兩份官方說明對 description 上限的說法不同（Ch 21 第六節，事實表 S-15a、S-15b）。參考版：

```
pm-prd: version "1.0.0"，description 373 字元／843 位元組，OK
```

### Step 2：列出 PRD 要回答的規格缺口，再準備 Claude 的工作目錄

讀 `input-poc-report.txt` 第 4–6 節與練習 B 的 `options.md`、`data-classification.md`，在 `$W/gaps.md` 列出 PRD 必須回答、練習 B 沒回答的事。提示：PoC 的分工 D-1 說模型只負責「理解與挑選」，那模型怎麼拿到候選？後端只看得到 schema 有的欄位，「下午」「下週」這種範圍要放哪？名錄沒有「團隊」欄位，「東京團隊」怎麼辦？寫完再打開 `input-sch-rules.md` 的後半，對照參考的七個缺口。

接著準備第一輪的工作目錄。工作目錄裡只放要給 Claude 的檔；`prompt.md` 不放進去，經由 `-p` 傳入：

```bash
R=runs/practice_c/prd_round1
mkdir -p $C/r1/.claude/skills/pm-prd $C/r1/inputs
cp $W/pm-prd/SKILL.md $C/r1/.claude/skills/pm-prd/
cp artifacts/practice-a/one-pager.md artifacts/practice-a/themes.md $C/r1/inputs/
for f in problem-statement options prioritization cost data-classification validation-plan; do cp artifacts/practice-b/$f.md $C/r1/inputs/; done
cp artifacts/practice-b/prioritization.csv schema/scheduler.schema.json prompts/scheduler_v0.md $C/r1/inputs/
cp $R/input-poc-report.txt $C/r1/inputs/poc-report.md
cp $R/input-nlb-prd-example.txt $C/r1/inputs/nlb-prd-example.md
cp $R/input-scheduler-data-README.txt $C/r1/inputs/scheduler-data-README.md
cp $W/sch-rules.md $C/r1/inputs/sch-rules.md      # $R/input-sch-rules.md 的 S1–S8＋你的 gaps.md
grep -rlE '"gold"|陷阱清單|GOLD_CHANGELOG' $C/r1; echo "exit=$?"
```

```
exit=1
```

`grep` 找不到任何一個字串時 exit 1：工作目錄裡沒有 gold、陷阱清單與 gold 修改紀錄。這是規則第一條的檢查，每一輪準備完都跑一次。

### Step 3：第一輪，用 stream-json 確認 skill 真的被叫了

```bash
pmrun() { claude -p "$(cat $1)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config \
    --no-session-persistence --max-turns 40 --output-format stream-json --verbose \
    --tools "Read,Write,Edit,Skill" --permission-mode acceptEdits \
    --allowedTools "Bash(uv run python scripts/*)" < /dev/null; }
( cd $C/r1 && pmrun $L/runs/practice_c/prd_round1/prompt.md > output.jsonl )
```

`pmrun` 會呼叫模型，作者沒有重跑；你的草稿會和凍結版不同。prompt 的第一句是「請用專案裡的 pm-prd skill……」，裡面寫死了「規格缺口 1～7」，你的缺口數不同就先改那兩處（改過的 prompt 存在 `$W`，路徑跟著換）；`--tools` 一定要列 `Skill`（[Ch 0](./00-environment-setup.md) 第六節）。沒有 Claude Code 可以用的話，拿凍結版做後面的步驟：`cp runs/practice_c/prd_round1/draft.txt $C/r1/prd-draft.md`。

skill 有沒有被叫，看串流，不看最後的 result（Ch 21 第四節）：

```bash
/usr/bin/grep -c '"name": *"Skill"' runs/practice_c/prd_round1/output.jsonl runs/practice_c/prd_round1/output.json
```

```
runs/practice_c/prd_round1/output.jsonl:1
runs/practice_c/prd_round1/output.json:0
```

再看它是先叫 skill 才讀輸入，還是讀到一半才想起來（凍結的兩輪一起看；Step 5 也會用這支）：

```bash
cat > $W/toolseq.py <<'EOF'
import json, sys
# 用法：toolseq.py <run 目錄>…　從 stream-json 列出工具呼叫的順序與 result 事件的摘要
for run in sys.argv[1:]:
    seq, r = [], {}
    for line in open(f"{run}/output.jsonl", encoding="utf-8"):
        e = json.loads(line)
        if e.get("type") == "assistant":
            for c in e["message"]["content"]:
                if c.get("type") == "tool_use":
                    arg = c["input"].get("skill") or c["input"].get("file_path", "").split("/")[-1]
                    seq.append(f"{c['name']}({arg})")
        elif e.get("type") == "result":
            r = e
    print(f"{run.rstrip('/').split('/')[-1]}: {len(seq)} 次工具呼叫，turns={r['num_turns']}，"
          f"${r['total_cost_usd']:.2f}，權限拒絕 {len(r.get('permission_denials', []))}")
    print("  " + " → ".join(seq[:3]) + " → …（略）→ " + seq[-1])
EOF
uv run python $W/toolseq.py runs/practice_c/prd_round1 runs/practice_c/prd_round2
```

```
prd_round1: 17 次工具呼叫，turns=19，$1.72，權限拒絕 0
  Skill(pm-prd) → Read(one-pager.md) → Read(themes.md) → …（略）→ Write(prd-draft.md)
prd_round2: 14 次工具呼叫，turns=16，$2.03，權限拒絕 0
  Skill(pm-prd) → Read(review-round1.md) → Read(prd-draft.md) → …（略）→ Write(prd-v0.2.md)
```

金額是 `claude -p` 回報的等值金額（以 2026-11 官方價目為準）。對你自己的 run 跑同一支，把 `runs/practice_c/prd_round1` 換成 `$C/r1`。

### Step 4：PM 審查，把「需要 PM 決定」逐條決定掉

草稿應該把它不該決定的事列成選項。先數有幾條（第 8 節的表；你的 skill 用別的寫法就改 `grep` 的字串）：

```bash
grep -E '^\| Q[0-9]+ \|' $C/r1/prd-draft.md | grep '需要 PM 決定' | cut -d'|' -f2 | tr -d ' ' | paste -sd' ' -
```

在 `$W/review-round1.md` 寫三段：**照收**（哪幾節保持原文）、**決定**（每條一個編號、選了什麼、理由、寫進 PRD 哪一節）、**改寫**。決定的理由要寫給第二輪那個沒有上下文的 Claude 看得懂；只寫「選 (b)」，第二輪會照字面改，改不對。幾個要特別小心的：

1. **呼叫方式**（一次還是兩次）牽動情境、重驗與成本。PoC 的 p95 離延遲上限還剩多少？兩步設計多了什麼？
2. **時段詞的界線**：你的理由必須是使用者的語意，不能是「哪個界線讓練習 B 的判定好看」。決定之後，練習 B 的判定回不回頭改？
3. **草稿的建議**：你和它不同時，寫出它的擔心哪裡是對的、你怎麼處理那個擔心。

### Step 5：第二輪，新的對話只拿得到草稿與審查意見

```bash
mkdir -p $C/r2 && cp -R $C/r1/.claude $C/r1/inputs $C/r2/
cp $C/r1/prd-draft.md $C/r2/ && cp $W/review-round1.md $C/r2/
shasum -a 256 $C/r2/prd-draft.md | cut -c1-16
( cd $C/r2 && pmrun $L/runs/practice_c/prd_round2/prompt.md > output.jsonl )
shasum -a 256 $C/r2/prd-draft.md | cut -c1-16    # 和呼叫前相同：它照指示寫新檔，沒改舊稿
uv run python $W/toolseq.py $C/r2
```

凍結那次的對照：`runs/practice_c/prd_round2/MANIFEST.json` 記的 `prd-draft.md` 雜湊是 `c78c2decad91…`，`shasum -a 256 runs/practice_c/prd_round1/draft.txt` 的前 16 碼是 `c78c2decad918fb2`，同一份。第二輪的回覆最值得讀的是「哪個決定有風險」那一段：照你的決定改寫的同時，它有沒有指出決定本身的漏洞？逐條決定收或不收，收的寫進定稿。第二輪的 prompt 也寫死了「D-1～D-13」，你的決定數不同，照 Step 3 的做法先改。

### Step 6：定稿、寫 prompt v1、核對逐字對應

定稿時刪掉草稿裡「照收」「（v0.2 新增）」這類編修痕跡，第 2 節的 AC 欄填上你寫的驗收情境編號（`acceptance.md` 由你自己寫，Ch 17 的三種分法）。然後寫 `$W/scheduler_v1.md`，第 9 節改成逐字對應表：每條規則一列，「逐字引用」欄用反引號放 prompt 的原文片段。時段詞表與 `online` 的定義這種「一個字不同就會判錯」的段落，PRD 與 prompt 要一字不差。

Ch 16 用 `trace.py chain` 核對，但它認的是 NLB 的檔名與編號；SCH 的規則叫 S1～S11，要自己寫一支：

```bash
cat > $W/map9.py <<'EOF'
import re, sys
# 用法：map9.py <prd.md> <prompt.md>　第 9 節每一段反引號引用都要在 prompt 裡逐字出現
prd, pr = (open(p, encoding="utf-8").read() for p in sys.argv[1:3])
sec = prd[prd.index("## 9."):prd.index("## 10.")]
n, miss = 0, []
for row in sec.splitlines():
    if not row.startswith("| "): continue
    cells = re.split(r"(?<!\\)\|", row)
    for q in re.findall(r"`([^`]+)`", cells[3]):
        n += 1; q = q.replace("\\|", "|")
        if q not in pr: miss.append(f"{cells[1].strip()}：{q[:24]}…")
table = prd[prd.index("| 說法 | not_before"):].split("\n\n")[0]
online = re.search(r"`online` 的定義\*\*.*?\n\n> (.+?)\n", prd, re.S).group(1)
print(f"{n} 段引用，{len(miss)} 段不在 prompt；時段詞表逐字：{table in pr}；online 定義逐字：{online in pr}")
for m in miss: print("  MISSING", m)
sys.exit(1 if miss or table not in pr or online not in pr else 0)
EOF
uv run python $W/map9.py $W/prd.md $W/scheduler_v1.md; echo "exit=$?"
```

### Step 7：冷讀一次，分三桶

冷讀者是全新 context、只開 Read、只拿到 `prd.md` 與 `acceptance.md`，扮下週一開工的後端工程師（Ch 20 第一節）。只開 Read 不能列目錄，prompt 要列出兩個檔名；不需要 `acceptEdits`，結果寫在回覆裡：

```bash
mkdir -p $C/cold && cp $W/prd.md $W/acceptance.md $C/cold/ && cp $W/prd.md $W/prd-r0.md   # prd-r0：冷讀前定稿，Step 9 用
( cd $C/cold && claude -p "$(cat $L/runs/practice_c/coldread/prompt.md)" --model claude-opus-5-5 \
    --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 10 \
    --output-format json --tools "Read" < /dev/null > output.json )
```

先讀它的三句話重述找誤讀，再把第 2 題的每一列（凍結那次是 `grep -c '^| [0-9]' runs/practice_c/coldread/result.md` → `20`）和第 3 題的每一條分三桶，寫進 `$W/coldread-log.md`。改 PRD 的，連 prompt、`acceptance.md` 要不要跟著改一起決定；改了 prompt 就重跑 `map9.py`。

### Step 8：gold、情境與評分：確認 v1 跑得起來

到這裡可以打開 `prompts/scheduler_v1.md`、`schema/scheduler_v1.schema.json`、`scripts/sched_candidates.py`，和你的版本對照。參考解答把 PRD 的一次呼叫實作成 `sched_candidates.py`：它依句子組情境（名字比對、可行區段、延伸區段、會議室、時差），`--check` 斷言情境裡沒有任何人的忙碌區段與工作時間，而且每題 gold 在情境裡做得到。LAB 的 gold 是照參考解答的界線（「下午」12:00 起）改過的；你的界線不同，就在 `$W` 做一份 gold 副本照你的界線改（測試用例第 12 條示範了做法），下面的 `--requests` 換成副本。時段界線定案後改過的兩個題組都要跑：

```bash
uv run python scripts/sched_candidates.py --requests data/requests/sched_analysis_40.jsonl --check | tail -1
uv run python scripts/sched_candidates.py --requests data/requests/sched_testset_20.jsonl --check | tail -1
uv run python scripts/grade_scheduler.py --requests data/requests/sched_analysis_40.jsonl --validate-gold | tail -1
```

```
40 requests, 0 problems
20 requests, 0 problems
40 requests, 0 problems
```

凍結的 40 筆用 `grade_scheduler.py` 評一次。`--run` 會重寫 `grades.jsonl`（**會覆寫，但內容相同**；作者跑之前備份、跑完用 `cmp` 比對過）；`--length-check --check-query` 在凍結時已寫進 run 的 `grade_config.json`，不用再加：

```bash
uv run python scripts/grade_scheduler.py --requests data/requests/sched_analysis_40.jsonl --run runs/sched_analysis_v1 \
  | grep -E "pass|後端"
```

```
runs/sched_analysis_v1: deterministic pass 39/40（含 S8 長度檢查）
query pass 40/40；det 與 query 都過 39/40
後端重驗會擋下 0 筆；det 不通過 1 筆中，後端擋得下 0、擋不下 1（SA10）
```

這一步只確認管線是通的：PRD → prompt → 情境 → 呼叫 → 評分。39/40 不是成績，理由在參考解答第六段。

### Step 9：run log、逐版比較、交件前一次跑完

每一次呼叫（兩輪起草、冷讀，以及 Step 8 若你自己跑了功能呼叫）記一列，欄位照 Ch 22 第一節的九欄；練習 C 的列不併進主表，編號寫 C1、C2……。Ch 22 的 `check_runlog.py` 只認數字編號；下面這版改了編號的比對，另外加一條 skill 欄要有版本號：

```bash
cat > $W/check_runlog.py <<'EOF'
import re, os, sys
from collections import Counter
# Ch 22 的 check_runlog.py，編號改成接受 C1、C2…；另外檢查 skill 欄有版本號
path = sys.argv[1]
rows = [l for l in open(path, encoding="utf-8") if re.match(r"^\| C?\d+ \|", l)]
problems, adopt = [], Counter()
for i, l in enumerate(rows, 1):
    c = [x.strip() for x in l.strip().strip("|").split("|")]
    if len(c) != 9:
        problems.append(f"第 {c[0]} 列：{len(c)} 欄，應為 9 欄"); continue
    n, run, batch, skill, used = c[0], c[2], c[4], c[5], c[8]
    if int(n.lstrip("C")) != i:
        problems.append(f"第 {n} 列：編號不連續（應為 {i}）")
    for p in re.findall(r"`(runs/[^`]+)`", run):
        if not os.path.isdir(p):
            problems.append(f"第 {n} 列：{p} 不存在")
    if "（否）" in batch:
        problems.append(f"第 {n} 列：輸入沒有去識別")
    if not re.search(r"\d+\.\d+\.\d+|^無", skill):
        problems.append(f"第 {n} 列：skill 欄沒有版本號，也沒寫「無」")
    adopt[used.split("（")[0]] += 1
print(f"{path}：{len(rows)} 列；採用 {dict(adopt)}")
for p in problems:
    print("  [FAIL]", p)
print(f"問題 {len(problems)} 個")
sys.exit(1 if problems else 0)
EOF
uv run python $W/check_runlog.py $W/run-log.md
```

**逐版比較**：同一份 PRD 走過四版（第一輪草稿、第二輪草稿、冷讀前定稿、冷讀後定稿），逐版數幾樣腳本數得出來的東西，看每一步改的是什麼：

```bash
cat > $W/versions.py <<'EOF'
import re, sys
# 用法：versions.py 標籤=檔案 …　逐版數幾樣腳本數得出來的東西
cols = ["行數", "（假設）", "需要PM決定", "S規則", "待解Q", "冷讀"]
print(f"{'版本':8}" + "".join(f"{c:>8}" for c in cols))
for arg in sys.argv[1:]:
    tag, path = arg.split("=", 1)
    t = open(path, encoding="utf-8").read()
    v = [t.count("\n"), t.count("（假設"), t.count("需要 PM 決定"),
         len(set(re.findall(r"^\| \*{0,2}(S\d+)\*{0,2} \|", t, re.M))),
         len(set(re.findall(r"^\| (Q\d+) \|", t, re.M))), t.count("冷讀")]
    print(f"{tag:8}" + "".join(f"{x:>8}" for x in v))
EOF
uv run python $W/versions.py v0.1=$C/r1/prd-draft.md v0.2=$C/r2/prd-v0.2.md v1.0-r0=$W/prd-r0.md v1.0=$W/prd.md
```

（`$W/prd-r0.md` 是 Step 7 送出之前存的冷讀前定稿。）交件前把 `skillcheck.py`、`map9.py`、`check_runlog.py`、`sched_candidates.py --check` 各跑一次，都要是 OK、0 個問題或 0 problems。

## 測試用例

第 1、3、4、6、7、8、10、11 條就是上面的步驟（換成參考產物或凍結檔）；其餘在 `$W/t/` 的副本上做，不動 LAB 的檔案。「實跑」欄是作者跑出的結果；第 2、5、9、12、13 條的輸出貼在表格下面，第 14 條會透露答案，輸出放在參考解答裡。

| # | 輸入／操作 | 預期 | 實跑 |
|---|---|---|---|
| 1 | `skillcheck.py skills/pm-prd` | `OK`，exit 0 | 相同 |
| 2 | 參考 skill 的副本刪掉「不該觸發」那半句、清空第 5 節的檢查欄 | 兩條 FAIL，exit 1 | 相同 |
| 3 | 用參考 skill 照 Step 2 準備工作目錄，`grep` gold 等三個字串 | 找不到，exit 1 | 相同 |
| 4 | 兩輪的 `output.jsonl` 與 `output.json` 各數一次 `Skill` | 串流各 1、result 各 0 | 相同 |
| 5 | Step 2 準備的工作目錄，逐檔 sha256 對 `prd_round1/MANIFEST.json` 的 `inputs` | 16 個輸入都和凍結那次相同 | 相同 |
| 6 | `toolseq.py` 跑兩輪 | 兩輪的第一個工具呼叫都是 `Skill(pm-prd)`，權限拒絕 0 | 相同 |
| 7 | 第一輪草稿裡標「需要 PM 決定」的 Q | 12 條：Q1～Q10、Q12、Q15 | 相同 |
| 8 | `map9.py` 對參考 PRD 與 `prompts/scheduler_v1.md` | 22 段引用、0 段不在 prompt、兩個逐字都是 True，exit 0 | 相同 |
| 9 | prompt 副本把「下午」改成 13:00 起，再跑 `map9.py` | 1 段 MISSING、時段詞表 False，exit 1 | 相同 |
| 10 | `sched_candidates.py --check`（40 題、20 題） | 都是 0 problems | 相同 |
| 11 | `grade_scheduler.py --run runs/sched_analysis_v1` | 39/40、query 40/40、擋不下 1（SA10）；`grades.jsonl` 不變 | 相同 |
| 12 | gold 副本把 SA02 的「下午」改回 13:00 起、SA30 補回 `not_after` 18:00，評同一批輸出 | 38/40、`q_time` 2 筆、擋不下 2 筆（SA02、SA10） | 相同 |
| 13 | `check_runlog.py` 對參考 README 的 C1～C4，再加一列寫壞的 C5 | 前者 0 個問題；後者 2 個 FAIL，exit 1 | 相同 |
| 14 | `versions.py` 跑參考的四版 | 「需要 PM 決定」逐版歸零、待解 Q 先減後增 | 相同 |

第 2 條：

```bash
mkdir -p $W/t/bad/pm-prd
sed -e 's/。不該觸發：.*$/。/' -e 's/| 這一節沒有任何門檻數字 |/| |/' skills/pm-prd/SKILL.md > $W/t/bad/pm-prd/SKILL.md
uv run python $W/skillcheck.py $W/t/bad/pm-prd; echo "exit=$?"
```

```
pm-prd: version "1.0.0"，description 233 字元／537 位元組，FAIL
  - description 沒寫不該觸發
  - PRD 第 5 節不在段落表，或「檢查」欄是空的
exit=1
```

第 5 條（在 `$C/r1` 準備好之後；skill 用 `skills/pm-prd/SKILL.md`、`sch-rules.md` 用 `$R/input-sch-rules.md` 原檔時 16 個都相同，換成你自己的 skill 或併入你的 gaps.md，那一兩個不同是正常的）：

```bash
(cd $C/r1 && shasum -a 256 inputs/* .claude/skills/pm-prd/SKILL.md) > $W/t/r1.sha
uv run python - $W/t/r1.sha runs/practice_c/prd_round1/MANIFEST.json <<'EOF'
import json, sys
got = {l.split()[1]: l.split()[0] for l in open(sys.argv[1])}
want = {i["as"]: i["sha256"] for i in json.load(open(sys.argv[2]))["inputs"]}
diff = [k for k in want if got.get(k) != want[k]]
print(f"{len(want)} 個輸入，和凍結那次不同的：{diff or '無'}")
EOF
```

```
16 個輸入，和凍結那次不同的：無
```

第 9 條：

```bash
sed 's/| 下午 | 12:00 | 18:00 |/| 下午 | 13:00 | 18:00 |/' prompts/scheduler_v1.md > $W/t/v1_pm13.md
uv run python $W/map9.py artifacts/practice-c/prd.md $W/t/v1_pm13.md; echo "exit=$?"
```

```
22 段引用，1 段不在 prompt；時段詞表逐字：False；online 定義逐字：True
  MISSING PD-6 時段詞（逐字）：| 下午 | 12:00 | 18:00 |…
exit=1
```

改一個數字，兩道檢查同時抓到。PRD 改了界線卻忘了改 prompt（或反過來），評測量的就是另一份規格。

第 12 條（只把 SA02 改回舊界線、SA30 改回看輸出之前的 gold，評同一批凍結輸出，看 gold 的一格能讓判定差多少）：

```bash
sed -e '/"id": "SA02"/s/"not_before": "12:00"/"not_before": "13:00"/' \
    -e '/"id": "SA30"/s/"not_before": "13:00"}/"not_before": "13:00", "not_after": "18:00"}/' \
    data/requests/sched_analysis_40.jsonl > $W/t/sa40_old.jsonl
cp -R runs/sched_analysis_v1 $W/t/old
uv run python scripts/grade_scheduler.py --requests $W/t/sa40_old.jsonl --run $W/t/old | grep -E "pass|q_time|out_of|後端"
```

```
$W/t/old: deterministic pass 38/40（含 S8 長度檢查）
    1  out_of_window
query pass 38/40；det 與 query 都過 37/40
    2  q_time
後端重驗會擋下 0 筆；det 不通過 2 筆中，後端擋得下 0、擋不下 2（SA02、SA10）
```

SA02「12/17 下午跟東京的由美視訊 30 分鐘」，模型照 PRD 把下午寫成 12:00 起、給了 12:00 的候選。照舊界線那是 `out_of_window`，而且**後端擋不下**：模型的查詢條件和它的候選自洽，後端只驗得了自洽，驗不了「這是不是使用者要的那一段」。這就是 PRD 第 4 節「擋不下」那一列的實例，也是界線必須在 PRD 裡定死、gold 跟著改的理由。

第 13 條：

```bash
grep '^| C' artifacts/practice-c/README.md > $W/t/runlog.md
uv run python $W/check_runlog.py $W/t/runlog.md | tail -1
echo '| C5 | 2026-12-04 | `runs/practice_c/prd_round3` | ST-07（練習 C） | 同 C2 | pm-prd | PRD 草稿 v0.3 | 好多了 | 是 |' >> $W/t/runlog.md
uv run python $W/check_runlog.py $W/t/runlog.md; echo "exit=$?"
```

```
問題 0 個
$W/t/runlog.md：5 列；採用 {'部分': 1, '是': 4}
  [FAIL] 第 C5 列：runs/practice_c/prd_round3 不存在
  [FAIL] 第 C5 列：skill 欄沒有版本號，也沒寫「無」
問題 2 個
exit=1
```

和 Ch 22 一樣，「好多了」這種理由它抓不到。

## 完整參考解答

**做完再看**！缺口怎麼列、決定怎麼做都沒有唯一答案；對答案時看的是「每個決定說得出依據嗎、和草稿不同時理由寫給第二輪看得懂嗎、冷讀的每一處都進了某一桶嗎」。參考產物在 [artifacts/practice-c/](./lab/artifacts/practice-c/README.md)：`README.md`（怎麼做出來的、run log 四列、和 NLB 的差異）、`prd.md`（v1.0）、`acceptance.md`（AC-01～AC-26）、`review.md`（人改了什麼）。寫的人是作者（寫這門課的 Claude）扮演 PM，不是真人 PM。

<details>
<summary>點開參考解答</summary>

### 一、skill：沒有自己改寫，用的是 Ch 21 的 pm-prd 1.0.0

參考解答直接用 `skills/pm-prd/SKILL.md`（1.0.0，只有 SKILL.md，沒有範本），所以它也是你對照自己版本的那一份。兩輪的 prompt 第一句都點名 skill，串流裡各有一次 `Skill` 呼叫，之後才開始 Read（測試用例第 4、6 條）。

**skill 管住的**：十節的段落與每節的檢查（「第 5 節不能有門檻數字」「每條不得都說得出誰擋」）、來源標註、待解問題要有 owner。草稿在這幾點上都合格。

**skill 管不到的**（這三條就是你的版本該補的地方）：

1. 「開始之前」要讀洞察卡（INS），練習 B 沒有洞察卡；第一輪自己改成「依據欄放 TH／FB 與 PoC」並在文件裡寫明。skill 該寫「缺哪一份就用什麼替代、寫在哪」。
2. 第五節的 `trace.py chain` 認的是 NLB 的檔名與編號，不認 SCH 的 REQ-09.x 與 S 規則；第 9 節的逐字對應要另外核對（Step 6 的 `map9.py`）。
3. 冷讀那節要「修完再讀一輪」，參考解答的預算只夠一輪（三次 Opus 呼叫：兩輪起草＋一次冷讀），修完沒有再讀。這一點照實記在 review.md。

### 二、第一輪：草稿把選項攤開，PM 推翻了兩個建議

草稿 v0.1（`runs/practice_c/prd_round1/draft.txt`，297 行）照十節寫完，把 REQ-09 拆成 REQ-09.1～09.6，S1～S8 照分工改寫並加了 S9（追問只問一件事）、S10（不得自己加偏好），七個缺口裡六個列成「需要 PM 決定」，加上它自己找到的另外六條，第 8 節共 12 條（測試用例第 7 條），每條都有選項、代價與建議。PM 的審查意見做了 13 個決定（定稿改名 PD-1～PD-13，避免和練習 B 的分工 D-1 撞名）。最重要的兩個和草稿相反：

| 決定 | 草稿的建議 | PM 的決定與理由 |
|---|---|---|
| PD-1 呼叫方式 | 兩步（理解 → 確認 → 後端算 → 挑選） | **一次呼叫**：後端先用名字比對與預設範圍算好可行區段，模型一次交出查詢條件＋候選。PoC 的 p95 14.3 秒離 15 秒只剩 0.7 秒；改條件時交給 OPT-B 重算，不需要第二次呼叫。代價（送得比較多、後端可能猜錯組合）寫進 PRD，兩步列為替代方案 |
| PD-6 「下午」 | 13:00 起（和既有 gold 一致） | **12:00–18:00**，「中午」「午餐後」另列：語意以使用者為準，13:00 是寫題目的人自己定的。草稿的擔心（看到結果才改定義）是對的，所以練習 B 的判定不回頭改、gold 的修改逐筆記錄 |

review.md 第一節多寫了一句值得學的誠實：PD-1 寫的是產品理由，但評測預算（40 次 Haiku）只夠一題一次呼叫，這個限制也在，照實記下。

### 三、第二輪：照決定改寫，也指出決定的漏洞

v0.2（362 行）照 13 個決定改寫，沒有重新討論；但回覆列了 8 條「這個決定有風險或和輸入檔有出入」（`runs/practice_c/prd_round2/result.md`）。PM 收了 5 條，其中兩條變成新的待解問題：延伸區段只在整組完全沒有交集時才列，使用者說「我晚上可以」時可能用不上（改成待解 Q18，先量頻率）；「使用者一律算與會者」和一頁需求裡替主管排會的秘書衝突（寫進「不在這一案」、加 Q19）。另外接受了它的提議：情境多附一行時差，S3 改成「依區段的當地時間與時差推出」。

PM 定稿時另外改的：刪編修痕跡、刪「候選要對齊 15 分鐘」、句數改成「後端不擋、只進評測」、上線條件 C-9 補最少人數、第 9 節改成逐字對應表、AC 由 PM 自己寫（沒有 Claude 草稿）。

### 四、冷讀：20 處用猜的，一處是真錯

冷讀（`runs/practice_c/coldread`，4 turns）讀的是冷讀前的 `prd_r0.txt` 與 `acceptance_r0.txt`。三句話重述沒有誤讀；第 2 題 20 處（prompt 設的上限就是 20，所以這個數字不代表洞只有這麼多），review.md 第三節的表把它們分成改 PRD 17 處、待決 3 處（併成 Q20、Q21）；第 3 題列了 20 條走得到但沒定義的分支（review.md 依細項算約 25 條），同樣分三桶，其中 3 條不做（例如「使用者不在台北辦公室」：v1.0 只對台北時區的租戶開放）。最有價值的三處：

- **#5 是真錯**：冷讀前的 S1 要求候選落在「這組與會者」的區段，但 SA39 這種句子（「她下午那場會如果是跟 David 開的」）會讓後端把 David 算進組合，模型正確地不列 David，就會被重驗擋下。S1 改成「區段所屬的組合包含模型的全部 attendees（組合可以比 attendees 多）」，評分器的 `not_in_block` 跟著改。
- **#3 婉拒被重驗擋掉**：「開 5 小時」照 S7 該婉拒，模型會老實填 `duration_min = 300`，冷讀前的第 4 節會把這個婉拒擋成「無法處理」。改成查詢條件的檢查只在 `suggest` 時擋顯示。
- **#1 情境格式只存在腳本裡**：評測結果只對那個格式成立。PRD 加了 3.4 節情境範例，寫明正式後端要逐字相同，否則重跑評測。

### 五、gold 的修改：兩題組改、一題組刻意不改，還有一筆看過輸出才改

PD-6 定案後，`sched_analysis_40` 與 `sched_testset_20` 裡「下午」的 gold 從 13:00 起改成 12:00 起，原本漏寫時段的 SA25 一併補上（它們在這之前沒有被任何凍結 run 評分過）；練習 B 的 `sched_poc_10` 刻意不改，因為練習 B 的判定、成本與 KEY_NUMBERS 都釘著它（照新界線 SP10 會改判通過，10 題 5 → 6，只記在練習 B 的 poc-report 末尾）。跑完 `runs/sched_analysis_v1` 之後又改了一題：SA30「午餐後」的 gold 原本有 `not_after` 18:00，PRD 的時段詞表定成不設，模型照 PRD 填 null 卻被 `--check-query` 判錯，錯的是 gold。這是看過輸出才改的，逐筆記在 GOLD_CHANGELOG 的 SCH 節；測試用例第 12 條把兩處改回去，就看得到差別。

### 六、v1 跑得起來，但 39/40 不是成績

`runs/sched_analysis_v1`：確定性檢查 39/40（含句數），查詢條件 40/40；`cost.py` 的每次嘗試 $0.00206、平均輸入 8,111 token、p95 13.0 秒（`uv run python scripts/cost.py runs/sched_analysis_v1` 的輸出，與 KEY_NUMBERS R 節、S4 節一致；以 2026-11 官方價目為準，`claude -p` 回報的等值金額，作者機器上、含 CLI 啟動）。情境字數從 v0 的 8,496 降到平均 2,662（MANIFEST 的 `context_chars`），平均輸入 token 卻和 v0 的 8,594 差不多：prompt v1 長得多，結構化輸出工具也算在輸入裡。

唯一的失敗是 SA10「12/15 跟倫敦的 Oliver 和紐約的 Priya 開 30 分鐘，我那天可以在家待到晚上十點」。後端給的情境裡，12/15 有一段只要使用者晚上配合的延伸區段：

```bash
uv run python scripts/sched_candidates.py --text "12/15 跟倫敦的 Oliver 和紐約的 Priya 開 30 分鐘，我那天可以在家待到晚上十點" \
  | grep -A4 '^12/15' | sed -n '1p;4p'
```

```
12/15（二）
  - 21:00–22:30｜當地時間：倫敦 13:00–14:30、紐約 08:00–09:30｜工作時間外：alice（當地 21:00–22:30）
```

使用者說了可以待到十點，模型卻回了婉拒（凍結的 reply 開頭）：

```
12/15 這天排不出 30 分鐘的會：你可以到晚上十點，但 12/15 晚上的可行區段都需要 Priya 在紐約的清晨（例如 20:00–21:00 台北時，紐約 07:00–08:00）配合，而你沒有說她可以例外……（略：全文見 runs/sched_analysis_v1/results.jsonl 的 SA10）
```

錯的婉拒不會產生違規候選，所以模擬的後端重驗擋不下它，這正是 PRD 第 4 節「擋不下」的第三列。reply 還超過兩句。

為什麼 39/40 不能當成績：**作者在寫 prompt v1、PRD 的規則與 `sched_candidates.py` 之前，已經讀過這 40 題的 gold**（辦公室群體展開 PD-2 就是讀到測試集 ST11 才寫的），這是 in-sample 的數字（KEY_NUMBERS S3 的標題寫明）；40 題是分層抽樣、難例偏多；而且共同空檔、工作時間、房間都由後端算好，模型能違反的結構化規則本來就少了，剩下的品質問題在 reply 的文字裡，要靠練習 E 的判準與評審。

### 七、逐版比較：每一步改的是什麼

```bash
uv run python $W/versions.py v0.1=runs/practice_c/prd_round1/draft.txt v0.2=runs/practice_c/prd_round2/draft.txt \
  v1.0-r0=runs/practice_c/coldread/prd_r0.txt v1.0=artifacts/practice-c/prd.md
```

```
版本            行數    （假設）  需要PM決定     S規則     待解Q      冷讀
v0.1         297      17      22      10      15       0
v0.2         362      22       1      11       6       0
v1.0-r0      369      18       0      11       8       2
v1.0         410      15       0      11      10      33
```

讀法：第一輪草稿把取捨攤開（「需要 PM 決定」22 處、待解 15 條）；第二輪照 13 個決定收掉大半（剩下那 1 處是修訂紀錄裡的字），代價是假設變多（17 → 22），新增的多半是一次呼叫的實作細節（情境附時差、`default_duration` 的型別、對齊 15 分鐘）；PM 定稿刪掉一些、加了第二輪指出的 Q18、Q19；冷讀後再加 Q20、Q21，「冷讀」出現 33 次，因為每一處修改都標了來源。待解問題先減後增是正常的：決定掉的是取捨，冷讀找出的是實作上的未知。三次呼叫的成本：兩輪起草 $1.72、$2.03，冷讀 $0.80（各自 MANIFEST 的 `total_cost_usd`，等值金額）。

run log 四列在 [README.md](./lab/artifacts/practice-c/README.md) 的「執行紀錄」：C1 第一輪採用「部分」（兩個決定和草稿相反）、C2 第二輪「是」、C3 冷讀「是」、C4 `runs/sched_analysis_v1`「是」。功能呼叫另計：凍結的 40 次 Haiku 之外，還有 4 次沒有凍結的試跑（README 寫明），共 44 次。

### 八、這份練習想讓你看到的

想像裁縫的紙型。老師傅把一款襯衫的紙型畫好：哪幾片、縫份留多少、對合記號在哪，每一片都標了尺寸怎麼量。紙型管得住「做出來是一件完整的襯衫」，管不了「這位客人要長袖還是短袖」；量身與選布是客人與師傅當面決定的。第一次假縫試穿，客人說領口太緊，師傅照著改；最後請一位沒量過這位客人的學徒，只拿紙型和訂單自己縫一件，縫不下去的地方就是訂單沒寫清楚的地方。skill 是紙型，PRD 是那件襯衫，第一輪是假縫，第二輪是照試穿意見修改，冷讀是那位學徒，run log 是紙型角落的改版紀錄。

類比在三處失準：紙型每次裁出同樣的形狀，skill 每次跑出不同的草稿（你重跑一定和凍結版不同）；紙型不會提出選項，skill 會讓 Claude 把取捨與建議攤開，而好的 PM 有時要推翻建議（PD-1、PD-6）；襯衫的問題試穿就看得出來，PRD 的問題要到有人照著實作（冷讀 #5）、或拿資料跑過一次（SA30 的 gold）才看得出來。

三件事是腳本給不了的：決定和草稿不同時把理由寫到第二輪看得懂；看出冷讀那 20 處裡哪一處是真錯而不是寫得不夠細；以及承認自己的數字是 in-sample。

</details>

## 如果你卡住了

1. **skill 寫不出「檢查」欄**：每一節問自己，一位審稿人不讀內容、只看格式，憑什麼判斷這一節寫完了？「每個數字有出處」「每條不得都說得出誰擋」「這一節沒有任何門檻數字」都是這種句子。判不出來的，那一節可能其實是兩節。
2. **第一輪草稿替你做了決定**：回頭看 prompt 有沒有明寫「需要 PM 取捨的列選項與建議，不要替 PM 決定」，skill 的回報段有沒有「不要自己替待解問題做決定」。兩處都有還是發生，就在審查意見裡把那一條當成新的決定重寫一次，理由寫清楚。
3. **第二輪把你的決定改回草稿的建議**：審查意見裡的決定要寫成「選了什麼＋為什麼不選另一個」，只寫結論，沒有上下文的 Claude 會找到草稿裡的理由把它改回去。prompt 也要明說「PM 的決定照做，覺得有風險寫在回覆裡」。
4. **`map9.py` 一直報 MISSING**：它假設第 9 節第三欄是引用、時段詞表的表頭是 `| 說法 | not_before`、`online` 定義寫在粗體標題後的引言裡（參考 PRD 的寫法），你的寫法不同先改那三處。其餘最常見的是表格裡的 `|` 被跳脫成 `\|`、全形與半形的冒號或括號不同，或 prompt 改了措辭但 PRD 沒跟上。印出那一段，在 prompt 裡用 `grep -F` 找前五個字，就知道從哪裡開始不同。
5. **不知道冷讀的某一處該進哪一桶**：問「這一處不改，下週一的工程師會寫出什麼錯的行為」。寫得出具體錯誤、而且你現在就能決定的，進「改 PRD」；寫得出錯誤但要等別人（OPT-B 的負責人、量測結果）的，進「待決」附 owner 與期限；寫不出錯誤、或刻意不支援的，進「不做」並寫理由。
6. **同一個任務不要同時跑兩份**：這份參考解答是兩個並行的 agent 一起做出來的，第一輪執行期間工作目錄出現過不是那次呼叫寫的檔（`prd_round1/MANIFEST.json` 的 `known_issue`），試跑的呼叫也多了一倍。一個任務一個工作目錄、一次一個對話。
7. **沒有 Claude Code 或不想用終端機**：skill 可以打包上傳到 claude.ai（ZIP 的根是 skill 資料夾，事實表 S-11；description 的上限兩份說明不同，S-15a、S-15b），這條路徑本課**未實測**，不提供點擊路徑。上傳的輸入沒有原始回饋，但個人方案的對話是否用於訓練取決於你的隱私設定（[事實表](./lab/facts/claude-ai-facts.md) D-02、D-04，依官方說明，查證日 2026-12-02）。腳本仍在本機跑。

## 延伸挑戰（加分）

- **pm-prd 1.1.0**：把參考解答第一段「skill 管不到的」三條寫進你的 skill（沒有 INS 時的替代、不是 NLB 時怎麼核對第 9 節、冷讀預算不夠第二輪時寫什麼），照 [Semantic Versioning](https://semver.org/) 決定該升哪一位、寫一段 CHANGELOG；再照 Ch 22 第五節，用同一批輸入跑新舊兩版，用 `versions.py` 與你的審查清單並排比較。參考解答沒有做這一步。
- **第二輪冷讀**：用同一份任務文字冷讀冷讀後的 `prd.md`，照 Ch 20 第五節比較兩輪：哪些洞消失了、修補在旁邊長出了什麼？
- **自己的 prompt 跑一次**：`run_scheduler.py --prompt $W/scheduler_v1.md --schema schema/scheduler_v1.schema.json --context-mode candidates --requests data/requests/sched_analysis_40.jsonl --out runs/my_pc_v1`（40 次 Haiku 呼叫；保留預設的 NOW_NOTE），用 `grade_scheduler.py --length-check --check-query` 評分，和凍結的 39/40 比。記得兩份都是 in-sample。

## 自我檢核

- [ ] 不看參考解答：一次呼叫和兩步呼叫各要後端在呼叫前算什麼？哪一個送給模型的東西比較多，為什麼參考解答還是選它？
- [ ] Step 2 的 `grep` 為什麼期待 exit 1 而不是 0？任務規格的第一條規則用哪一句話說明工作目錄裡為什麼不能有 gold 與陷阱清單？
- [ ] 不查表：SA02 用舊的「下午」界線評，為什麼後端擋不下？這說明了後端重驗能驗什麼、不能驗什麼
- [ ] 把 PD-6 的理由刪掉、只留「下午 12:00 起」，第二輪的 Claude 最可能怎麼改？參考解答用哪兩個做法防止「看到結果才改定義」？
- [ ] 用一句話向主管說明：AI 排會建議這一層做什麼、不做什麼、在什麼條件下才上線

## 延伸閱讀

- **[Extend Claude with skills](https://code.claude.com/docs/en/skills)** — Anthropic，Claude Code Docs（持續更新）
  - **讀哪裡**：「Configure skills」的「Frontmatter reference」與「Control who invokes a skill」、「Troubleshooting」的「Skill not triggering」「Skill triggers too often」
  - **學到什麼**：專案 `.claude/skills/<name>/SKILL.md` 的結構與觸發；Step 1 寫 description、Step 3 確認 skill 被叫
  - **前提知識**：會用 Claude Code
- **[Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)** — Anthropic，Claude Platform Docs（持續更新）
  - **讀哪裡**：「Core principles」（Set appropriate degrees of freedom）、「Evaluation and iteration」（Build evaluations first）、「Advanced: Skills with executable code」的「Create verifiable intermediate outputs」
  - **學到什麼**：先寫檢查再寫 skill、讓中間產物可以被驗證；本練習的 `skillcheck.py`、`map9.py` 就是這個原則
  - **前提知識**：讀過上一條
- **[Semantic Versioning 2.0.0](https://semver.org/)** — Tom Preston-Werner，semver.org（持續更新，規格版本 2.0.0）
  - **讀哪裡**：「Summary」、FAQ 的「How should I deal with revisions in the 0.y.z initial development phase?」
  - **學到什麼**：延伸挑戰把 pm-prd 升版時，改了輸出格式與只加檢查各該升哪一位
  - **前提知識**：無

Part 4 與 Part 5 到這裡結束。你手上有一份 RD 讀得懂、每一條都回得到來源的 PRD，和一份會產生下一份 PRD 的 skill。Part 6 換一種讀者：在寫程式之前，先讓使用者與設計師點得到這個功能長什麼樣子。

→ [Ch 23 — 可點擊原型](./23-clickable-prototype.md)

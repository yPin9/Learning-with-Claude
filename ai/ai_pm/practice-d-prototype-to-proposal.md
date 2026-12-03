# 練習 D — 從原型到提案

> **目標**：把 Part 6（Ch 23–27）的方法在 AI 排會建議（SCH）的 AI 層上從頭走一次。你要交出一包四件：一個用凍結輸出當假資料、用 Playwright 驗過的可點擊原型；一份只寫差額的工程交付文件，重點是行事曆同步與新鮮度；一頁商業提案，價值、成本、風險一律和「只有 OPT-B」比；一份試點計畫，對照組是只有 OPT-B。最後要能回答產品負責人一句話：AI 層要不要開工，不開工的話下一步花多少錢量什麼。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15、Playwright Python 1.64.1、chromium 156.0.8078.4、Claude Code 2.1.333。指令都在 `ai/ai_pm/lab/` 底下執行，暫存放 `W=/tmp/aipm/pd`，貼出的輸出是作者實跑的結果（路徑寫成 `$W`）。作者寫這份練習時**沒有新的模型呼叫**：原型的假資料是練習 C 凍結的 `runs/sched_analysis_v1`（配方 F、`claude-haiku-5-5`、`prompts/scheduler_v1.md`、candidates 情境、2026-12-03）摘出的 8 筆；參考解答的原型草稿來自 `runs/practice_d/prototype`（2026-12-03，`claude-opus-5-5`，配方 P，pm-prototype skill，一次呼叫）。交付文件、提案、試點計畫在參考解答裡**沒有 Claude 草稿**，是作者扮演的 PM 直接寫的，也沒有做冷讀與財務主管挑戰。名錄、忙碌資料、請求、產品事件**全部是合成的**，見 [data/scheduler/README.md](./lab/data/scheduler/README.md) 開頭與 [data/README.md](./lab/data/README.md)。

## 背景與動機

練習 C 交出了 AI 排會建議的 PRD v1.0。它的範圍很窄：練習 B 的評分選了不用模型的 OPT-B（規則式共同空檔查詢），第一版先做它；AI 層疊在上面，負責把一句話轉成查詢條件，再在後端算好的可行區段裡挑 1～3 個候選並說明。PRD 寫好了，產品負責人在週會上說：「AI 層要不要開工，兩週後我要看到東西。」會議上有四個人等著你：

- 設計主管：「主辦人看到候選卡，會直接點，還是回去私訊問人？」→ 原型，而且要先說清楚它要幫我們決定什麼。
- OPT-B 的後端負責人：「你的 AI 層要叫我的計算，參數我收不收？系統說某人有空，那個『有空』是多久以前的資料？」→ 交付文件。
- 財務：「OPT-B 已經要做了。多一個 AI 層，比只有 OPT-B 多賺什麼？」→ 一頁提案。
- 客戶成功：「要找哪幾家試？怎樣算成功、什麼時候喊停？」→ 試點計畫。

這份練習有兩個主軸，貫穿四份文件：

1. **AI 層是增量。** 共同空檔、時差、視訊房的價值屬於 OPT-B，不管 AI 層做不做都會有。AI 層的價值只剩「比填 OPT-B 的表單好多少」，而那個差距是整包裡最沒量過的數字。比較基準寫成「現況」，提案就會把 OPT-B 的功勞算給 AI。
2. **交付的關鍵是行事曆同步與新鮮度。** 練習 B 驗證計畫排第 1 的最危險假設，是「讀不讀得到 free/busy、系統說有空時那個人是不是真的有空」（FB-56：「Google 行事曆同步常常延遲半天，系統顯示我有空，其實我早就被約走了。」）。這個假設錯了，OPT-B 和 AI 層一起做不成；它半對，AI 層會把延遲包裝成一段很有自信的說明。

> 這份練習用到的方法在 [Ch 23](./23-clickable-prototype.md)（決策句、凍結輸出當假資料、Playwright）、[Ch 25](./25-engineering-handoff.md)（只寫差額、EARS、待決與阻擋項）、[Ch 26](./26-business-proposal.md)（七欄、數字由腳本算、保守與樂觀）、[Ch 27](./27-pilot-plan.md)（影子模式、事先算樣本數、決策表）都講過；這裡不重講，只把它們接成一條線、換一個案例。「每次執行成本、建置與維護成本要和人工基準比」的框架，[harness Ch 41](../harness_engineering/41-when-to-agentify.md) 的「ROI：技術上適合，經濟上也得划算」有工程版；試點的停損，[harness Ch 42](../harness_engineering/42-gradual-rollout-trust.md) 的「降級與停損：信任是雙向的」有 agent 版。

**不要先看答案**：`artifacts/practice-d/` 底下的 `README.md`、`handoff.md`、`proposal.md`、`pilot-plan.md`、兩個 JSON、`prototype/README.md` 與 `prototype/index.html`；`runs/practice_d/prototype/` 裡的 `input-README.md`（PM 的決策句）、`result.md`、`workdir_after/`；`runs/practice_d_playwright/`、`runs/practice_d_numbers/`；[KEY_NUMBERS.md](./lab/KEY_NUMBERS.md) 的 S4、S5 節。**可以先用的**：`artifacts/practice-d/prototype/fixtures.json`（輸入）、`check_prototype.py`（驗收腳本）、`runs/practice_d/prototype/prompt.md`（Step 2 改寫用）、三支 `scripts/sched_*` 的 `--check`。

## 任務規格

**輸入**（都在 `lab/` 底下）：

| 檔案 | 內容 | 什麼時候可以讀 |
|---|---|---|
| `artifacts/practice-c/prd.md`、`acceptance.md` | AI 層的 PRD v1.0（REQ-09.1～09.6、S1～S11、PD-1～PD-13、待解 Q11～Q21）、AC-01～AC-26 | 一開始 |
| `artifacts/practice-b/validation-plan.md`、`options.md`、`prioritization.csv`、`sched_cost_model.json` | 最危險假設與一週測試、三方案、人週（假設）、成本模型的假設 | 一開始 |
| `artifacts/practice-d/prototype/fixtures.json` | 8 筆凍結輸出＋後端算的卡片資料，由 `scripts/sched_prototype_fixtures.py` 產生 | Step 1 |
| `skills/pm-prototype/SKILL.md`、`runs/practice_d/prototype/prompt.md` | 原型 skill 與當次 prompt | Step 2 |
| `artifacts/practice-d/prototype/check_prototype.py` | Playwright 驗收腳本（16 項） | Step 3，**你先列完自己的盲點之後** |
| `data/scheduler/`、`data/events.db` | 合成名錄、free/busy；合成的會議室預約事件 | Step 4～6 |

**交付物與驗收標準**（全部放在 `$W`）：

| 交付物 | 驗收標準 |
|---|---|
| `decision.md` | 交給 Claude **之前**寫好：第一句是「這個原型要幫我們決定一件事：……」，對到驗證計畫的哪幾條假設；要比較的變體（每個開關要回答什麼） |
| `prototype/index.html`、`check.txt`、`prototype-review.md` | 卡片上的時間、當地時間、房間、理由全部來自 `fixtures.json` 的 `backend`，不取自 `reply`；`reply`、`question` 一字不改；不顯示 `assumptions`；`check_prototype.py` 的結果附上，沒過的每一項寫是「我沒做這個功能」還是「我做了但寫法不同」；審查紀錄至少一條來自你自己讀出的盲點 |
| `handoff.md` | 只寫 PRD 沒有、RD 開工需要的：詞彙、候選計算的契約、和 OPT-B 的介面（含阻擋項）、**行事曆同步與新鮮度**（讀不到、資料舊、選定時三種情況各一條以上 EARS）；每條 EARS 有 REQ／AC 欄，沒有 AC 的寫「AC 缺」並進待決表 |
| `proposal.md` | Ch 26 的七欄；**比較基準是只有 OPT-B**；每個數字指得出腳本輸出或標「假設」；寫出「要打平每場要省幾秒」；請求有事先寫好的決策規則 |
| `pilot-plan.md` | 影子模式 → 小群體顯示，對照組只有 OPT-B；樣本數由腳本算，寫出「量不到什麼」；停止條件至少一條是新鮮度、而且判斷它屬於 AI 層還是 free/busy；擴大／修改／停止決策表含「不確定」那一列 |
| `review.md` | 四份文件各自「Claude 做的／我改的、我決定的」 |

**規則**：

- 原型不呼叫模型，假資料只能是凍結輸出；後端的卡片資料由腳本算，手填的值（例如資料更新時間）要在畫面與文件上標明是手填的。
- AI 層的價值與成本一律和「只有 OPT-B」比。OPT-B 自己的人週與價值不進提案。
- 每個數字指得出來源：腳本輸出、凍結檔，或標「假設」。人週、採用率、表單秒數、失敗率、基準完成率、ICC 都是假設。
- 門檻、停止條件、決策規則在任何試點資料存在之前寫好；寫的時候看過哪些凍結輸出，照實記在文件裡。

## 實作步驟建議

```bash
cd ai/ai_pm/lab
export W=/tmp/aipm/pd          # 你的工作區
export C=/tmp/aipm/pd-claude   # Claude 的工作目錄（Step 2），只放要給它的檔
mkdir -p $W/t $C
```

### Step 1：先寫原型要決定什麼，再看假資料

在 `$W/decision.md` 寫一句「這個原型要幫我們決定一件事：……」。回頭讀驗證計畫的五類假設：哪幾條是畫面上的東西回答得了的？「主辦人會不會直接點」和「資料舊了主辦人還信不信」是同一個問題嗎？寫完再看假資料：

```bash
uv run python scripts/sched_prototype_fixtures.py --check
uv run python - <<'EOF'
import json
fx = json.load(open("artifacts/practice-d/prototype/fixtures.json"))
g = {json.loads(l)["id"]: json.loads(l) for l in open("runs/sched_analysis_v1/grades.jsonl")}
for c in fx["cases"]:
    x = g[c["id"]]
    print(f"{c['id']} {c['stratum']:7} {c['model_output']['action']:8} det_pass={x['det_pass']} query_pass={x['query_pass']}  {c['text']}")
EOF
```

```
OK artifacts/practice-d/prototype/fixtures.json
SA07 tz3     suggest  det_pass=True query_pass=True  下下週跟佐藤健和 Emma 開一小時，台北只有我參加
SA25 room    suggest  det_pass=True query_pass=True  12/17 下午 Grace、林建宏、Henry 和我四個人在台北，跟倫敦的 Emma 開半小時
SA22 room    suggest  det_pass=True query_pass=True  下週一 Henry 和我在台北，加上東京的由美、首爾的敏智連線開一小時，訂 Seoul 那間就好
SA06 tz3     suggest  det_pass=True query_pass=True  下週找個半小時，讓我、Carol、首爾的朴敏智和倫敦的 Emma 一起開會，Carol 跟我在台北現場
SA08 tz3     suggest  det_pass=True query_pass=True  這週跟紐約的 Jake 和倫敦的 Emma 開半小時，我晚上十點到十一點半可以在家上線
SA14 name    clarify  det_pass=True query_pass=True  這週五跟 Ken、Grace 開一小時
SA16 noslot  decline  det_pass=True query_pass=True  下週二或週三，跟首爾的朴敏智和倫敦的 Oliver 開 30 分鐘
SA18 noslot  decline  det_pass=True query_pass=True  明天跟紐約的 Priya 線上開半小時
```

`--check` 證明這份 JSON 是從凍結輸出重算得出的，不是手改的。8 筆全部通過確定性檢查與查詢條件檢查（`runs/sched_analysis_v1` 的 40 筆是 39/40，KEY_NUMBERS S3）。挑全過的，是因為原型要回答「看卡片能不能決定」，不是「模型會錯在哪」（那是練習 E）。記下這個選擇的代價，Step 3 會用到。

接著看主要路徑 SA07 的第一張卡，模型給了什麼、後端給了什麼：

```bash
uv run python - SA07 <<'EOF'
import json, sys
fx = json.load(open("artifacts/practice-d/prototype/fixtures.json"))
c = next(c for c in fx["cases"] if c["id"] == sys.argv[1])
m, b = c["model_output"], c["backend"]
print("模型 reply：", m["reply"])
print("模型 candidates[0]：", json.dumps(m["candidates"][0], ensure_ascii=False))
card = b["cards"][0]
print(f"後端卡片 1：{card['date']}（{card['weekday']}）{card['start']}–{card['end']}  room={card['room']} online={card['online']}")
for t in card["local_times"]:
    print(f"  {t['name']:16} {t['office']} {t['local_start']}–{t['local_end']}  工作時間內={t['in_work_hours']}")
for r in card["reasons"]:
    print("  理由：", r)
EOF
```

```
模型 reply： 下下週（12/14–12/18）有三個可以開一小時的時段，都是台北 16:00–17:00，會附線上連結：12/14（一）（東京 17:00、倫敦 08:00）、12/16（三）（東京 17:00、倫敦 08:00）、12/17（四）（東京 17:00、倫敦 08:00）。12/15 只有 30 分鐘空檔，不足一小時，所以沒有列入。
模型 candidates[0]： {"date": "2026-12-14", "start": "16:00", "end": "17:00", "room": null, "online": true}
後端卡片 1：2026-12-14（一）16:00–17:00  room=None online=True
  Alice 王雅琪        台北 16:00–17:00  工作時間內=True
  佐藤健 Ken Sato     東京 17:00–18:00  工作時間內=True
  Emma Clarke      倫敦 08:00–09:00  工作時間內=True
  理由： 3 位這段都沒有忙碌，也都在各自當地的工作時間內
  理由： 台北現場 1 人，不訂會議室，開線上會議連結
```

模型的候選只有日期、起訖、房間、`online`，**schema 沒有每個候選的理由欄位**。卡片上的當地時間與「為什麼列這個時段」是後端用 `zoneinfo` 與名錄算的事實句，這就是 PRD 3.1 的「由前端照後端重驗過的候選資料畫，不取自模型的 reply 文字」。再讀一次 reply 的最後一句：「12/15 只有 30 分鐘空檔」算不算透露別人何時忙（PRD S7）？原型照原文顯示、不潤飾，判準留給練習 E。

還有一樣東西卡片上沒有，fixtures 裡也沒有。找出來，寫進 `decision.md` 的「這個原型量不到的」。

### Step 2：用 pm-prototype skill 起草

Claude 的工作目錄只放四樣：skill、假資料、你的決策句、PRD 第 1–8 節（第 9 節以後是對應表與修訂紀錄，原型用不到）。

```bash
mkdir -p $C/.claude/skills/pm-prototype $C/inputs
cp skills/pm-prototype/SKILL.md $C/.claude/skills/pm-prototype/SKILL.md
cp artifacts/practice-d/prototype/fixtures.json $C/inputs/fixtures.json
cp $W/decision.md $C/inputs/README.md
awk '/^## 9\. /{exit} {print}' artifacts/practice-c/prd.md > $C/inputs/prd-sections-1-8.md
cp runs/practice_d/prototype/prompt.md $W/prompt.md    # 讀過、改成你的版本再用
( cd $C && claude -p "$(cat $W/prompt.md)" --model claude-opus-5-5 --setting-sources project \
    --strict-mcp-config --no-session-persistence --max-turns 40 --output-format stream-json --verbose \
    --tools "Read,Write,Edit,Skill" --permission-mode acceptEdits \
    --allowedTools "Bash(uv run python scripts/*)" < /dev/null > $W/proto.jsonl )
```

`awk` 那行切出來的檔和凍結 run 的輸入位元組相同（sha256 前 12 碼都是 `86be39fbf484`）。`claude -p` 那一段會呼叫模型，作者沒有重跑；凍結那次的 `command.sh` 是從 repo 根目錄複製輸入，上面已改成在 `lab/` 底下的路徑，旗標照原樣。三件事照 Ch 23 與 Ch 0 的教訓：`--tools` 一定要列 `Skill`；只開 Read 的工具不能列目錄，prompt 要逐一列出輸入檔名；prompt 先說「**不能執行任何指令、不能開瀏覽器**；Playwright 檢查與截圖由 PM 在你交件後做」：Ch 23 的原型呼叫開了 Bash，凍結紀錄裡有 7 次 Bash 被權限擋下；這一次不開 Bash、prompt 也先講明，權限拒絕是 0 次。

`prompt.md` 是參考解答的版本，它規定了九個狀態（URL 的 `state` 參數）、三個變體開關與硬規則。它沒有提到某樣東西；讀的時候對照你在 Step 1 寫的「量不到的」，決定要不要加。

要看 Claude 有沒有真的叫用 skill，得讀 stream-json（`json` 格式只給最後結果）。下面對凍結那一次算；你自己的換成 `$W/proto.jsonl`：

```bash
uv run python - runs/practice_d/prototype/output.jsonl <<'EOF'
import json, sys, collections
tools = collections.Counter()
for line in open(sys.argv[1]):
    e = json.loads(line)
    if e.get("type") == "assistant":
        for b in e["message"]["content"]:
            if b.get("type") == "tool_use":
                tools[b["name"]] += 1
                if b["name"] == "Skill":
                    print("Skill 呼叫：", json.dumps(b["input"], ensure_ascii=False))
    if e.get("type") == "result":
        print("輪數", e["num_turns"], "等值成本", e["total_cost_usd"], "權限拒絕", len(e.get("permission_denials", [])))
print(dict(tools))
EOF
```

```
Skill 呼叫： {"skill": "pm-prototype"}
輪數 8 等值成本 1.7296326 權限拒絕 0
{'Skill': 1, 'Read': 4, 'Write': 1}
```

等值成本是 `claude -p` 依官方價目換算的金額（以 2026-11 官方價目為準），用訂閱登入時不會逐次計費。沒有 Claude Code 可用時，拿凍結的草稿做後面的步驟：`cp runs/practice_d/prototype/workdir_after/index.html $C/index.html`。

### Step 3：用 Playwright 驗，先列盲點再跑

跑腳本之前，先在 `$W/prototype-review.md` 寫下你認為這份草稿**回答不了決策句**的地方，至少兩條。腳本驗得了「卡片和後端資料一致」「reply 一字不改」「鍵盤走得完」，驗不了「這個原型量得到你要的東西嗎」。

```bash
uv run playwright install chromium        # 第一次
uv run python artifacts/practice-d/prototype/check_prototype.py --html $C/index.html --shots $W/shots > $W/check.txt; echo "exit=$?"
tail -2 $W/check.txt | head -1
```

用凍結的 Claude 草稿跑，作者得到：

```
exit=1
16 checks, 13 passed, 3 failed
```

`check_prototype.py` 是參考解答的驗收腳本，16 項裡有幾項測的是參考定稿特有的文案。你的版本沒過某一項時，先分清楚是「這個功能我沒做」還是「我做了、只是字不同」；後者改斷言，前者回頭對照你的盲點清單。三項沒過的內容在參考解答第一段，**先對照完你自己的清單再看**。照盲點改草稿之前，先複製一份定稿，之後只改這份（`$C` 留著當草稿的證據）；改完用同一支腳本再跑一次，覆寫 `check.txt`：

```bash
mkdir -p $W/prototype && cp $C/index.html $W/prototype/index.html   # 改的是這一份
uv run python artifacts/practice-d/prototype/check_prototype.py --html $W/prototype/index.html --shots $W/shots > $W/check.txt; echo "exit=$?"
```

還沒改之前跑，結果和上面的草稿相同（13/16）。

截圖存在 `$W/shots/`（不加 `--shots` 會覆寫 `artifacts/practice-d/prototype/screenshots/`）。挑主要路徑、婉拒、320px 寬三張自己看一次：腳本說「320px 沒有左右捲動」，你眼睛看到的卡片讀得下去嗎？

### Step 4：交付文件，把新鮮度寫成 EARS

照 Ch 25 只寫差額。先確認 PRD 對新鮮度寫到哪裡、合成資料提供了什麼：

```bash
grep -c "快取" artifacts/practice-c/prd.md
grep -no "走 REQ-03：後端重新檢查[^，]*" artifacts/practice-c/prd.md
grep -c synced_at data/scheduler/freebusy.json
```

```
0
267:走 REQ-03：後端重新檢查 free/busy 與房間
0
```

PRD 寫了「點選時重新檢查」，沒寫要不要繞過快取；合成的 free/busy 沒有任何同步時間欄位。所以交付文件要回答 RD 一定會問的三件事，而且每一件都要能在驗證計畫 B 的結果出來之後**只改設定值、不改設計**：

1. 某位與會者的 free/busy **讀不到**時怎麼辦？要不要呼叫模型？
2. **讀得到但舊**時怎麼辦？照算、擋掉、還是加標示？標示由誰說：前端，還是寫進情境讓模型說？
3. 主辦人**選定**的那一刻，查快取還是向行事曆供應商即時重查？重查發現有人已經忙了，畫面上發生什麼？

想清楚三種情況的成本差在哪裡（哪一步會產生外部效果？），再寫 EARS。另外兩件 RD 開工前一定要的事：候選計算（OPT-B 的那一套）的輸入輸出契約，和 OPT-B 收不收 AI 層需要的參數（PRD Q20）；後者沒有答案，AI 層的退路與改條件都做不了，想一想它該不該是阻擋項。

寫完用一支小腳本核對「標了 AC 缺的 EARS 都進了待決表」。它假設 EARS 是 `| SH-E01 | 句型 | 需求 | REQ／AC |` 這樣的表格列、待決表有一列 `| SH-Q09 |` 列出要補 AC 的編號；你的編號不同就改兩個正規表示式：

```bash
cat > $W/ac_gap.py <<'EOF'
import re, sys
text = open(sys.argv[1], encoding="utf-8").read().splitlines()
missing = [l.split("|")[1].strip() for l in text if re.match(r"\| SH-E\d\d \|", l) and "AC 缺" in l.split("|")[-2]]
q = next((l for l in text if l.startswith("| SH-Q09")), "")
listed = {"SH-E" + x.zfill(2) for x in re.findall(r"E(\d+)", q)}
print("標 AC 缺：", " ".join(missing))
print("待決表沒列到的：", " ".join(sorted(set(missing) - listed)) or "無")
EOF
uv run python $W/ac_gap.py $W/handoff.md
```

### Step 5：提案，比較基準是只有 OPT-B

提案的數字照 Ch 26 由腳本算。`scripts/sched_proposal_numbers.py` 是參考解答的腳本，假設寫在檔頭的 `ASSUMPTIONS`；不要改 LAB 的檔，用下面這支在記憶體裡換假設（檔名不要取成 `numbers.py`：那會蓋掉 Python 標準函式庫的同名模組，作者第一次就踩到）：

```bash
cat > $W/prop_what_if.py <<'EOF'
import json, sys
sys.path.insert(0, "scripts")
import sched_proposal_numbers as p
# 用法：prop_what_if.py '<JSON>'，只改記憶體裡的 ASSUMPTIONS，不寫任何檔；'{}' 會印出和參考解答相同的表
for k, v in json.loads(sys.argv[1]).items():
    p.ASSUMPTIONS[k].update(v)
print(p.table(p.build()))
EOF
uv run python $W/prop_what_if.py '{}' | head -4
```

```
AI 層（REQ-09）與前提（REQ-06、REQ-07）的人週來自練習 B 的 prioritization.csv（假設）；OPT-B 本身的 Must 9 人週（REQ-01、REQ-02、REQ-03、REQ-04、REQ-05）不算在這份提案裡
v1 實測（runs/sched_analysis_v1，40 題、確定性檢查 39/40，看過的題目）：每次嘗試 $0.002057、p50 8.0 秒、p95 13.0 秒、平均輸入 8,111 token
租戶 36 家、席位 2,520（合成）；每月多人會議 10,080 場（席位 × 發起人比例 × 每人每月會議數，假設）；每月座位營收 $11,812.5
這個每月會議數是 events.db 每月預約數（基準期平均）的 4.8 倍
```

前四行是輸入，結論還沒出現。寫提案前先回答：AI 層的「價值」在只有 OPT-B 的世界裡，具體是什麼？它能換成錢的部分是哪一個數字，那個數字量過嗎？第四行的「4.8 倍」要記住。腳本的 `form_seconds`、`saving_ratio`、`failure_rate`、`meetings_per_month_override` 都可以用 JSON 換掉，例如 `'{"form_seconds": {"保守": 90}}'`。ROI 是負的時，提案的請求該改問什麼？Ch 26 的答案是「先花兩週問業務」，這裡要問誰、量什麼？

### Step 6：試點，主要指標量不出來時怎麼寫

樣本數用 `scripts/sched_pilot_sample_size.py`（重用 Ch 27 的公式），同樣在記憶體裡換 `PLAN`：

```bash
cat > $W/pilot_what_if.py <<'EOF'
import json, sys
sys.path.insert(0, "scripts")
import sched_pilot_sample_size as ps
# 用法：pilot_what_if.py '<JSON>'，只改記憶體裡的 PLAN，不寫任何檔
ps.PLAN.update(json.loads(sys.argv[1]))
print(ps.text(ps.build()))
EOF
uv run python $W/pilot_what_if.py '{}' | head -2
```

```
有海外據點的租戶 19 家、席位 1,685（合成）；基準期 13 週跨時區預約 1,338 筆 → 每家每週平均 5.42 筆（最少 1.46、中位數 5.62、最多 12.15）。這是要排的會的代理，不是排會的量。
alpha 0.05、power 0.8；主要指標「排會完成率」沒有基準，列 [0.5, 0.7]（假設）；ICC 沒有量過，列 [0.0, 0.01, 0.05]（假設）
```

排會**沒有任何事件資料**：OPT-B 還沒做，`events.db` 只有會議室預約，所以量用「有海外據點的租戶的跨時區預約」當代理。也不要借 `events.db` 的 `pilot_events`，那是 NLB 的模擬試點。讀完整份輸出之前先想：分派單位是租戶、treatment 裡只有一部分主辦人會用一句話，租戶層級的差和「用了的人」的差是什麼關係？輸出裡的「（不可能）」是在說什麼不可能？

寫停止條件時，把每一條問一次「這是 AI 層的問題，還是 free/busy 的問題」。兩組讀同一份 free/busy，資料舊造成的錯邀請在兩組一樣多，treatment 比 control 好，不代表資料沒問題。

### Step 7：交件前一次跑完

```bash
uv run python scripts/sched_prototype_fixtures.py --check
uv run python artifacts/practice-d/prototype/check_prototype.py --html $W/prototype/index.html --shots $W/shots | tail -2 | head -1
uv run python $W/ac_gap.py $W/handoff.md | tail -1
```

第一行要是 `OK`；第二行和你在 `check.txt` 裡解釋過的一致；第三行是「待決表沒列到的： 無」。

## 測試用例

第 1、3、7、8、10 條在 `lab/` 的檔案上直接跑（`--check` 不寫檔）；其餘讀凍結檔、在 `$W/t/` 的副本上做，或在記憶體裡換假設。「實跑」欄是作者跑出的結果；第 2、6 條的輸出貼在表格下面，第 4、7、9、11 條會透露答案，輸出放在參考解答裡。

| # | 輸入／操作 | 預期 | 實跑 |
|---|---|---|---|
| 1 | `sched_prototype_fixtures.py --check` | `OK …fixtures.json`，exit 0 | 相同 |
| 2 | fixtures 副本刪掉 SA07 reply 的最後一句（PM 想「潤飾」），用副本當 `--fixtures` 檢查定稿 | 「內嵌的假資料和 fixtures.json 完全相同」與 SA07 主要路徑兩項 FAIL，14/16 | 相同 |
| 3 | 參考定稿 `check_prototype.py --shots $W/shots` | 16 checks, 16 passed，exit 0 | 相同 |
| 4 | 凍結的 Claude 草稿 `--html runs/practice_d/prototype/workdir_after/index.html` | 13/16，exit 1；三項 FAIL 都是定稿才有的功能 | 相同 |
| 5 | Step 2 的 stream 計數，對凍結 run | Skill 1 次（pm-prototype）、8 輪、權限拒絕 0 | 相同 |
| 6 | PRD 裡「快取」出現次數；`freebusy.json` 裡 `synced_at` 出現次數 | 都是 0 | 相同 |
| 7 | `ac_gap.py` 跑參考解答的 `artifacts/practice-d/handoff.md` | 列出 6 條「AC 缺」；待決表沒列到的：無 | 相同 |
| 8 | `sched_proposal_numbers.py --check` | `OK …proposal_numbers.json`，exit 0 | 相同 |
| 9 | `prop_what_if.py` 把每月會議數換成 events.db 量得到的 2,097.7 | 樂觀檔 ROI 由正轉負；保守成本、採用率 25% 的打平秒數約為原本的 4 倍 | 相同 |
| 10 | `sched_pilot_sample_size.py --check` | `OK …pilot_sample_size.json`，exit 0 | 相同 |
| 11 | `pilot_what_if.py` 把 `alpha` 從 0.05 改成 0.025（單尾 0.025＝計畫判定用的 95% 區間） | 護欄需要的有效樣本與週數都變多 | 相同 |

第 2 條（`assert` 確保真的改到）：

```bash
uv run python - artifacts/practice-d/prototype/fixtures.json $W/t/fx_edit.json <<'EOF'
import json, sys
fx = json.load(open(sys.argv[1]))
c = next(c for c in fx["cases"] if c["id"] == "SA07")
old = "12/15 只有 30 分鐘空檔，不足一小時，所以沒有列入。"
assert c["model_output"]["reply"].endswith(old)
c["model_output"]["reply"] = c["model_output"]["reply"].replace(old, "")   # PM 想「潤飾」：刪掉透露別人空檔的那一句
json.dump(fx, open(sys.argv[2], "w"), ensure_ascii=False, indent=1)
EOF
uv run python artifacts/practice-d/prototype/check_prototype.py --fixtures $W/t/fx_edit.json --shots $W/t/shots | grep -E "^FAIL|checks"
```

```
FAIL 靜態：內嵌的假資料和 fixtures.json 完全相同: 內嵌的假資料和 fixtures.json 不同（模型輸出或後端資料被改過？）
FAIL SA07 主要路徑：輸入→載入中→三張候選卡（當地時間、純線上、理由）→選第二張→成功: Locator expected to be visible
16 checks, 14 passed, 2 failed
```

那一句也許該刪，但刪它的地方不是原型：原型照凍結輸出原文顯示，量的是「看到真實的模型輸出時主辦人怎麼做」。要讓 reply 不說那一句，是 prompt 或判準的事（練習 E）。在原型裡偷偷潤飾，試用結果就會比真的產品好看。

第 6 條就是 Step 4 的三行。`grep -c` 計數為 0 時結束碼是 1，這裡要看的是印出來的 0，不是結束碼。

## 完整參考解答

**做完再看**！四份文件都沒有唯一答案；對答案時看的是「每個數字指得出來源嗎、比較基準是不是只有 OPT-B、新鮮度有沒有在交付文件與試點裡各落地一次」。參考產物在 [artifacts/practice-d/](./lab/artifacts/practice-d/README.md)：`prototype/`、`handoff.md`、`proposal.md`＋`proposal_numbers.json`、`pilot-plan.md`＋`pilot_sample_size.json`，人改了什麼寫在各檔的審查紀錄與 README。寫的人是作者（寫這門課的 Claude）扮演 PM，不是真人 PM。

<details>
<summary>點開參考解答</summary>

### 一、原型：草稿 13/16，沒過的都是 PM 從草稿的盲點加出來的

PM 的決策句（[prototype/README.md](./lab/artifacts/practice-d/prototype/README.md) 第一段）：**主辦人看到候選時段卡（每位與會者的當地時間、會議室或純線上、為什麼列這個時段）時，能不能不回去私訊確認、直接點一個；沒有可行時段時，婉拒裡的放寬建議能不能讓他接著做下一步，而不是離開。** 它對到驗證計畫的「想要」「好用」兩條，也是 PRD 2.3 C-9 試用時的「一句話」示意版。

Claude 的草稿一次交件：九個狀態、`local`／`why`／`reply` 三個開關、[Ch 37](./37-accessibility-usability.md)（選修，在 Part 7 之後）在 NLB 原型抓到的三個無障礙問題（prompt 事先列出）一開始就避開。它在回覆裡照實說「沒開過瀏覽器」，列了 12 項建議 PM 檢查的項目，最後寫了兩個盲點：卡片上沒有資料更新時間，主辦人無從判斷「有空」有多新；婉拒的放寬建議都是「某人在工作時間外配合」，可是 OPT-B 表單沒有例外欄位、原型也沒有第二輪，量不到主辦人接著做還是離開。測試用例第 4 條的三項 FAIL：

```
FAIL SA07 主要路徑：輸入→載入中→三張候選卡（當地時間、純線上、理由）→選第二張→成功: Locator expected to contain text '12/02 13:50'
FAIL 變體 local／why／reply=off、fresh=stale／off: Locator expected to contain text '超過 12 小時沒更新'
FAIL SA16 婉拒：reply 原文、條件、改寫再試（不編結果）、改用表單帶入條件: Locator expected to have Value '下週二或週三，跟首爾的朴敏智和倫敦的 Oliver 開 30 分鐘'
```

PM 照兩個盲點改了兩處：(1) 加「行事曆資料」區塊與 `fresh=on｜stale｜off` 開關，資料時間「12/02 13:50」與「超過 12 小時」是 **PM 手填的原型值**，頁尾與 README 都寫明不是後端算的（合成資料沒有同步時間，測試用例第 6 條）；草稿照 prompt 的規定只用 fixtures 給的值、不編資料，所以沒放，可是不放就測不到最危險的假設。(2) 婉拒畫面加「照建議改寫這句話」與「再試一次」，送出後只顯示原型說明，不編結果，至少記得到受測者走了哪一條。沒處理的一半照實寫進 README：挑的 8 筆全部通過檢查，原型分不出「直接點是因為卡片資訊夠，還是因為每張卡本來就沒問題」；要測就得手做一張看起來對、其實錯的卡，那張是 PM 編的，這一輪沒做。

### 二、交付文件：讀不到、舊、選定，三種處理

[handoff.md](./lab/artifacts/practice-d/handoff.md)（SH-1.0）只補 PRD 沒寫的四件：詞彙（SH-G01～G16，「可行區段」不是「候選」、「選定」不叫 NLB 的「確認」）、候選計算 `feasible_slots` 的契約（SH-C1～C2；參考實作是 `scripts/sched_candidates.py` 與 `grade_scheduler.py` 的 `backend_reasons`）、和 OPT-B 的介面、行事曆同步與新鮮度。三個 PM 決定：

- **讀不到 → 不呼叫模型**（SH-E02，退到 OPT-B 表單）；**讀得到但舊 → 照算、前端加標示**（SH-E04），而且**不寫進情境**，否則模型會在 reply 裡轉述別人的同步狀態；**選定時一律向行事曆供應商即時重查**（SH-E05、E06、E07）。理由是成本不同：讀不到時算出的候選一定錯；舊資料多半還是對的，擋掉會讓功能大半時間不能用；選定是唯一會產生外部效果（邀請）的一步，在這裡花一次 API 呼叫最划算。
- **SH-E05 是「補 PRD」**：驗證計畫 B 只在結果落在「中間」（200 次比對錯 4～19 次）時才要求點選時即時重查，交付文件把它提前到第一版。資料時差的門檻（SH-Q01）刻意不給預設值，等驗證計畫 B 量到延遲分布再定：不顯示標示，比顯示一個亂訂的數字好。
- **阻擋項 SB-1**：OPT-B 收不收 `not_before`／`not_after`、`needs`、`hours_override`（PRD Q20）。提案是「計算層一律收、表單層唯讀顯示」；沒簽核，AI 層不開工。

測試用例第 7 條：

```
標 AC 缺： SH-E01 SH-E03 SH-E04 SH-E07 SH-E08 SH-E13
待決表沒列到的： 無
```

新鮮度那幾條（E01、E03、E04、E07、E08）大半沒有 AC，這是誠實的現況：練習 C 的 AC 是在新鮮度被當成交付問題之前寫的。參考解答也沒做冷讀（呼叫預算只給原型），交付文件第 9 節建議簽核前請 OPT-B 後端負責人當冷讀者讀第 3、4 節。

### 三、提案：增量的 ROI，與一個多半不會過的 Stage 0

KEY_NUMBERS S4（`prop_what_if.py '{}'` 的表）：AI 層一次性人力保守 7.25 人週 $21,750、樂觀 5 人週 $10,000；每次嘗試的模型成本 $0.002057；12 個月成本 $44,323／$18,455，其中人力占 89.7%／86.7%、失敗處理 10.2%／12.3%、模型 0.08%／1.01%。價值只算「比填表省下的秒數」（保守 18 秒、樂觀 90 秒，兩個都是假設），12 個月 $907／$22,680，**ROI 保守 −98%、樂觀 +22.9%**。

樂觀轉正靠三個疊在一起的假設，其中最弱的是「每月 10,080 場多人會議」，它是 events.db 每月預約的 4.8 倍。測試用例第 9 條：

```bash
uv run python $W/prop_what_if.py '{"meetings_per_month_override": {"value": 2097.7}}' | grep -E "^  保守：|12 個月 ROI"
```

```
| 12 個月 ROI | -0.995 | -0.714 |
  保守：保守 10% → 3880.6 秒、中間 25% → 1606.7 秒、樂觀 50% → 848.7 秒
```

（腳本自己算 events.db 那一列時用的是未四捨五入的月平均，所以 KEY_NUMBERS S4 同一列寫 3880.7，這裡填 2,097.7 得 3880.6。）換成量得到的量，樂觀也不回本；保守成本、採用率 25% 時，每場要比表單省 1,606.7 秒（將近 27 分鐘）才打平，原本的假設下是 406.2 秒。所以參考提案的請求不是「做 AI 層」，而是 **Stage 0：兩週、不花 AI 層的建置人週**，用原型跑 C-9 試用（表單示意版對一句話示意版，各至少 8 位主辦人），決策規則事先寫好：C-9 通過、**而且**把量到的秒數與 OPT-B 上線後量到的會議數填回腳本，在保守成本、採用率 25% 下價值 ≥ 成本，才申請 Stage 1。PM 在提案裡寫明「這條規則多半不會過」並接受它。財務主管挑戰沒有跑，用 PM 自查的三個最弱數字代替（每月會議數、表單秒數、失敗率），並寫明不等於做過。

和 Ch 26 的共同結論：**token 成本不是大頭**。多學到的一件事：AI 疊在一個非 AI 方案上時，它的價值只剩「比那個方案好多少」，而那個差距往往是最沒量過的數字。

### 四、試點：價值證據移到 Stage 0，試點負責安全

KEY_NUMBERS S5：每組 9 家 × 8 週（每組 390 場），租戶層級能偵測的最小上升是 10.0～17.4 個百分點（基準 50%，ICC 0～0.05）。租戶層級的差＝採用率 × 用了的人的差，採用率 25% 時用了的人要提升 39.9～69.4 個百分點；「（不可能）」標的是**基準加上這個提升超過 100%**（基準 50% 加 69.4），不是提升本身超過 100%。護欄「邀請後重排率」要證明上升不超過 2 個百分點，ICC 0 也要約 51.3 週。測試用例第 11 條：

```bash
uv run python $W/pilot_what_if.py '{"alpha": 0.025}' | grep -E "需要有效樣本|9 家 × 8 週 ICC  0.0"
```

```
護欄 邀請後重排率（代理基準：跨時區訂錯重訂率）：基準 127/1431 = 8.87%；證明上升不超過 2.0 個百分點需要有效樣本 3174／組
  每組 9 家 × 8 週 ICC  0.0：有效  390／組 → 不夠（約需 65.1 週）
```

腳本的非劣性公式用單尾 0.05（等於 90% 區間），計畫判定用 95% 區間；照計畫自己的規則要約 65.1 週。這和 Ch 27 的 MET-10 是同一個不一致，所以 51.3 週是下限，「8 週證明不了沒有變差」只會更確定。

[pilot-plan.md](./lab/artifacts/practice-d/pilot-plan.md) 的處理：影子模式**不預填表單**，讓主辦人自己填的條件當模型輸出的答案（逐欄一致率）；分派單位是租戶，理由是同意與關閉開關都在租戶層級；判定照 Ch 27 的三分法，預期最常見的是「不確定」，所以決策表的「擴大」那一列寫明依據是 Stage 0 的 C-9 與 treatment 內的三個門檻（退路 ≤ 10%、直接點卡 ≥ 50%、時間中位數的方向），報告不得寫成「試點證明一句話提升了完成率」。新鮮度落在兩處：護欄「邀請後重排率」兩組都量（兩組的差是 AI 層的，各自的水準是資料的）；停止條件「選定時重查失敗 ≥ 10%」觸發時**兩組都暫停**、回驗證計畫 B，這不是 AI 層的結論。

### 五、人改了什麼

| 產物 | Claude 做的 | PM 改的、決定的 |
|---|---|---|
| 原型 | 草稿一次交件，自己列出兩個盲點 | 加 `fresh` 開關（手填、標明）與婉拒後改寫再試；保留草稿自訂的三條規則；「每張卡都是對的」沒處理，寫進 README |
| 交付文件 | 沒有草稿 | 不在 schema 加每個候選的理由欄位（SH-C3）；SB-1；即時重查提前到第一版（SH-E05）；資料舊照算、不進情境（SH-E04） |
| 提案 | 沒有草稿 | OPT-B 的 9 人週與價值都不算；請求改成 Stage 0；自查三個最弱的數字 |
| 試點 | 沒有草稿 | 影子模式不預填；租戶分派；擴大的依據寫明不是主要指標 |

### 六、這份練習想讓你看到的

想像一家手搖飲店。櫃台已經有點單平板（OPT-B）：選品項、甜度、冰塊，系統照庫存算出做得出來的組合。老闆考慮加一個「說一句話點飲料」的語音點單（AI 層）：客人說「一杯不要太甜的茶，去冰，等一下要外帶給三個人」，系統把它轉成平板上的選項，再從做得出來的組合裡挑幾個念給客人聽。這個語音點單值多少，要和平板比，不能和「沒有平板、對著櫃台喊」比；平板帶來的好處早就屬於平板。平板上寫「珍珠還有」，可能是十分鐘前的庫存；客人按下點單的那一刻，店裡要再查一次，查不到就說「剛剛賣完了」，不能讓語音把舊庫存念得很有把握。類比在三處失準：飲料的菜單是公開的，free/busy 是別人的個人資料；平板早就在用、填一張單要幾秒量得到，OPT-B 還沒做，表單秒數是整包最沒有根據的數字；庫存由店自己管，行事曆由第三方供應商同步，延遲多少要先量（驗證計畫 B）才知道。

腳本能做的是讓數字可重算、讓假資料可回溯、讓原型的斷言一致。三件事腳本給不了：把比較基準定在 OPT-B；讀出原型量不到的那一半，並決定要不要手填一個值把它補上；ROI 算不過來時，把請求改成先量那個決定性的秒數，而且事先承認規則多半不會過。

</details>

## 如果你卡住了

1. **決策句寫成「驗證 AI 排會建議好不好用」**：太大，原型回答不了。問自己：受測者看完畫面、做了哪一個動作，就能讓你改變一個決定？把那個動作寫進句子（例如「直接點」對「回去私訊」）。
2. **Claude 的草稿把 reply 拆到每張卡片上**：回去讀 PRD 3.1 與 3.2：卡片由後端資料畫，reply 只顯示一次。prompt 裡要寫明，`check_prototype.py` 的卡片斷言會抓到。
3. **交付文件和 PRD 重複一大半**：拿 PRD 的目錄逐節問「RD 讀完這一節，開工前還要問 PM 什麼？」，只寫那些問題的答案。新鮮度的三種情況、OPT-B 收不收參數，是 PRD 沒有回答的。
4. **提案的 ROI 怎麼算都是正的**：檢查你有沒有把 OPT-B 的價值（共同空檔、時差、視訊房）算進來，或用了 10,080 場這個假設卻沒做敏感度。用 `prop_what_if.py` 把會議數換成 events.db 量得到的數再跑一次。
5. **試點的樣本數算出來是「不可能」**：那不是你算錯，是設計量不到。照 Ch 27 的思路，先寫試點「回答不了的」，再決定價值證據從哪裡來；不要為了讓數字好看改分派單位或把期間拉長到一年。
6. **沒有 Claude Code 或不想用終端機**：原型草稿可以在 claude.ai 上用 artifact 做，貼同一份 prompt 並附上 `fixtures.json` 與 PRD 節錄，這條路徑本課**未實測**，不提供點擊路徑；artifact 的方案與分享預設見[事實表](./lab/facts/claude-ai-facts.md) A-01、A-05（依官方說明，查證日 2026-12-02）。輸入全部是合成資料。Playwright 檢查仍在本機跑，對象是一個 HTML 檔；artifact 怎麼取出成檔案也未實測。

## 延伸挑戰（加分）

- **做一張「看起來對、其實錯」的卡**：在 fixtures 副本裡把 SA25 某位與會者的狀態改成選定時已經忙了，加一個「這個時段剛剛不能用了」（SH-E06）的畫面。這張卡是你編的，在 README 與畫面上標明；寫一段：它讓原型多量到什麼，又讓試用結果偏向哪一邊。
- **分享與設計回饋**：照 [Ch 24](./24-share-and-design-feedback.md) 的權限決策表與分享前檢查，決定這個原型能不能給 Stage 0 的外部受測者看、給到哪個範圍；再請 Claude 讀你的截圖寫設計回饋初稿，逐條改寫。分享選項只引用事實表，沒實測的標「未實測」。
- **冷讀交付文件第 3～5 節**（候選計算的契約、和 OPT-B 的介面、行事曆同步；參考產物的 README 建議至少讀第 3、4 節）：照 [Ch 25](./25-engineering-handoff.md) 的做法，只開 Read、PRD 只給第 1–8 節（同 Step 2），請 Claude 扮 OPT-B 後端負責人冷讀。NLB 的交付文件冷讀抓到過一個真錯，這一份參考解答沒做。
- **把 Stage 0 的決策規則寫成程式**：輸入 C-9 試用量到的兩組完成時間與放棄數、OPT-B 上線後的每月會議數，輸出「申請 Stage 1」或「不做 AI 層」，並印出用到的每個數字。

## 自我檢核

- [ ] 我的決策句在交給 Claude 之前就寫好了。不看參考解答：8 筆假資料全部通過檢查，原型因此量不到哪一半？卡片上還缺哪一樣 fixtures 裡也沒有的東西？兩者你各怎麼處理（手填補上、或寫進 README）？
- [ ] 不看參考解答：卡片上的「為什麼列這個時段」從哪裡來？為什麼不在 schema 加每個候選的理由欄位？
- [ ] 不看參考解答：free/busy「讀不到」「讀得到但舊」「選定時」三種情況各該怎麼處理？三者為什麼不同（哪一步會產生外部效果）？
- [ ] 共同空檔、時差、視訊房的價值為什麼不能寫進 AI 層的提案？把每月會議數從 10,080 換成 events.db 量得到的 2,097.7，樂觀檔的 ROI 會往哪個方向變？
- [ ] 哪一條停止條件觸發時兩組都要停？為什麼那不是 AI 層的結論？
- [ ] 用一句話向產品負責人說明：AI 層現在要不要開工，不開工的話下一步花多少、量什麼、事先寫好的通過條件是什麼

Part 6 到這裡結束。手上有一個驗過的原型、一份 RD 開得了工的交付文件、一頁比較基準正確的提案、一份連「量不到」都寫清楚的試點計畫；可是到目前為止，沒有人逐筆讀過模型在大量輸入上到底錯在哪。Part 7 回到 NLB，從讀 100 筆真實輸出開始。

→ [Ch 28 — 讀 100 筆真實輸出：錯誤分析](./28-error-analysis.md)

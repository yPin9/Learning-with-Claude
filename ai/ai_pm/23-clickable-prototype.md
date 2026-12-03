# Ch 23 — 可點擊原型

> **目標**：先寫一句「這個原型要幫我們決定什麼」，再請 Claude 做一個單一路徑的 HTML 原型（輸入一句話 → 載入中 → 提案卡 → 確認或修改；另有追問、婉拒、逾時、後端驗證失敗），假資料一律從凍結的模型輸出摘出來，要比較的變體放在同一個切換器，刻意不做的寫成清單；最後用 Playwright 把每個狀態點過一遍、截圖，用腳本證明原型沒有潤飾任何一句模型輸出。你也會看到 Claude 的草稿說自己「比對過了」、而凍結紀錄裡被權限擋下的指令有三次正是這個比對，以及這份原型誠實寫下的「這一題它測不到」。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15、Playwright Python 1.64.1、chromium 156.0.8078.4。本章**沒有新的模型呼叫**。Claude 的原型草稿來自凍結的 `runs/ch23_prototype`（2026-12-03，配方 P，`claude-opus-5-5`，Claude Code 2.1.333）；Playwright 的點擊與截圖是確定性的，凍結在 `runs/ch23_playwright`；原型裡的假資料是 `runs/poc_v0` 與 `runs/costhard_v0_haiku` 的凍結輸出（2026-12-02，`claude-haiku-5-5`，prompt v0）。請求句子全部是**合成**資料。指令都在 `ai/ai_pm/lab/` 底下執行，輸出是作者實跑貼上的。

## 為什麼需要這個？

PRD v1.0（[Ch 16](./16-ai-prd.md)）第 4 節有一句話，是整個 Part 6 的起點：**v1.0 的後端不檢查設備、不重算時區**，這兩類錯誤會到達使用者面前，只能靠使用者在提案卡上看出來。Ch 8 的 P03 就是活生生的例子：使用者要跟紐約視訊，模型提了只有螢幕的 Taipei，後端照樣放行（[Ch 17](./17-acceptance-scenarios.md) 第三節用 `hard_checks` 實跑過）。

文件寫到這裡，三個人會同時來問 PM：

- **設計**：提案卡上到底放什麼？房間、時間、設備、模型的說明，排在哪？
- **RD**：卡片上的每一格資料從哪來？schema 給得出來嗎？
- **主管**：Ch 15 驗證計畫的 H3 寫「使用者按確認前會看、也看得出錯」，這件事怎麼驗？

PRD 是文字，這三個問題都要一個**點得動的東西**才答得了。這一章交出 [artifacts/prototype/](./lab/artifacts/prototype/README.md)：README 的第一句是決策問題、`index.html` 是原型本體、`fixtures.json` 是從凍結輸出摘出的假資料、`check_prototype.py` 把 16 個檢查點跑過一遍並存下 12 張截圖，外加兩張表：刻意不做的，以及畫面上哪些資訊 schema 給不出來（這張表會交給 [Ch 25](./25-engineering-handoff.md) 的交付文件）。要先說清楚：這一章交出的是**能用來回答問題的工具**，不是答案。Ch 15 的綠野仙蹤測試與 Ch 37 的試用都是計畫，本課沒有真人受測者用過這份原型。

## 先建立直覺：汽車設計的油土模型

一台新車在開模之前，設計團隊會先做一座等比例的油土模型。它擺在燈光底下，大家繞著它走，看腰線在反光裡順不順、車頂比例對不對，伸手摸過去感覺曲面。它看起來就是那台車，可是它沒有引擎、沒有底盤，不能開上路。也沒人想開它：它存在是為了回答「這個造型要不要」，答完就可以刮掉重做。

```
  油土模型                                  可點擊原型（本章）
  ────────                                  ─────────────────
  能看：比例、線條、光影                     能看：提案卡上有什麼、排在哪
  能摸：伸手摸過曲面                         能點：送出、確認、修改、改用表單
  不能開：沒有引擎、沒有底盤                 不能「開」：不呼叫模型、沒有後端
  為一個問題而做：這條腰線要不要             為一個問題而做：只看卡片能不能判斷要不要確認
  兩種車燈造型，換著擺上去比                 兩種卡片，同一個切換器裡切著比
  答完就刮掉，不會變成量產車                 答完就丟，不是正式前端的起點
```

這個類比在三個地方失準：

1. **油土模型的表面就是量產的表面；原型上的文字只是一次抽樣。** 卡片上的 `reply` 來自一次凍結的呼叫，同一句話重跑五次，reply 會有五種寫法（Ch 7 的 `runs/nondet_v0`，KEY_NUMBERS §N）。受測者看到的是模型的「某一次」，不是它的長相。
2. **原型可以展示引擎給不出的東西。** 提案卡上的「倫敦時間 10:00–11:30」是 PM 手填的，schema 根本沒有這個欄位。油土模型做一個底盤裝不下的造型會被工程師當場擋下；原型做了，要靠我們自己在 README 寫明。這反而是本章最有用的發現（第二節）。
3. **油土模型由設計師評；這份原型要給使用者評，而那一步還沒發生。**

（Ch 11 用過「買二手車」的類比，那是在評一台已經存在的車；Ch 18 的汽車儀表板講的是讀數；這裡是車還不存在時做給人看的模型，角度不同。）

## 橋接：原型原則與 Artifacts 已經講過

> 這一節的機制在 [pstack Ch 9](../pstack/09-feature-refactoring.md) 的「三、Prototype playbook：規則反轉的那一份」與 [AI 應用 Ch 3](../ai_applications/03-claude-app.md) 的「Artifact 的最強用法:prototype React UI」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：**原型的假資料要用真實的模型輸出（包括錯的）**，以及 AI 功能特有的畫面：載入中、追問、婉拒、模型逾時、後端驗證失敗。

- pstack Ch 9 給了四條原則：先寫下要做的決定（「No decision means no prototype」）、速度優先、變體放在同一個切換器、明說可丟棄。本章全部照用：第一節的決策句、第三節 prompt 裡的切換器、README 的「刻意不做的」與「可丟棄」，就是它們的落地。
- AI 應用 Ch 3 介紹 claude.ai 的 Artifact 能直接跑互動原型。那段寫的限制是較早的說法；現行規格以 [facts/claude-ai-facts.md](./lab/facts/claude-ai-facts.md) 為準。和本章直接相關的兩條：Claude Code 的 artifact 在 `claude -p` 下預設關閉（CA-04），所以配方 P 交回來的是本機的 HTML 檔；artifact 是靜態頁、沒有後端（CA-13）。本章沒有實測發佈 artifact。

兩章沒有談的是：AI 功能的原型，最容易犯的錯是**假資料太乾淨**。設計師手寫的假提案永遠是對的，受測者永遠看不到模型錯的樣子，原型就測不到「看不看得出錯」。

## 一、先寫一句：這個原型要幫我們決定什麼

起點是 PRD 第 4 節的那一句：

```bash
grep -no '在它有結論之前.*提案卡上看出來' artifacts/prd.md
```

```
102:在它有結論之前，v1.0 的後端不檢查設備、不重算時區**：設備只靠模型守 B3，時區只靠模型守 B1；這兩類錯誤在 v1.0 會到達使用者面前，只能靠使用者在提案卡上看出來
```

README 的第一句，在請 Claude 動手之前就寫好了：

> **這個原型要幫我們決定一件事：使用者只看提案卡、不打開表單，能不能正確判斷要不要按「確認」；提案卡上的設備清單（REQ-08）與雙時區時間（REQ-05）有沒有幫他看出錯的提案。**

這句話不是憑空想的，它是從 PRD 一路推出來的：

```
PRD 第 4 節：v1.0 後端不檢查設備、不重算時區
  → 這兩類錯會到使用者面前，只能靠使用者在提案卡上看出來
    → Ch 15 的 H3「確認前會看、也看得出錯」是還沒驗過的假設
      → Ch 14 排的 REQ-08（Should，提案卡列全部設備）、REQ-05（Could，雙欄時間）就是押在這個假設上的補救
        → 原型要回答：卡片看得出錯嗎？這兩條補救有沒有用？
```

注意 REQ-08、REQ-05 都不在 PRD 的 Must 表裡。原型要回答的，正是它們值不值得排進第一版。

寫決策句時有三個檢查：

1. **它是一個決定，不是一個願望。** 「看看提案卡長怎樣」不是決定，做完不知道該停在哪；「卡片上要不要列全部設備」是決定。
2. **它決定了原型的範圍。** 這一句要的是提案卡被看、被判斷，所以單一路徑是「輸入 → 提案卡 → 確認或修改」，追問、婉拒、錯誤是旁支；登入、行事曆總覽、多筆預約都不做。
3. **它決定了要放哪些假資料。** 「看不看得出錯」需要一張錯的卡，所以 P03（設備錯）必須在裡面，而且原型不能提示它錯了。

### PoC 說過「不做原型」，那這一章？

Ch 8 的 poc-report 與 Ch 11 的 feasibility-value 都寫了「重跑通過之前不做原型」。[Ch 11](./11-feasibility-value.md) 第七節（判定）已經把這句話講精確：它禁止的是**接上 v0＋現行 schema、讓模型提案即時出現在使用者面前**的原型。本章的原型不呼叫模型，卡片上的每一筆提案都是凍結輸出，不會建立任何預約，所以不在禁止範圍內。這條界線也決定了第三節的硬規則：原型裡不准有任何對外請求。

## 二、假資料：從凍結輸出摘出來，一字不改

假資料由確定性腳本 `scripts/prototype_fixtures.py` 從凍結的 run 摘出，沒有模型呼叫。先確認 LAB 裡的 `fixtures.json` 就是腳本算出來的那一份：

```bash
uv run python scripts/prototype_fixtures.py --check
```

```
OK artifacts/prototype/fixtures.json
```

看它摘了哪幾筆（只讀檔）：

```bash
uv run python - <<'EOF'
import json
fx = json.load(open("artifacts/prototype/fixtures.json", encoding="utf-8"))
for c in fx["cases"]:
    o, b = c["model_output"], c["backend_check_v1_0"]
    tz = c["prototype_only"]["other_tz"]
    chk = "—" if o["action"] != "propose" else ("通過" if b["passed"] else ",".join(b["failed"]))
    print(c["id"], c["source_run"].removeprefix("runs/"), o["action"], o.get("room"),
          o.get("date"), f'{o.get("start")}-{o.get("end")}', "| 後端", chk,
          "| 對方時區", tz["label"] if tz else "—", "|", c["duration_ms"], "ms")
EOF
```

```
P04 poc_v0 propose Tokyo 2026-12-08 18:00-19:30 | 後端 通過 | 對方時區 倫敦 | 5465 ms
P05 poc_v0 propose Taipei 2026-12-04 10:00-11:00 | 後端 通過 | 對方時區 東京 | 3991 ms
P01 poc_v0 propose Taipei 2026-12-09 13:00-14:30 | 後端 通過 | 對方時區 — | 2579 ms
P03 poc_v0 propose Taipei 2026-12-04 10:00-11:00 | 後端 通過 | 對方時區 紐約 | 7246 ms
P08 poc_v0 clarify Seoul 2026-12-10 14:00-15:00 | 後端 — | 對方時區 — | 3807 ms
P09 poc_v0 decline Seoul 2026-12-07 11:00-12:00 | 後端 — | 對方時區 — | 6422 ms
K31 costhard_v0_haiku propose Tokyo 2026-12-24 08:00-20:00 | 後端 P1_over_4h | 對方時區 — | 3013 ms
```

七筆各有角色（完整的對照見 [README 的「假資料從哪來」](./lab/artifacts/prototype/README.md)）：P04 是主要路徑（倫敦時間、要視訊 → Tokyo），P05 考房名與城市，P01 是一般句子，P03 是那張錯的卡，P08 追問、P09 婉拒，K31 後端驗證失敗。有三件事值得停下來看：

**P03 的「後端 通過」是刻意的。** 這一欄用 `grade.py` 的 `hard_checks` 重算，但傳進去的設備需求是空清單，因為正式環境沒有 gold，v1.0 的後端不知道使用者要視訊。Ch 17 用同一個函式示範過：帶 gold 的 `needs` 時 P03 會報 `missing_equipment`，不帶就放行。原型照正式環境的樣子顯示它，P03 才會像真的一樣出現在使用者面前。

**K31 是借來的。** 錯誤畫面「後端驗證失敗」需要一筆後端擋得下的輸出，可是 `poc_v0` 的 10 筆沒有（KEY_NUMBERS §R：det 9/10，唯一沒過的 P03 錯在設備，後端檢查不了）。所以從 Ch 9 的難題組 `runs/costhard_v0_haiku` 借了 K31：「幫我訂 12/24 整天的 Tokyo」，v0 提了 08:00–20:00，違反單筆最長 4 小時（P1）。借的來源寫在 `source_run` 欄，README 也寫了為什麼借。

**`prototype_only` 是 PM 手填的。** 對方時區的時間（P04 的倫敦 10:00–11:30）與句子要求的設備，schema 都沒有。README 把這件事整理成一張表「畫面上哪些資訊不是來自 schema」：對方時區時間是手填的、「為什麼推薦這間」直接用 `reply` 原文、句子要求的設備原型刻意不顯示（它等於標準答案）。這張表的三列，就是 PRD 第 8 節待解問題 1 的具體樣子，Ch 25 會把它寫成 schema 變更提案。

為什麼不自己寫假資料？手寫的提案一定是對的、文字一定通順。凍結輸出帶著模型真實的毛病：P03 提了一間沒有視訊的房，P09 的 question 向使用者要名字（PRD 第 7 節不允許，原型因此不顯示它）。原型要測的是使用者面對**這個模型**的反應，假資料就得是這個模型寫的。

## 三、交給 Claude：工作目錄與原型 prompt

Part 6 的原型是用配方 P 直接請 Claude 做的。`lab/skills/pm-prototype/` 這個 skill 是在 Part 6 參考產物建置途中才寫好的，所以**參考解答不是 skill 產生的**；你可以照 [Ch 21](./21-workflow-to-skills.md) 的做法把它裝進自己專案的 `.claude/skills/` 再做一次，對照時看格式差異。

工作目錄裡只放四個檔：決策問題那一段 README、`fixtures.json`、PRD 第 1–9 節、prompt。沒有回饋原文，沒有 `private/`。準備方式：

```bash
W=/tmp/aipm/ch23
mkdir -p $W/work
sed -n '1,5p' artifacts/prototype/README.md > $W/work/README.md      # 只放決策問題那一段
awk '/^## 10\./{exit} {print}' artifacts/prd.md > $W/work/prd.md     # PRD 第 1–9 節
cp artifacts/prototype/fixtures.json runs/ch23_prototype/prompt.md $W/work/
grep '^## ' $W/work/prd.md | tail -1
```

```
## 9. PRD 與 prompt v1 的對應表
```

最後一節是第 9 節，表示切對了。為什麼不把整份 README、整份 PRD 丟進去，進階一節會講；要先招認的是，作者當次給 Claude 的其實是整份 `prd.md`（MANIFEST 的 `known_issue`），這裡的切法是事後補的。作者當次的指令記在 `runs/ch23_prototype/MANIFEST.json`；重跑會花錢，也會得到不一樣的草稿，不跑也能讀完本章：

```bash
(cd $W/work && claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project \
  --strict-mcp-config --no-session-persistence --max-turns 20 --output-format json \
  --tools "Read,Write,Edit,Bash,Skill" --permission-mode acceptEdits \
  --allowedTools "Bash(uv run python scripts/*)" < /dev/null > output.json)
```

（外面的括號是 subshell，跑完你還留在 `lab/`。）[prompt.md](./lab/runs/ch23_prototype/prompt.md) 分六段，值得整份讀一次。它的結構是：

| 段落 | 寫了什麼 | 為什麼 |
|---|---|---|
| 開頭（工作目錄） | 三個檔各是什麼、`README.md` 第一段先讀 | 每個取捨都要回來對照決策句 |
| 產品是什麼 | 三種回應、固定的「現在」2026-12-02（星期三）14:05 | 工作目錄裡沒有其他背景，Claude 只知道這幾行 |
| 要做的畫面 | 7 個畫面逐一寫：輸入、載入中（`role="status"`）、提案卡、追問、婉拒、逾時、後端驗證失敗 | 失敗畫面照 PRD 第 6 節，不讓 Claude 自己發明錯誤訊息 |
| 變體切換器 | URL 參數 `case`、`state`、`equip`、`tz`、`delay`；頁面頂端一條「不是產品的一部分」的切換器 | pstack 的「變體放同一個切換器」；每個狀態都能直接打開、停住、截圖 |
| 硬規則 | 不連外部資源；`reply`、`question`、`assumptions` 一字不改；不用 `new Date()`；原生元素與 `role`；**不替 P03 加任何提示** | 每一條都對應第五節的一個檢查 |
| 完成後 | 回覆四件事：做了哪些狀態、哪些資訊不是來自 schema、刻意沒做什麼、最大的盲點 | 逼它交出 PM 審查要用的材料，不只交檔案 |

最後一段最值錢。「你覺得這個原型回答 README 那個問題時最大的盲點」，等於請 Claude 當第一個挑戰決策句的人。下一節會看到，它真的挑中了。

## 四、Claude 交回什麼，PM 改了什麼

先看這次呼叫的帳（只讀凍結檔）：

```bash
uv run python - <<'EOF'
import json
d = json.load(open("runs/ch23_prototype/output.json", encoding="utf-8"))
print("num_turns", d["num_turns"], "| duration_s", round(d["duration_ms"] / 1000, 1),
      "| total_cost_usd", round(d["total_cost_usd"], 2))
print("permission_denials", len(d["permission_denials"]))
for p in d["permission_denials"]:
    print(" ", p["tool_name"], "|", p["tool_input"]["description"])
EOF
```

```
num_turns 18 | duration_s 271.7 | total_cost_usd 1.24
permission_denials 7
  Bash | Check prompt.md and validate fixtures JSON
  Bash | Embed fixtures into index.html and scan for banned APIs
  Bash | Embed fixtures verbatim into index.html and scan for banned APIs
  Bash | Diff embedded JSON against fixtures.json
  Bash | Count lines in fixtures.json
  Bash | Verify embedded JSON, weekday math, and JS syntax with Node
  Bash | List fixtures.json lines missing verbatim from index.html
```

$1.24 是依官方價目換算的等值金額（以 2026-11 官方價目為準），用訂閱登入時不會逐次計費；拿 KEY_NUMBERS §C 的 Haiku 一般題 $0.00085／次來比，這一次原型草稿約等於 1,400 多次功能呼叫；PM 工作呼叫的成本要另外記帳（Ch 22 的 run log）。

七次被拒的全是 Bash。`--allowedTools` 只放行 `uv run python scripts/*`，而工作目錄裡沒有 `scripts/`；Claude 想用 `python3`、`node`、`diff`、`grep` 驗證自己的成品，這七次都被擋下。`--output-format json` 只記被拒的呼叫，有沒有別的 Bash 指令跑成，這份紀錄看不出來。它的回覆（[result.md](./lab/runs/ch23_prototype/result.md)，逐字）開頭這樣寫：

> 我做好了 `index.html`，是單一檔案，沒有任何外部資源。內嵌的假資料逐行比對過 `fixtures.json`，每一行都原樣出現在檔案裡。我沒有在瀏覽器裡實際點過一遍：Node 和 Python 的執行沒有被核准，所以 JS 能不能跑、每個畫面長什麼樣子都還沒驗證，請開一次確認。（略）

後半句很誠實。前半句「逐行比對過」要打個問號：上面七次被拒的指令裡，有三次正是這個比對（`Diff embedded JSON…`、`Verify embedded JSON… with Node`、`List fixtures.json lines missing verbatim…`）。它也許是用 Read 把兩個檔讀進來自己對的，凍結紀錄看不出來。PM 的做法是不採信、也不追究：第五節的檢查 2 會獨立確認這件事。

### 它挑中的盲點

回覆第 4 點是這一次呼叫最有價值的部分（逐字，刪去處標「略」）：

> 這個原型最強的錯誤訊號在 `reply` 和 `assumptions` 裡，而不在設備清單或雙時區。P03 的 `reply` 直接寫了「視訊設備只有 Tokyo…因此提案改訂 Taipei」，第三條 `assumptions` 也寫了「若需要攝影機或視訊設備，則只有 Tokyo 符合」。使用者讀到這兩句就看得出這間房不對，有沒有設備清單（REQ-08）都一樣。
>
> 所以切換 `equip=on/off`、`tz=on/off` 比出來的差別，很可能被 `reply` 蓋掉，量不出 REQ-08 和 REQ-05 本身的作用。真實輸出也不一定每次都這樣自己招認：PRD 第 3 節提到 `reply` 每次跑都不同（略：後半句引用了 PRD 檔尾之後才加上的修訂，見進階）
>
> 另外兩點也會讓結果偏樂觀：
> - 錯誤提案只有 P03 一筆，而且是設備錯；沒有時區算錯的錯誤 case，所以 REQ-05 有沒有幫上忙，這個原型其實測不到。
> - 對方時區那一欄是手填的正確值。（略）
>
> 若要乾淨地比較 REQ-08 和 REQ-05，建議多加一組變體，把 `reply` 和 `assumptions` 藏起來（略）。

P03 的 reply 原文是：「紐約週四（12/3）21:00 對應台北週五（12/4）10:00。視訊設備只有 Tokyo，但 12/4 Tokyo 10:00–12:00 已被 Alice 預約，因此提案改訂 Taipei 12/4 10:00–11:00（有螢幕，該時段空閒）。」模型自己招認了。只要這段字在卡片上，受測者看不看得出錯，量到的是「會不會讀 reply」，不是設備清單有沒有用。（reply 裡的預約人姓名是 Ch 10 決定送進情境的；原型拿去分享前怎麼處理，見 Ch 24。）

PM 的處理記在 [README 的審查紀錄](./lab/artifacts/prototype/README.md)（這裡的 PM 是作者，也就是寫這門課的 Claude 扮演的，不是真人 PM；README 開頭寫明了），五條裡關鍵的兩條：

1. **加 `notes` 開關**，關掉時不顯示 `reply` 與假設，只剩結構化欄位與房間設定。依據只有一條：關掉它，才量得到 REQ-08 本身。
2. **把「測不到」寫進 README。** REQ-05 這份原型測不到；PM 沒有為了湊答案去編一張時區錯的卡。要測就得手做一張，那張是 PM 編的、不是模型輸出，要標明。

其他都照 Claude 的版本：版面、文案、無障礙寫法、它自己加的時長顯示（「60 分鐘」，前端相減，不靠模型）、不顯示 P09 要名字的 `question`。PM 實際動到的程式碼不多：

```bash
diff runs/ch23_prototype/workdir_after/index.html artifacts/prototype/index.html | grep -c '^[<>]'
```

```
26
```

26 行差異，全部是 `notes` 開關（切換器多一個 `<select>` 與一句說明、URL 多一個參數、提案卡四行加條件）。截圖 [06_proposal_P03.png](./lab/artifacts/prototype/screenshots/06_proposal_P03.png) 與 [07_proposal_P03_notes_off.png](./lab/artifacts/prototype/screenshots/07_proposal_P03_notes_off.png) 並排看：前者卡片下半部是「為什麼推薦這間」與四條假設，後者到「設備：螢幕」就結束，接著是兩個按鈕。受測者在後者看得出錯，才是設備清單的功勞。

## 五、用 Playwright 點過一遍

Claude 沒點過，PM 要點。`check_prototype.py` 把每個狀態走一次、斷言關鍵元素、截圖。截圖寫到暫存目錄，不要寫回 `screenshots/`（PNG 的位元組會隨 chromium 版本與字型不同，見 `runs/ch23_playwright/MANIFEST.json` 的 note）：

```bash
uv run playwright install chromium          # 第一次
W=/tmp/aipm/ch23
uv run python artifacts/prototype/check_prototype.py --shots $W/shots
```

```
html index.html sha256 e663abeb3158
PASS 靜態：沒有 new Date／Date.now／fetch／外部網址
PASS 靜態：內嵌的假資料和 fixtures.json 完全相同（全部 case 的模型輸出都沒被改）
chromium 156.0.8078.4
PASS P04 主要路徑：輸入→載入中→提案卡→確認
PASS P04 修改：表單帶好房間、日期、時間
PASS P04 變體 equip=off、tz=off：不顯示設備與對方時間
PASS P03 設備錯的提案：照常顯示；沒填人數不能確認
PASS P03 變體 notes=off：只剩欄位與房間設定
PASS P05 東京時間＋Taipei 房：雙時區顯示
PASS P08 追問：reply 與 question 原文、回答框、改用表單
PASS P09 婉拒：reply 原文、不顯示要名字的 question、改用表單
PASS 逾時：alert、不顯示提案、可改用表單
PASS K31 後端驗證失敗：不顯示提案、不說哪條沒過、表單帶日期時間不帶房間
PASS state=loading 停住不往下走
PASS 切換器：選 case 會更新 URL 並重畫
PASS 沒有對外請求
PASS 沒有 JavaScript 錯誤
16 checks, 16 passed, 0 failed
（略：最後一行列出 12 張截圖檔名）
```

和凍結的 `runs/ch23_playwright/output.txt` 一致。16 個檢查分三類：

- **靜態（2 個）**：原始碼裡不准有 `new Date(`、`Date.now`、`fetch(`、外部網址；內嵌在 `<script type="application/json">` 的假資料解析後要和 `fixtures.json` 完全相同。第二個就是 Claude 說「比對過」的那件事，現在由腳本獨立確認了。
- **走流程（12 個）**：元素大多用 `get_by_role`／`get_by_label` 找（只有提案卡的欄位區用了一個 CSS 選擇器 `dl.facts` 縮小範圍），`reply`、`question` 用 `get_by_text(exact=True)` 逐字比對。用角色找元素的理由在 [ai_bdd Ch 23](../ai_bdd/23-frontend-e2e-playwright.md) 的「三、定位器：找使用者看得到的東西」講過：找不到，就代表無障礙樹裡沒有它。
- **守門（2 個）**：任何不是 `file://` 的請求都被攔下並記為失敗；任何 JavaScript 錯誤都算失敗。

要誠實補一句：這 16 個檢查不是在草稿之前寫好的。`runs/ch23_playwright/MANIFEST.json` 記錄，檢查 2 是 PM 依審查加的，加了之後重跑並覆寫兩個輸出檔；檢查 7（`notes=off`）測的是 PM 後來加的開關。所以對 Claude 的草稿跑同一支腳本：

```bash
W=/tmp/aipm/ch23
uv run python artifacts/prototype/check_prototype.py \
  --html runs/ch23_prototype/workdir_after/index.html --shots $W/draft_shots | grep -E '^html|FAIL|checks'
```

```
html index.html sha256 b9c2aacde845
FAIL P03 變體 notes=off：只剩欄位與房間設定: Locator expected to have count '0'
16 checks, 15 passed, 1 failed
```

15／16，和凍結的 `output_claude_draft.txt` 一致。沒過的那項不是 Claude 的錯，是 PM 改了題目。要讀成：**Claude 做到了 prompt 要求的全部畫面，而且一字未改模型輸出**；它唯一沒做的，是它自己在盲點分析裡建議、PM 採納後才加的東西。

### 檢查有沒有牙齒：故意潤飾一句

「一字不改」這條規則，最常被好心破壞：覺得 reply 讀起來生硬，順手改得客氣一點。在副本上試一次：

```bash
W=/tmp/aipm/ch23
mkdir -p $W/tamper && cp artifacts/prototype/index.html $W/tamper/
sed -i '' 's/建議預約 Tokyo 會議室/為您推薦 Tokyo 會議室/' $W/tamper/index.html
uv run python artifacts/prototype/check_prototype.py --html $W/tamper/index.html --shots $W/tamper/shots | grep -E 'FAIL|checks'
```

```
FAIL 靜態：內嵌的假資料和 fixtures.json 完全相同（全部 case 的模型輸出都沒被改）: 內嵌的假資料和 fixtures.json 不同（模型輸出被改過？）
FAIL P04 主要路徑：輸入→載入中→提案卡→確認: Locator expected to be visible
16 checks, 14 passed, 2 failed
```

（`sed -i ''` 是 macOS 的寫法；Linux 改成 `sed -i`。）「建議預約」換成「為您推薦」，改四個字，兩道檢查同時亮紅：靜態比對抓到資料被動過，走流程時逐字找不到原本的 reply。潤飾過的卡片會讓受測者看到比真實好的模型，試用結果就高估了。

## 六、錯誤畫面與刻意不做的

AI 功能的原型，一半的畫面在講「沒成功時怎麼辦」。打開 [12_backend_fail_K31.png](./lab/artifacts/prototype/screenshots/12_backend_fail_K31.png)：K31 送出後，畫面不顯示那筆 12 小時的提案，紅框寫「找不到符合條件的時段」，下面是表單，日期帶好 12/24、開始 08:00、結束 20:00，房間留空。每一格都照 PRD 第 6 節：不說是哪一條沒過（原因可能牽涉別人的預約）、不帶房間（房間可能正是原因）。

這張截圖也藏著一個邊界：**帶進表單的 08:00–20:00，本身就超過 4 小時。** 用同一個 `hard_checks` 試，表單照帶入的時間送出，換哪一間房都一樣：

```bash
uv run python - <<'EOF'
import sys
sys.path.insert(0, "scripts")
from grade import hard_checks
# K31 的提案：Tokyo 12/24 08:00–20:00；錯誤畫面把同一段時間帶進表單
print("K31 提案:", hard_checks("Tokyo", "2026-12-24", "08:00", "20:00", 0, []))
print("表單照帶入的時間送出、選 Taipei:", hard_checks("Taipei", "2026-12-24", "08:00", "20:00", 0, []))
EOF
```

```
K31 提案: ['P1_over_4h']
表單照帶入的時間送出、選 Taipei: ['P1_over_4h']
```

使用者照著送出，會再撞一次同一條規則。PRD 說「帶入模型解析出的日期與時間」，沒想到時間本身就是違規的來源。原型沒有修它，README 把它留給 Ch 24 的設計回饋。這正是原型存在的理由：PRD 上讀不出來的問題，畫面一擺出來就看得到。

### 刻意不做的，要寫理由

[README 的「刻意不做的」](./lab/artifacts/prototype/README.md) 有八列，每列都有理由。挑三列看寫法：

| 不做 | 理由 |
|---|---|
| 呼叫模型 | 原型要回答的是「看卡片能不能判斷」，不是「模型做不做得到」（那是 Ch 8 的 PoC）。接上模型，每次看到的卡片都不一樣，受測者之間不能比 |
| 第二輪追問的回應 | 沒有凍結的第二輪輸出；按「回答」只顯示一行原型說明，不編 |
| 提示 P03 可能錯了 | 原型要看使用者自己看不看得出來；切換器的 case 選單也只列編號與原句，不列它在原型裡扮演什麼 |

「不編」是貫穿整份原型的原則：沒有凍結輸出的地方，寫一行原型說明，而不是替模型寫一段看起來合理的回應。

### 怎麼拿它回答決策句（計畫）

README 的「怎麼用它回答第一句的問題」寫了比較方式：同一位受測者看 P04、P05、P01、P03 四張卡，每張問「你會按確認嗎？為什麼？」；一半的人看 `notes=off&equip=on&tz=on`，另一半看 `notes=off&equip=off&tz=off`。兩個提醒：

- **載入時間要調成真實的。** `delay` 預設 1200 毫秒，但 Ch 9 成本實跑的 p95 是一般題 3.7 秒、難題 5.9 秒（KEY_NUMBERS §C，`claude -p` 在作者機器上的數字）。給人試用時設成 3700 或 5900，原型才不會比真的快。上面輸出裡 P03 那一次呼叫就花了 7246 毫秒。
- **這一步沒有發生。** README 原文寫用法在 Ch 37、「那一章會辦試用」，實際上 Ch 37 交出的是試用計畫與範本（`usability-test-plan.md`），沒有真人受測者。所以到本章為止，決策句的答案是：**REQ-08 有一個量得到它的工具，REQ-05 連工具都還沒有。**

## 底層機制：狀態就是網址

原型裡每個畫面都對應一組 URL 參數，例如 `index.html?case=K31&state=backend_fail`、`?case=P03&state=proposal&notes=off`。這個設計讓三件事成立：

```
  網址參數 ──▶ 讀 case 的凍結輸出 ──▶ 依 state 畫出畫面（停住不動）
     │                                       │
     │ state 沒給                             ├─ Playwright 直接 goto，斷言、截圖
     ▼                                       ├─ 給受測者固定的連結，每個人看到同一張卡
  輸入畫面 → 送出 → 等 delay → 依 action 換畫面 └─ 設計回饋時指著網址講，不用描述「點了哪裡」
```

1. **可重現。** 原型不讀系統時間（「現在」固定 2026-12-02 14:05），不連網，不呼叫模型。同一個網址永遠畫出同一個畫面，作者環境重跑兩次，12 張截圖位元組完全相同（`runs/ch23_playwright/MANIFEST.json`）。
2. **可測。** 每個狀態都能直接打開，Playwright 不用每次從輸入畫面走過去；需要驗流程的（P04、P08、K31）才從頭走。
3. **可比。** 變體是參數，不是另一個檔案。比較 `equip=on` 與 `off`，其他一切都相同。

這也是為什麼第三節的硬規則禁止 `new Date()`：只要畫面依賴今天的日期，「下週二」就會在明天變成另一天，截圖與斷言都會漂移。

## 對比與取捨

| 做法 | 回答得了 | 回答不了 | 什麼時候用 |
|---|---|---|---|
| 靜態設計稿 | 卡片放什麼、層級 | 流程、狀態轉換、等待感 | 還在決定卡片上有哪些欄位 |
| 綠野仙蹤原型（Ch 15，計畫） | 打一句話這種互動值不值得 | 模型會怎麼錯（背後是人，永遠不出模型的錯） | 決定做不做這個方向 |
| **凍結輸出當假資料的可點擊原型（本章）** | 使用者面對真實的模型錯誤看不看得出來；每種退路長怎樣 | 模型這次會不會錯、多常錯 | PoC 與 PRD 之後，驗介面 |
| 接上模型的原型 | 真實的輸出分布 | 受測者之間不能比；設備錯的提案會即時到使用者面前 | Ch 11 條件 1 有結論、評測過門檻之後 |

**為什麼不接上模型？** 看起來最真實，但它同時破壞了兩件事：每個受測者看到不同的卡片，「有沒有設備清單」這個比較就混進了模型的變異；而且 P03 這種設備不符的提案會即時出現在受測者面前，正是 Ch 11 條件 1 沒有結論之前不能做的事。凍結輸出保留了模型的毛病，又把它固定住，是這個階段最划算的折衷。

**為什麼不請 Claude 用 React 或在 claude.ai 做 artifact？** 原型要能在 `file://` 下被 Playwright 驗、被 Ch 24 的設計回饋釘住版本（sha256），單一 HTML 檔最容易做到。artifact 的分享與權限是 [Ch 24](./24-share-and-design-feedback.md) 的題目；本章沒有實測發佈。

## 踩雷集錦

1. **沒有決策句就開工**：「先做一個看看」做出來的東西沒有停止條件，最後會被當成正式前端的起點。寫不出那一句，就回到 Ch 15 的驗證計畫。
2. **假資料太乾淨**：手寫的提案永遠是對的，受測者永遠看不到模型出錯的樣子，「看不看得出錯」這一題就沒有題目。至少要有一張真實的、錯的卡。
3. **潤飾模型輸出**：把 reply 改客氣一點，等於讓受測者評一個比真實好的模型。用腳本逐字比對，改四個字就會亮紅燈。
4. **原型比產品快**：預設 1.2 秒的載入，比 p95 的 3.7 秒、5.9 秒快得多。等待感是 AI 功能體驗的一部分，原型不該替它美化。
5. **把手填的值當成產品做得到**：卡片上的對方時區時間是 PM 手填的，schema 沒有這個欄位。沒在 README 寫明，RD 會以為照著畫面做就好。
6. **相信「我驗證過了」**：Claude 說比對過，權限紀錄裡被擋的七次指令有三次正是比對。不必猜它到底對了沒，自己跑一個獨立的檢查。

## 進階：交給 Claude 的檔案、驗證權限與之後的版本

- **給 Claude 的檔案要和當時的版本一致。** 原型做在 Part 6，它只該看見那時候存在的文件。`artifacts/prd.md` 檔尾有之後才加上的修訂紀錄，所以第三節只給第 1–9 節；README 現在含有定稿後的審查紀錄（等於答案），所以只給決策句那一段。作者這次沒做到：工作目錄裡的 `prd.md` 是整份檔，Claude 的盲點分析因此引用了那段之後才有的修訂（第四節的引文把那半句略掉了），MANIFEST 的 `known_issue` 照實記下，PM 定稿也沒有以它為依據。之後的 Part 6 呼叫都改給只含第 1–9 節的 PRD。
- **讓 Claude 自己驗。** 這次七次被拒，是因為放行規則指向一個不存在的 `scripts/`。可以把 `check_prototype.py` 放進工作目錄，放行一條很窄的規則（例如只允許執行那一支檢查）。這個做法**未實測**；就算 Claude 自己跑過，PM 還是要在自己的環境重跑一次，獨立確認不能省。
- **Claude Code 的 artifact。** 互動式 Claude Code 可以把頁面發佈成 claude.ai 上的私人網址（事實表 CA-05），新 artifact 一開始只有自己看得到（A-05）。本課都在 `-p` 下跑，依 CA-04 不會發佈，這條路**未實測**。
- **截圖比斷言，不比位元組。** PNG 會隨 chromium 版本與字型改變，`check_prototype.py` 的 PASS／FAIL 才是要對的東西。這也是本章叫你把截圖寫到 `$W`、不要覆寫 `screenshots/` 的原因。
- **之後的版本不改 `index.html`。** Ch 24 的設計回饋與 `runs/ch23_playwright` 都釘了它的 sha256。Ch 36 的四狀態版另存為 `states.html`，Ch 37 的無障礙修正另存為 `index-a11y.html`、`states-a11y.html`。要拿去給人試用的，是以 `index-a11y.html` 為底另做的版本（前置條件見 [usability-test-plan.md](./lab/artifacts/usability-test-plan.md)，目前都還沒做）。
- **練習 D 會在排會功能上再做一次。** 第二條案例線（AI 排會建議）的原型要先寫自己的決策句；那裡沒有 NLB 的凍結輸出可借，假資料要從 `runs/sched_*` 摘。

## 動手練習

1. **換一個決策句**：假設你要決定的是「追問卡上，使用者會回答問題，還是直接改用表單」。寫出決策句，從 `fixtures.json` 挑出需要的 case，說明這一題用現在的原型測得到、測不到哪一半。
2. **看兩張截圖判斷**：只看 [07_proposal_P03_notes_off.png](./lab/artifacts/prototype/screenshots/07_proposal_P03_notes_off.png)，假裝你是要跟紐約視訊的使用者，你從哪一格看得出這張卡不對？再想像 `equip=off` 也關掉，還剩什麼線索？
3. **再試一次牙齒**：在 `$W/tamper2/` 的副本裡，於主程式的 `<script>`（不是放假資料的 `<script type="application/json">`，那裡加東西會讓 JSON 壞掉、全部畫面一起掛）第一行加 `var t = new Date();`。先預測 16 個檢查裡哪幾個會 FAIL，再跑 `check_prototype.py --html $W/tamper2/index.html --shots $W/tamper2/shots` 對答案。
4. **用 skill 做一次**：把 `lab/skills/pm-prototype/` 複製到你自己專案的 `.claude/skills/`，用配方 P（記得 `--tools` 要列 `Skill`）做原型，再用 `check_prototype.py --html` 跑你的檔。哪些檢查過不了？是你的原型少了東西，還是檢查假設了參考版本的文案？
5. **REQ-05 的缺口**：設計一張「時區算錯」的提案卡，讓 REQ-05 測得到。寫下這張卡要怎麼標示，受測者與讀報告的人才不會把它當成模型的真實輸出。

<details>
<summary>練習 3、4 的提示</summary>

練習 3：作者把這行加在主程式 `<script>` 的第一行，結果是 15／16，只有第 1 個靜態檢查 FAIL（`原始碼含禁用寫法：['new Date\\(']`）。宣告了沒用到的變數不會改變畫面，流程檢查照樣通過。這說明靜態掃描和流程檢查各管一半：前者抓「可能漂移的寫法」，後者抓「畫面真的錯了」。

練習 4：`check_prototype.py` 用 `get_by_role("heading", name="預約提案：請確認")` 這類寫死的文案找元素，你的原型標題寫「請確認這筆預約」就會失敗。這種失敗要分兩種讀：決策相關的（`reply` 被改、P03 被提示）是真問題；文案不同是檢查寫死了參考版本，改檢查或改文案都可以，但要記下來。

</details>

## 本章重點整理

- 原型先寫一句決策句，而且要從 PRD 推出來：v1.0 後端擋不下設備與時區的錯，所以要問「只看卡片能不能判斷」。
- AI 功能原型的假資料要用真實的模型輸出，包括錯的那一筆（P03）；沒有就從別的凍結 run 借（K31），並寫明出處。
- 畫面上 schema 給不出的資訊（對方時區時間、句子要求的設備）要列成表，交給交付文件；手填的值不能假裝是產品做得到的。
- 請 Claude 回報「最大的盲點」很值得：它指出 `reply` 會蓋掉設備清單的作用，PM 加了 `notes` 開關。
- Claude 說「驗證過」不算數；用 Playwright 獨立點過每個狀態、逐字比對模型輸出，並用一次故意潤飾確認檢查有牙齒。
- 原型交出的是工具，不是答案：REQ-08 有了量得到它的工具，REQ-05 還沒有，試用也還沒辦。

## 自我檢核

- [ ] 不看本章，寫出這份原型的決策句，並說出它是從 PRD 哪一節推出來的。
- [ ] P03 在 `fixtures.json` 裡的 `backend_check_v1_0` 為什麼是通過？換成帶 gold 的檢查會報什麼？
- [ ] 為什麼「後端驗證失敗」的假資料要從 `costhard_v0_haiku` 借？
- [ ] `notes=on` 時比較 `equip=on` 與 `equip=off`，為什麼量不到設備清單的作用？
- [ ] Claude 的草稿跑 `check_prototype.py` 是 15／16，這代表草稿有一個錯嗎？
- [ ] K31 的錯誤畫面把 08:00–20:00 帶進表單，這會造成什麼問題？PRD 哪一句沒想到這種情況？
- [ ] 你手上的 AI 功能如果要做原型，哪一筆真實的錯誤輸出一定要放進去？

## 延伸閱讀

- **[INSPIRED: How to Create Tech Products Customers Love（2nd Edition）](https://www.wiley.com/en-us/INSPIRED%3A+How+to+Create+Tech+Products+Customers+Love%2C+2nd+Edition-p-9781119387503)** — Marty Cagan，Wiley（2017）
  - **讀哪裡**：第 47 章 User Prototype Technique；對照第 46 章 Feasibility Prototype Technique（只核對到書目與目錄）
  - **學到什麼**：「給使用者看的原型」和「給工程確認做不做得到的原型」是兩種東西；本章原型與 Ch 8 文字 PoC 的分工就是這兩章的區分
  - **前提知識**：無
- **[What are artifacts and how do I use them?](https://support.claude.com/en/articles/17153992-what-are-artifacts-and-how-do-i-use-them)** — Anthropic，Claude Help Center（持續更新）
  - **讀哪裡**：「What is an artifact?」、「Edit and iterate」、「Share an artifact」
  - **學到什麼**：在 claude.ai 上做互動原型與分享的現行說法；頁面常改，引用介面步驟時以 `facts/claude-ai-facts.md` 為準
  - **前提知識**：無
- **[Installation（Playwright Python）](https://playwright.dev/python/docs/intro)** — Playwright 官方文件（Microsoft），持續更新
  - **讀哪裡**：「Introduction」、「Updating Playwright」、「System requirements」
  - **學到什麼**：第五節 `check_prototype.py` 的執行環境；lab 的 `pyproject.toml` 釘了 playwright 版本，更新時截圖可能改變、斷言不該變
  - **前提知識**：會用 uv 跑 Python
- **[Guidelines for Human-AI Interaction](https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/)** — Saleema Amershi 等，Microsoft Research，CHI（2019）
  - **讀哪裡**：摘要與論文中的 18 條準則表
  - **學到什麼**：一份可逐條勾選的 AI 互動設計清單；拿來檢查提案卡的「為什麼推薦這間」、追問與婉拒畫面，也是下一章設計回饋的共同語言
  - **前提知識**：無

原型做好了，可是它現在只在 PM 的電腦上。下一章要決定它能給誰看、分享前要檢查什麼，以及怎麼把看過的人的意見寫成設計回饋。

→ [Ch 24 — 把原型交出去：分享權限與設計回饋](./24-share-and-design-feedback.md)

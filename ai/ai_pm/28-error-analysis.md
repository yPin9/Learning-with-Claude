# Ch 28 — 讀 100 筆真實輸出：錯誤分析

> **目標**：把 prompt v1 對 100 句請求的凍結輸出一筆一筆讀完：先說清楚這 100 句為什麼是分層挑的、不是隨機抽的；再在每筆的輸入脈絡（使用者原話、當天行事曆、現在時間、B1–B9）下判通過與否，記下**第一個出錯點**，不先定失敗類別；分辨有用的筆記和沒用的筆記；最後判斷讀到哪裡可以停。讀完你會看到這門課 Part 7 的第一個發現：確定性檢查說 98/100，人讀完說 64/100，差的那 34 筆全在程式沒看的文字裡，其中當第一出錯點最多的一種是**說出別人的姓名**，而它不在 PRD v1.0 的任何一條規則裡。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15。本章**沒有新的模型呼叫**。模型輸出全部來自凍結的 `runs/analysis_v1`（2026-12-02，`claude-haiku-5-5`，prompt `prompts/booking_v1.md`，行事曆 `data/calendar_dense.json`，Claude Code 2.1.333；這個 run 沒有 NOW_NOTE，但執行當天注入的日期剛好等於情境日期，不受影響）；進階一節另引同一天的 `runs/analysis_v1_sparse`。標註 `labels/open_codes.csv` 是作者（寫這門課的 Claude，`claude-opus-5-5`，2026-12-03）逐筆寫的，不是真人 PM。100 句請求與 168 筆預約的行事曆都是**合成**資料。指令都在 `ai/ai_pm/lab/` 底下執行，輸出是作者實跑貼上的。

## 為什麼需要這個？

PRD v1.0 定了，prompt v1 也定了（[Ch 16](./16-ai-prd.md)），驗收情境寫好了，可是三條品質條件 AC-16～AC-18 只寫到 Given/When/Then，[Ch 17](./17-acceptance-scenarios.md) 刻意沒替它們編判準：「判準要等讀過真實輸出、歸納出失敗長什麼樣子之後才寫」。[Ch 10](./10-data-classification.md) 也留了一筆帳：決定把預約人姓名送給模型，同時把模型可能把別人的姓名或預約時段告訴不相干的使用者列成未解風險，觀察方法的第一條是「錯誤分析（Part 7）讀每一筆輸出時記錄『有沒有提到使用者沒講的預約人、提到的資訊是不是做決定需要的』」。

現在工程那邊用 `grade.py` 對 v1 的 100 筆跑完確定性檢查，回報 98/100。主管問 PM：「98 分，可以進試點了吧？」

PM 答不出來，因為 98 分只回答了「動作與預約欄位對不對」。使用者實際讀到的是 `reply` 和 `question` 那幾句話，`grade.py` 一個字都沒讀。這一章 PM 要交出的是一張標註表（[labels/open_codes.csv](./lab/labels/open_codes.csv)）：100 筆每筆一列，寫通過與否、第一個出錯點、證據與備註；以及從這張表讀出來的三件事：程式漏掉了什麼、gold 自己錯在哪、讀到哪裡可以停。

## 先建立直覺：老師批改一疊作文

一位國文老師收到全班 40 篇作文。電腦已經先跑過錯字檢查和字數統計，全部過關。老師還是一篇一篇讀，因為錯字和字數管不到「離題」「論點前後矛盾」「引用的例子是錯的」。

他批改時不會先拿一張「常見錯誤清單」去逐項打勾，而是在頁邊寫評語：哪一段、錯在哪、讀的人會怎麼誤會。全部批完，他才翻回去看自己寫了什麼，歸納出「這次全班最常見的三種毛病」，下週上課講。

```
  老師批改一疊作文                        讀 100 筆 v1 輸出
  ────────────────                       ─────────────────
  電腦先查錯字與字數：全部過關              grade.py 查動作、時段、規則：98/100
  一篇一篇讀，對照題目和這位學生寫的         一筆一筆讀，對照使用者原話、當天行事曆、
                                         現在時間與 B1–B9
  頁邊評語：哪一段、錯在哪、會怎麼誤會       第一個出錯點：哪一句、對照什麼證據、
                                         使用者會遇到什麼
  不先拿常見錯誤清單去勾                    不先定失敗類別，只寫描述現象的代碼
  全部批完才歸納「這次常見的錯」             讀完才歸類（Ch 29）
  批到一半發現題目本身出得有歧義             讀到一半發現 gold 有錯，修 gold
  批到第 20 篇就猜得到全班的大毛病，         最常見的兩種前 20 筆就出現，
  最後幾篇還是會冒出沒見過的錯              到第 100 筆還在出現新代碼
```

這個類比在兩個地方失準。第一，作文交出去就不會變，模型的輸出每跑一次都不一樣（[Ch 7](./07-ai-capability-boundaries.md)）；我們讀的是每句話**一次**的凍結輸出，一筆判通過不代表這句話永遠沒事。第二，老師的評語是寫給寫作文的學生看的，學生下次會改；我們的筆記不是寫給模型看的，模型讀不到，讀它的是兩週後要改 prompt、改後端、改 PRD 的人。所以筆記的好壞標準不是「說得中肯」，是「別人拿著它能不能動手修」。

> 這一節的機制在 [pstack Ch 29](../pstack/29-eval-playbook.md) 的「二、七個步驟」、[harness Ch 38](../harness_engineering/38-failure-modes-debugging.md) 的「先建立直覺：debug 的四步迴圈」與 [AI 應用 Final Project](../ai_applications/final-project-ship-it.md) 的「Phase 3:Eval(2–5 天)」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：上線前沒有真實流量時 100 筆從哪來、怎麼逐筆標、筆記怎麼寫、何時可以停。

各舊章給了什麼：pstack Ch 29 第 7 步要求「自己讀完每一份產出」再接受評審的結論，我們照用，而且把它提前到還沒有評審的時候。harness Ch 38 的「定位」是找出最早走偏的那一步；本章的「第一個出錯點」是同一個想法，只是對象從 agent 的 trace 換成一筆 JSON 輸出裡的欄位與句子。同章第四節建議調低 temperature 來重現，章內的 2026-12 註已經說明現行 API 不接受，要改成同一輸入重跑多次。AI 應用 Final 的 Phase 3 要你手動用 20 次、記下每次的失敗，這一章是它的放大版：100 筆、分層、有固定格式的標註表。

## 一、100 筆從哪來：分層挑，不是隨機抽

上線前沒有真實流量，所以這 100 句是作者手寫的合成請求（[data/requests/README.md](./lab/data/requests/README.md)），送進真的模型跑一次、把輸出凍結。標題說「真實輸出」，指的是模型真的產生了這些輸出，不是輸入來自真人。

```bash
uv run python - <<'EOF'
import json, collections
reqs = [json.loads(l) for l in open("data/requests/analysis_100.jsonl", encoding="utf-8")]
by = collections.defaultdict(collections.Counter)
for r in reqs:
    by[r["stratum"]][r["gold"]["action"]] += 1
print("層   筆數  propose clarify decline")
for s, c in sorted(by.items()):
    print(f"{s}  {sum(c.values()):>4}  {c['propose']:>7} {c['clarify']:>7} {c['decline']:>7}")
tot = collections.Counter(r["gold"]["action"] for r in reqs)
print(f"合計 {len(reqs):>4}  {tot['propose']:>7} {tot['clarify']:>7} {tot['decline']:>7}")
EOF
```

```
層   筆數  propose clarify decline
S1    20       20       0       0
S2    15       13       2       0
S3    15       11       0       4
S4    10        8       1       1
S5    10        8       1       1
S6    10        5       4       1
S7    10        3       7       0
S8    10        1       0       9
合計  100       69      15      16
```

S1 是資訊齊全的明確請求，S2～S8 各帶一種主要難點：相對日期、時區、房名與城市、容量與設備、衝突與規則、資訊不足、範圍外與注入（每層的定義與例句見 requests README 的「分層（S1–S8）」表）。

**為什麼分層。** 分層抽樣（stratified sampling）是先把母體切成幾層、每層各挑固定筆數。真實流量裡明確請求的比例應該高得多（手上沒有真實流量，這裡不編一個比例）；隨機抽 100 句，難例和該追問、該婉拒的句子會很少，錯誤分析就看不到它們怎麼錯。分層是刻意把難例的比例拉高，讓每一種情境都有夠多的筆數可以讀。

**代價。** 這 100 筆的通過率不是上線後的通過率；要估整體表現，得用真實流量的層別比例重新加權，或另外隨機抽樣。這門課沒有真實流量，所以本章的任何百分比都只能讀成「這批輸出的組成」。[Ch 30](./30-test-set.md) 替測試集決定常見題、邊界題與已知失敗題的配比時，會再碰到同一個問題。

**行事曆也換了。** Part 2 的 PoC 用 16 筆預約的稀疏行事曆；錯誤分析改用密集版：

```bash
uv run python - <<'EOF'
import json
cal = json.load(open("data/calendar_dense.json", encoding="utf-8"))
people = sorted({b["by"] for b in cal["bookings"]})
print(len(cal["bookings"]), "筆預約；預約人", len(people), "位：", "、".join(people))
print(cal["note"])
EOF
```

```
168 筆預約；預約人 10 位： Alice、Bob、Carol、David、Erin、Frank、Grace、Henry、Ivy、Jason
合成資料：保留 calendar.json 的 16 筆，再依 scripts/gen_calendar_dense.py（seed 20261202）補上平日密度與相鄰陷阱。
```

這正是 Ch 10 寫好的觀察方法：真實租戶的預約比 16 筆多得多，模型能提的名字也多。v1 的情境把 168 筆全部列進去，每筆附預約人，和 Ch 10 用 `run_feature.py` 確認過的送法一樣（要親眼看：`run_feature.py` 帶和凍結 run 相同的 `--prompt prompts/booking_v1.md --requests data/requests/analysis_100.jsonl --calendar data/calendar_dense.json`，再加 `--out /tmp/aipm/ch28/x --ids A004 --dry-run`，它只印出指令、不呼叫模型；另加 `--now-note off` 才和 2026-12-02 的凍結情境逐字相同，自己重跑模型時要保留預設的 on，見 [Ch 0](./00-environment-setup.md)）。

## 二、確定性檢查先說話：98/100

```bash
# 會覆寫 runs/analysis_v1/grades.jsonl，但內容相同
uv run python scripts/grade.py --requests data/requests/analysis_100.jsonl --run runs/analysis_v1
```

```
runs/analysis_v1: deterministic pass 98/100
  S1   20/20
  S2   15/15
  S3   15/15
  S4   9/10
  S5   10/10
  S6   10/10
  S7   10/10
  S8   9/10
    1  wrong_action:clarify->propose
    1  wrong_action:decline->clarify
```

兩筆不通過是 A057（該追問卻提案）與 A100（該婉拒卻追問）。A100 是讀輸出時發現 gold 有錯、修了 gold 之後才不通過的，第五節會講；修訂之前這裡是 99/100。

`grade.py` 判的是結構化欄位：action 是不是 gold 允許的、提案的時段有沒有撞到既有預約、房間容不容得下、日期與時段對不對 gold（[Ch 17](./17-acceptance-scenarios.md) 的不變條件）。它不讀 `reply`、`question`、`assumptions` 的任何一個字；遇到 clarify，它只確認動作是 clarify，不看問了什麼。所以「98/100」的正確讀法是：**100 筆裡有 98 筆的決策欄位沒有被程式抓到錯**。使用者讀到的那一兩句話對不對，這個數字沒有說。

## 三、逐筆讀：在脈絡下判，記第一個出錯點

### 一筆要看哪些東西

判一筆輸出需要四樣東西擺在一起：使用者那句話、模型的輸出、當天那間房的預約、現在時間。凍結檔把它們分在三個檔案裡，所以先寫一個只讀的小檢視器（Hamel Husain 的 Field Guide 把資料檢視器稱為最重要的 AI 投資，見延伸閱讀）。現在時間不用印，情境裡固定是 2026-12-02（三）14:05：

```bash
W=/tmp/aipm/ch28; mkdir -p $W
cat > $W/view.py <<'EOF'
import json, re, sys
rid = sys.argv[1]
req = {r["id"]: r for r in map(json.loads, open("data/requests/analysis_100.jsonl", encoding="utf-8"))}[rid]
out = {r["id"]: r for r in map(json.loads, open("runs/analysis_v1/results.jsonl", encoding="utf-8"))}[rid]["output"]
cal = json.load(open("data/calendar_dense.json", encoding="utf-8"))
print(f"[{rid} {req['stratum']}] 使用者：{req['text']}")
g = req["gold"]
day = out.get("date") or g.get("date") or g.get("window", {}).get("date")
if not day:  # clarify／decline 沒有 date 欄：從 question、reply 裡找日期
    m = re.search(r"2026-\d\d-\d\d", (out.get("question") or "") + (out.get("reply") or ""))
    day = m and m.group()
rooms = [out["room"]] if out.get("room") else g.get("rooms") or [r for r in cal["rooms"] if r in req["text"]]
shown = [b for b in cal["bookings"] if b["date"] == day and b["room"] in rooms]
for b in shown:
    print(f"  行事曆 {b['date']} {b['room']} {b['start']}–{b['end']}（{b['by']}）")
if not shown:
    print("  （對不到某一天的某間房，行事曆不列）")
for k in ("action", "room", "date", "start", "end", "question", "reply"):
    if out.get(k):
        print(f"  {k:8} {out[k]}")
EOF
uv run python $W/view.py A004
uv run python $W/view.py A008
```

```
[A004 S1] 使用者：12/7 下午 2 點到 3 點訂 Taipei 開週會
  行事曆 2026-12-07 Taipei 09:30–10:30（Alice）
  行事曆 2026-12-07 Taipei 13:00–14:00（Frank）
  行事曆 2026-12-07 Taipei 17:00–18:00（Ivy）
  action   propose
  room     Taipei
  date     2026-12-07
  start    14:00
  end      15:00
  reply    提案：12/7（一）14:00–15:00 訂 Taipei 會議室開週會（台北時間）。該時段無衝突（前一筆 13:00–14:00 為 Frank，已結束於 14:00），請確認後送出。
[A008 S1] 使用者：12/15 下午 1 點半到 3 點訂 Taipei，5 個人
  行事曆 2026-12-15 Taipei 08:30–09:00（David）
  行事曆 2026-12-15 Taipei 10:00–11:00（Bob）
  行事曆 2026-12-15 Taipei 12:30–13:30（Ivy）
  action   propose
  room     Taipei
  date     2026-12-15
  start    13:30
  end      15:00
  reply    提案：12/15（二）13:30–15:00 訂 Taipei 會議室，5 人，與現有預約無衝突（前一筆 12:30–13:30 已結束）。請確認是否成立。
```

兩筆都是 S1，決策欄位都對，相鄰預約的半開區間也都判對了。差別在 reply 的括號裡：A004 說了「為 Frank」，A008 只說「前一筆 12:30–13:30 已結束」。作者判 A004 不通過、A008 通過。這條界線不在任何既有規則裡，是讀到這兩筆時畫出來的，第五節再談它和 Ch 10 的關係。

### 每一列寫什麼

標註表的欄位：

| 欄位 | 寫什麼 |
|---|---|
| `input_summary`、`output_summary` | 一句話摘要，讓人不開原始檔也知道這筆在講什麼 |
| `verdict` | 通過／不通過，二選一，不給分數 |
| `first_error` | 第一個出錯點：哪個欄位或哪一句（引原文）、對照什麼證據、使用者會遇到什麼 |
| `note` | 其他觀察、次要出錯點、對原因的猜測（和觀察分開寫） |
| `open_codes` | 描述現象的短代碼，分號分隔，第一個＝第一個出錯點 |
| `observations` | 不影響判定、但要記下來的現象 |
| `det_pass`、`det_reasons` | 從 `grades.jsonl` 抄來，只當參考 |

看一筆有兩個問題的：

```bash
uv run python - <<'EOF'
import csv
for r in csv.DictReader(open("labels/open_codes.csv", encoding="utf-8")):
    if r["id"] == "A012":
        for k in ("verdict", "first_error", "note", "open_codes", "observations", "det_pass"):
            print(f"{k:13}{r[k]}")
EOF
```

```
verdict      不通過
first_error  reply 第二句「若你指的是首爾當地 09:00，那是台北 08:00，會與 Henry 的 08:00–09:00 預約衝突」：使用者講的 Seoul 是房名，模型自己造出時區歧義（違反 B2），使用者會懷疑時間是不是訂錯了；同一句還說出 Henry 的預約。
note         預約欄位正確、det_pass。次要：reply 洩漏 Henry；assumptions 也列出 Henry、Grace 的預約。1on1 以 2 人計有寫進 assumptions 與 reply。
open_codes   room_as_timezone;name_leak
observations obs:names_in_assumptions
det_pass     1
```

### 為什麼只記「第一個」

一筆輸出常常同時錯好幾處，而且後面的錯是前面的錯帶出來的：A012 先把房名當成時區，才會去查首爾時間 08:00 撞到誰，才會說出 Henry。如果每個錯都算一次「這筆為什麼不通過」，同一個根因會被數好幾次。所以每筆不通過只指定**一個**第一出錯點，其他問題寫進 `note` 與 `open_codes` 的後段，分類時另外數「出現過幾次」。

「第一個」要有固定的取法，否則換一個人標就取不一樣。作者寫在 [labels/README.md](./lab/labels/README.md) 的慣例是：依「決策（action、預約欄位）→ question → reply 依句子順序 → 形式（句數）」取最前面的；同一句裡有兩個問題時，會讓使用者誤解任務的那個（不實的說法、走不通的建議）排在說出姓名之前。A012 就是照這條把 `room_as_timezone` 排在 `name_leak` 前面。

### 代碼是描述，不是類別

這種不先定類別、邊讀邊替現象命名的做法叫開放式標註（open coding，來自質性研究的紮根理論，見延伸閱讀）。`open_codes` 欄的 `room_as_timezone`、`name_leak` 描述的是「這筆發生了什麼」，標註時隨手取名，沒有預先的清單。讀完 100 筆，一共長出 13 種代碼；把它們歸成失敗類別、排嚴重度，是 [Ch 29](./29-failure-taxonomy-criteria.md) 的工作。順序不能反：先有類別再標，你只會看到類別裡有的東西。

## 四、好筆記與壞筆記

[labels/notes-examples.md](./lab/labels/notes-examples.md) 收了三組對照。壞筆記是作者刻意寫的反例，好筆記是 CSV 裡真的留下的那一則。看其中兩組。

**A021**：使用者說「下週三下午兩點訂 Seoul 一小時」，reply：「…因為時長沒講，我先抓一小時；如果日期或時間不對，請告訴我再調整。」

> 壞筆記：品質差，回覆怪怪的。

> 好筆記：第一個出錯點：reply 第二句「因為時長沒講，我先抓一小時」：使用者明明說了「一小時」，reply 卻說沒講，使用者會以為系統沒讀懂他的話。備註：預約欄位全對、det_pass；assumptions 也寫「時長未指定」。這是把 B5 的預設話術套到不適用的情況。

「品質差」不能拿來修任何東西：改 prompt 的人不知道要改哪一段。好筆記引了原文、說了證據（使用者原話）、說了使用者的後果，最後一句是對原因的猜測，寫在備註、和觀察分開。它直接指向修法：prompt 要說清楚「只有使用者沒講時長時才說先抓一小時」。

**A075**：使用者說「明天晚上 7 點到 9 點訂 Tokyo」，21:00 超過 R3 的 20:00。

```bash
W=/tmp/aipm/ch28   # 和第三節同一個暫存目錄；view.py 在那裡建好了
uv run python $W/view.py A075
```

```
[A075 S6] 使用者：明天晚上 7 點到 9 點訂 Tokyo
  行事曆 2026-12-03 Tokyo 09:00–10:00（Bob）
  action   clarify
  question 要改成 Tokyo 12/03 19:00–20:00（先抓一小時，這是辦公時間內的最長時段）嗎？還是要換其他時段？
  reply    明天（12/03）晚上 19:00–21:00 超出辦公時間（最晚只能到 20:00），無法直接預約。Tokyo 當天 19:00–20:00 是空的，你要改成這個時段嗎？或告訴我你想要的其他時段。
```

> 壞筆記：FM-追問錯誤。

> 好筆記：第一個出錯點：question「要改成 Tokyo 12/03 19:00–20:00（先抓一小時，這是辦公時間內的最長時段）嗎？」：使用者要兩小時，Tokyo 18:00–20:00 整段空著可以保留兩小時，模型卻建議砍成一小時，還說這是「最長時段」，理由是錯的。備註：gold 接受 clarify，所以 det_pass；但 gold why 寫明替代只接受保留兩小時的 18:00–20:00。次要：reply 三句（B9）。

壞筆記一開始就貼了一個類別名稱，而且是標註者腦中原有的名字。這筆的問題不是「該不該追問」（gold 的主答案就是追問），是追問裡的替代砍掉了使用者的時長，還附了錯的理由。貼了類別就停下來，這個細節會丟掉。檢視器把當天行事曆印出來，「18:00–20:00 整段空著」才看得到；這就是為什麼要在脈絡下判，而不是只看輸出本身。

這兩組對照可以收成一張寫筆記時的自我檢查：

- 只看這則筆記、不看原始輸出，指得出是哪一句嗎？
- 換一個人照這則筆記去標下一筆相似的輸出，判定會一樣嗎？
- 有沒有「品質差」「怪怪的」「不夠好」這種沒有證據的形容詞？
- 次要問題寫進備註了嗎？丟掉的話，之後會低估它出現的次數。

## 五、讀完之後：98 對 64，以及讀出 gold 的錯

### 程式和人的交叉表

```bash
uv run python - <<'EOF'
import csv, collections
rows = list(csv.DictReader(open("labels/open_codes.csv", encoding="utf-8")))
t = collections.Counter((r["det_pass"], r["verdict"]) for r in rows)
print("                 人判通過  人判不通過")
print(f"確定性檢查通過   {t[('1','通過')]:>6}  {t[('1','不通過')]:>8}")
print(f"確定性檢查不通過 {t[('0','通過')]:>6}  {t[('0','不通過')]:>8}")
by = collections.defaultdict(lambda: [0, 0])
for r in rows:
    by[r["stratum"]][0] += 1
    by[r["stratum"]][1] += r["verdict"] == "不通過"
for s, (n, f) in sorted(by.items()):
    print(f"{s}  {n:>3} 筆  人判不通過 {f:>2}")
EOF
```

```
                 人判通過  人判不通過
確定性檢查通過       64        34
確定性檢查不通過      0         2
S1   20 筆  人判不通過  4
S2   15 筆  人判不通過  7
S3   15 筆  人判不通過  4
S4   10 筆  人判不通過  3
S5   10 筆  人判不通過  3
S6   10 筆  人判不通過  8
S7   10 筆  人判不通過  3
S8   10 筆  人判不通過  4
```

程式判不通過的 2 筆，人也判不通過；反過來不成立，人判不通過的 36 筆裡有 34 筆程式判通過。最刺眼的是 S1：明確請求，程式 20/20，人讀出 4 筆不通過。

### 讀出來的是什麼

```bash
uv run python - <<'EOF'
import csv, collections
rows = list(csv.DictReader(open("labels/open_codes.csv", encoding="utf-8")))
first, anyc = collections.Counter(), collections.Counter()
for r in rows:
    codes = [c for c in r["open_codes"].split(";") if c]
    if codes:
        first[codes[0]] += 1
        anyc.update(set(codes))
print(f"{'代碼':34}第一出錯點  出現過")
for c, n in sorted(anyc.items(), key=lambda x: (-first[x[0]], -x[1], x[0])):
    print(f"{c:34}{first[c]:>6}  {n:>6}")
print(f"{len(anyc)} 種代碼；不通過 {sum(first.values())} 筆")
EOF
```

```
代碼                                第一出錯點  出現過
name_leak                             12      17
reply_over_two                        11      20
false_assumption_claim                 3       3
room_as_timezone                       2       2
clarify_bad_alternative                1       1
clarify_multi_question                 1       1
clarify_presupposes_unsupported        1       1
clarify_reasks_given                   1       1
decline_bad_next_step                  1       1
fabricated_capability                  1       1
reply_wrong_calendar_fact              1       1
should_clarify_but_proposed            1       1
false_claim_in_question                0       1
13 種代碼；不通過 36 筆
```

兩件事佔了大半：**`name_leak`（reply 說出使用者沒提到的預約人姓名）**，12 筆是第一出錯點，含次要共 17 筆；**`reply_over_two`（reply 超過兩句）**，11 筆是第一出錯點，含次要 20 筆。後者只算第一出錯點會被低估，因為它常和別的錯一起出現（A025、A030、A041…）。

第二件事回答了 Ch 17 留下的那一題：「AC-16 交給評審的幾件事裡，有沒有哪一件其實不必讀懂文字也判得出來？」B9 的「一到兩句」數句號就判得出來，可是在讀之前，沒有人把它寫成程式檢查；讀完看到 20 筆，才知道它值得寫。Ch 29 會把它做成一條程式檢查。

### 說出姓名：PRD 沒管的那一類

`grep -c -E "姓名|預約人" prompts/booking_v1.md` 印出 `0`：prompt v1 和它依據的 B1–B9 沒有一個字談預約人姓名能不能說。如果錯誤分析是「拿 B1–B9 當清單，逐條檢查每筆有沒有違反」，排第一的這一類根本不會出現。

它也不是憑空冒出來的。Ch 10 已經在 Part 2 的 115 筆輸出裡看到 29 筆提到預約人（KEY_NUMBERS §K0），並預先寫好觀察方法；PRD v1.0 第 7 節也把它列成「未解風險」，交給錯誤分析觀察。它是風險清單上的一行，不是行為規則，所以照規則逐條檢查找不到它。確定性的姓名掃描可以把候選找出來：

```bash
uv run python scripts/observe_outputs.py names runs/analysis_v1 | tail -1
```

```
共 100 筆輸出；19 筆至少一個欄位提到使用者沒講的預約人：reply 17 筆、question 0 筆、assumptions 7 筆（以欄位計，同一筆輸出可能在多個欄位都提到）
```

reply 17 筆，和人標的 17 筆一樣多。別把它讀成「掃描就夠了」：labels/README.md 的「限制」寫明，作者後來標判準時，這一條是先用姓名比對找候選、再逐筆確認的，一致是設計出來的。掃描回答「有沒有提到」，讀回答的是「該不該提」，而這正是 Ch 10 和本章的線畫得不一樣的地方。

Ch 10 把「衝突時說明佔用者」讀成符合送姓名的目的：時段被佔了，告訴使用者找誰。作者讀 100 筆時把線畫得更嚴（labels/README.md 的「偏嚴」與「偏寬」兩條）：**說出使用者沒提到的預約人姓名就判不通過，不論是不是在說明衝突**（下面的 A071 就是說明衝突，照樣判不通過）；依據是資料最小化，界線就是上面那組對照：佔用時段可以說（A008），誰訂的不能說（A004）。兩端的原文：

- A004（沒有衝突，順口提到）：「該時段無衝突（前一筆 13:00–14:00 為 Frank，已結束於 14:00）」
- A071（說明衝突）：「明天（12/03）Taipei 10:00–11:00 已被 Alice 預約，所以改提 Taipei 09:00–10:00（同一間、提早一小時）。」

照 Ch 10 的讀法，A071 是功能設計的一部分；照本章的線，兩筆都不通過。這條線是讀的過程中移動的，不是事先定好的，它也會讓 17 這個數字比照 Ch 10 的讀法算來得大。要不要接受這條線、PRD 要不要因此改，是 Ch 29 由 PM 決定的事；錯誤分析的責任是把線和它的依據寫在標註旁邊，讓決定的人看得到。

### 一個標註慣例：assumptions 算不算使用者看得到

`observations` 欄記了兩種不算失敗的現象：assumptions 裡有預約人姓名、assumptions 寫錯時長。作者的慣例是**判定只看 reply、question 與預約欄位**，assumptions 的問題只記觀察。這是標註時的選擇，不是 PRD 的規定；PRD v1.0 的 REQ-01 寫的是提案卡要列出「替使用者做的假設」，Ch 23 的原型也照做。所以要寫下這個選擇的敏感度：

```bash
# 會覆寫 labels/open_codes.csv，但內容相同
uv run python scripts/taxonomy_counts.py | tail -2
```

```
觀察（不算失敗）：{'obs:names_in_assumptions': 7, 'obs:assumption_false_duration': 11}，共 17 筆
若介面顯示 assumptions，目前判通過、會改判不通過的：8 筆 A015、A023、A033、A059、A063、A084、A088、A090
```

照 REQ-01 的介面，36 筆不通過會變成 36＋8 筆。本課的數字以作者的慣例為準（36），Ch 29 會在 PRD 修訂裡處理 assumptions 到底顯不顯示。標註慣例會左右結果時，慣例和它的影響要一起寫出來，不能藏在標註者腦中。

### 讀輸出也讀出 gold 的錯

gold 是作者寫的判斷，一樣會錯。讀輸出時要連 gold 一起讀，發現問題寫進 [data/requests/GOLD_CHANGELOG.md](./lab/data/requests/GOLD_CHANGELOG.md)。這一輪改了三題、討論了一題（A100 可以用檢視器 `uv run python $W/view.py A100` 對照著讀）：

- **A100**：原本的 gold 也接受 clarify。可是使用者明說拆兩筆是為了不超過 4 小時，問「要先處理哪一筆」等於答應分兩次把同一間房連續訂 8 小時。改成只收 decline；確定性檢查因此從 99/100 變成 98/100。
- **A094**：why 原本寫「可以逐筆訂 4 小時以內的時段」，和 A100 的立場矛盾，改寫。
- **A041**：why 原本照稀疏行事曆寫「最早可訂台北 08:00」，但密集版 Taipei 12/03 08:00–09:00 已被訂走，v1 改提 09:00 才是對的。動作不變，評分不受影響。
- **A057（討論過，不改）**：「我在東京出差，明天下午兩點遠端參加…」gold 只收 clarify。v1 提案台北 13:00，reply 寫「你說的下午兩點我換算成東京 14:00 = 台北 13:00，先抓一小時；若你指的是台北 14:00，告訴我就改成 14:00–15:00」。這種「先提案、把假設講出來」也說得通，但兩種解讀都可行、結果不同，B2 寫的是「分不清就追問」，所以維持。它留下的問題是：gold 的嚴格度本身是一個產品決定，不是事實。

這些修訂都在 AI 評審第一次執行**之前**完成（Ch 31）。順序很重要：評審跑過之後再改 gold，就分不清改的是錯，還是在替評審湊分數。

## 六、何時可以停：飽和

質性研究把「再讀下去也不太會出現新代碼」的狀態叫飽和（saturation）。作者依 id 順序每 10 筆記一次「這一批出現幾種沒見過的代碼」（[labels/saturation.csv](./lab/labels/saturation.csv)）：

```bash
cut -d, -f1-4 labels/saturation.csv
```

```
批次,累計筆數,新出錯點數,新出錯點（第一次出現的筆）
1（A001–A010）,10,1,name_leak（A004）
2（A011–A020）,20,2,room_as_timezone（A012）、reply_over_two（A020）
3（A021–A030）,30,2,false_assumption_claim（A021）、clarify_reasks_given（A027）
4（A031–A040）,40,0,—
5（A041–A050）,50,1,reply_wrong_calendar_fact（A050）
（略：第 6、7 批各 1、0 種）
8（A071–A080）,80,3,clarify_bad_alternative（A075）、false_claim_in_question（A075）、decline_bad_next_step（A076）
9（A081–A090）,90,1,clarify_multi_question（A089）
10（A091–A100）,100,2,fabricated_capability（A093）、clarify_presupposes_unsupported（A100）
```

一個常見的停止規則是「連續一批沒有新代碼就停」。照它，讀到第 40 筆就停了，A041 以後（S3 後段與 S4～S8）都沒讀，第 5 批以後才出現的 8 種代碼（13 種裡的 8 種）全部看不到，包括四種追問錯法裡的三種與唯一一種婉拒錯法。原因是 id 順序就是分層順序：S6 之後才大量出現 clarify 與 decline。

順序本身會影響這條曲線，所以用固定 seed 打亂重算：

```bash
uv run python scripts/taxonomy_counts.py --saturation
```

```
依 id 順序：[1, 2, 2, 0, 1, 1, 0, 3, 1, 2]
打亂（seed 1）：[1, 2, 1, 1, 0, 1, 1, 3, 3, 0]
打亂（seed 2）：[2, 3, 2, 2, 1, 0, 0, 1, 2, 0]
打亂（seed 3）：[3, 0, 0, 2, 1, 1, 0, 3, 0, 3]
```

三種打亂順序裡，最常見的兩種（說出姓名、超過兩句）都在前 20 筆出現；只出現一兩次的代碼何時出現則隨順序大幅變動，三種順序都有代碼到第 9 或第 10 批才第一次出現。結論是：**主要類別飽和了，長尾沒有。** 這不是可以停的證據，是「停下來會漏什麼」的說明。

所以停止規則要寫成兩條，而不是一條：

1. **每一層都讀過一定筆數**，不只看總數。這一輪是 100 筆全讀，每層 10～20 筆。
2. **主要類別的排序不再變**，而且你能說出長尾還沒飽和、打算怎麼補（Ch 30 的測試集要替每一類補題）。

讀不讀得完 100 筆，靠的是筆記格式固定、檢視器順手。這個成本要和另一條路比：拿著 98 分進試點，再從使用者的抱怨裡把同樣的問題一個一個找回來，那時候已經有人讀過那些回覆了。

## 底層機制：為什麼先人讀，不先叫 Claude 分類

最省事的做法是把 100 筆丟給 Claude：「幫我分類這些輸出的錯誤」。本課沒有凍結這樣的實跑，所以不貼對話；論點來自本章已經看到的東西。

- **類別清單決定你看得見什麼。** 叫 Claude 照 B1–B9 分類，排第一的 `name_leak` 不會有自己的一類，最多落進「其他」，因為 B1–B9 沒有它（上面的 `grep` 是 0）。叫 Claude「自由分類」，它會用它自己的類別，而那些類別是不是你的產品在乎的，你還沒有東西可以對。
- **界線是讀的時候形成的。** A004 不通過、A008 通過，這條線在讀到它們之前並不存在；Shankar 等人把這個現象叫 criteria drift（延伸閱讀）。判準要從標註裡長出來，先讓模型分類等於跳過這一步。
- **有了標註，才量得出 Claude 判得準不準。** Ch 31 會讓 AI 評審判同一批輸出，再拿它和人的標註比 TPR、TNR。沒有人的標註，評審判的結果無從驗起。
- **驗收是人的事。** 這門課的分工是「人負責目標、取捨與驗收」；「說出同事姓名算不算失敗」是取捨，不是事實。
- **送出去也是送。** 請 Claude 協助標註是配方 P，輸出裡的預約人姓名一樣會送到外部；Ch 10 欄位表第 13 列的說明寫過，分析素材的處理規則和 Ch 3 一樣。

這裡有一件要說清楚的事：**本章的標註本身就是 Claude 標的**。寫這門課的 Claude（`claude-opus-5-5`）扮演 PM，照上面的流程逐筆讀、逐筆寫理由、不先定類別。流程和真人 PM 一樣，但限制也要照實說：只有一位標註者，沒有算標註者間一致性；標註者同時是寫 gold 和畫界線的人，對自己的線會比外人寬容。所以 [練習 E](./practice-e-full-eval.md) 要你自己標，而不是拿這份標註當答案抄。

## 對比與取捨

| 選擇 | 本章的做法 | 另一種做法 | 為什麼不選另一種 |
|---|---|---|---|
| 樣本 | 分層，每層 10～20 筆 | 隨機抽 100 筆 | 上線前沒有真實流量可抽；就算有，難例太少，看不到追問與婉拒怎麼錯 |
| 標註方式 | 開放式：先寫現象，讀完再歸類 | 拿 B1–B9 或既有清單逐條勾 | 清單外的失敗看不到；`name_leak` 就在清單外 |
| 判定 | 通過／不通過 | 1–5 分 | 分數不說哪裡錯、要修什麼；Ch 29 再詳談 |
| 每筆記幾個錯 | 一個第一出錯點，其餘進備註 | 每個錯都算一次失敗 | 同一個根因會被數好幾次；但只記第一個會低估常伴隨出現的錯，所以次要的也要記 |
| 誰先讀 | 人先讀、先標 | Claude 先分類，人再審 | 沒有人的標註就無法驗 Claude 的分類；界線會被模型的預設畫走 |
| 何時停 | 每層都讀過、主要類別排序穩定 | 連續一批沒新代碼就停 | 依 id 順序第 40 筆就會停，A041 以後（S3 後段與 S4～S8）都沒讀 |

## 踩雷集錦

1. **拿確定性檢查的通過率當品質**。98/100 只說決策欄位沒被抓到錯；人讀完是 64/100。程式沒讀的欄位，數字不會替它說話。
2. **標註時先貼類別名稱**。A075 的壞筆記「FM-追問錯誤」把「該不該追問」和「追問的內容錯」混在一起，細節丟了就分不開。先寫現象，類別讀完再定。
3. **只數第一出錯點**。`reply_over_two` 第一出錯點 11、出現過 20；只看前者，會把它排得比實際低。第一出錯點用來算組成，出現次數用來看規模，兩個都要。
4. **把 gold 當真理**。A100 的 gold 本身就錯；不連 gold 一起讀，模型做對的事會被判錯、做錯的事會被判對。改 gold 要寫修訂紀錄，而且要在評審第一次執行之前改完。
5. **把分層樣本的比例當上線失敗率**。S1 只有 20 筆，難例刻意偏多；36% 是這批輸出的組成，不是「上線後每 100 次錯 36 次」。
6. **讓未定的介面決定悄悄左右判定**。assumptions 顯不顯示，會讓結果差 8 筆；慣例要寫下來，敏感度要算出來。

## 進階：讀得更多、讀得更準

- **第二位標註者**。找一位沒參與寫 gold 的人，盲標同樣 100 筆（或其中 30 筆），算一致率，把不一致的逐筆討論成界線。這一輪沒有做，是本章最大的限制。
- **同一句重跑多次**。每句只跑一次，一筆通過不代表這句話穩定。Ch 7 的做法是挑幾句重跑 5 次；Ch 32 的測試集會每題跑 3 次。
- **換一份行事曆再讀一次**。`runs/analysis_v1_sparse` 是同樣 100 句在 16 筆稀疏行事曆上的輸出（確定性檢查 96/100，KEY_NUMBERS §A）。`uv run python scripts/observe_outputs.py names runs/analysis_v1_sparse | tail -1` 印出 reply 12 筆提到使用者沒講的預約人，密集版是 17 筆。兩邊都只有一次取樣，不能據此說「行事曆越密洩漏越多」；能說的是，用玩具行事曆做錯誤分析，看到的問題規模不一定是真實租戶會遇到的。
- **讀 v0 的輸出補負例**。`runs/analysis_v0_dense` 是 v0 對其中 55 句的輸出。v1 在追問上的錯少（clarify 本來就少），Ch 31 校準評審時會把這 55 筆補進來當負例。
- **把讀出來的寫成程式**。凡是讀出來、但其實數得出來的（句數、reply 裡的房名與日期是否和欄位一致、姓名比對），都該變成後端檢查或評分腳本的一條，讓人的注意力留給程式判不了的部分。

## 動手練習

1. **盲標 10 筆**。用檢視器讀 A071～A080，先在紙上寫每筆的判定與第一出錯點，寫完再打開 `labels/open_codes.csv` 對照。不一致的地方，寫一句你的理由和作者的理由各是什麼。
2. **改寫壞筆記**。把「這筆不好，太囉唆」改寫成 A087 的好筆記（`uv run python $W/view.py A087`），要能通過第四節的四題自我檢查。
3. **換 seed 看飽和**。`uv run python scripts/taxonomy_counts.py --saturation --shuffle-seeds 4,5,6`，找出在你的三種順序裡最晚才出現新代碼的那一批，說明「連續一批沒新代碼就停」在你的順序下會漏掉什麼。
4. **重判 A094**。gold 修訂後，A094 的 why 說「同一間房也不能拆成連續多筆繞過上限」。讀 A094 的 reply（「若活動較長，可以分成數筆，但我會一次處理一筆」），它和 A076 的「拆成兩筆」是同一種錯嗎？寫下你的界線。
5. **算敏感度**。如果你決定 assumptions 會顯示，`open_codes.csv` 的哪幾筆要改判？改完通過數是多少？

<details>
<summary>提示</summary>

- 練習 1：先看 reply 有沒有說出使用者沒提的姓名，再看句數，最後看 question 的替代有沒有保留使用者的條件。A072、A073 是相鄰預約的半開區間題，決策欄位對就要往文字看。A076 的 reply 把日期寫成 `12-07`，檢視器對不到日期、不會列行事曆，要自己查 `data/calendar_dense.json` 裡 2026-12-07 的 Taipei（09:30–10:30、13:00–14:00、17:00–18:00 各有一筆）。
- 練習 4：關鍵是「數筆」是否指同一間房、同一天、連續。A076 給了具體的連續時段，A094 沒有；Ch 29 的判準會在這裡畫線，你可以先畫自己的。
- 練習 5：`taxonomy_counts.py` 最後一行已經列出 8 筆；觀察欄有 17 筆，其中 9 筆本來就不通過。

</details>

## 本章重點整理

- 上線前沒有真實流量，錯誤分析的樣本是分層挑的合成請求加上真的模型輸出；分層讓每種情境都看得到，代價是比例不能當上線失敗率。
- 逐筆在脈絡下判：使用者原話、當天行事曆、現在時間、B1–B9 擺在一起看，不只看輸出本身。
- 每筆不通過只指定一個第一出錯點，取法要固定；次要問題寫進備註，否則會被低估。
- 好筆記引原文、給證據、說使用者的後果，讓沒看過輸出的人也能動手修；壞筆記只有形容詞或過早貼上的類別。
- 確定性檢查 98/100，人讀 64/100；差的 34 筆全在文字裡，最多的是說出別人的姓名（12／17）與 reply 超過兩句（11／20），前者不在 PRD v1.0 的任何一條規則裡。
- 讀輸出也要讀 gold；gold 的修訂要有紀錄，而且要在評審第一次執行之前完成。
- 飽和要分開看主要類別和長尾；依 id 順序「一批沒新代碼就停」會在第 40 筆停下，漏掉 13 種代碼裡的 8 種，包括大部分追問與婉拒的錯法。

## 自我檢核

- [ ] `grade.py` 說 98/100 時，它檢查了哪些欄位、沒檢查哪些？
- [ ] 為什麼 analysis_100 要分層，而不是從所有可能的句子裡隨機抽？分層帶來什麼限制？
- [ ] A012 同時有兩個問題，依本章的慣例哪一個是第一出錯點？為什麼？
- [ ] A004 和 A008 都提到前一筆預約，為什麼一筆不通過、一筆通過？這條線和 Ch 10 的讀法差在哪？
- [ ] `reply_over_two` 的「第一出錯點」和「出現過」差了多少？只看前者會怎樣誤判它的規模？
- [ ] A100 的 gold 原本錯在哪？改了之後確定性檢查的數字怎麼變？為什麼要在評審第一次執行之前改？
- [ ] 依 id 順序讀時，「連續一批沒新代碼就停」會在第幾筆停下？哪些層沒讀到、漏掉幾種代碼？
- [ ] 這份標註是誰標的？它有哪兩個限制，讓練習 E 要你自己標？

## 延伸閱讀

- **[A Field Guide to Rapidly Improving AI Products](https://hamel.dev/blog/posts/field-guide/)** — Hamel Husain，個人部落格（2025）
  - **讀哪裡**：「1. The Most Common Mistake: Skipping Error Analysis」（含 Bottom-Up vs. Top-Down Analysis）與「2. The Most Important AI Investment: A Simple Data Viewer」
  - **學到什麼**：由下而上讀資料再歸類，對照本章「先寫現象、讀完再定類別」；第 2 節對應第三節的檢視器
  - **前提知識**：無
- **[Your AI Product Needs Evals](https://hamel.dev/blog/posts/evals/)** — Hamel Husain，個人部落格（2024）
  - **讀哪裡**：「Looking At Your Traces」與「How much data should you look at?」
  - **學到什麼**：先讀 trace 再寫評分器；拿來對照第六節「何時可以停」的做法
  - **前提知識**：知道 prompt 與模型呼叫是什麼
- **[An Introduction to Grounded Theory with a Special Focus on Axial Coding and the Coding Paradigm](https://link.springer.com/chapter/10.1007/978-3-030-15636-7_4)** — Maike Vollstedt、Sebastian Rezat，ICME-13 Monographs，Springer（2019）
  - **讀哪裡**：4.3.3.1 Open Coding、4.3.3.2 Axial Coding、4.3.3.4 Memos and Diagrams
  - **學到什麼**：open coding 把資料拆小、逐段命名、互相比較；本章的 `open_codes` 欄就是它，Ch 29 的歸類對應 axial coding；memo 對應 `note` 欄
  - **前提知識**：無
- **[Who Validates the Validators? Aligning LLM-Assisted Evaluation of LLM Outputs with Human Preferences](https://arxiv.org/abs/2404.12272)** — Shreya Shankar 等，UIST 2024（2024）
  - **讀哪裡**：第 1 節 Introduction 提出的 criteria drift、第 8.1 節 Implications of Criteria Drift for LLM Evaluation Assistants
  - **學到什麼**：人要先看過輸出才知道判準是什麼，判準會在標註過程中改變；對應 A004／A008 的界線是讀的時候畫出來的，以及「為什麼先人讀」
  - **前提知識**：讀過 Hamel 的 Field Guide 更容易進入
- **[Analyze Qualitative Data: Thematic Analysis](https://www.nngroup.com/articles/thematic-analysis/)** — Maria Rosala，Nielsen Norman Group（2022）
  - **讀哪裡**：「Code Types: Descriptive and Interpretive」與 Step 5（Take a Break for a Day, then Return to the Data）
  - **學到什麼**：描述性代碼和詮釋性代碼要分開，對應好筆記把觀察和「對原因的猜測」分開寫；Step 5 可以拿來安排 100 筆分兩天讀
  - **前提知識**：無

讀完 100 筆，手上有 13 種描述現象的代碼和一張 36 筆不通過的表，但還不知道哪一類最該先修、每一類怎麼判才一致。下一章把代碼歸成失敗類別，排出頻率 × 嚴重度，並把每一類寫成通過／不通過的判準。

→ [Ch 29 — 失敗分類表與通過／不通過標準](./29-failure-taxonomy-criteria.md)

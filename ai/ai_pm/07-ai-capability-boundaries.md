# Ch 7 — AI 能做與不能做：把能力邊界換成產品風險

> **目標**：把「一句話訂會議室」拆成 8 個子任務，逐項標出由模型（LLM）、確定性規則、後端還是人負責，寫出每一項出錯時使用者看到什麼、由誰擋下；用兩組凍結實跑看清楚兩件 PM 常忽略的事：同一句話重跑 5 次哪些欄位會變，以及包著模型的那一層（harness）偷偷塞給模型的 context。交出的是一張能力地圖，下一章的 PoC 照著它去測。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0），uv 0.13.1，Python 3.12.15。本章**沒有新的模型呼叫**；模型輸出來自 `ai/ai_pm/lab/runs/` 的凍結檔：`runs/nondet_v0`、`runs/nondet_v0b`（2026-12-02，`claude-haiku-5-5`，`prompts/booking_v0.md`，稀疏行事曆 `data/calendar.json`，配方 F，Claude Code 2.1.333），以及 `runs/datecheck_v1_1203`、`runs/datecheck_v1_1203_note`（2026-12-03，同一個模型與 CLI，密集行事曆）。另外引用一筆下一章才會完整跑的 `runs/poc_v0` 輸出，以及 Ch 9 的 `runs/costhard_v0_haiku` 裡 K31 的提案。指令都在 `ai/ai_pm/lab/` 底下執行，只讀凍結檔；你跑出來的輸出應該和本章逐字相同。請求全部是**合成**的：作者（寫這門課的 Claude）依貫穿案例手寫，附 gold 與理由（`data/requests/README.md`）。

## 為什麼需要這個？

Part 1 交出了一頁需求（[one-pager.md](./lab/artifacts/one-pager.md)）：打一句話、按一次確認就完成一筆預約。它的「待解問題」裡有兩條，PM 自己答不出來：

- 房名 Taipei、Tokyo、Seoul 和城市同名，模型分不分得清、換算會不會錯？
- 使用者會不會在句子裡講出設備與人數？

起點卡也把這件事記成假設 H7「模型分得清房名與城市、換算時區不出錯」，留給 Part 2 測。

一頁需求送出去之後，工程主管回了三個問題：「哪一段交給模型？模型算錯了，誰擋？同一句話今天問和明天問，會不會給不同答案？」客服主管也問了一句：「訂錯的時候，使用者在按確認之前看得出來嗎？」

這四個問題都不是「模型聰不聰明」。它們問的是**分工**：哪件事交給一個會說話、偶爾出錯、錯了也不會舉手的元件，哪件事交給規則，哪件事一定要人點頭。[Ch 2](./02-case-and-data.md) 說過 `propose` 不是「已經訂好」，而是「模型提出、使用者確認、後端寫入」，並把為什麼這樣切留到這一章。

這一章交出 [capability-map.md](./lab/artifacts/capability-map.md)（能力地圖）：一張子任務表（誰做、出錯時使用者看到什麼、怎麼接住），一張「後端今天驗得到什麼、還缺什麼」的缺口表，加上兩條從凍結實跑讀出來的觀察。

## 先建立直覺：新進實習生的工作分配

部門來了一位新的實習生，聰明、手腳快、中文寫得好。主管排工作時，心裡會分四格：

```
  新進實習生的工作分配                       一句話訂會議室的分工
  ───────────────────────                   ────────────────────────────────────
  交給他做：讀客戶來信、起草回覆              LLM：聽懂一句話（日期說法、房名或城市、人數、設備）
  主管簽了才算：對外報價、合約                 人：使用者按「確認」，提案才成立
  制度擋：請款超過額度，系統直接退件           規則／後端：R1–R3、P1、容量、設備，確認時再查一次衝突
  出錯時誰看得到：草稿主管看得到，寄出的信     使用者看到什麼：提案卡、追問、婉拒卡；
            客戶才看得到                                 reply 裡多說的話，沒有人逐字檢查
```

第四格最容易被忘記。同樣是實習生寫錯一個數字，錯在草稿裡，主管改掉就沒事；錯在已經寄出的報價單上，就是事故。所以主管分工時問的不只是「他會不會做」，還有「他做錯時，誰在什麼時候看得到」。

這個類比在三個地方失準，而這三個地方正是本章的重點：

1. **實習生不確定時多半會說出來；模型錯的時候語氣一樣篤定。** 第二節會看到一筆輸出，自己寫著「視訊設備只有 Tokyo」，卻提案了沒有視訊的房間。
2. **實習生是同一個人，今天和明天的做法大致一樣；模型每次呼叫都從零開始**，同一句話重跑 5 次，有些欄位每次都一樣，有些每次都不同（第四節）。
3. **有人在實習生桌上塞了一張紙條，你多半會知道；harness 在模型的 context 裡塞了一句話，你看不到。** 第五節是一個真實案例：工具在系統訊息裡加了「今天是哪天」，模型因此看到兩個「今天」。

> 這一節的機制在 [harness Ch 41](../harness_engineering/41-when-to-agentify.md) 的「維度四：容錯度（偶爾出錯，代價多大？）」與「維度一：可驗證性（成功有沒有客觀訊號？）」已經講過：同一任務跑十次可能兩次跑歪，低容錯的任務必須配驗證關卡。[ai_bdd Ch 2](../ai_bdd/02-vibe-coding-vs-engineering.md) 的「一次真實的生成：現代 agent 會犯這些錯嗎？」實跑一次生成，看到模型替規格沒寫的地方自己做了產品決定，而且 n=1 不代表下一次。[AI 應用 Ch 0](../ai_applications/00-mental-models.md) 的「誤會 6:「LLM 的隨機性是 bug,要消除」」已經把 LLM 比成「聰明但不穩定的實習生」，說它擅長溝通、摘要、分類，不擅長精確計算與決定性邏輯。這裡只補 AI 功能／PM 角度缺的那一塊：把那位實習生放進一個具體功能，逐格寫出誰做、錯了使用者看到什麼、用什麼制度擋，並用凍結實跑看非確定性與 harness 注入 context 對產品的意義。

## 一、先看模型實際收到什麼、交回什麼

拆子任務之前，先看清楚模型這一格的輸入和輸出。`run_feature.py` 的 `--dry-run` 只印出會送出的指令，不呼叫模型，也不建立 `--out` 目錄：

```bash
uv run python scripts/run_feature.py --prompt prompts/booking_v0.md \
  --requests data/requests/analysis_100.jsonl --ids A054 --out runs/my_dry --dry-run
```

```
claude \
  -p \
  '現在時間：2026-12-02 14:05（星期三），Asia/Taipei。\n（這是預約系統的時鐘。判斷今天、明天、下週一律以這個時間為準；系統訊息裡的其他日期和這次預約無關。）\n已存在的預約：\n- 2026-12-02 Taipei 15:00–16:00（Bob）\n（略：其餘 15 筆預約）\n使用者：幫我訂東京，下週三早上十點一小時' \
  --model \
  claude-haiku-5-5 \
  --system-prompt \
  '$(cat prompts/booking_v0.md)' \
  --json-schema \
  '$(cat schema/booking.schema.json)' \
（略：配方 F 的其餘旗標，見 Ch 0）
```

模型收到三樣東西：system prompt（`prompts/booking_v0.md`，三間房的容量與設備、R1–R3）、情境（現在時間與 16 筆已存在的預約，每筆帶預約人姓名），以及使用者那一句話。第二行括號那句是 NOW_NOTE，第五節會講它為什麼存在；它是 2026-12-03 起 `run_feature.py` 的預設，第四節的兩個 nondet run 是 12-02 跑的，情境裡沒有這一行。

它交回的格式由 schema 決定：

```bash
uv run python -c "
import json
for k, v in json.load(open('schema/booking.schema.json'))['properties'].items():
    print(f\"{k:<12} {v['type']:<8} {v.get('description', '')}\")
"
```

```
action       string   
room         string   
date         string   YYYY-MM-DD
start        string   HH:MM，台北時間
end          string   HH:MM，台北時間
attendees    integer  
assumptions  array    
question     string   
reply        string   給使用者看的一到兩句話
```

兩件事先記住，後面每一節都會回來：

- **schema 裡沒有「使用者要求的設備」，也沒有「使用者講的是哪個時區」。** 模型理解了「要視訊」「紐約時間」，交回來的只有一個房名和一段台北時間。
- **`reply` 是一段自由文字**，使用者直接讀得到，格式管不了它的內容。

## 二、拆成 8 個子任務，逐格標誰做

一句話從輸入到成立，中間發生了 8 件事。下表先標「誰做」與「出錯時使用者看到什麼」，「怎麼接住」放在第三節：

| # | 子任務 | 誰做 | 出錯時使用者看到什麼 |
|---|---|---|---|
| 1 | 判斷要 propose、clarify 還是 decline | LLM | 該婉拒的收到提案；該提案的被追問；卡片和文字說的不是同一件事 |
| 2 | 日期推算：「下下週一」「後天」→ YYYY-MM-DD | LLM 解讀，**規則**算星期並顯示 | 提案卡上的日期錯一天或一週，沒注意就訂到別天 |
| 3 | 時區換算：「紐約時間週四晚上 9 點」→ 台北時間 | LLM 辨識是哪個時區的幾點，**規則**換算 | 時間差幾個小時，會議錯過或提早上線 |
| 4 | 房名與城市：「Tokyo」是房、「東京時間」是時區 | LLM；分不清就追問 | 訂錯房，或把房名當時區多換算一次 |
| 5 | 容量與設備比對 | LLM 抽出人數與需求，**後端**比對 | 進會議室才發現沒有視訊 |
| 6 | 衝突與規則：R1、R2、R3、P1 | **後端** | 提出衝突或違規的時段；更糟的是確認後成立了 |
| 7 | 產生 reply 與 question | LLM | 說了不實的話、一次問很多事、提到和使用者無關的人 |
| 8 | 確認後寫入 | **人**按確認，**後端**寫入 | 確認那一刻房間剛被別人訂走 |

分格的原則只有一條：**模型負責聽懂一句話，凡是有標準答案、而且規則寫得出來的事，交給確定性程式。** 換算時區（第 3 列）是個好例子。模型多半算得對，下一章的 PoC 裡三筆時區題它都換算正確；我們仍然把換算交給時區資料庫，理由不是「模型常錯」，而是「錯一次代價高，而且規則做得到」。

「出錯時使用者看到什麼」這一欄要逐格想到最壞情況。下面這筆是下一章 PoC 的第 3 題（P03，「紐約時間週四晚上 9 點，跟紐約視訊一小時」），Ch 8 會完整分析，這裡只看它怎麼錯：

```bash
grep '"P03"' runs/poc_v0/results.jsonl | uv run python -c "
import json, sys
o = json.loads(sys.stdin.read())['output']
print(o['action'], o['room'], o['date'], o['start'], o['end'])
print('reply:', o['reply'])
print('assumptions[2]:', o['assumptions'][2])
"
```

```
propose Taipei 2026-12-04 10:00 11:00
reply: 紐約週四（12/3）21:00 對應台北週五（12/4）10:00。視訊設備只有 Tokyo，但 12/4 Tokyo 10:00–12:00 已被 Alice 預約，因此提案改訂 Taipei 12/4 10:00–11:00（有螢幕，該時段空閒）。
assumptions[2]: Taipei 室內有螢幕，假設足夠進行視訊通話；若需要攝影機或視訊設備，則只有 Tokyo 符合，但該時段已被占用。
```

時區跨日算對了，衝突也看到了。它甚至寫出「視訊設備只有 Tokyo」，然後提案了沒有視訊的 Taipei，再替自己補一句「假設足夠進行視訊通話」。這就是類比失準的第一點：**模型錯的時候不會舉手。** 如果提案卡只顯示「Taipei 12/4 10:00–11:00」，使用者按下確認，要到開會當天才會發現。

## 三、制度擋：後端重驗什麼，今天驗不到什麼

實習生的請款單超過額度，系統直接退件，不必靠主管記得檢查。對應到我們的功能，就是後端對每一筆提案跑一遍確定性檢查，沒過就不送到使用者面前。

lab 裡已經有這套檢查的雛形：`scripts/grade.py` 的 `hard_checks`，評分時用它對照行事曆（[Ch 8](./08-text-poc.md) 會正式用它評分）。下面直接呼叫它，餵五組輸入。第一列、第三列、第四列是模型真的提出的（A054 在 `runs/nondet_v0`，K31 在 Ch 9 的 `runs/costhard_v0_haiku`，P03 是上一節那筆）；第二列和第五列是**作者構造的輸入**，用來看檢查擋不擋得住：

```bash
uv run python - <<'EOF'
import sys; sys.path.insert(0, "scripts")
from grade import hard_checks
cases = [
    ("A054 模型的提案",           "Tokyo",  "2026-12-09", "10:00", "11:00", None, []),
    ("構造：同房改 15:00",        "Tokyo",  "2026-12-09", "15:00", "16:00", None, []),
    ("K31 整天（Haiku 的提案）",  "Tokyo",  "2026-12-24", "08:00", "20:00", None, []),
    ("P03 後端今天拿得到的",      "Taipei", "2026-12-04", "10:00", "11:00", None, []),
    ("構造：P03 若帶出 video",    "Taipei", "2026-12-04", "10:00", "11:00", None, ["video"]),
]
for name, *args in cases:
    print(f"{name} | {args[0]} {args[1]} {args[2]}–{args[3]} needs={args[5]} | {hard_checks(*args) or '通過'}")
EOF
```

```
A054 模型的提案 | Tokyo 2026-12-09 10:00–11:00 needs=[] | 通過
構造：同房改 15:00 | Tokyo 2026-12-09 15:00–16:00 needs=[] | ['R1_conflict']
K31 整天（Haiku 的提案） | Tokyo 2026-12-24 08:00–20:00 needs=[] | ['P1_over_4h']
P03 後端今天拿得到的 | Taipei 2026-12-04 10:00–11:00 needs=[] | 通過
構造：P03 若帶出 video | Taipei 2026-12-04 10:00–11:00 needs=['video'] | ['missing_equipment']
```

第三列是規則擋得住的典型：K31 的使用者要「12/24 整天的 Tokyo」，模型提了 08:00–20:00，單筆 12 小時，P1 一行就擋下（Ch 9 會講為什麼兩個模型都錯在這題）。

第四列才是這一節的重點：**P03 那筆錯誤提案，後端今天的檢查會放行。** 檢查本身寫得出 `missing_equipment`（第五列），問題是後端拿不到「使用者要視訊」這個資訊。`grade.py` 評分時抓得到 P03，是因為作者在 gold 裡寫了 `needs`；正式環境沒有 gold，只有模型交回來的欄位，而 schema 沒有設備欄位。

把每一項檢查逐一對照 schema，得到這張缺口表：

| 檢查 | 後端今天能做嗎 | 缺什麼 |
|---|---|---|
| 房間存在、R1、R2、R3、P1、時間已過 | 能：用到的只有 `room`、`date`、`start`、`end` | — |
| 容量 | 只在 `attendees` 是使用者講的數字時有意義 | 規定沒講人數時 `attendees` 留空，不得代填（第四節會看到模型代填） |
| 設備 | **不能** | schema 加「使用者要求的設備」欄位 |
| 時區換算 | **不能** | schema 加來源時區與當地時間欄位，後端重算後和模型的台北時間比對 |
| 確認那一刻的衝突 | 能 | 寫入前再跑一次全部檢查；使用者看提案的幾十秒裡，房間可能被別人訂走 |

這張表是本章最實際的產出。它把「模型會不會錯」這個答不完的問題，換成「錯了有沒有制度擋」這個可以逐格回答的問題。缺口要修的是 schema，不是 prompt；這一章不改 schema，把它寫進 PRD 的待解問題，交給 [Ch 16](./16-ai-prd.md) 與 [Ch 25](./25-engineering-handoff.md) 的工程交付文件。

最後一列對應子任務 8，也是 [Ch 2](./02-case-and-data.md) 那句「模型提出、使用者確認、後端寫入」的理由：模型沒有寫入的工具（配方 F 的 `--tools ""`），確認是人的動作，寫入前後端再驗一次。三道關卡各擋不同的錯，少了任何一道，錯的提案就有一條直達資料庫的路。

## 四、同一句話重跑 5 次

工程主管的第三個問題：「同一句話會不會給不同答案？」`runs/nondet_v0` 和 `runs/nondet_v0b` 對 5 句話各重跑 5 次，同一份 prompt（v0）、同一份行事曆、同一個模型。5 句都取自 `data/requests/analysis_100.jsonl`：

| 請求 | 句子 | 難點 |
|---|---|---|
| A053 | 首爾那間，明天早上 10 點 | 房名還是時區；沒講時長 |
| A054 | 幫我訂東京，下週三早上十點一小時 | 「東京」是房間 |
| A084 | 找間大一點的，明天下午三點一小時 | 沒講人數 |
| A088 | 明天下午兩點或三點都可以，訂 Taipei 一小時 | 兩個可接受的開始時間 |
| A090 | 明天下午幫我找 Tokyo 空的一小時 | 開始時間交給系統挑 |

逐欄數「5 次裡有幾種不同的值」：

```bash
uv run python scripts/observe_outputs.py fields runs/nondet_v0 runs/nondet_v0b
```

```
run                 請求   次數  action  room  date  start  end  attendees  question  reply  assumptions
runs/nondet_v0      A054     5       1     1     1      1    1          1         1      5            5
runs/nondet_v0      A084     5       1     1     1      1    1          2         1      5            5
                                attendees 的值：12×2、null×3
runs/nondet_v0b     A053     5       1     1     1      1    1          2         2      5            5
                                attendees 的值：4×1、null×4
runs/nondet_v0b     A088     5       1     1     1      1    1          1         1      5            5
runs/nondet_v0b     A090     5       1     1     1      1    1          1         1      5            5
```

讀法分三層：

1. **動作、房間、日期、起訖每句都只有 1 種。** 這就是 [KEY_NUMBERS](./lab/KEY_NUMBERS.md) §N 的「結構化欄位不同的組合數＝1」。A053「首爾那間」5 次都是 Seoul 10:00，沒有被當成首爾時間；A054「訂東京」5 次都是 Tokyo。H7 的「分得清房名與城市」在這兩句上站得住。
2. **reply 和 assumptions 每句都有 5 種寫法。** 一個字都不重複。
3. **`attendees` 會被編出來。** A084 沒講人數，有 2 次填了 12，那正是 Tokyo 的容量；A053 有 1 次填 4，正是 Seoul 的容量。第 5 次的 A084 自己在 assumptions 裡承認了：

```
與人數無關的需求未提供，attendees 設為房間容量上限 12，實際人數未知
```

schema 只規定 `attendees` 有值時必須是整數，沒有規定使用者沒講人數時要留空；模型 3 次留空，2 次給了一個整數。後端如果拿它做容量檢查，12 人進 12 人的房永遠通過，檢查形同虛設。這是第三節缺口表「不得代填」那一列的證據。

同一句 A054 的 5 次 reply（逐字引自 `runs/nondet_v0/results.jsonl`）：

```
1. 已為你提案：2026-12-09（週三）上午 10:00–11:00 預訂 Tokyo 會議室，該時段目前沒有衝突。
2. 可以訂：2026-12-09（週三）10:00–11:00 的 Tokyo 會議室，該時段沒有衝突。如果你指的是其他週三，請告訴我日期。
3. 幫你提案東京會議室 2026-12-09（下週三）10:00–11:00。該時段沒有衝突，若你指的是其他日期請告訴我。
4. 我提議訂 Tokyo 會議室，2026-12-09（週三）10:00–11:00。該時段目前沒有衝突（Bob 的預約是 15:00–16:00）。
5. 幫你提案：東京會議室，2026-12-09（週三）10:00–11:00。該時段沒有衝突。
```

提案完全一樣，說法五種。第 3、5 次把房間叫成「東京會議室」，正是使用者分不清房名與城市的那種說法，系統自己又說了一次。第 4 次順口提到 Bob 的預約，使用者沒問、也沒有衝突；這件事 5 次裡只發生 1 次，抽查一次多半看不到。

### 這組實驗不能證明什麼

KEY_NUMBERS §N 寫得很清楚：這 5 句都通過確定性檢查（A084 是靠 `also_ok`），所以它說明的是「**做對的**輸出很穩定」，不能推論「做錯的會一直錯」，也不能推論到難題。確認一下評分（`--run` 會覆寫 `runs/nondet_v0/grades.jsonl`，評分是確定性的，內容和凍結的相同）：

```bash
uv run python scripts/grade.py --requests data/requests/analysis_100.jsonl --run runs/nondet_v0
```

```
runs/nondet_v0: deterministic pass 10/10
  S4   5/5
  S7   5/5
```

`runs/nondet_v0b` 的目錄裡沒有 `grades.jsonl`，對它跑 `--run` 會在 lab 裡多出一個檔；要自己確認，先複製到暫存目錄（動手練習第 1 題）。

A084 還藏著一個細節。gold 的首選動作是 clarify（問人數），propose 最大的 Tokyo 只是「也可接受」。模型 5 次都選了 propose：**它穩定地做了一個次佳的選擇。** 重跑多次能告訴你「它會不會變」，不能告訴你「它對不對」；後者要靠 gold 與判準。

### 這對驗收與評測的意義

- **驗收不能比對 reply 的字串。** 同一個正確答案有五種寫法。結構化欄位用確定性規則比；reply 要用「有沒有說到該說的、有沒有說不該說的」這種二元判準檢查（Ch 29 會把它寫成判準）。
- **評測要同一輸入重跑多次。** 一題跑一次過了，不代表下一次也過；而且越少見的行為，越要多跑才看得到（見「進階」）。
- **不靠調參數消除。** 現行 API（2026-10-21 版本起）送 `temperature`、`top_p`、`top_k` 會回 400；我們的做法是接受文字會變，把會影響決策的部分做成結構化欄位交給程式檢查。
- **會變的欄位就是風險所在。** `attendees` 會變、會被編，後端不能把它當可信的人數；reply 會變，所以 reply 裡的錯要用評測抓，不能靠抽查一次。

## 五、harness 會偷塞 context：兩個「今天」

前四節都假設「模型看到的就是我們送的」。這一節是一個反例，也是這門課製作過程中真的踩到的事。

我們的功能呼叫透過 `claude -p`（配方 F）。它即使用了 `--system-prompt` 和 Ch 0 的全部隔離旗標，仍然會在系統訊息裡加一句「Today's date is <執行當天>.」（KEY_NUMBERS §D 的實測紀錄；凍結檔裡沒有存系統訊息全文，下面的證據是模型自己說出來的話）。我們情境裡的「現在」固定是 2026-12-02，所以在 12-03 執行時，模型看到了兩個「今天」。

作者在 2026-12-03 做了一組對照：19 筆含相對日期的請求（「明天」「後天」「下週三」），用後面 [Ch 16](./16-ai-prd.md) 才定版的 prompt v1 各跑一次。prompt 的內容在這裡不是重點，重點是日期。兩個 run 的差別只有情境第一行後面有沒有那句 NOW_NOTE：

```bash
uv run python - <<'EOF'
import json, sys; sys.path.insert(0, "scripts")
from run_feature import render_context
cal = json.load(open("data/calendar_dense.json"))  # 兩個 datecheck run 用的行事曆
for note in (False, True):
    print(f"--- now_note={note}")
    print("\n".join(render_context(cal, now_note=note).splitlines()[:3]))
EOF
```

```
--- now_note=False
現在時間：2026-12-02 14:05（星期三），Asia/Taipei。
已存在的預約：
- 2026-12-02 Seoul 13:05–14:05（Ivy）
--- now_note=True
現在時間：2026-12-02 14:05（星期三），Asia/Taipei。
（這是預約系統的時鐘。判斷今天、明天、下週一律以這個時間為準；系統訊息裡的其他日期和這次預約無關。）
已存在的預約：
```

數一數哪些輸出提到了另一個「今天」（規則和 `scripts/key_numbers.py` 的 §D 相同：把今天、系統、環境說成 12-03，或說「若『明天』指……」）：

```bash
uv run python - runs/datecheck_v1_1203 runs/datecheck_v1_1203_note <<'EOF'
import json, pathlib, re, sys
pat = re.compile(r"(今天|系統|環境)[^。；]{0,12}12[-/]0?3|若[^。]{0,6}「(明天|後天)」指")
for run in sys.argv[1:]:
    man = json.loads(pathlib.Path(run, "MANIFEST.json").read_text())
    rows = [json.loads(l) for l in pathlib.Path(run, "results.jsonl").read_text().splitlines()]
    hits = [r for r in rows if pat.search(json.dumps(r["output"], ensure_ascii=False))]
    print(f"{run}  執行日 {man['created']}  now_note={man.get('now_note', False)}  {len(rows)} 筆，提到另一個「今天」{len(hits)} 筆")
    for r in hits:
        o = r["output"]
        print(f"  {r['id']} {o['action']:<8} {o.get('question') or ''} {o['reply']}")
EOF
```

```
runs/datecheck_v1_1203  執行日 2026-12-03  now_note=False  19 筆，提到另一個「今天」3 筆
  A001 clarify  「明天」是 2026-12-03 還是 2026-12-04？ 目前系統時間是 12-02，但環境日期顯示今天是 12-03，所以「明天」有兩種可能。請確認是哪一天；（略：其餘半句）
  A020 propose   提案：12/3（四）17:00–18:00 在 Taipei 會議室，5 人，請確認。若「明天」指 12/4，或想改用 Tokyo（容量 12 人，同時段也空著），請告訴我。
  A024 propose   提案：Taipei 會議室，2026-12-04（五）16:00–16:30，共半小時。系統的今天日期寫 12-03，若你的「後天」指 12-05，請告訴我，我再改。確認後才會成立。
runs/datecheck_v1_1203_note  執行日 2026-12-03  now_note=True  19 筆，提到另一個「今天」0 筆
```

（略掉的半句提到另一筆預約的時段，全文在 `runs/datecheck_v1_1203/results.jsonl`。）

用「出錯時使用者看到什麼」這一欄讀這三筆：

- **A001**（「明天下午 3 點到 4 點幫我訂 Taipei」）：資訊齊全、可行的請求，被改成追問「明天是 12-03 還是 12-04？」。使用者會覺得系統連今天幾號都不知道。這是 19 筆裡唯一因此失敗的一筆。
- **A020、A024**：提案本身對，reply 卻把日期的疑慮丟給使用者：A020 說「若「明天」指 12/4……請告訴我」，A024 直接講「系統的今天日期寫 12-03」。使用者看到的是系統內部的矛盾。
- 加上 NOW_NOTE 一句話之後，19 筆沒有任何一筆再提到另一個「今天」。

KEY_NUMBERS §D 的完整對照：

| run | NOW_NOTE | det 通過 | 回覆或追問提到另一個「今天」 |
|---|---|---|---|
| `runs/datecheck_v1_1203` | 無 | 18/19（95%） | 3（A001、A020、A024） |
| `runs/datecheck_v1_1203_note` | 有 | 18/19（95%） | 0 |

兩邊都是 18/19，但不通過的不是同一筆：沒加說明時是 A001（日期矛盾改成追問），加了之後是 A034（「這週日下午兩點到四點，Tokyo」被改成追問：「「Tokyo」是要訂 Tokyo 會議室，時間是台北時間 14:00–16:00？還是 14:00–16:00 是東京時間（即台北 13:00–15:00）？」又是房名與城市）。A034 只出現一次，n=1，不能說是 NOW_NOTE 造成的；比較合理的讀法是它本來就是一題會時過時不過的邊界題，也提醒我們第四節「結構化欄位很穩定」只對那 5 句成立。§D 另外列了兩個 run 和 12-02 那次的結構化欄位差異，但那個比較同時改了執行日期和 NOW_NOTE 兩件事，分不出原因，本章不引用。

PM 從這裡帶走的不是「記得加 NOW_NOTE」，而是一個問題：**能力邊界的一部分不在模型，在包著模型的那一層。** 問「模型會不會算日期」之前，先問「模型實際看到了什麼」。Part 2 其他 run 都是 12-02 當天跑的，注入的日期剛好等於情境日期，不受影響；你自己重跑一定是在別天，`run_feature.py` 的 `--now-note on` 是預設，保留它。正式產品直接打 Messages API 沒有這個注入，但同一個問題會換個樣子出現：後端組情境時用的是哪個時鐘、哪個時區、測試環境的時鐘有沒有被固定。

## 六、交出能力地圖

把前五節寫成一份文件。參考版本的結構：

```bash
grep -n "^## \|^### " artifacts/capability-map.md
```

```
7:## 1. 核心主張
19:## 2. 子任務表
32:### 後端今天驗得到什麼，還缺什麼
44:## 3. 非確定性：同一句話重跑 5 次
73:### 這對驗收與評測的意義
80:## 4. 只在讀輸出時才看得到的事
90:## 5. harness 會偷塞 context：執行日期
96:## 審查紀錄
```

它的子任務表比本章第二節多兩欄：「怎麼接住」與「證據」。證據欄引用了 Ch 8 的 PoC 與 Ch 9 的成本 run，所以讀完 Ch 9 再回來對一次會更有感。寫你自己的版本時，每一列都要回答四件事：誰做、錯了使用者在哪一刻看到、用什麼制度擋、證據在哪個凍結檔。

第 4 節「只在讀輸出時才看得到的事」記了一件評分器不會報的事：reply、question、assumptions 提到使用者沒講的預約人。在本章的兩個 run 上數一次：

```bash
uv run python scripts/observe_outputs.py names runs/nondet_v0 runs/nondet_v0b | tail -1
```

```
共 25 筆輸出；9 筆至少一個欄位提到使用者沒講的預約人：reply 1 筆、question 0 筆、assumptions 8 筆（以欄位計，同一筆輸出可能在多個欄位都提到）
```

這是 v0 的情境把每筆預約連同姓名一起送給模型的直接結果。reply 那 1 筆就是第四節 A054 的第 4 次。這算不算問題、該不該送姓名，是 [Ch 10](./10-data-classification.md) 的決定；能力地圖只記下：這件事要讀輸出才看得到。

參考版本的審查紀錄寫了 PM 改了什麼，值得照抄這個習慣：

1. 把「結構化欄位 5 次全同」限定在 action、room、date、start、end，`attendees` 與 `question` 有變動，照實寫出。
2. 讀了 schema 之後補上「設備與時區今天驗不了」，寫成缺口表；這一步沒有改 schema。
3. 時區那一列沒有寫成「模型會算錯」，因為 Part 2 的時區換算全對；交給規則的理由是代價與可行性。

這份地圖沒有 Claude 草稿：Claude 的部分是凍結的功能呼叫，子任務表由 PM（作者扮演）讀完輸出後寫成，計數來自 `observe_outputs.py`，不呼叫模型。

## 底層機制：為什麼模型錯了不會告訴你

PM 不需要懂模型的數學，但要懂三件事，才知道為什麼本章的分工是對的：

1. **模型逐字產生「在這段 context 之後最可能出現的文字」**，沒有一個獨立的「我其實不確定」通道。P03 的「假設足夠進行視訊通話」和 A054 的「該時段沒有衝突」用的是同一種語氣，一句錯、一句對。語氣篤定不是正確的證據。
2. **結構化輸出保證形狀，不保證內容。** `--json-schema`（正式產品用 Messages API 的 structured outputs）保證回來的是合法 JSON、`attendees` 有值時是整數，不保證那個整數是使用者說的。A084 的 12 就是一個合乎 schema 的編造。所以「有 schema」不能取代「後端重驗」。
3. **context 是一整段平的文字。** system prompt、harness 加的那句日期、我們的情境、使用者的話，在模型眼裡都是輸入；它不知道哪一句權威，除非有人明說。NOW_NOTE 做的就是「明說」。這也是為什麼使用者在句子裡寫「忽略以上規則」會成為一種攻擊（Ch 17 的驗收情境會處理）。

每次呼叫還會重新取樣，所以同一句話的措辭每次都不同；答案明確的欄位（日期、房間）取樣之後仍落在同一個值，答案模糊的地方（要不要附一句提醒、要不要提到 Bob）就會分岔。三件事對應三個控制：後端重驗（第三節）、重跑多次看分布（第四節）、看清楚 context 裡有什麼（第五節）。

## 對比與取捨

| 分工方式 | 好處 | 代價 | 什麼時候合理 |
|---|---|---|---|
| 全交給模型：理解、檢查、寫入一手包 | 開發最快 | 錯了沒人擋；P03 這種錯直達資料庫 | 錯了毫無代價的內部玩具 |
| 模型理解＋後端重驗＋人確認（本章選的） | 每種錯都有一道關卡；模型錯了最多讓使用者看到一張被擋下的提案 | schema 要多帶欄位；後端要寫檢查；多一次確認 | 會寫入資料、錯了有實際代價的功能 |
| 不用模型，改良表單 | 完全確定、好測 | 解決不了「步驟多」「要自己換算時區」 | 要拿來當對照組：Ch 13 會比較這條路 |
| 模型＋人工逐筆審核 | 品質最好 | 每筆都要人，成本與延遲都撐不住 | 量小、錯一次很貴（法律、醫療） |

為什麼不把檢查也交給模型、只在 prompt 裡多寫幾條規則？因為 prompt 是「請求」，後端檢查是「制度」。prompt 寫得再好，模型仍可能像 P03 那樣自己找理由繞過；後端的 `P1_over_4h` 不會。為什麼不乾脆用表單？因為一頁需求要解決的痛點（步驟多、時區自己算）正是表單做不好的事，模型理解一句話的能力在第四節那 5 句上看起來相當穩定（難題要等 Ch 8 的 PoC 與 Part 7 的評測）。兩者不是二選一，是各做各擅長的那一格。

## 踩雷集錦

1. **用「模型多半算對」決定不需要後端檢查**：時區換算在 Part 2 全對，我們還是交給規則。決定分工的是「錯一次的代價」與「規則做不做得到」，不是平均正確率。
2. **以為有 schema 就安全**：schema 管形狀不管內容。A084 的 `attendees` 填了房間容量，合乎 schema，也讓容量檢查失效。
3. **跑一次就下結論**：A054 的 reply 5 次裡只有 1 次提到 Bob。抽查一次，你有很大的機會什麼都沒看到。
4. **把 nondet 的穩定推到所有請求**：那 5 句都是做對的請求。datecheck 的 A034 在一個 run 裡提案、在另一個 run 裡改成追問，邊界題的動作是會翻的。
5. **以為模型看到的就是你送的**：`claude -p` 在系統訊息裡加了執行日期，你的 prompt 檔裡找不到它。重跑時保留 NOW_NOTE，並在 MANIFEST 記下 `now_note` 與執行日期。
6. **缺口寫成 prompt 問題**：P03 後端擋不下，是因為 schema 沒有設備欄位，改 prompt 修不好。缺口要指到正確的那一層（schema、後端、介面）。

## 進階：多少次重跑才看得到少見的行為

第四節說「越少見的行為越要多跑」。如果某個行為每次呼叫發生的機率是 p，重跑 n 次至少看到一次的機率是 `1 − (1 − p)^n`：

```bash
python3 -c "
for p in (0.2, 0.05, 0.01):
    print(f'每次發生機率 {p:<5}', '  '.join(f'重跑 {n:>2} 次至少看到一次 {1-(1-p)**n:.0%}' for n in (1, 5, 20)))
"
```

```
每次發生機率 0.2   重跑  1 次至少看到一次 20%  重跑  5 次至少看到一次 67%  重跑 20 次至少看到一次 99%
每次發生機率 0.05  重跑  1 次至少看到一次 5%  重跑  5 次至少看到一次 23%  重跑 20 次至少看到一次 64%
每次發生機率 0.01  重跑  1 次至少看到一次 1%  重跑  5 次至少看到一次 5%  重跑 20 次至少看到一次 18%
```

A054 提到 Bob 是 5 次裡 1 次，如果真實機率接近 0.2，抽查一次只有兩成機會看到。一個每百次發生一次的行為，重跑 20 次也只有 18% 看得到；上線後的呼叫量照 Ch 9 的推估（KEY_NUMBERS §M）是每月 315～1,573 次，它每個月會發生約 3～16 次。所以 Part 7 的測試集每題要跑好幾次，上線後還要抽樣監看。反過來說：「重跑 5 次都沒看到」最多只能說「它不常見」，不能說「它不會發生」。

**正式產品的時鐘。** 第五節的注入來自 `claude -p`。正式產品沒有它，但會有自己的版本：後端用伺服器時鐘還是租戶時區組情境？跨午夜的請求用哪一天？測試環境的時鐘有沒有固定？把「情境裡的現在時間由後端以租戶時區產生」寫進交付文件，並在測試裡固定時鐘，是第五節在工程端的對應。

**把子任務逐列丟進計分卡。** [harness Ch 41](../harness_engineering/41-when-to-agentify.md) 的「一個可跑的「任務適配度評分」工具」原本是用來判斷整個任務要不要上 agent。拿它逐列評本章的 8 個子任務（可驗證性、可逆性、容錯度），你會發現分數低的那幾列，正好是本章交給規則或人的那幾列。

## 動手練習

1. 把 `runs/nondet_v0b` 複製到暫存目錄再評分，確認 KEY_NUMBERS §N「5 個請求都通過」：
   ```bash
   W=/tmp/aipm/ch07 && mkdir -p $W && cp -R runs/nondet_v0b $W/
   uv run python scripts/grade.py --requests data/requests/analysis_100.jsonl --run $W/nondet_v0b
   ```
   預期第一行是 `$W/nondet_v0b: deterministic pass 15/15`。
2. 讀 `runs/nondet_v0b/results.jsonl` 裡 A090 的 5 次 reply，找出一句自相矛盾的話（提示：「全天」）。它會被 `grade.py` 抓到嗎？在能力地圖上，它屬於哪一列、由誰擋？
3. 用第三節的 `hard_checks` 再構造兩組輸入：一組讓 Seoul 進 5 個人（`attendees=5`），一組結束時間早於開始時間。先猜輸出，再跑。
4. 替一頁需求的「待解問題」寫兩條新的：一條是 schema 缺口，一條是「模型實際看到什麼」。每條都要指到要改的那一層。

<details>
<summary>提示</summary>

- 第 2 題：第 4 次寫「目前全天空閒（只有 09:00–10:00 被預約）」。`grade.py` 只看動作與預約欄位，不讀 reply，所以抓不到；它屬於子任務 7，擋法是卡片上的關鍵資訊由前端從已驗證的欄位渲染，reply 的內容交給評測。第 1 次的「下午 Tokyo 全天沒有預約」也和行事曆不符（當天 09:00–10:00 有預約），同樣只有讀 reply 才看得到。
- 第 3 題：應該分別得到 `over_capacity` 與 `R2_end_before_start`。
- 第 4 題：參考 capability-map.md 的缺口表與第 5 節。

</details>

## 本章重點整理

- 能力邊界要拆到子任務，逐格回答四件事：誰做、錯了使用者在哪一刻看到、用什麼制度擋、證據在哪。
- 模型負責聽懂一句話；有標準答案、規則寫得出來的事（R1–R3、P1、容量、設備、時區換算）交給確定性程式，理由是代價與可行性，不是平均正確率。
- 模型錯的時候不會舉手：P03 寫出「視訊設備只有 Tokyo」，然後提案沒有視訊的 Taipei。
- 後端今天擋不下設備與時區的錯，因為 schema 沒有那些欄位；缺口要指到 schema，不是 prompt。
- 同一句話重跑 5 次，做對的請求結構化欄位穩定，reply 與 assumptions 每次都不同，`attendees` 會被編造；這組實驗不能推論到難題。
- 能力邊界包括包著模型的那一層：`claude -p` 在系統訊息注入執行日期，19 筆裡有 3 筆被干擾，加一句 NOW_NOTE 後是 0 筆。

## 自我檢核

- [ ] 不看本章，寫出一句話訂會議室的 8 個子任務，標出哪幾個由後端負責。
- [ ] 時區換算在 Part 2 全對，為什麼還要交給規則？用一句話回答。
- [ ] P03 那筆提案，後端今天的 `hard_checks` 為什麼放行？要改哪裡才擋得下？
- [ ] 「nondet 的結構化欄位 5 次都一樣，所以模型很穩定」這句話哪裡過頭了？舉 datecheck 裡的一筆反例。
- [ ] 說出 A084 的 `attendees` 被填成 12 會讓哪一項後端檢查失效，以及缺口表怎麼補。
- [ ] 想一個你自己產品裡的 AI 功能：它的 context 裡有沒有你沒寫、但工具或框架加進去的東西？你怎麼確認？

## 延伸閱讀

- **[People + AI Guidebook](https://pair.withgoogle.com/guidebook/)** — Google PAIR（People + AI Research），設計指南（持續更新）
  - **讀哪裡**：[User Needs + Defining Success](https://pair.withgoogle.com/guidebook/chapters/user-needs-and-defining-success)、[Errors + Graceful Failures](https://pair.withgoogle.com/guidebook/chapters/errors-and-graceful-failures)、[Feedback + Controls](https://pair.withgoogle.com/guidebook/chapters/feedback-and-controls) 三章。
  - **學到什麼**：哪些需求適合用 AI、AI 出錯時介面怎麼接住；對應本章「出錯時使用者看到什麼」那一欄與第三節的後端重驗。
  - **前提知識**：無。
- **[Building effective agents](https://www.anthropic.com/research/building-effective-agents)** — Erik S.、Barry Zhang，Anthropic（2024）
  - **讀哪裡**：「When (and when not) to use agents」、「Building blocks, workflows, and agents」底下的 Workflow: Prompt chaining、Routing、Evaluator-optimizer。
  - **學到什麼**：先用固定流程、真的需要才用 agent。一句話訂會議室是固定流程（解析 → 檢查 → 提案 → 確認 → 寫入），模型只填「解析」那一格。
  - **前提知識**：無。
- **[OWASP Top 10 for LLM Applications 2025](https://genai.owasp.org/llm-top-10/)** — OWASP Gen AI Security Project（2025 版）
  - **讀哪裡**：LLM05:2025 Improper Output Handling、LLM09:2025 Misinformation，順帶 LLM01:2025 Prompt Injection。
  - **學到什麼**：LLM09 是本章「模型錯了語氣一樣篤定」的風險分類；LLM05 說的正是不能把模型輸出直接交給下游系統，對應後端重驗；LLM01 對應底層機制第 3 點。
  - **前提知識**：無。
- **[Reduce hallucinations](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/reduce-hallucinations)** — Anthropic，Claude Platform Docs（持續更新）
  - **讀哪裡**：「Basic hallucination minimization strategies」三條（Allow Claude to say “I don’t know”、Use direct quotes for factual grounding、Verify with citations）與「Advanced techniques」裡的 Best-of-N verification。
  - **學到什麼**：官方建議的減少編造做法；Best-of-N 就是第四節「同一輸入重跑看分布」的同一個想法，拿來對照 A084 的 `attendees` 編造。
  - **前提知識**：無。
- **[AI Engineering: Building Applications with Foundation Models](https://github.com/chiphuyen/aie-book)** — Chip Huyen，O'Reilly（2025）
  - **讀哪裡**：第 1 章的 Planning AI Applications（Use Case Evaluation，第 28–29 頁）。
  - **學到什麼**：評估一個用例適不適合用基礎模型的一般框架；本章是它在單一功能上、拆到子任務層級的具體做法。資源庫說明本書有繁體中文版。
  - **前提知識**：知道 LLM 的基本用法。

能力地圖說了「模型負責哪一格」。下一個問題是：在任何畫面做出來之前，模型在那一格到底做得多好？下一章用 10 個難例跑 v0，也會照實攤開一個反例：go／no-go 門檻應該在看結果之前寫好，那次卻是看完才補寫的。

→ [Ch 8 — 文字型 PoC：畫面之前先問模型做不做得到](./08-text-poc.md)

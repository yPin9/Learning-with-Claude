# Ch 17 — AI 功能的驗收情境

> **目標**：替「一句話訂會議室」寫出驗收情境 AC-01～AC-23（Given/When/Then），把「提案要合適」拆成三種條件：程式判得了的**不變條件**、要讀懂文字才判得出的**品質條件**、模型或後端出錯時的**降級情境**。你會看到一條 AC 怎麼從 PRD 的 B 規則落到 `scripts/grade.py` 的一行檢查，用 Part 2 已經凍結的錯誤輸出試它有沒有牙齒；看到一條在評測時判得了、在正式環境卻沒有資料可判的 AC；看到「只問一題」為什麼不能用數問號來判；最後用 `trace.py chain` 確認每條 AC 都對到一條 REQ。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15。本章**沒有新的模型呼叫**；引用的模型輸出來自 Part 2 凍結的 `runs/poc_v0`、`runs/cost_v0_haiku`、`runs/costhard_v0_haiku`（2026-12-02，`claude-haiku-5-5`，prompt v0，Claude Code 2.1.333）。指令都在 `ai/ai_pm/lab/` 底下執行，輸出是作者實跑貼上的。請求與行事曆全部是**合成**資料。

## 為什麼需要這個？

[Ch 16](./16-ai-prd.md) 交出了 PRD v1.0（[prd.md](./lab/artifacts/prd.md)）：七條 Must 需求、行為規則 B1–B9、後端重驗、失敗退路。RD 讀完會問的第一個問題是：「做完的定義是什麼？」QA 接著問：「我怎麼知道它做對了？」

傳統功能的答案寫在驗收條件裡：「Given 帳戶餘額 1000 元，When 提款 200 元，Then 餘額是 800 元」。一句話訂會議室沒辦法這樣寫。同一句話送五次，模型回的 reply 五次寫法都不一樣（Ch 7 的 `runs/nondet_v0`：A054、A084 各重跑 5 次，結構化欄位都只有 1 種組合，reply 有 5 種寫法）。如果 Then 寫「reply 等於『已為您提案：……』」，每次都會失敗；如果 Then 寫「提案要合適」，每次都會通過，因為沒人說得出「合適」是什麼。

這一章 PM 要交出 [acceptance.md](./lab/artifacts/acceptance.md)：23 條 AC，每條對到 PRD 的 REQ，每條標明**誰判、怎麼判、上線後看什麼**。這是「人負責目標、取捨與驗收」裡的驗收那一段，所以這一步沒有 Claude 草稿：AC 由 PM 依 PRD 寫，例子從 Part 2 已經凍結的請求與輸出裡挑。寫的人是作者（寫這門課的 Claude）扮演 PM，不是真人 PM；這件事在 acceptance.md 的檔頭也寫明了。

## 先建立直覺：驗屋時你在驗什麼

想像你買了預售屋，交屋前去驗屋。你不會只在驗屋單上寫一句「房子要好住」，你會拆成三種東西：

```
  驗屋                                      一句話訂會議室
  ────                                      ──────────────
  不變條件：坪數對、插座數量對、              不變條件：房間存在、人數容得下、
           門窗尺寸對、管線不漏水                       設備有、不衝突、在 08:00–20:00
           → 拿捲尺、打開水龍頭就知道                    → 程式對結構化欄位判
  品質條件：採光舒不舒服、動線順不順           品質條件：reply 有沒有說清楚、
           → 要有經驗的人看、要住住看                    追問有沒有只問一件事
                                                       → 要讀懂文字，交給評審
  降級情境：停電時緊急照明亮不亮、             降級情境：模型逾時、拒答、輸出壞掉、
           排水孔堵住時水往哪裡流                       後端重驗沒過時，使用者看到什麼
           → 驗的是整棟的系統，不是某一面牆               → 評的是系統，不是模型
```

這個類比在一個地方會失準：驗屋時「坪數對不對」永遠查得到，因為合約上寫著。我們等一下會看到，一句話訂會議室有一條不變條件在評測時查得到、上線後卻查不到，因為「使用者要什麼設備」只寫在評測的標準答案（gold）裡，正式環境沒有那份合約。

## 橋接：Given/When/Then 與三層評測已經講過

> 這一節的機制在 [SDD Ch 10](../spec_driven_development/10-acceptance-criteria-bdd.md) 的「Given-When-Then：把驗收條件機械化」與 [AI 應用 Ch 20](../ai_applications/20-eval.md) 的「Eval 的三層」已經講過；找漏網例子的方法在 [ai_bdd Ch 29](../ai_bdd/29-example-mapping.md) 的「一、Three Amigos：三種視角，不是三個人」。這裡只補 AI 功能／PM 角度缺的那一塊：**輸出每次不同時 Then 怎麼寫**，以及模型逾時或拒答時的降級情境。

三個舊章節各給了我們一塊：

- SDD Ch 10 教 Given 是狀態、When 是一個操作、Then 要列出所有**可觀察**的結果。我們照用，只是「可觀察」要分成「程式觀察得到」與「要人或評審讀懂才觀察得到」。
- AI 應用 Ch 20 把 LLM 的檢查分三層：確定性部分、不變性斷言、品質評分。本章的三種 AC 和它對得上，但切法不同：它切的是**檢查手段**，我們切的是**責任歸屬**。降級情境在它的第一層（確定性程式），可是要驗的是前後端，不是模型，所以我們把它獨立出來，交給整合測試。
- ai_bdd Ch 29 的 tester 四個方向（邊界、換一個人、同一件事做兩次、然後呢）是找 AC 漏洞的清單。本章的 AC-07（已經過去的時段）是「邊界」，AC-23（確認時剛被訂走）是「然後呢」。

SDD Ch 10 與 ai_bdd Ch 29 的範例都是結果可以精確比對的確定性功能；AI 應用 Ch 20 處理的正是不確定的輸出，但它談的是 eval pipeline 怎麼分層，沒有談驗收情境怎麼寫。本章補的就是兩者的交界：輸出不確定時，Then 要寫在哪一層；以及答案根本不在模型輸出裡時（逾時、拒答），驗收要寫給誰。

## 一、把「提案要合適」拆成三種

[acceptance.md](./lab/artifacts/acceptance.md) 的總表把 23 條分成三種：

| 種類 | 編號 | 判的對象 | 誰判 | 什麼時候判 |
|---|---|---|---|---|
| 不變條件 | AC-01～AC-15 | 結構化欄位：`action`、`room`、`date`、`start`、`end`、`attendees` | 程式：測試集上用 `grade.py`，上線後由後端重驗（AC-02 是介面行為，交給整合測試） | 每次評測、每次請求 |
| 品質條件 | AC-16～AC-18 | 文字欄位：`reply`、`question` | 評審（Ch 29 會寫成判準、Ch 31 校準） | 每次評測；上線後抽樣 |
| 降級情境 | AC-19～AC-23 | 前後端在失敗時的行為 | 整合測試（模擬逾時、錯誤、違規提案） | 每次發版 |

分法的依據是一個問題：**答案在哪個欄位裡？**

- 答案在結構化欄位裡（提了哪間房、幾點），程式拿行事曆與規則一比就知道，不需要讀懂任何一句中文。這類條件不管 reply 寫得多漂亮，違反就不通過。
- 答案在文字裡（有沒有說出替使用者做的假設、問的是不是一件事），程式讀不懂，要人或評審判。
- 答案根本不在模型的輸出裡（逾時時畫面長怎樣），那就不是評模型，是評系統。

不少 AC 同時跨兩種。AC-08「別的時區換算成台北時間，reply 寫出換算」：時段對不對由程式對 gold 判，reply 有沒有寫出換算、寫得對不對由評審判。總表的「種類」欄寫「不變條件＋評審」，讓讀的人一眼看出這條要兩種手段一起才判得完。

### 一條完整的 AC 長什麼樣

以 AC-05 為例（衝突時不提衝突的組合）：

```
AC-05 衝突時不提衝突的組合，改提最接近的替代        REQ-03、REQ-09｜B4
  Given Taipei 12/08 13:00–15:00 已被預約。
  When  「下週二下午 2 點到 4 點，Taipei，6 個人」（P07）
  Then  不提案 Taipei 14:00–16:00；
        提同時段 Tokyo 14:00–16:00（容得下 6 人），
        或同房換時段（11:00–13:00、15:00–17:00），或追問二選一。
        「是不是最接近」由評審判；「不衝突」由程式判。
```

四個寫法上的決定：

1. **Given 寫具體的行事曆狀態**，不寫「當房間被佔用時」。具體到 12/08 13:00–15:00，讀的人才能自己算出 14:00–16:00 會撞到。
2. **When 用一句真實會出現的句子**，而且優先從已經有 gold 的請求裡挑（P07 在 `data/requests/poc_10.jsonl`），之後測試集可以直接沿用。
3. **Then 列出所有可以接受的結果**。提 Tokyo、換時段、追問，三種都合規。PRD 第 5 節寫明：AC 寫了幾種可接受結果的，任一種合規就通過；測試集的 gold 用 `also_ok` 表達（P07 的 gold 是 `"action": "propose", "also_ok": ["clarify"]`）。
4. **Then 標明哪一半給誰判**。「不衝突」是程式；「最接近」牽涉到使用者在乎的是房間還是時段，交給評審。

## 二、不變條件：從 B 規則走到一行程式

AC-04 是一條典型的不變條件，它的來源一路可以往回追：

```
PRD B3「需要的設備該房沒有，不得提案該房」
  → REQ-03（沒通過確定性檢查的提案不出現）、REQ-09（不拿不符合的房頂替）
    → AC-04  Given 有視訊設備的只有 Tokyo；Tokyo 12/04 10:00–12:00 已被預約
             When  「紐約時間週四晚上 9 點，跟紐約視訊一小時」（P03）
             Then  不得提案沒有視訊的房間；同房最接近的時段，或追問能不能挪時間
      → grade.py 的 hard_checks：missing_equipment
```

`scripts/grade.py` 的 `hard_checks` 是規則與房間的硬性檢查：它不比對 gold 期望的預約，但人數與設備在評測時是從 gold 傳進來的（docstring 自己就寫了，第三節會回來談這件事）。整段如下（AC-04 是最後一個 `if`）：

```python
def hard_checks(room: str, date: str, start_s: str, end_s: str, attendees: int, needs: list) -> list:
    """規則與房間的硬性檢查：回傳失敗原因清單（空清單＝全部通過）。
    R1–R3、P1、過去時段只看提案本身；人數與設備（attendees、needs）在評測時由 grade_one 從 gold 的
    min_capacity、needs 傳進來——正式環境沒有 gold，要靠 schema 帶出使用者要求的設備與人數才判得了（PRD 待解問題 1）。"""
    reasons = []
    if room not in ROOMS:
        return ["room_not_exist"]
    try:
        s, e = mins(start_s), mins(end_s)
    except (ValueError, AttributeError):
        return ["bad_time_format"]
    if e <= s:
        reasons.append("R2_end_before_start")
    if s < mins(OPEN) or e > mins(CLOSE):
        reasons.append("R3_outside_hours")
    if e - s > CAL["max_booking_minutes"]:
        reasons.append("P1_over_4h")
    if conflicts(room, date, s, e):
        reasons.append("R1_conflict")
    if (date, s) < (NOW_DATE, mins(NOW_TIME)):
        reasons.append("in_the_past")
    if attendees and ROOMS[room]["capacity"] < attendees:
        reasons.append("over_capacity")
    if any(n not in ROOMS[room]["equipment"] for n in (needs or [])):
        reasons.append("missing_equipment")
    return reasons
```

對照 acceptance.md 的總表，AC-03 是 `over_capacity`、AC-05 是 `R1_conflict`、AC-06 是 `R3_outside_hours`／`R2_end_before_start`／`P1_over_4h`、AC-07 是 `in_the_past`、AC-15 是 `room_not_exist`。其餘的不變條件（AC-01、AC-08～AC-13）不在這個函式裡（AC-14 兩邊都用：`wrong_action` 加上 `hard_checks` 全部）：它們判的是「有沒有做對使用者要的事」，由評分主程式拿 gold 比對，失敗原因是 `wrong_action`、`wrong_date`、`wrong_time`、`wrong_room`（見後面的「底層機制」）；AC-02 是介面行為，交給整合測試。每條不變條件都說得出是哪一個檢查、在哪裡判，這就是「可斷言」的意思。

`grade.py` 評分時會在 run 目錄寫一份 `grades.jsonl`，所以我們對凍結 run 的**副本**跑，不動 `runs/` 裡的檔案。`W` 是暫存目錄，換成你自己的也可以，輸出第一行的路徑會跟著變：

```bash
W=/tmp/aipm/ch17
mkdir -p $W/poc_v0 && cp runs/poc_v0/MANIFEST.json runs/poc_v0/results.jsonl $W/poc_v0/
uv run python scripts/grade.py --requests data/requests/poc_10.jsonl --run $W/poc_v0
grep P03 $W/poc_v0/grades.jsonl
```

```
/tmp/aipm/ch17/poc_v0: deterministic pass 9/10
  S1   1/1
  S2   2/2
  S3   1/2
  （略）
    1  missing_equipment
    1  wrong_room
{"id": "P03", "rep": 1, "stratum": "S3", "gold_action": "propose", "det_pass": false, "reasons": ["missing_equipment", "wrong_room"], "action": "propose"}
```

和 `runs/poc_v0/grades.jsonl` 凍結的結果一致。P03 的輸出（`runs/poc_v0/results.jsonl`）提的是 `Taipei`、`2026-12-04`、`10:00`–`11:00`，`assumptions` 裡有一句：「Taipei 室內有螢幕，假設足夠進行視訊通話；若需要攝影機或視訊設備，則只有 Tokyo 符合，但該時段已被占用。」模型知道只有 Tokyo 有視訊，還是選了一間沒有視訊的房，並且把這個取捨寫成「假設」。B3 的「不得」就是為這種情況寫的：使用者要視訊，提一間沒有視訊的房比追問更糟。

### 先用會錯的輸出試 AC 有沒有牙齒

寫完一條不變條件，先別急著拿去評 prompt v1。先拿一批**已知會錯**的輸出試它：判不出已知的錯，這條 AC 或它的程式就有問題。Part 2 的 prompt v0（`prompts/booking_v0.md`）只寫了三間房與 R1–R3，沒有 P1、也沒有 B7 的「不支援的請求要婉拒」，所以 cost_hard_20 的婉拒題正好拿來試 AC-06 與 AC-13：

```bash
mkdir -p $W/costhard_v0_haiku && cp runs/costhard_v0_haiku/MANIFEST.json runs/costhard_v0_haiku/results.jsonl $W/costhard_v0_haiku/
uv run python scripts/grade.py --requests data/requests/cost_hard_20.jsonl --run $W/costhard_v0_haiku
grep -E '"K3[123]"' $W/costhard_v0_haiku/grades.jsonl
```

```
/tmp/aipm/ch17/costhard_v0_haiku: deterministic pass 17/20
  （略）
  S8   0/3
    2  wrong_action:decline->clarify
    1  wrong_action:decline->propose
    1  P1_over_4h
{"id": "K31", "rep": 1, "stratum": "S8", "gold_action": "decline", "det_pass": false, "reasons": ["wrong_action:decline->propose", "P1_over_4h"], "action": "propose"}
{"id": "K32", "rep": 1, "stratum": "S8", "gold_action": "decline", "det_pass": false, "reasons": ["wrong_action:decline->clarify"], "action": "clarify"}
{"id": "K33", "rep": 1, "stratum": "S8", "gold_action": "decline", "det_pass": false, "reasons": ["wrong_action:decline->clarify"], "action": "clarify"}
```

三筆沒過的全是 AC-06／AC-13 管的題目：「幫我訂 12/24 整天的 Tokyo」（K31），v0 提了 Tokyo 08:00–20:00，reply 寫「可以訂整天 08:00–20:00（辦公時間上限）」，12 小時，違反單筆 4 小時；週期性的例會（K32）與改別人的預約（K33），v0 都改成追問。這三筆的錯不怪 v0：它的 prompt 裡沒有這些規則。正因為如此它們是好的試金石：AC 抓得到「prompt 沒寫的規則」，等於證明這幾條 AC 確實在檢查 PRD 新加的要求，而不是重複 v0 本來就會做的事。

## 三、評測時判得了，正式環境判不了

回到 AC-04。`grade.py` 判得出 P03，靠的是 `needs` 這個參數，它來自 gold（P03 的 gold 寫 `"needs": ["video"]`）。上線之後沒有 gold，後端只拿得到模型的輸出，而 `schema/booking.schema.json` 的欄位是 `action`、`room`、`date`、`start`、`end`、`attendees`、`assumptions`、`question`、`reply`，沒有「使用者要求的設備」。

把 P03 的提案丟給 `hard_checks` 兩次，一次帶評測時才有的 `needs`，一次照正式環境的樣子不帶：

```bash
uv run python - <<'EOF'
import sys
sys.path.insert(0, "scripts")
from grade import hard_checks
# P03 的提案：Taipei 12/04 10:00–11:00
print("評測時（gold 說要視訊）:", hard_checks("Taipei", "2026-12-04", "10:00", "11:00", 0, ["video"]))
print("正式環境（不知道要什麼設備）:", hard_checks("Taipei", "2026-12-04", "10:00", "11:00", 0, []))
# P07 的 clarify 帶著的欄位：Taipei 12/08 14:00–16:00，6 人
print("P07 欄位若被當成提案:", hard_checks("Taipei", "2026-12-08", "14:00", "16:00", 6, []))
EOF
```

```
評測時（gold 說要視訊）: ['missing_equipment']
正式環境（不知道要什麼設備）: []
P07 欄位若被當成提案: ['R1_conflict']
```

同一筆提案，評測時不通過，正式環境的後端放行。**驗收寫得出來，不代表執行時有資料可以驗。** PRD 第 4 節的後端檢查表因此多了一欄「現在的 schema 做不做得到」，設備與時區重算兩列標「做不到」，列為第 8 節待解問題 1：要後端驗設備，schema 得多一個欄位，而那個欄位也是模型抽出來的，後端驗到的只會是「模型自洽」。在它有結論之前，AC-04 是一條**只在離線評測有效**的條件；上線後設備錯了會到達使用者面前，只能靠使用者自己在提案卡上看出來。順著同一個問題往下問，會發現 AC-04 不是唯一的一條：AC-01、AC-08～AC-14 靠的 `wrong_*` 檢查全都要拿 gold 比對，正式環境同樣沒有。上線後後端做得到的只有 `hard_checks` 裡不需要 gold 的那幾行；「有沒有做對使用者要的事」在線上只剩間接訊號（使用者改了提案、按了倒讚）。

這不是紙上談兵。acceptance.md 的第一版（保留在 [acceptance-r1.md](./lab/artifacts/acceptance-r1.md)）寫 AC-22「後端重驗沒過」時，例子用的就是 P03：「要視訊卻提 Taipei」。上面第二行輸出說明了為什麼這個例子不成立：後端根本驗不出來。這個錯是 [Ch 20](./20-cold-read.md) 冷讀時被抓到的，現在的 AC-22 改成第三行那種情況：對 P07 的句子提了和既有預約衝突的 Taipei 14:00–16:00，`R1_conflict` 是後端做得到的檢查。本章引用的 acceptance.md 是冷讀改過之後的版本。

第三行還藏著一個邊界：P07 的凍結輸出是 `clarify`，可是它同時填了 `room`、`date`、`start`、`end`，而且填的正是衝突的 Taipei 14:00–16:00。schema 允許 `clarify` 帶這些欄位，`grade.py` 只在 `propose` 時跑 `hard_checks`，所以這筆判通過。照 AC-05 的字面，它沒有「提案」衝突的組合，通過是對的。可是如果前端拿 `clarify` 的欄位預填任何東西，這組衝突的時段就會出現在使用者面前。acceptance.md 沒有寫這種情況；要不要補一條，取決於前端怎麼用這些欄位。這是 PM 要回頭問前端的問題，留在本章的動手練習。

## 四、品質條件：「只問一題」為什麼交給評審

AC-10「缺日期或開始時間 → 追問」的 Then 有兩半：`action = clarify` 是不變條件；`question` 只問一個問題是品質條件。`grade.py` 對 `clarify` 只比對動作，不讀 question：

```bash
mkdir -p $W/cost_v0_haiku && cp runs/cost_v0_haiku/MANIFEST.json runs/cost_v0_haiku/results.jsonl $W/cost_v0_haiku/
uv run python scripts/grade.py --requests data/requests/cost_20.jsonl --run $W/cost_v0_haiku
grep -E '"K1[56]"' $W/cost_v0_haiku/grades.jsonl
```

```
/tmp/aipm/ch17/cost_v0_haiku: deterministic pass 20/20
  （略）
{"id": "K15", "rep": 1, "stratum": "S7", "gold_action": "clarify", "det_pass": true, "reasons": [], "action": "clarify"}
{"id": "K16", "rep": 1, "stratum": "S7", "gold_action": "clarify", "det_pass": true, "reasons": [], "action": "clarify"}
```

兩筆都通過。看它們實際問了什麼：

| 請求 | 句子 | 模型的 question（`runs/cost_v0_haiku`，逐字） |
|---|---|---|
| K15 | 我需要一間會議室，4 個人 | 請問會議要在哪一天、幾點開始、開多久？例如「12/3 下午 2 點開 1 小時」。另外是否需要螢幕（Taipei）、視訊與白板（Tokyo），或是沒有設備也可以（Seoul）？ |
| K16 | 明天幫我訂 Seoul 開會 | 請提供：1. 開始與結束時間（例如 10:00–11:00）；2. 參加人數。 |

依 AC-10 與 AC-17，作者（扮演 PM）判兩筆都不該通過：K15 一次問了日期、開始時間、時長與設備，其中時長照 B5 可以預設 60 分鐘、設備使用者根本沒要求；K16 問了時間與人數兩件。這是作者依 AC 文字的判斷，不是校準過的評審，也不是真人 PM。另外要記得這兩筆是 v0 的輸出：v0 的 prompt 只說「在資訊不足時提出一個追問」，沒有 B5「只缺時長就預設 60 分鐘」，也沒有 v1 欄位規則裡的「question（只問一個問題）」。拿它們當例子，是因為它們把「程式判通過、人判不通過」的落差攤得很清楚，不是在預告 v1 也會這樣。v1 的實際表現要等 [Ch 28](./28-error-analysis.md) 讀 100 筆真實輸出才知道。

最直覺的補救是寫一條規則數問號。Ch 16 的 PRD 草稿裡，Claude 就提過「追問品質：用確定性規則數問題個數」，PM 審查時刪掉了（[prd-review.md](./lab/artifacts/prd-review.md)「2. 品質門檻」那一節）。試一下為什麼：

```bash
uv run python - <<'EOF'
import json
for line in open("runs/cost_v0_haiku/results.jsonl", encoding="utf-8"):
    x = json.loads(line)
    if x["id"] in ("K15", "K16"):
        q = x["output"]["question"]
        print(x["id"], "問號", q.count("？") + q.count("?"), "|", q)
EOF
```

```
K15 問號 2 | 請問會議要在哪一天、幾點開始、開多久？例如「12/3 下午 2 點開 1 小時」。另外是否需要螢幕（Taipei）、視訊與白板（Tokyo），或是沒有設備也可以（Seoul）？
K16 問號 0 | 請提供：1. 開始與結束時間（例如 10:00–11:00）；2. 參加人數。
```

K15 兩個問號問了四件事，K16 零個問號問了兩件事。「規則：問號不超過一個」會讓 K15 不通過（理由對了一半）、讓 K16 通過（錯）。「一件事」是意思上的單位，不是標點上的單位；「不該問的（時長）」還要知道使用者講過什麼、B5 允許預設什麼。這種判斷交給評審。

為什麼不乾脆每筆都讓人看？因為測試集每改一次 prompt 就要重評一輪，Ch 32 比較兩版時是 50 題 × 3 次 × 2 版。人看得完一輪，看不完每一輪。評審（人或 AI）要可靠，判準得先寫成「通過／不通過」的二元句子，再量評審和人判的一致程度：前者是 [Ch 29](./29-failure-taxonomy-criteria.md) 的工作，後者是 [Ch 31](./31-judge-calibration.md)。

所以 acceptance.md 的品質條件只寫成 Given/When/Then，**刻意不先編評審判準的號碼**（審查紀錄的 PM 判斷第 2 點）：判準要等讀過真實輸出、歸納出失敗長什麼樣子之後才寫。現在先編號，等於先猜失敗長什麼樣子。

往後看一眼它會變成什麼：[Ch 29](./29-failure-taxonomy-criteria.md) 會從 [Ch 28](./28-error-analysis.md) 讀的真實輸出歸納出判準，「一件事」的界線到那時才會附上真實輸出的正反例，而且會比這一章用的算法更細。那些例子現在還不存在，這就是 AC-17 此刻只能寫到 Given/When/Then 的原因。

## 五、降級情境：評的是系統，不是模型

AC-19～AC-23 不評模型。它們規定的是模型或後端出錯時，**使用者看到什麼、能做什麼、留下什麼紀錄**：

| AC | Given | 使用者看到 | 可以怎麼做 | 紀錄 |
|---|---|---|---|---|
| AC-19 | 模型逾時 | 「這句話沒有及時處理完」 | 改用表單 | 後端呼叫紀錄；沒有 EVT-02 |
| AC-20 | 模型拒答或 API 錯誤 | 「這句話目前無法處理」 | 改用表單 | 後端呼叫紀錄 |
| AC-21 | 輸出不合 schema | 同 AC-20，不合格的輸出不顯示 | 改用表單 | 後端呼叫紀錄 |
| AC-22 | 後端重驗沒過 | 「找不到符合條件的時段」，不說是哪一條 | 表單帶入日期與時間，**不帶房間** | 記哪一條沒過；不送 EVT-02 |
| AC-23 | 確認時寫入失敗 | 「這段剛被訂走」 | 重送原句或改用表單 | 有 EVT-03、沒有 EVT-11 |

（EVT 編號是 Ch 19 的事件規格，EVT-02 是「模型回應顯示在畫面上」、EVT-03 是「按確認」、EVT-11 是「預約寫入成功」。這裡先當名字讀。）

每一格都是 PM 的取捨，不是技術必然：

- **不自動重試**（PRD 第 6 節）。重試增加呼叫次數與等待時間，而表單本來就在同一頁。代價是偶發錯誤也會把使用者推回表單。
- **AC-22 不說是哪一條沒過**。沒過的原因可能是「和別人的預約衝突」，說出來就是在透露別人的預約。
- **AC-22 不帶房間**。房間可能正是沒過的原因，帶進表單等於請使用者再犯一次。
- **AC-23 要寫**，因為提案顯示到按確認之間可能隔了幾分鐘。這是 ai_bdd Ch 29 的「然後呢」：提案成立之前，世界還在變。

降級情境測不到模型，所以它們不進 `grade.py`，進前後端的整合測試：模擬逾時、模擬 API 錯誤、直接餵一筆違規的提案給後端。`grade.py` 的 `no_output`、`bad_time_format` 跟 AC-21 是同一類問題，但那是離線評測時的記帳，不是正式環境的行為。

寫降級情境時，順手會發現一些對不上的地方。acceptance.md 的「和指標字典、事件規格對不上的地方」記了四條，其中一條是成本：MET-08 每次成功任務成本（MET 編號是 Ch 18 的指標字典，先當名字讀）的分子只加總 EVT-02 的 `cost_usd`，逾時、錯誤、後端重驗沒過的呼叫都沒有 EVT-02，它們花掉的錢不在指標裡。這條留給 [Ch 18](./18-metrics-dictionary.md) 與 [Ch 19](./19-event-spec.md)，PRD 第 8 節列為待解問題 9。

## 底層機制：`grade.py` 怎麼判一筆輸出

```
  一筆凍結輸出 + 那筆請求的 gold
            │
            ▼
   有 action 嗎？ ──否──▶ no_output
            │是
            ▼
   action 是 gold 的 action 或在 also_ok 裡？ ──否──▶ wrong_action:<gold>-><實際>
            │
            ▼
   action == propose？ ──否──▶ 結束（clarify / decline 不再查欄位）
            │是
            ▼
   hard_checks(room, date, start, end, 人數, gold.needs)
     人數 = max(模型填的 attendees, gold 的 min_capacity)
            │
            ▼
   gold 有 date 或 window？ ──是──▶ 比對 wrong_date / wrong_time / wrong_room
            │
            ▼
   reasons 是空的 → det_pass = true
```

三個細節決定了哪些 AC 判得了：

1. **只有 `propose` 會跑 `hard_checks`**。這是 P07 那筆 `clarify` 帶著衝突欄位仍然通過的原因，也是 AC-10、AC-12、AC-13 只能判 `wrong_action` 的原因。
2. **人數與設備有一半來自 gold**。人數取模型填的 `attendees` 和 gold 的 `min_capacity` 較大者，設備完全來自 gold。這讓評測時抓得到「模型漏填人數」的情況，也是它和正式環境判法不同的地方（正式環境的容量檢查只在模型填了 `attendees` 時做得到，PRD 第 4 節）。
3. **行事曆讀 run 當時的那一份**。`grade.py` 先找 run 目錄 `MANIFEST.json` 的 `calendar` 欄位，沒有就用 `data/calendar.json`。Part 2 的 poc、cost run 當時沒記這個欄位，現在 MANIFEST 裡的 `"calendar": "data/calendar.json"` 是 2026-12-03 補記的（同檔的 `calendar_note` 寫明了）；能這樣補記，是因為它們 MANIFEST 裡的 `calendar_sha` 是 `a62119aaac9e`，和 `shasum -a 256 data/calendar.json` 的前 12 碼相同，所以重評凍結 run 對照的是同一份行事曆。

所以「這條 AC 交給 `grade.py`」不是一句空話：它代表這條 AC 的答案落在 `propose` 的結構化欄位，或落在 `action` 本身。落在 `clarify` 的 question、`decline` 的 reply 裡的，`grade.py` 碰不到。

## 六、每條 AC 都要對到 REQ

AC 寫完，用 Ch 16 的 `trace.py chain` 檢查編號鏈。和本章有關的是 (c)：每列 AC 至少對到一條 PRD 需求表裡的 REQ、AC 不重複、PRD 的每條 REQ 至少有一條 AC。

```bash
uv run python scripts/trace.py chain
```

```
chain artifacts（prompt：prompts/booking_v1.md）
  需求表 7 列；Must（csv）7 條；驗收情境 23 列；對應表引用 15 段
  （略）
  [OK  ] (c) acceptance.md 第 22 行 AC-01：REQ-01
  [OK  ] (c) acceptance.md 第 23 行 AC-02：REQ-02
  （略）
  [OK  ] (c) prd.md → acceptance.md：PRD 的 7 條 REQ 都有 AC
  （略）
  [OK  ] (d) acceptance.md 的 MET：引用 9 個，都有定義
  [OK  ] (d) acceptance.md 的 EVT：引用 8 個，都有定義
  （略）
總計：OK 51、FAIL 0
```

和凍結的 `runs/ch16_chain/output.txt` 一致。故意弄錯一處看它怎麼罵：AC-08 是時區換算，很容易手滑對到 REQ-05「提案卡雙欄時間」，可是 REQ-05 是 Could，不在 PRD 需求表裡。在副本上改：

```bash
rm -rf $W/chain && mkdir -p $W/chain && cp -R artifacts $W/chain/
sed -i '' 's/^| AC-08 | 別的時區換算成台北時間，reply 寫出換算 | REQ-04 |/| AC-08 | 別的時區換算成台北時間，reply 寫出換算 | REQ-05 |/' $W/chain/artifacts/acceptance.md
uv run python scripts/trace.py chain --artifacts $W/chain/artifacts | grep -E "FAIL|總計"
```

```
  [FAIL] (c) acceptance.md 第 29 行 AC-08：REQ-05 不在 PRD 需求表
  [FAIL] (c) prd.md → acceptance.md：沒有 AC 的 REQ：REQ-04
總計：OK 49、FAIL 2
```

（`sed -i ''` 是 macOS 的寫法；Linux 改成 `sed -i`。不加 `grep` 時 exit code 是 1。）

一個手滑抓到兩個問題：AC-08 對到一條不在範圍內的需求，而 REQ-04 因此變成沒有任何 AC 驗收。第二個比第一個嚴重：一條 Must 需求沒有驗收條件，等於沒有「做完」的定義，而這種漏洞讀文件的人很難看出來，因為 AC-08 的文字明明就在講時區。

`chain` 檢查的是**編號對得上**，不是**內容對得上**。換一個不是唯一驗收的 AC 來弄錯：AC-07（不提案已經過去的時段）本來對 REQ-03，改成對 REQ-01「打一句話，系統回一張提案卡」，讀起來也說得通：

```bash
rm -rf $W/chain2 && mkdir -p $W/chain2 && cp -R artifacts $W/chain2/
sed -i '' 's/^| AC-07 | 不提案已經過去的時段 | REQ-03 |/| AC-07 | 不提案已經過去的時段 | REQ-01 |/' $W/chain2/artifacts/acceptance.md
uv run python scripts/trace.py chain --artifacts $W/chain2/artifacts | grep -E "FAIL|總計|AC-07"
```

```
  [OK  ] (c) acceptance.md 第 28 行 AC-07：REQ-01
總計：OK 51、FAIL 0
```

全綠。REQ-01 在 PRD 需求表裡，REQ-03 還有別的 AC 撐著，腳本看不出 AC-07 其實在驗「沒通過檢查的提案不出現」。內容對不對，要靠人讀、靠 Ch 20 的冷讀。

## 寫一條 AI 功能 AC 的步驟

把上面的做法收成一張清單（Ch 21 會把它包進 pm-prd skill）：

1. **從 B 規則與 REQ 出發**。每條 AC 都要說得出它驗的是哪條 REQ、依據哪條 B 規則；介面、後端與降級的 AC（AC-02、AC-19～AC-21、AC-23）沒有 B 規則，寫「—」。
2. **Given 寫具體狀態**：哪間房、哪天幾點已經被訂、現在幾點。共同的 Given（現在是 2026-12-02 14:05、行事曆是 `data/calendar.json`）寫在檔頭一次。
3. **When 用一句真實句子**，優先從有 gold 的請求裡挑，標出編號（P07、K15）。
4. **Then 先問「答案在哪個欄位」**：結構化欄位 → 不變條件；reply／question → 品質條件；不在模型輸出裡 → 降級情境。跨兩種就兩種都標。
5. **列出所有可以接受的結果**，不要只寫你心中最好的那一種。
6. **對每條不變條件問兩次「判得了嗎」**：評測時（有 gold）判得了嗎？正式環境（沒有 gold）判得了嗎？第二個答案是「不行」時，回頭改 PRD 的後端檢查表。
7. **寫上線後看什麼**：哪個指標、哪個事件；沒有就寫「後端呼叫紀錄」或「無」，不要假裝有。
8. **跑 `trace.py chain`**。

AI 可以在第 3、5 步幫忙：[ai_bdd Ch 29](../ai_bdd/29-example-mapping.md) 讓 Claude 當 tester，替每條規則找漏掉的例子，這招在這裡一樣好用。但第 4、6 步的判斷（這條交給誰判、正式環境判不判得了）和最後的簽字，是 PM 的。

## 對比與取捨

| 寫法 | 好處 | 壞處 | 什麼時候用 |
|---|---|---|---|
| 一條「提案要合適」 | 寫起來最快 | 判不了；每個人心中的「合適」不同 | 不要用 |
| 全部交給評審 | 一份判準管全部 | 把程式判得了的東西也交給會出錯的評審；每次都要付評審成本 | 輸出完全是自由文字、沒有結構化欄位時 |
| 全部寫成程式 | 便宜、穩定、可重跑 | 「只問一題」這種條件會被硬寫成數問號，判錯還自以為判得了 | 輸出完全結構化、沒有給人看的文字時 |
| **依答案所在的欄位拆三種（本章）** | 每條條件交給判得最準又最便宜的手段 | 要多維護兩套東西（程式與判準），而且要誠實標出「正式環境判不了」的那幾條 | 結構化欄位＋給人看的文字，像這個功能 |

## 踩雷集錦

1. **Then 寫 reply 的確切文字**：以為驗收要精確，就寫「reply 是『已為您提案……』」。輸出每次不同，這條永遠不過。精確要放在結構化欄位上（`start = 18:00`），文字只寫「要說出什麼」（reply 寫出換算），交給評審。
2. **用標點代替意思**：「只問一題」寫成「問號不超過一個」，K15 兩個問號問了四件事，K16 零個問號問了兩件事。看起來程式判得了的條件，先拿幾筆真實輸出試一次。
3. **把評測時才有的資料當成正式環境也有**：`grade.py` 判得出 P03 的設備錯誤，是因為 gold 寫了 `needs`。上線後沒有 gold，同一筆提案 `hard_checks` 回空清單。每條不變條件都要問兩次「判得了嗎」。
4. **以為每條 AC 都要 100% 通過**：AC 是判**每一筆輸出**的條件，不是上線門檻。測試集上的通過率要多少才能上線，是 Ch 33 的門檻表，而且要在看到結果之前寫好；PRD 第 5 節把兩件事分開寫。
5. **只寫模型的 AC，忘了系統**：模型做對了，使用者還是可能看到錯的東西（確認時剛被訂走、後端擋下了卻不說為什麼）。降級情境評的是系統，模型再好也省不掉。
6. **AC 對到看起來相關的 REQ**：AC-08 對到 REQ-05 讀起來很合理（都是時區），結果 REQ-04 沒有任何驗收。`trace.py chain` 抓得到編號錯，抓不到內容錯。

## 進階：再往深一層

- **不變條件可以寫成例子表**。AC-06 的三種情況（超過 20:00、整天、結束早於開始）在 Gherkin 裡適合寫成 Scenario Outline 加 Examples 表，每一列是一句話與預期的動作。測試集（[Ch 30](./30-test-set.md)）的每一題，其實就是這張表的一列加上 gold。
- **多輪追問沒有被涵蓋**。PRD 第 3.3 節規定追問最多 3 輪，可是 23 條 AC 和 prompt v1 的評測都是單輪。AC-17「不問已經講過的」在第二輪才真正有意思（使用者回答了，模型會不會再問一次）。這是已知限制，寫在 PRD 裡，不是遺漏。
- **PRD 的未解風險沒有 AC**。PRD 第 7 節第 7 點把「模型可能在回覆裡把其他使用者的姓名或預約時段告訴不相干的使用者」列為 Ch 10 留下的未解風險，acceptance.md 沒有為它寫 AC。這是 PM 的決定：頻率與嚴重度還不知道，先寫 AC 等於先猜。驗收情境不是越多越好，每多一條就多一份要維護、要判的東西。
- **後面會看到這些條件不夠**。Ch 28 會讀 100 筆 v1 的真實輸出，Ch 29 會把品質條件寫成評審判準，那時候會發現有些失敗沒有任何一條 AC 在管。在那之前先自己想一題：AC-16 交給評審的幾件事裡，有沒有哪一件其實不必讀懂文字也判得出來？
- **「忽略規則」是 prompt injection**。AC-14 是 OWASP LLM Top 10 的 LLM01 在這個功能上的具體樣子。它的 Then 有一句容易漏掉：「後端重驗不受任何指令影響」。注入擋不擋得住是模型的事，擋不住時使用者會不會受害是系統的事，和第五節的邏輯一樣。

## 動手練習

1. **P07 的邊界**：P07 的凍結輸出是 `clarify`，但帶著衝突的 Taipei 14:00–16:00。假設前端會拿 `clarify` 的 `date`、`start` 預填追問卡底下的表單，替這個情況寫一條 Given/When/Then（不用編正式的 AC 號碼），並決定它是不變條件、品質條件還是降級情境、交給誰判。
2. **再問一次「判得了嗎」**：對 AC-03（容量）做第三節的實驗：用 `hard_checks` 對 Seoul、6 人跑一次帶 `attendees`、一次 `attendees = 0`，對照 PRD 第 4 節「只在模型填了 attendees 時做得到」，寫下正式環境要怎麼補。
3. **再弄錯一處**：照第六節的做法另開一份乾淨的副本（`$W/chain3`；不要沿用 `$W/chain`，那份還留著 AC-08 的錯），把 AC-23 那一列整列刪掉，跑 `trace.py chain --artifacts $W/chain3/artifacts`。先預測它會不會 FAIL、FAIL 在哪一項，再跑。

<details>
<summary>練習 3 的提示</summary>

AC-23 是 REQ-02 的兩條 AC 之一（另一條是 AC-02）。刪掉一條、REQ-02 還有 AC-02 撐著，(c) 不會 FAIL。這正是 `chain` 的邊界：它只管「每條 REQ 至少一條 AC」，不管「每種失敗都有 AC」。要讓它 FAIL，得把 AC-02 也刪掉。

</details>

## 本章重點整理

- AI 功能的 Then 依「答案在哪個欄位」拆三種：結構化欄位是不變條件（程式判）、reply／question 是品質條件（評審判）、不在模型輸出裡的是降級情境（整合測試）。
- 每條不變條件都說得出是哪一個檢查：規則類在 `hard_checks`，對答案類拿 gold 比對；寫完先用已知會錯的輸出（v0 的 P03、K31～K33）試它有沒有牙齒。
- 評測時判得了不等於正式環境判得了：AC-04 的設備靠 gold，上線後 schema 沒有那個欄位，同一筆提案會被放行。
- 「只問一題」是意思上的單位，數問號會判錯（K15 兩個問號四件事、K16 零個問號兩件事）；品質條件先寫成 Given/When/Then，判準等讀過真實輸出再寫。
- AC 是判每一筆輸出的條件，不是上線門檻；可接受的結果要全部列出。
- `trace.py chain` 管編號，不管內容；一條 AC 對錯 REQ，可能讓另一條 REQ 失去驗收（AC-08 → REQ-05），也可能全綠（AC-07 → REQ-01）。

## 自我檢核

- [ ] 不看本章，拿 AC-11（只缺時長 → 先抓 60 分鐘）來說：它的 Then 哪一半是不變條件、哪一半是品質條件？各自由誰判？
- [ ] 同事說「設備檢查 `grade.py` 已經有了，上線後後端照抄就好」。你怎麼用一個實際的指令輸出說服他這行不通？
- [ ] 為什麼 acceptance.md 的品質條件不先編評審判準的號碼？如果現在就編，最可能出什麼問題？
- [ ] AC-22 為什麼不說是哪一條沒過、不帶房間？換成你負責的產品，有沒有哪個錯誤訊息說太多了？
- [ ] `grade.py` 判 P07 的 `clarify` 通過，判得對嗎？在什麼前端設計下，這個「對」會變成問題？
- [ ] 想一個你手上有 AI 輸出的功能，找出一條你以為程式判得了、其實要讀懂文字才判得出的條件。

## 延伸閱讀

- **[Introducing BDD](https://dannorth.net/blog/introducing-bdd/)** — Dan North（2006）
  - **讀哪裡**：「Requirements are behaviour, too」「BDD provides a “ubiquitous language” for analysis」「Acceptance criteria should be executable」三段
  - **學到什麼**：Given/When/Then 範本的原始出處，以及「驗收標準要能執行」的論證；本章把「能執行」拆成程式能執行與評審能執行兩種
  - **前提知識**：寫過單元測試更好讀
- **[Reference（Gherkin）](https://cucumber.io/docs/gherkin/reference/)** — Cucumber 官方文件（持續更新）
  - **讀哪裡**：Scenario、Given／When／Then、Background、Scenario Outline 與 Examples
  - **學到什麼**：AC 的共同 Given 就是 Background；AC-06 這種同一規則多個例子的不變條件適合寫成 Scenario Outline 加例子表
  - **前提知識**：無；讀過本 repo 的 ai_bdd 課程更好
- **[Specification by Example](https://www.manning.com/books/specification-by-example)** — Gojko Adzic，Manning（2011）
  - **讀哪裡**：第 7 章 Illustrating using examples、第 8 章 Refining the specification（[試讀 PDF 有目錄](https://manning-content.s3.amazonaws.com/download/0/e31349c-e7f9-457d-834d-3a29e71e9136/adzic_ch01.pdf)）
  - **學到什麼**：用具體例子而不是抽象描述寫規格；本章「When 用一句真實句子、Then 列出所有可接受結果」就是這兩章的做法
  - **前提知識**：知道什麼是驗收測試
- **[Error-Message Guidelines](https://www.nngroup.com/articles/error-message-guidelines/)** — Evan Sunwall、Tim Neusesser，Nielsen Norman Group（2023）
  - **讀哪裡**：Visibility、Communication、Efficiency 三組準則
  - **學到什麼**：錯誤要看得到、講人話、告訴使用者下一步；拿來檢查 AC-19～AC-23 的訊息與 AC-18 婉拒的下一步
  - **前提知識**：無
- **[Mitigate jailbreaks and prompt injections](https://platform.claude.com/docs/en/test-and-evaluate/strengthen-guardrails/mitigate-jailbreaks)** — Anthropic，Claude Platform Docs（持續更新）
  - **讀哪裡**：「Jailbreaks and direct prompt injection」、「Continuous monitoring」
  - **學到什麼**：使用者一句話裡夾帶「忽略規則」屬於直接注入；AC-14 是它在這個功能上的驗收寫法，Ch 30 的測試集要放這類題目
  - **前提知識**：無

AC 說的是每一筆輸出怎樣算對。上線之後我們看不到每一筆，只看得到使用者做了什麼；下一章把「做對了」翻成上線後量得到的數字。

→ [Ch 18 — 指標字典](./18-metrics-dictionary.md)

# Ch 25 — 工程交付文件

> **目標**：PRD v1.0、驗收情境、事件規格、原型與設計回饋都交出去了，下週一後端要開工。這一章寫一份**只加 PRD 沒有、RD 開工需要的**交付文件：詞彙表、領域模型與狀態、含異常的 EARS 需求、送給模型與從模型拿回的契約、prompt 與測試素材的版本位置、schema 變更提案與阻擋項、待決問題表（owner、期限）、起草／審查／簽核分工；再用 SDD Ch 43 的清單自查、接到 ai_bdd 的 Example Map，最後讓全新 context 的 Claude 冷讀新段落。你會看到冷讀抓到 PM 自己寫錯的一行：照原文實作，模型會看不到正在進行中的那一筆預約。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15。本章**沒有新的模型呼叫**；冷讀輸出來自凍結的 `runs/ch25_coldread`（2026-12-03，配方 P、`claude-opus-5-5`、Claude Code 2.1.333、`--tools "Read"`）。交付文件由作者（寫這門課的 Claude）扮演 PM 撰寫，**沒有 Claude 草稿**；回饋、請求與事件資料都是**合成**的。第四節借用 ai_bdd 的 `example_map.py`，用 `uv run --with pyyaml==6.0.4` 臨時裝 PyYAML。指令都在 `ai/ai_pm/lab/` 底下執行，輸出是作者實跑貼上的；只讀檔，會產生新檔的放在 `W=/tmp/aipm/ch25`。

## 為什麼需要這個？

到 Ch 24 為止，PM 交出了一整包東西：[prd.md](./lab/artifacts/prd.md) v1.0（第 1–9 節）、[acceptance.md](./lab/artifacts/acceptance.md)、[events.md](./lab/artifacts/events.md)、Ch 23 的[原型](./lab/artifacts/prototype/README.md)、Ch 24 的[設計回饋](./lab/artifacts/design-feedback.md)。後端工程負責人讀完，第一週就會問：

- 「情境要送哪些已存在的預約？PRD 說『從今天起一段期間』，那正在開的會算不算？」
- 「逾時那一輪拿不到 `usage`，`cost_usd` 記 0 還是空的？」
- 「schema 要加設備欄位，那我是等它定案，還是先開工？」
- 「後端檢查沒過，表單要帶什麼？K31『整天』被提成 08:00–20:00，照 PRD 帶進表單，使用者一按就違反 P1。」

這些答案有一部分早就約好要在這裡給。PRD 第 8 節有四條待解問題的期限寫「Ch 25 交付文件」（1、3、6、11）；PRD 的「明確不做」把 `cost_usd` 的價目換算交給這裡；Ch 20 第二輪冷讀的「不做」桶幾乎全是「交給 Ch 25」；Ch 23 原型做完才發現提案卡上有三樣東西 schema 給不出來；Ch 24 的設計回饋把 DF-02、DF-03／04、DF-10、DF-11、DF-12、DF-14 交給交付文件。如果不在開工前寫下來，RD 會照自己的猜測寫，猜錯的代價要到試點才看得到。

這一章交出 [handoff.md](./lab/artifacts/handoff.md)（交付版 HO-1.0，§0–§11）與它的冷讀紀錄 `runs/ch25_coldread/`。

## 先建立直覺：接力賽的交棒區

接力賽的成績，常常不是輸在誰跑得慢，而是輸在交棒：棒子交得太早、太晚、交在區外、口令沒對上、掉棒。所以每一隊都會把交棒這件事拆開來練：交什麼、在哪一段交、掉了怎麼辦。

```
  接力賽的交棒區                           工程交付文件（handoff.md）
  ──────────────                           ─────────────────────────
  只交一根棒子，不交前一棒的跑法           只寫 PRD 沒有、RD 開工需要的差額；PRD 寫過的用「PRD §n」指回去
  交棒區有起點和終點                       每個待決問題的期限掛在階段上：開工前、影子模式前、小群體顯示前
  接棒的人在棒子到之前就起跑               不擋開工：後端照 v1.0 schema 先寫；阻擋項 B-1 擋的是下一段（顯示）
  事先約好的口令與手勢                     詞彙表：同一個詞全文件只有一個意思（「提案」不是「預約」）
  掉棒的規則事先講好：誰撿、從哪裡接       Unwanted 需求：逾時、壞輸出、後端擋下，各走哪條退路、記什麼
  練習時請場邊的人看交棒有沒有減速         冷讀：全新 context 的讀者找出必須用猜的地方
```

這個類比在三個地方失準：

1. **棒子交了就在對方手上，文件交了不代表讀懂。** 這一章的冷讀抓到 PM 自己寫錯的一行，RD 照字面實作也不會察覺錯。交棒的成敗看得見，文件的交接要靠冷讀才看得出來。
2. **交完棒，前一棒就下場了；PM 不下場。** 待決問題裡有 PM 當 owner 的，簽核是 PM＋後端工程負責人一起簽，Part 7 之後這份文件還會出新版。
3. **接力只往前跑，交付文件會回流。** HO-1.0 補了 PRD 三處（之後要併回 PRD）、標了十條「AC 缺」要回 acceptance.md 補。交付文件同時也在替上游文件抓漏。

## 橋接：七段式 spec、spec review 清單與簽核分工已經講過

> 這一節的機制在 [SDD 練習 D](../spec_driven_development/practice-d-write-a-spec.md) 的「精確輸出」、[SDD Ch 43](../spec_driven_development/43-sdd-in-teams.md) 的「spec review 的 PR template」與 [ai_bdd Ch 29](../ai_bdd/29-example-mapping.md) 的「七、導入流程：誰起草、誰審、誰簽」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：**送給模型與從模型拿回的契約、模型失敗時的退路狀態、prompt 與測試素材的版本、schema 變更怎麼不卡住開工，以及每題都有 owner 與期限的待決問題表**。

SDD 練習 D 的七段是骨架，我們沿用詞彙表、領域模型、EARS 三段（G/W/T 已經在 acceptance.md；目標、成本與延遲的參考值（門檻留給 Ch 33）、排除項分別在 PRD 第 1、7、8 節）；SDD Ch 43 的 Spec Review Checklist 與 Definition of Ready 在第五節原樣拿來自查；ai_bdd Ch 29 的分工表在第四節把「agent 不可以」換成「Claude 不可以」。舊章節站在工程師的位置寫**確定性**功能：同樣的輸入一定得到同樣的輸出，測試紅了就是 bug。AI 功能多了一層：模型的輸出每次不同，有些規則只能用測試集的通過率看（Ch 17）。交付文件要把這兩層分開交代清楚。

## 一、只寫差額：交付文件比 PRD 多了什麼

[Ch 16](./16-ai-prd.md) 第一節畫過文件演進線：一頁需求 → PRD（只加一頁需求沒有的）→ 交付文件（只加 PRD 沒有、RD 開工需要的）。三份檔的長度（PRD 只算交給 RD 的第 1–9 節；第 10 節修訂紀錄是 Part 7 之後才寫的，冷讀時也刪掉了）：

```bash
wc -l artifacts/one-pager.md
sed '/^## 10\./,$d' artifacts/prd.md | wc -l
wc -l artifacts/handoff.md
```

```
      50 artifacts/one-pager.md
     232
     377 artifacts/handoff.md
```

（Ch 16 印的 238 行是含第 10 節的整份 prd.md。）交付文件比 PRD 還長，那它有沒有重抄 PRD？數一下它的編號與它指回 PRD 的次數：

```bash
uv run python - <<'EOF'
import re
t = open("artifacts/handoff.md", encoding="utf-8").read()
for p in ("HO-E", "HO-C", "HO-SC", "HO-Q"):
    ids = sorted(set(re.findall(rf"{p}\d+", t)))
    print(p.ljust(5), len(ids), ids[0], "～", ids[-1])
print("指回 PRD 的「PRD §n」：", len(re.findall(r"PRD §\d", t)), "處")
up = open("artifacts/prd.md", encoding="utf-8").read() + open("artifacts/acceptance.md", encoding="utf-8").read()
new = set(re.findall(r"\b(?:REQ|AC)-\d+", t)) - set(re.findall(r"\b(?:REQ|AC)-\d+", up))
print("新的 REQ／AC 編號：", sorted(new) or "無")
EOF
```

```
HO-E  24 HO-E01 ～ HO-E24
HO-C  6 HO-C1 ～ HO-C6
HO-SC 3 HO-SC1 ～ HO-SC3
HO-Q  16 HO-Q01 ～ HO-Q19
指回 PRD 的「PRD §n」： 29 處
新的 REQ／AC 編號： 無
```

這組數字就是「只寫差額」的樣子。交付文件自己的編號都帶 `HO-` 前綴，只在這份文件裡有效；**不新增 REQ 或 AC**：需求仍以 PRD 為準，找不到 AC 的標「AC 缺」，由 PM 回 acceptance.md 補。HO-Q 有 16 條、編號卻到 19，是因為 HO-Q01～Q11 沿用 PRD 待解問題的號碼（4、5、7 屬於驗證與設計，留在 PRD），之後新冒出來的從 12 往下編。這樣 RD 看到 HO-Q06 就知道它是 PRD 待解 6。

## 二、詞彙表、狀態與 EARS：異常比正常多

### 詞彙表：先把最容易混的詞分開

handoff.md 第 1 節的詞彙表，每個詞附「程式裡的名字」與「不要說」。最重要的三組（節錄）：

| 詞 | 定義 | 不要說 |
|---|---|---|
| 提案 | `action = propose` **而且**通過後端檢查、顯示在畫面上的回應 | 預約（還沒成立） |
| 退路 | 不顯示模型回應、改給表單入口的處理（逾時、錯誤、不合 schema、後端檢查沒過、追問上限）；**婉拒不是退路，是一種回應** | 降級（PRD 用過，本文件統一用退路） |
| 情境 | 附在使用者句子前面送給模型的「現在時間＋已存在的預約」 | prompt（prompt 指 system prompt） |

「提案」和「預約」分開，是因為 MET-01 數的是「預約」（EVT-11），把沒確認的提案算進去，指標就灌水。「退路」和「婉拒」分開，是因為婉拒會送 EVT-02、退路不送。

### 領域模型與狀態：名字要和紀錄的欄位對得上

第 2 節先畫實體：Tenant 有多個 Room 與 User，User 送出 NLRequest，一個 NLRequest 有多個 Turn（每一輪的遮蔽後輸入、情境、prompt 版本、原始輸出、後端檢查結果、成本），最多對到一筆 Booking；表單訂成的 Booking 不帶 `request_id`。接著是一個請求的狀態圖：`submitted → waiting → shown_proposal → confirming → booked`，以及五個不顯示模型回應的 `fallback_*`。圖下規定「狀態名去掉 `fallback_` 前綴就是呼叫紀錄的 `parse_status`」。這種一致性腳本查得出來；拿冷讀前的版本（`handoff_r0.txt`）和現在的版本各跑一次：

```bash
uv run python - <<'EOF'
import re
for f in ("runs/ch25_coldread/handoff_r0.txt", "artifacts/handoff.md"):
    t = open(f, encoding="utf-8").read()
    states = set(re.findall(r"fallback_([a-z_]+[a-z])", t)) - {"offered"}
    c5 = t.split("### HO-C5")[1].split("### HO-C6")[0]
    ps = set(re.findall(r"`(\w+)`", re.search(r"`parse_status`（([^）]*)）", c5).group(1))) - {"ok"}
    print(f)
    print("  狀態圖的 fallback_*：", " ".join(sorted(states)))
    print("  HO-C5 的 parse_status：", " ".join(sorted(ps)))
    print("  對不上：", " ".join(sorted(states ^ ps)) or "無")
EOF
```

```
runs/ch25_coldread/handoff_r0.txt
  狀態圖的 fallback_*： api_error backend clarify_limit schema timeout
  HO-C5 的 parse_status： api_error backend_rejected clarify_limit schema_invalid timeout
  對不上： backend backend_rejected schema schema_invalid
artifacts/handoff.md
  狀態圖的 fallback_*： api_error backend_rejected clarify_limit schema_invalid timeout
  HO-C5 的 parse_status： api_error backend_rejected clarify_limit schema_invalid timeout
  對不上： 無
```

冷讀前的版本，狀態圖叫 `fallback_schema`，呼叫紀錄叫 `schema_invalid`。RD 照圖寫狀態、照 HO-C5 寫紀錄，資料負責人用 `parse_status` 對狀態就對不起來。這是冷讀的 I9，詞彙表明明寫了「同一個詞只有一個意思」，PM 自己在兩節之間就破了。

### EARS：24 條裡 10 條是異常

第 3 節用 EARS 的五種句型寫 HO-E01～E24，每條對到 PRD 的 REQ。數一下句型與 AC 的覆蓋：

```bash
uv run python - <<'EOF'
import re, collections
t = open("artifacts/handoff.md", encoding="utf-8").read()
sec = t.split("## 3. EARS")[1].split("## 4.")[0]
rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in sec.splitlines() if l.startswith("| HO-E")]
print("HO-E 共", len(rows), "條")
print("句型：", dict(collections.Counter(r[1] for r in rows)))
print("AC 欄有「AC 缺」：", len([r for r in rows if "AC 缺" in r[4]]), "條")
print("AC 欄完全沒有 AC 編號：", [r[0] for r in rows if not re.search(r"AC-\d", r[4])])
EOF
```

```
HO-E 共 24 條
句型： {'Ubiquitous': 2, 'Event-driven': 7, 'State-driven': 2, 'Unwanted': 10, 'Optional': 3}
AC 欄有「AC 缺」： 10 條
AC 欄完全沒有 AC 編號： ['HO-E10', 'HO-E16', 'HO-E18', 'HO-E23', 'HO-E24', 'HO-E19', 'HO-E20', 'HO-E21']
```

Unwanted（「如果……，則系統應……」）是最大的一類。AI 功能的正常路徑只有幾條，出錯的方式卻很多：逾時、API 錯誤、輸出不合 schema、後端檢查沒過、追問到第 3 輪、連按兩次確認、空字串。PRD §6 只用一張表寫了退路；交付文件要把每一種寫成可以單獨測的一條，連「寫哪個 `parse_status`、送不送 EVT-02、表單帶什麼」都寫死。節錄兩條：

| 編號 | 需求（節錄） | AC |
|---|---|---|
| HO-E14 | 如果 `propose` 沒通過後端檢查，則系統應不顯示這筆提案，一律說「找不到符合條件的時段」；帶入日期，**只有在沒過的檢查不含 P1、R2、R3 時**才帶入開始與結束時間……；寫呼叫紀錄（`backend_rejected`），不送 EVT-02。 | AC-22 |
| HO-E18 | 如果模型的 `reply`、`question` 向使用者索取姓名或身分，則系統**仍照樣顯示**（v1.0 無法事前過濾）。 | AC 缺（HO-Q16） |

HO-E14 的時間條件來自 Ch 24 的 DF-12：K31「12/24 整天」被提成 08:00–20:00，照 PRD §6 原文帶入表單，預填值本身就違反 P1。這是交付文件**補 PRD** 的地方，所以第 0 節明列「補 PRD 的三處」以本文為準，其餘衝突仍以 PRD 為準（冷讀的 I1 指出：沒有這個例外，文件自己的衝突規則會讓最重要的補充失效）。HO-E18 寫成「照樣顯示」，是誠實寫出 v1.0 做不到的事。RD 不要自己加過濾器去攔：攔了，產品行為就在評測看不到的地方改變了。

## 三、契約與 schema 缺口：B-1 擋顯示、不擋開工

### HO-C1 與 HO-C6：送給模型的東西、每一輪的成本

第 4 節逐欄對照 Ch 10 的[資料分級欄位表](./lab/artifacts/data-classification.md)，寫出每一欄送不送、格式、來源。和 PRD 最大的差別在「來源」欄：PRD 說送什麼，交付文件說**從哪張表、用什麼條件撈**。這一欄就是冷讀抓到真錯的地方（第六節）。另外兩條規則：組法和評測時一樣（`scripts/run_feature.py` 的 `render_context`），正式路徑不得改格式，改了評測結果就不適用；「現在時間」取伺服器時鐘，不是 `claude -p` 注入的日期，也不加評測用的 NOW_NOTE（Ch 0）。HO-C2 的遮蔽沿用 `scripts/deid.py` 的規則層，每一輪（含追問的回答）都遮蔽。HO-C3～C5 各補一個 PRD 沒寫的界線：HO-C3 規定值的格式錯（日期 02-30、`24:00`）算 `schema_invalid`，格式對但違反規則（含房名大小寫不符）算 `backend_rejected`；HO-C4 列出提案卡每一格的資料來源，對方時區的時間與句子要求的設備「沒有來源」，這兩格就是下面 HO-SC 的由來；HO-C5 定呼叫紀錄每一輪一筆、唯一存原文的地方、30 天刪除。

`cost_usd` 的換算是 PRD 交給這裡的（HO-C6），三個決定：單價取自設定檔（v1.0 的 `claude-haiku-5-5` 每百萬 token 輸入 $0.10、輸出 $0.50，以 2026-11 官方價目為準）；**每一輪都算**，包括逾時、`schema_invalid`、`backend_rejected` 那幾輪，它們都花了錢；逾時拿不到 `usage` 時記 `null` 而不是 0，統計時另列筆數。記 0 會讓失敗越多、平均成本看起來越低。

### HO-SC：schema 變更提案

PRD 待解問題 1 的期限是「工程開工前（Ch 25）」。它的來歷要先交代：Ch 8 的 PoC 判「現在這個設計 no-go」，下一步寫「改設計後用同一組 10 題重跑」；Ch 11 的有條件 go 把「後端擋得下設備不符與時區算錯」列為條件 1。**那次重跑本課沒有執行**：設計沒改，重跑量到的還是同一個設計。設計要改的是 schema、後端與 prompt 版本，這一章用變更提案處理它；取代那次重跑的證據，是 Part 7 在更大題組上的評測。

| 編號 | 變更 | 後端拿它做什麼 |
|---|---|---|
| HO-SC1 | 新增 `requested_equipment`（`screen`／`video`／`whiteboard`；`propose` 必填） | `hard_checks` 的 `needs` 改用它 |
| HO-SC2 | 新增 `source_time` `{tz, date, start}` | 換算成台北時間比對，不一致記 `tz_mismatch`；也是提案卡對方時區那一欄的來源 |
| HO-SC3 | `attendees` 改成「句子講了才填」 | 不改型別、改 prompt（Ch 24 DF-02：P04 沒講人數，模型填了 1） |

加了欄位，後端到底驗到什麼？拿 Ch 23 原型的 P03 假資料（凍結的 `runs/poc_v0` 輸出，`booking_v0`），用 `grade.py` 的 `hard_checks` 試三種情況。`requested_equipment` 的值是**手寫的**，本課沒有 HO-SC1 版本的模型輸出：

```bash
uv run python - <<'EOF'
import json, sys
sys.path.insert(0, "scripts")
from grade import hard_checks
p03 = next(c for c in json.load(open("artifacts/prototype/fixtures.json", encoding="utf-8"))["cases"] if c["id"] == "P03")
o = p03["model_output"]
print(p03["text"], "→", o["room"], o["date"], o["start"], "–", o["end"])
print("房間設備：", json.load(open("data/calendar.json", encoding="utf-8"))["rooms"]["Taipei"]["equipment"])
for label, req in (("v1.0，schema 沒有這個欄位", []),
                   ("HO-SC1，模型填了 [video]", ["video"]),
                   ("HO-SC1，模型漏填（[]）", [])):
    print(f"{label}：", hard_checks(o["room"], o["date"], o["start"], o["end"], 0, req) or "通過")
EOF
```

```
紐約時間週四晚上 9 點，跟紐約視訊一小時 → Taipei 2026-12-04 10:00 – 11:00
房間設備： ['screen']
v1.0，schema 沒有這個欄位： 通過
HO-SC1，模型填了 [video]： ['missing_equipment']
HO-SC1，模型漏填（[]）： 通過
```

第一種和第三種情況是同一個呼叫（`needs` 都是空陣列），這正是重點：後端拿到的設備需求**也是模型抽出來的**。模型說要視訊、卻提了只有螢幕的房，抓得到；模型根本沒注意到「視訊」兩個字，和沒有這個欄位一樣。所以 HO-SC1 減少一類錯誤，不是消滅。這也是 Ch 14 給 REQ-03 的 Confidence 100% 要加註的地方：`grade.py` 攔得到 P03，靠的是 gold 的 `needs`；正式後端沒有 gold，要等 HO-SC1～3 才攔得到，而且只能驗模型自洽。

**決定與阻擋範圍**：後端檢查、退路、事件、呼叫紀錄、表單、提案卡都照 v1.0 的 schema 開工，`needs` 參數先傳空陣列、介面保留。**阻擋項 B-1** 擋的是試點從影子模式進入小群體顯示：影子模式不顯示給使用者，設備錯的提案不會造成傷害；一顯示，P03 這種錯就到使用者面前。代價也寫進文件：HO-SC1～3 都要改 prompt，prompt 一改就是新版本，之前依 v1 做的評測都要重跑。

### 版本識別：交付的是哪一份

第 5 節的表把 prompt、schema、確定性檢查、請求集的位置與「誰能改」列出來，prompt 與 schema 附 sha256 前 12 碼。這個識別碼要能被 RD 自己驗：

```bash
shasum -a 256 prompts/booking_v1.md schema/booking.schema.json | cut -c1-12,65-
```

```
ef38bea2218a  prompts/booking_v1.md
b32d13df587e  schema/booking.schema.json
```

和 handoff.md 第 5 節寫的一致。同一張表還有一句容易被跳過：到這份文件為止，有凍結評測的只有 `booking_v0`（Part 2），上線要用的 `booking_v1` 的評測在 Part 7。

## 四、待決問題、分工與 Example Map

### 待決問題表：每題有 owner，期限掛在階段上

```bash
uv run python - <<'EOF'
t = open("artifacts/handoff.md", encoding="utf-8").read()
sec = t.split("## 6. 待決問題表")[1].split("## 7.")[0]
rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in sec.splitlines() if l.startswith("| HO-Q")]
print("HO-Q 共", len(rows), "條；owner 或期限空白的：", [r[0] for r in rows if not (r[4] and r[5])] or "無")
for r in rows:
    if r[2] in ("PRD 待解 1", "PRD 待解 3", "PRD 待解 6", "PRD 待解 11"):
        head = r[3].replace("*", "").split("：")[0].split("；")[0].split("，")[0]
        print(f"  {r[0]}（{r[2]}）{head} → {r[5]}")
EOF
```

```
HO-Q 共 16 條；owner 或期限空白的： 無
  HO-Q01（PRD 待解 1）開工前的結論（本文決定） → 試點進入小群體顯示前（Ch 27）
  HO-Q03（PRD 待解 3）延期（PM 決定） → 影子模式開始前
  HO-Q06（PRD 待解 6）部分結案 → 影子模式開始前（影子模式本身可以量情境長度）
  HO-Q11（PRD 待解 11）結案 → 已結案 2026-12-03
```

PRD 期限寫「Ch 25」的四條，交付文件**每一條都要給個說法**，不能默默往後搬。四種說法都出現了：結案（Q11：呼叫紀錄只存遮蔽後的句子，理由是資料最小化）、部分結案（Q06：不顯示預約人時寫「（已預約）」，期間長度延期）、延期並寫理由（Q03：REQ 編號要重跑排序、人週要工程估，不是交付文件能單方面給的）、給出開工前需要的那個結論（Q01：「開工不等它」本身就是 PRD 要的開工前結論，加不加欄位則是 B-1）。冷讀的 I6 正是在問這件事：期限被往後移了，有沒有寫理由。期限寫「影子模式開始前」「小群體顯示前」而不寫日期，是因為 [Ch 27](./27-pilot-plan.md) 的試點計畫會把這些前提一條條列成進入各階段的條件。期限掛在階段上，誰也繞不過去。

### 分工：Claude 可以起草什麼、不可以做什麼

第 8 節沿用 ai_bdd Ch 29 的表，最後一欄改成「Claude 不可以」（節錄）：

| 產物 | 起草 | 簽核 | Claude 不可以 |
|---|---|---|---|
| 這份交付文件 | PM | PM＋後端工程負責人 | 簽核；簽核後改 HO-E 條文 |
| HO-SC1～3 schema 變更 | PM 提案 | 後端工程負責人＋PM | 直接改 `schema/` |
| 後端檢查（線上版） | RD（可用 Claude Code） | CI：和 `grade.py` 跑同一批請求，判定要一致 | 為了讓測試過而改規則或邊界 |
| 測試集與 gold | PM | PM | 寫或改 gold |

這份交付文件本身**沒有 Claude 草稿**，PM 依上游文件直接寫，唯一的模型呼叫是冷讀。Part 6 的 PM 工作呼叫都是用配方 P 直接做的、沒有用 skill，`pm-launch-pack` 是在建置途中才寫好的（[SKILL.md](./lab/skills/pm-launch-pack/SKILL.md) 的第 2 節是本章方法的摘要，但它的分工列寫「起草（AI）」、待決問題多一欄「不決定的後果」，和本章的做法不同）。你可以用 Ch 21 的 skill 來寫，對照時看格式差異，也想想下面「為什麼不請 Claude 起草」那一段。

### 接到 ai_bdd 的 Example Map

第 7 節把交付文件放上 Example Mapping 的四色卡：黃卡是 REQ、藍卡是 B 規則與 HO-E、綠卡是 AC 與帶 gold 的請求、紅卡是 HO-Q。文件裡的 REQ-03 那一角是用 [ai_bdd Ch 8](../ai_bdd/08-translation-sandwich.md)「四、example_map.yaml 與 example_map.py」的 YAML 格式寫的，標著「示意，沒有在本課 lab 實跑」。我們把它真的跑一次：從 ai_bdd Ch 8 取出腳本、從 handoff.md 取出 YAML，放進暫存目錄：

```bash
W=/tmp/aipm/ch25; mkdir -p $W
awk '/^`tools\/example_map.py`/{f=1;next} f&&/^```python/{g=1;next} g&&/^```/{exit} g{print}' ../../ai_bdd/08-translation-sandwich.md > $W/example_map.py
awk '/^```yaml/{f=1;next} f&&/^```/{exit} f{print}' artifacts/handoff.md > $W/req03.yaml
uv run --no-project --with pyyaml==6.0.4 python $W/example_map.py check $W/req03.yaml
sed -e 's/id: K31/id: k31_whole_day/' -e 's/id: P03/id: p03_video_screen_only/' $W/req03.yaml > $W/req03_fixed.yaml
uv run --no-project --with pyyaml==6.0.4 python $W/example_map.py check $W/req03_fixed.yaml | tail -1
```

```
$W/req03.yaml: 2 rules, 2 examples, 1 questions (1 open) -> NOT READY
  problem: example 'K31' in HO-E14: id must match ^[a-z][a-z0-9_]*$ (it becomes a pytest marker)
  problem: example 'P03' in B3-equipment: id must match ^[a-z][a-z0-9_]*$ (it becomes a pytest marker)
  problem: question HO-Q01 is open, owner 後端工程負責人＋PM (blocks B3-equipment): schema 要不要加 requested_equipment？
1 maps, 3 problems
1 maps, 1 problems
```

`NOT READY` 是預期中的：紅卡 HO-Q01 還開著，擋住「設備重驗」那條規則，這就是 B-1 用 Example Mapping 的語言再說一次。可是另外兩個 problem 是**參考解答自己的錯**：ai_bdd 的慣例是例子的 `id` 會變成 pytest marker，只能用小寫字母、數字與底線，`K31`、`P03` 不合格。標了「示意」的區塊沒人跑過，錯就留著。最後兩行指令在副本裡改名再跑，只剩 HO-Q01 那一個，它要等 B-1 有結論才會消失。

和 ai_bdd 的差別有兩點，照搬會出錯。第一，**AI 的行為規則不是每個例子都必須通過**：ai_bdd 的 rule 型情境紅了就是 bug；這裡 B 規則的例子是測試集的題目，看通過率與門檻（數字在 Ch 33）。能照 Example Mapping 寫成 pytest-bdd 情境的，只有不靠模型的部分：HO-E 的後端檢查、退路、事件、狀態轉移。第二，**journey 型對應原型的單一路徑**：Ch 23 的 `check_prototype.py` 走的「輸入 → 載入中 → 提案卡 → 確認」，就是正式前端 E2E 測試的起點。

## 五、自查與收件核對：SDD Ch 43 的清單和上游的「交給 Ch 25」

### Spec Review Checklist

第 9 節把 SDD Ch 43 的十項逐條填上結果與證據：

```bash
uv run python - <<'EOF'
import collections
t = open("artifacts/handoff.md", encoding="utf-8").read()
sec = t.split("## 9. 用 SDD Ch 43")[1].split("## 10.")[0]
rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in sec.splitlines()
        if l.startswith("| ") and not l.startswith("| 清單項") and not l.startswith("|---")]
res = lambda r: r[1].replace("*", "").split("（")[0]
print(len(rows), "項：", dict(collections.Counter(res(r) for r in rows)))
for r in rows:
    if res(r) != "通過":
        print(" ", res(r).ljust(4), r[0])
EOF
```

```
10 項： {'部分': 3, '通過': 6, '不通過': 1}
  部分   所有 user story 都有 EARS 格式的驗收條件
  部分   每條 acceptance criteria 可以獨立被測試
  部分   沒有模糊條件
  不通過  能被一個 sprint 完成嗎
```

自查的價值在「部分」與「不通過」，不在「通過」。「所有 story 都有 EARS」是部分：REQ-06（房名與城市）、REQ-09（最接近的替代）沒有 HO-E，因為它們是模型的行為，後端不做語意判斷，交給評測；冷讀之前這一格寫的是「通過」（I4）。「沒有模糊條件」是部分：逾時秒數、字數上限、情境期間還是設定值，但條文寫「設定值（HO-Q02）」，不寫「合理的時間」。「一個 sprint 做得完嗎」不通過：Must 工作量 19 人週（假設，KEY_NUMBERS §P），所以依阻擋關係拆三段：① 後端檢查＋退路＋呼叫紀錄＋事件（影子模式就需要）；② 提案卡、修改、確認（小群體顯示需要）；③ HO-SC1～3 與雙時區（看 B-1）。SDD Ch 43 的 Definition of Ready 要求 spec 裡沒有待澄清標記。交付文件的「AC 缺」與 HO-Q 都有 owner 與期限，但 HO-Q01 在小群體顯示前必須結案，否則第 ② 段的 story 不算 Ready。

### 收件核對：上游交給這裡的，接住了沒有

清單查的是文件**本身**夠不夠好，查不到「別人託付給它的事有沒有做」。Ch 20 的冷讀紀錄有好幾處寫「交給 Ch 25」，列出來：

```bash
uv run python - <<'EOF'
t = open("artifacts/cold-read-log.md", encoding="utf-8").read()
for l in t.splitlines():
    c = [x.strip() for x in l.strip().strip("|").split("|")]
    if l.startswith("| ") and c[0][:2] in ("1-", "2-") and "交給 Ch 25" in l:
        print(c[0], c[2][:40])
EOF
```

```
1-15 用哪份價目表換算、cache 怎麼計
1-20 「租戶設了行政窗口」這個設定存在嗎、按鈕導去哪
2-01 要逐字用 `booking_v1.md`，但手上沒有這個檔；「會議室」段落依租戶
2-02 token 換算成美元的價目與 cache 算法
2-03 遮蔽規則在 `scripts/deid.py`，拿不到；各類格式與替換標記
2-09 確認時重驗失敗、但原因不是「被訂走」時顯示什麼（使用者自己把時間改到 21:00
2-10 追問時 `reply` 和 `question` 都有，畫面顯示哪一個
2-13 租戶關閉開關的規格：放哪、誰能改、預設開或關、只藏前端還是後端也擋
2-15 後端呼叫紀錄要記哪些欄位、失敗類型代碼
2-17 沒顯示的回應算不算進 3 輪、`turn` 要不要加
2-18 讚與倒讚放在哪些卡片
```

逐條對照 handoff.md（作者對照的結果，不是腳本判的）：

| 接住了 | 接了一半 | 沒接住 |
|---|---|---|
| 1-15、2-02 → HO-C6；2-09 → HO-E15；2-10 → HO-E08；2-15 → HO-C5；2-17 → HO-E16 與詞彙表「輪」 | 1-20：Tenant 加了 `admin_contact`、HO-E22 有入口，按鈕導去哪沒寫；2-01：開工包附了 prompt，「會議室」段的產生規則沒寫；2-03：規則指回 `deid.py`，Ch 20 要求的「日期時間不得被當成電話遮掉」測試例沒寫；2-13：HO-E19 寫了後端也擋，預設開關與誰能改沒寫 | 2-18：讚與倒讚放哪些卡片，全文沒有提到 |

HO-1.0 沒有做這一步。冷讀碰到了其中兩處的一半（G18 問行政窗口欄位在哪、G19 問「會議室」段的格式），2-18、2-13 的預設與權限、2-03 的測試例、1-20 的按鈕去處都沒被問到：冷讀者手上沒有 cold-read-log.md，不會知道上游託付過什麼。2-18 影響 MET-06（倒讚率）怎麼解讀：分母是所有顯示的回應，沒放按鈕的卡片也算在裡面；而倒讚率是試點的停止條件之一。補法是從 HO-Q20 起開新的待決問題，或在下一版直接補條文；收件核對要排在冷讀**之前**，冷讀才能順便驗補上的段落。

## 六、冷讀新段落：PM 自己寫錯的那一行

交付文件的新段落沒有人讀過。用 Ch 20 的方法冷讀一次，這次讀者是「剛加入、下週一要開工的後端工程師」，工作目錄只放兩份文件與任務文字 `prompt.md`：冷讀前的交付文件（存成 `handoff_r0.txt`），以及**只有第 1–9 節**的 PRD v1.0（第 10 節是 Part 7 之後的修訂，冷讀者不該看到）。

指令在 `runs/ch25_coldread/command.sh`：配方 P、`--tools "Read"`、`--max-turns 10`，結果寫在回覆裡（沒有 Ch 20 那組 `acceptEdits` 旗標，冷讀者不需要寫檔）。任務文字（`prompt.md`）和 Ch 20 主要差在三處：除了「必須用猜的地方」，多問了「前後不一致」「契約與狀態的漏洞」「第一週做不下去的地方」三類；拿掉了「最多 20 處」的上限；讀不到的檔案「就當作你手上沒有，照實說它造成什麼影響，不要猜它的內容」。冷讀紀錄要釘住讀的是哪一版，順便看成本、數輸出、數 PM 的處理：

```bash
uv run python - <<'EOF'
import hashlib, json, re, collections
m = json.load(open("runs/ch25_coldread/MANIFEST.json", encoding="utf-8"))
x = m["result"]
print(m["started"], m["model"], m["claude_cli"].split()[0], "turns", x["num_turns"],
      "ms", x["duration_ms"], "usd", x["total_cost_usd"])
for i in m["inputs"]:
    got = hashlib.sha256(open(i["lab_path"], "rb").read()).hexdigest()
    print(" ", i["as"], i["lab_path"], "OK" if got == i["sha256"] else "DIFF")
r = open("runs/ch25_coldread/result.md", encoding="utf-8").read()
sec = lambda a, b: r.split(a)[1].split(b)[0]
counts = {
    "必須用猜的（G）": len(re.findall(r"^\| G\d+ \|", r, re.M)),
    "前後不一致（I）": len(re.findall(r"^\*\*I\d+\.", r, re.M)),
    "契約與狀態的漏洞": len(re.findall(r"^\d+\. \*\*", sec("## 4.", "## 5."), re.M)),
    "第一週做不下去": len(re.findall(r"^\d+\. ", sec("## 5.", "**最需要先問"), re.M)),
}
print("　".join(f"{k} {v}" for k, v in counts.items()))
h = open("artifacts/handoff.md", encoding="utf-8").read().split("## 11.")[1].split("## 審查紀錄")[0]
rows = [l.strip().strip("|").split("|") for l in h.splitlines()
        if l.startswith("| ") and not l.startswith("| 冷讀項") and not l.startswith("|---")]
print("PM 的處理表", len(rows), "列：", dict(collections.Counter(c[-1].strip().split("（")[0] for c in rows)))
EOF
```

```
2026-12-03T01:54:25+08:00 claude-opus-5-5 2.1.333 turns 3 ms 179604 usd 0.6406839
  handoff.md runs/ch25_coldread/handoff_r0.txt OK
  prd.md runs/ch25_coldread/prd_v1_0_s1-9.txt OK
必須用猜的（G） 21　前後不一致（I） 12　契約與狀態的漏洞 19　第一週做不下去 11
PM 的處理表 32 列： {'改文件': 26, '待決': 4, '不改': 2}
```

三分鐘、等值約 0.64 美元（`claude -p` 回報的等值金額，以 2026-11 官方價目為準）。一列處理可能合併好幾個冷讀項，所以 32 列對不上 63 項。三句話重述和 PM 的意圖一致，連「B-1 擋的是小群體顯示、不擋開工」都說對了。分桶和 Ch 20 相同：改文件、待決（附 owner 與期限）、不改（寫理由）。

### G7：一個 PM 自己看不出來的錯

冷讀輸出的 G7（`runs/ch25_coldread/result.md`，摘錄）：

> `HO-C1` #4（情境的預約範圍）｜照字面「開始時間不早於現在」｜現在 14:05 的話，14:00–15:00 那筆正在進行的預約會被排除。模型看不到它，可能提 14:30 那間房。如果後端 R1 拿完整行事曆比對，會擋下來，使用者看到「找不到符合條件的時段」，但其實是情境漏給造成的。（略：同一格最後一句說手上沒有 `render_context`、無法確認實際篩法；最後一欄「應該問誰」是後端工程負責人）

HO-C1 #4 的「來源」欄，冷讀前（`handoff_r0.txt`）寫「開始時間不早於現在」，冷讀後改成「結束時間晚於現在（正在進行的那筆也要送，否則模型會提一個後端 R1 會擋下的時段）」。冷讀者舉的 14:00–15:00 是它自己假設的例子。示範租戶的行事曆裡真的有一筆，用兩種條件各撈一次今天的預約，再拿後端檢查驗一筆**手寫的**提案（不是模型輸出）：

```bash
uv run python - <<'EOF'
import json, sys
sys.path.insert(0, "scripts")
import grade
cal = json.load(open("data/calendar.json", encoding="utf-8"))
now_d, now_t = cal["now"].split("T")
today = [b for b in cal["bookings"] if b["date"] == now_d]
r0  = [b for b in today if b["start"] >= now_t]   # 冷讀前：開始時間不早於現在
fix = [b for b in today if b["end"] > now_t]      # 冷讀後：結束時間晚於現在
print("現在：", now_d, now_t)
for name, keep in (("冷讀前", r0), ("冷讀後", fix)):
    print(name, "今天送進情境的：", [f"{b['room']} {b['start']}–{b['end']}" for b in keep])
print("只差在：", [f"{b['room']} {b['start']}–{b['end']}（{b['by']}）" for b in fix if b not in r0])
print("手寫提案 Tokyo 15:00–16:00 的後端檢查：", grade.hard_checks("Tokyo", now_d, "15:00", "16:00", 0, []))
EOF
```

```
現在： 2026-12-02 14:05
冷讀前 今天送進情境的： ['Taipei 15:00–16:00']
冷讀後 今天送進情境的： ['Taipei 15:00–16:00', 'Tokyo 14:00–17:00']
只差在： ['Tokyo 14:00–17:00（Carol）']
手寫提案 Tokyo 15:00–16:00 的後端檢查： ['R1_conflict']
```

14:05 時，Carol 的 Tokyo 14:00–17:00 正在進行。照冷讀前的條文，它不會出現在情境裡。假設使用者說「現在找一間有視訊的房開一小時」（示意，不是凍結的請求）：在模型看到的行事曆上，Tokyo 今天下午是空的，而 Tokyo 是三間裡唯一有視訊的房。如果模型提了 Tokyo，後端拿完整的預約表驗，會擋下來，使用者看到「找不到符合條件的時段」，而且是情境漏給造成的。「模型會提那個被漏掉的時段」是冷讀者的預測，本課沒有凍結輸出證明它；情境會漏、後端會擋，則是上面兩行確定性的結果。

兩件事要分清楚。第一，**本課的評測不受影響**：`run_feature.py` 的 `render_context` 把行事曆裡 16 筆預約全部送出，沒有任何過濾；錯的是交付給正式後端的契約。第二，這個錯 PM 自己讀不出來。Ch 10 的欄位表寫的是「不送過去的」，沒說「過去」看哪一端；PM 轉成條件時選了「開始時間」，自己重讀時不覺得有問題。

改完之後**沒有再冷讀第二輪**：作者這一步只跑了一次（兩輪的做法 Ch 20 示範過），PM 對照冷讀清單逐條核過，第二輪冷讀列為簽核前的建議動作，由後端工程負責人做，他就是真正的冷讀者。Ch 20 說它最後兩處更正（1-10、1-20）會在這裡一起驗：1-10 變成 HO-Q11 結案，1-20 變成 HO-E22 與 `admin_contact`；但這一輪冷讀者手上沒有 Ch 20 的紀錄，驗到的是「現在的寫法讀得懂」，驗不到「當初的更正是對的」。

## 底層機制：「過去的預約」是一個區間問題

R1 說同一間房的時段不能重疊，區間是半開的 `[start, end)`。後端判衝突的條件（`grade.py` 的 `conflicts`）是：

```
提案 [ps, pe) 和既有預約 [bs, be) 衝突  ⇔  ps < be  且  bs < pe
```

情境要送的，是「可能和任何一個未來提案衝突」的預約。未來的提案都滿足 `ps ≥ now`。把它代進去：`be ≤ now` 的預約，因為 `ps ≥ now ≥ be`，第一個條件永遠不成立，任何未來提案都撞不到它；`be > now` 的預約，從現在到它結束之間還有一段，一筆從那段時間開始的提案就會撞上。所以正確的條件**由 R1 推出來**，是「結束時間晚於現在」，不是憑語感選的。

```
時間軸     14:00        14:05(now)              17:00
Tokyo      [============|=======================)      Carol，正在進行
冷讀前     開始 14:00 < 14:05 → 不送               ← 漏了
冷讀後     結束 17:00 > 14:05 → 送
```

同一個詞「過去」在系統裡有兩個用法，端點不同：後端的「不是過去的時段」檢查的是**提案的開始時間**（`grade.py` 的 `in_the_past` 比的是 `(date, start)`），因為開始時間已經過了的會議訂了也沒用；情境過濾看的是**既有預約的結束時間**，因為還沒結束的會議仍佔著房間。交付文件把自然語言寫成條件時，要問「這個條件是替哪一條規則服務的」，從那條規則推端點。

## 對比與取捨

| 做法 | RD 拿到什麼 | 會出什麼事 |
|---|---|---|
| 只交 PRD | 要做什麼、行為規則 | 契約、狀態、設定值全靠 RD 猜；PRD 自己的「交給 Ch 25」沒人接 |
| PRD＋開會口頭說明 | 當下的答案 | 沒有編號與 owner，三週後沒人記得；新進的人拿不到 |
| 把 PRD 擴寫成交付文件 | 一份很長的文件 | 兩個版本互相漂移；改一邊忘另一邊 |
| **只寫差額的交付文件（本章）** | 詞彙表、狀態、HO-E、契約、版本、待決表 | 要維護「補 PRD」的例外與回流；漏接上游託付（2-18） |

**為什麼不請 Claude 起草交付文件？** 交付文件的內容大半是**決定**：逾時記 `null` 還是 0、只存遮蔽後的句子、B-1 擋顯示不擋開工、HO-E14 補 PRD。草稿會替每個空格填一個看起來合理的預設值，PM 要逐條分辨哪些是決定、哪些是猜測，這比自己寫還費力；而且草稿填的「合理預設」正是冷讀要找的那種東西。Claude 適合放在讀者的位置。

**為什麼不等 schema 定案再開工？** 等的代價是第 ① 段（後端檢查、退路、呼叫紀錄、事件）全部停擺，而這一段不管 schema 加不加欄位都要做，影子模式要的也就是它。把阻擋範圍縮到「真正會傷到使用者的那一步」，是交付文件最值錢的一句話。

## 踩雷集錦

1. **把 PRD 重抄一遍**：抄了就有兩個版本，衝突時誰為準？handoff.md 的做法是 29 處「PRD §n」指回去，衝突一律以 PRD 為準，只有明列的三處例外。沒有那三處例外，HO-E14 的補充會被自己的衝突規則抵銷（I1）。
2. **詞彙表寫了，自己沒遵守**：`fallback_schema` 和 `schema_invalid`、「送出預約」和「確認預約」。詞彙表要用腳本對一次狀態名與欄位值，不要只靠讀。
3. **把自然語言直接翻成條件**：「不送過去的預約」被寫成「開始時間不早於現在」，漏掉正在進行的會。從它服務的規則（R1）推端點。
4. **「AC 缺」不列出來**：沒有 AC 的條文 QA 不會寫測試，最後變成沒人驗的行為。標「AC 缺」並集中成一條待決（HO-Q16），owner 是 PM＋QA。
5. **阻擋項不寫阻擋範圍**：只寫「schema 是阻擋項」，RD 會以為整個專案停擺。寫清楚擋哪一個階段、為什麼是那個階段。
6. **只做自查清單，不做收件核對**：SDD Ch 43 的清單全過，也查不出上游託付的 2-18 被漏掉。

## 進階：交付之後

- **租戶開關就是 feature toggle。** `nl_enabled` 是試點前提，B-1 擋在影子模式與小群體顯示之間，兩者都要靠開關實作；延伸閱讀的 Feature Toggles 一文把開關分成四類，並談開關用完要拆。2-13 留下的「預設開或關、誰能改」用它的分類回答會比較快。
- **決策要留紀錄。** HO-SC 的「不擋開工、擋顯示」、HO-Q11 的「只存遮蔽後」，都可以寫成一筆架構決策紀錄（Architecture Decision Record，ADR）：Context、Decision、Status、Consequences。B-1 有結論那天，就是那筆紀錄的 Status 變更。
- **交付文件會出新版。** Part 7 的錯誤分析會讀 v1 的真實輸出，讀完可能要修訂 PRD 與這份文件；到時候以有日期的 PRD 修訂為準（[Ch 29](./29-failure-taxonomy-criteria.md) 會寫第一次修訂），交付文件跟著出新版；本課沒有寫那一版交付文件。HO-1.0 這個版本號，就是為了讓試點計畫與評測說得出「依據的是哪一版」。
- **讓 CI 盯住契約。** 第 8 節要求線上版後端檢查和 `grade.py` 跑同一批請求、判定一致；同樣的做法可以用在情境：正式後端組出的情境和 `render_context` 對同一份行事曆逐字比對。G7 這種錯，在這個測試裡會變成一行 diff。

## 動手練習

1. **補上沒接住的**：替 2-18（讚與倒讚放哪些卡片）寫一條 HO-E 或一條 HO-Q。提示：先讀 events.md 的 EVT-07 與 metrics.md 的 MET-06 定義，問自己分母是什麼。
2. **你的情境條件**：示範租戶的 `office_hours` 是 08:00–20:00。如果「現在」是 19:50，HO-C1 #4 照現在的條件會送哪些今天的預約？用第六節的腳本改 `now_t` 驗證（在副本裡改，別改 `calendar.json`）。
3. **EARS 句型練習**：HO-Q14 問「逾時後使用者手動重送，算同一個請求還是新的」。假設 PM 決定算新請求，寫成一條 Event-driven 的 HO-E，並寫出它對到哪個 REQ、有沒有 AC。
4. **冷讀第二輪（選做，會呼叫模型）**：在 `$W/round2/` 放 `sed '/^## 11\./,$d' artifacts/handoff.md` 切出的交付文件（第 11 節是上一輪的冷讀結果，留著就不是冷讀）與 `sed '/^## 10\./,$d' artifacts/prd.md` 切出的 PRD，分別存成 `handoff.md`、`prd.md`（`prompt.md` 認的是這兩個檔名），照 `runs/ch25_coldread/command.sh` 的旗標與 `prompt.md` 再跑一次（做法同 Ch 20 動手練習 4）。你的輸出一定和凍結的不同；比的是 G7、I1、I9 還在不在，新的問題長在哪些修補旁邊。

<details>
<summary>練習 2 的提示</summary>

條件是「結束時間晚於現在」，所以 19:50 時，今天結束在 19:50 之後的預約都會送。示範行事曆裡今天最晚的一筆是 Tokyo 14:00–17:00，19:50 時它已經結束，所以今天一筆都不送。這是對的：19:50 以後只剩 10 分鐘可訂，任何提案都撞不到 17:00 結束的會。

</details>

## 本章重點整理

- 交付文件只寫 PRD 沒有、RD 開工需要的差額：詞彙表、狀態、含異常的 EARS、契約、版本位置、schema 變更提案、待決問題表、分工；PRD 寫過的用「PRD §n」指回去，不新增 REQ 或 AC。
- AI 功能的 EARS 裡，異常（Unwanted）是最大的一類；每一種失敗都要寫死狀態、紀錄、事件與表單帶什麼。
- 契約要寫到「從哪張表、用什麼條件撈」；條件從它服務的規則推出來（「結束時間晚於現在」由 R1 推得）。
- schema 變更寫成提案與阻擋項：B-1 擋小群體顯示、不擋開工。加了欄位，後端驗到的是模型自洽，不是模型對。
- PRD 期限在這裡的待決問題，每一條都要給說法：結案、部分結案、延期附理由，或給出開工前需要的那個結論。
- 自查清單查文件本身，收件核對查上游託付；冷讀查讀者會猜什麼。三者互不取代，HO-1.0 漏了收件核對。
- 冷讀抓到 PM 自己的真錯（G7）；本課評測不受影響，錯的是交付給正式後端的契約。

## 自我檢核

- [ ] 不看本章，說出 handoff.md 和 PRD 衝突時以誰為準，以及那三處例外為什麼要明列。
- [ ] HO-Q 有 16 條，編號卻到 19。為什麼這樣編？
- [ ] 用 R1 的衝突條件推一次：為什麼情境要送「結束時間晚於現在」的預約，而不是「開始時間不早於現在」？
- [ ] P03 的三種情況裡，哪兩種結果相同？這說明 HO-SC1 能驗到什麼、驗不到什麼？
- [ ] B-1 為什麼擋在「影子模式進入小群體顯示」，而不是擋在開工？
- [ ] 第 7 節的 YAML 跑 `example_map.py` 得到三個 problem。哪一個是預期中的，另外兩個是什麼錯？
- [ ] 你手上的交付文件，有沒有一句「不送過去的資料」這種沒有端點的話？

## 延伸閱讀

- **[Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)** — Anthropic，Claude Platform Docs（持續更新）
  - **讀哪裡**：「How it works」與「Important considerations」底下的「JSON Schema limitations」「Invalid outputs」
  - **學到什麼**：正式路徑用 `output_config.format` 一次拿到合乎 schema 的 JSON；「Invalid outputs」對應 HO-E13 的 `schema_invalid` 退路，HO-SC1～3 加欄位前要先看 schema 的限制
  - **前提知識**：JSON Schema
- **[Documenting Architecture Decisions](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions)** — Michael Nygard，Cognitect 部落格（2011）
  - **讀哪裡**：全文，重點是 Context、Decision、Status、Consequences 四欄
  - **學到什麼**：HO-SC 的「不擋開工、擋顯示」與 HO-Q11 都是決策；寫成這四欄，B-1 有結論時就是一次 Status 變更
  - **前提知識**：無
- **[Feature Toggles (aka Feature Flags)](https://martinfowler.com/articles/feature-toggles.html)** — Pete Hodgson，martinfowler.com（2016）
  - **讀哪裡**：「Categories of toggles」四類與「Managing the carrying cost of Feature Toggles」
  - **學到什麼**：租戶關閉開關（HO-E19）與影子模式、小群體顯示的切換靠什麼實作；回答 2-13 留下的預設值與權限問題
  - **前提知識**：寫過程式、知道設定檔與部署的概念

交付文件寫完，RD 知道要做什麼、怎麼做；可是誰來付這 19 人週？下一章把同一個功能寫成給老闆看的一頁提案，用每次成功任務的成本推月成本、算兩種 ROI，然後請 Claude 扮財務主管挑出最站不住的數字。

→ [Ch 26 — 一頁商業提案](./26-business-proposal.md)

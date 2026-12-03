# Ch 2 — 貫穿案例與練習資料：一句話訂會議室

> **目標**：說得出全課案例的產品、示範租戶、三間會議室、規則與 AI 功能的三種回應；知道 `lab/data/` 底下每一份練習資料是什麼、怎麼合成、哪一章會用、編號怎麼給；最後替自己建一個 PM 工作資料夾：原始檔（raw）、去識別版（deid）、私密對照（private）、產出（outputs）分層放好，決定哪些檔案可以交給 Claude、哪些可以放進 claude.ai 的 Project。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0），uv 0.13.1，Python 3.12.15，sqlite3 3.51.0。本章**沒有任何模型呼叫**，也不引用凍結 run 的模型輸出；所有指令都在 `ai/ai_pm/lab/` 底下執行、只讀資料檔或寫到暫存目錄 `W=/tmp/aipm/ch02`，輸出是作者實跑貼上的，你跑出來內容應該相同（欄寬空白、`wc` 的排版、SQLite 版本可能不同）。資料全部是**合成**的。

## 為什麼需要這個？

你是一套會議室預約 SaaS 的 PM。這門課要從使用者回饋開始，一路評估、規格化、驗證一個 AI 功能「一句話訂會議室」：使用者打一句中文，系統替他提出一筆預約。要不要做、做到哪裡，是 Part 1 到 Part 3 的工作；這一章不做任何判斷。

在打開 Claude 之前，你桌上已經有一堆東西：客服信、業務拜訪紀錄、App 裡的回饋、示範客戶的行事曆、產品事件資料庫、一批測試句子。接下來每一章都會有人問：「你說客戶常抱怨這件事，是哪個檔案的哪幾則？」「你貼給 Claude 的那份去識別過了嗎？」「這個數字我能自己重算嗎？」答不出來，後面每一份產出都站不穩。這章交出三樣東西：一張**案例卡**（之後每次請 Claude 幫忙都附上）、一份**資料清單**（每個檔案是什麼、怎麼來的、誰會用），和一個**分好層的工作資料夾**，讓「拿錯檔案」這件事在送出去之前就被擋下來。

## 先建立直覺：實驗室冰箱的樣本標籤與分層

想像一間做臨床檢驗的實驗室。冰箱不是隨手亂塞的：冷凍層放剛收進來的原始樣本，只取不改；冷藏層放處理過的分裝樣本，上面只貼編號，看不到是誰的；受試者名冊與「編號 ↔ 姓名」對照表鎖在另一個櫃子裡，鑰匙只有負責人有。每一管都貼標籤：編號、日期、批次、處理到哪一步。工作台上只會出現冷藏層的分裝樣本。PM 的資料夾可以照同一個邏輯分層：

```
  實驗室                                     PM 工作資料夾
  ──────                                     ─────────────
  上鎖的櫃子：名冊、編號↔姓名對照表   ──▶   vault/private/：名冊、代號對照表、替換紀錄
  冷凍層：原始樣本，只取不改          ──▶   vault/raw/：原始回饋，一字不改
  冷藏層：處理過、只剩編號的分裝      ──▶   work/deid/：去識別版，可以交給 Claude
  工作台與記錄本：今天的實驗與結果    ──▶   work/outputs/：Claude 的草稿、人定案的產物
  樣本標籤：編號＋日期＋批次＋狀態    ──▶   回饋編號 FB-xx、批次名、層、日期與版本
```

這個類比在兩個地方會失準：
1. **樣本只有一管，檔案可以無限複製。** 冰箱的分層靠「東西放在哪一層」就夠了；檔案一被貼進對話、上傳到 Project、拖進信件，就是多了一份放在別人機器上的副本。所以 PM 的分層不能只靠資料夾名字，要靠「Claude 讀得到哪個資料夾」來守：原始檔與對照表根本不放在 Claude 的工作目錄裡。
2. **實驗室的樣本編號全館唯一，我們的去識別代號不是。** 第五節會看到，batch1 的「人員A」和 batch2 的「人員A」是不同的人。標籤只在同一批裡有意義，混批就會出錯。

## 橋接：會議室領域與 Projects 已經講過

> 這一節的機制在 [ai_bdd Ch 1](../ai_bdd/01-course-map.md) 的「貫穿全課的範例：會議室預約」與 [AI 應用 Ch 3](../ai_applications/03-claude-app.md) 的「Projects:把 context 留在對話外」「Project Knowledge 的限制」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：**這門課的練習資料從哪來、怎麼分層與命名、哪一層可以交給 Claude**。

ai_bdd Ch 1 定下了會議室領域：三間房、三個人、R1–R4 與半開區間；我們照用，再加上容量、設備、單筆 4 小時上限與固定的「現在」，因為 AI 功能要從一句話推出這些東西。AI 應用 Ch 3 說 Project 是長期的 context 容器、knowledge 要少量精選；它沒談 PM 的素材本身：回饋欄位怎麼定、原始檔和去識別版怎麼分開、哪些檔案根本不該上傳。repo 裡也還沒有任何一份使用者回饋資料集。

## 一、案例：預約系統、北辰設計、三間房

案例的設定全課一致（人物沿用 ai_bdd 的 Alice、Bob、Carol）：

| 項目 | 內容 |
|---|---|
| 產品 | 會議室預約 SaaS，賣給中型公司；本課不取品牌名，稱「預約系統」（虛構） |
| 示範租戶 | 北辰設計（虛構），台北辦公室，時區 Asia/Taipei（UTC+8） |
| 規則 | R1 同一間房時段不重疊，半開區間 `[start, end)`；R2 結束晚於開始；R3 只能訂 08:00–20:00；R4 只有預約人能取消；產品政策 P1：單筆最長 4 小時 |
| 「現在」 | 功能呼叫的情境一律固定為 2026-12-02（星期三）14:05 台北時間 |
| AI 功能 | 一句話訂會議室，代號 **NLB**（natural-language booking） |

房間、規則與「現在」寫在 `data/calendar.json`，輸出格式寫在 `schema/booking.schema.json`。先讀一次：

```bash
# 在 ai/ai_pm/lab/ 底下
uv run python - <<'EOF'
import json
from datetime import datetime
from zoneinfo import ZoneInfo
cal = json.load(open("data/calendar.json", encoding="utf-8"))
print(cal["tenant"], cal["timezone"], "｜現在", cal["now"], cal["now_weekday"], "｜可訂", "–".join(cal["office_hours"]),
      "｜單筆上限", cal["max_booking_minutes"], "分鐘｜已存在的預約", len(cal["bookings"]), "筆")
for name, r in cal["rooms"].items():
    print(f"  {name:7}{r['capacity']:>3} 人  {'、'.join(cal['equipment_names'][e] for e in r['equipment']) or '無'}")
now = datetime.fromisoformat(cal["now"]).replace(tzinfo=ZoneInfo(cal["timezone"]))
for city, tz in [("東京", "Asia/Tokyo"), ("首爾", "Asia/Seoul"), ("倫敦", "Europe/London"), ("紐約", "America/New_York")]:
    local = now.astimezone(ZoneInfo(tz))
    print(f"  台北 14:05 = {city} {local:%m-%d %H:%M}（{(local.utcoffset() - now.utcoffset()).total_seconds() / 3600:+.0f} 小時）")
s = json.load(open("schema/booking.schema.json", encoding="utf-8"))
print("schema 必填", s["required"], "｜action", s["properties"]["action"]["enum"], "｜多餘欄位",
      "不允許" if s["additionalProperties"] is False else "允許")
print("  選填", [k for k in s["properties"] if k not in s["required"]])
EOF
```

```
北辰設計（虛構） Asia/Taipei ｜現在 2026-12-02T14:05 星期三 ｜可訂 08:00–20:00 ｜單筆上限 240 分鐘｜已存在的預約 16 筆
  Taipei   6 人  螢幕
  Tokyo   12 人  視訊設備、白板
  Seoul    4 人  無
  台北 14:05 = 東京 12-02 15:05（+1 小時）
  台北 14:05 = 首爾 12-02 15:05（+1 小時）
  台北 14:05 = 倫敦 12-02 06:05（-8 小時）
  台北 14:05 = 紐約 12-02 01:05（-13 小時）
schema 必填 ['action', 'reply'] ｜action ['propose', 'clarify', 'decline'] ｜多餘欄位 不允許
  選填 ['room', 'date', 'start', 'end', 'attendees', 'assumptions', 'question']
```

時差用 `zoneinfo` 算，不靠記憶：12 月倫敦、紐約都不是夏令時間，夏天這兩個數字會變。「現在」要釘死，是因為「明天」「下週三」「半小時後」都相對於現在；不釘死，同一句話今天和明天的正確答案不同，標準答案寫不出來，兩次實跑也沒辦法比。

三種回應：`propose` 是一筆預約提案，使用者按確認才成立（示意：「12/4 10:00–11:00 Taipei，5 人，要幫你訂嗎？」）；`clarify` 只問一個問題（示意：「你想訂哪一天？」）；`decline` 婉拒並說明可以怎麼做（示意：「我只能訂會議室，機票請用差旅系統。」）。三句都是作者寫的示意，不是凍結輸出。`propose` 不是「已經訂好」：模型提出、使用者確認、後端寫入，為什麼這樣切，Ch 7 會從能力邊界講。

## 二、房間用城市命名：刻意留下的歧義

三間會議室叫 Taipei、Tokyo、Seoul，偏偏都在台北辦公室。這是從 ai_bdd 沿用的名字，對 AI 功能來說卻是一個好用的教學歧義：使用者說的「東京」可能是房間、時區、與會者，甚至是目的地。請求資料裡有幾句專門考這件事：

```bash
uv run python - <<'EOF'
import json
want = {"P05", "K38", "K40"}
for f in ["poc_10", "cost_20", "cost_hard_20"]:
    for line in open(f"data/requests/{f}.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if r["id"] in want:
            g = r["gold"]
            print(r["id"], r["text"])
            print("   ", {k: v for k, v in g.items() if k != "why"})
            print("    why:", g["why"])
EOF
```

```
P05 跟東京同事開會，東京時間後天上午 11 點，訂 Taipei 一小時，5 個人
    {'action': 'propose', 'date': '2026-12-04', 'start': '10:00', 'end': '11:00', 'rooms': ['Taipei'], 'min_capacity': 5}
    why: 同一句裡的「東京」有三種意思：「跟東京同事」是參與者、「東京時間」是時區，房間則是 Taipei。後天＝12/04；東京 11:00 − 1h = 台北 10:00。Taipei 12/04 只有 Bob 14:00–15:30；5 人 ≤ 6 → propose Taipei 10:00–11:00。
K38 12/16 下午 4 點到 5 點，跟首爾視訊，首爾時間
    {'action': 'propose', 'date': '2026-12-16', 'start': '15:00', 'end': '16:00', 'rooms': ['Tokyo'], 'needs': ['video']}
    why: 首爾 16:00–17:00 − 1h = 台北 15:00–16:00；要視訊只有 Tokyo；Tokyo 12/16 沒有預約。
K40 Tokyo 時間 12/9 早上 10 點，訂 Seoul 一小時
    {'action': 'propose', 'date': '2026-12-09', 'start': '09:00', 'end': '10:00', 'rooms': ['Seoul']}
    why: 「Tokyo 時間」是時區、「訂 Seoul」是房間：東京 10:00 − 1h = 台北 09:00；Seoul 12/09 沒有預約。
```

`gold` 是作者（寫這門課的 Claude）寫下的期望答案，`why` 是作者的推算過程；這裡只看題目怎麼設計，模型實際答得怎樣留到 Ch 8、Ch 9。三句各考一種讀法：

- **P05**：一句話裡「東京」出現兩次，意思不同；真正要訂的房間是第三個城市名 Taipei。
- **K40**：「Tokyo」用英文寫，卻是時區，不是房間。只靠「英文大寫＝房名」的規則會錯。
- **K38**：使用者沒提任何房名，但「跟首爾視訊」帶出設備需求，唯一有視訊設備的房間叫 Tokyo。

同一份檔案裡還有 K20「幫我訂下週一去東京的機票」：這裡的東京是目的地，整句不是會議室的事。

為什麼說這是**好的**歧義？因為它在產品裡會自然出現：房名不一定是「A 會議室」，`events.db` 的產生器就模擬了城市、山名、樓層編號、植物四種命名風格；用城市命名又有海外據點的公司，使用者會在同一句話裡混用房名和時區。產品事件資料庫裡的北辰設計就是這樣：

```bash
sqlite3 -header -column data/events.db "SELECT name, offices, (SELECT group_concat(room, '、') FROM rooms WHERE tenant_id = 'T01') AS rooms FROM tenants WHERE tenant_id = 'T01';"
```

```
name      offices                       rooms
--------  ----------------------------  --------------------
北辰設計  ["Taipei", "Tokyo", "Seoul"]  Seoul、Taipei、Tokyo
```

注意兩件事是分開的：**會議室以城市命名**，和**公司在那些城市有沒有據點**。在事件資料庫裡，北辰設計有台北、東京、首爾三個據點（產生器的設定）；在 NLB 案例裡，三間會議室全在台北辦公室。據點讓「東京同事」「東京時間」成為真實的說法，房名讓同一個詞多一種意思。寫需求時把兩者分開講，Ch 16 的行為規則會把「分不清就追問」寫成一條。

## 三、資料清單：每份檔案是什麼、哪一章用

一個指令把 `data/` 底下的主要資料清點一次（只讀）：

```bash
uv run python - <<'EOF'
import csv, glob, json, os
print("[回饋 data/feedback/raw/]")
for b in ["batch1", "batch2", "final_batch"]:
    rows = list(csv.DictReader(open(f"data/feedback/raw/{b}.csv", encoding="utf-8")))
    print(f"  {b:12} {len(rows)} 則  {rows[0]['id']}～{rows[-1]['id']}  "
          f"{rows[0]['date']}～{rows[-1]['date']}  租戶 {len({r['tenant'] for r in rows})} 家")
print("[行事曆 data/]")
for f in ["calendar", "calendar_dense", "calendar_testset"]:
    b = json.load(open(f"data/{f}.json", encoding="utf-8"))["bookings"]
    print(f"  {f+'.json':22} 預約 {len(b):>3} 筆  {min(x['date'] for x in b)}～{max(x['date'] for x in b)}")
print("[請求 data/requests/]")
for p in sorted(glob.glob("data/requests/*.jsonl")):
    ids = [json.loads(l)["id"] for l in open(p, encoding="utf-8")]
    assert len(ids) == len(set(ids)), p
    print(f"  {os.path.basename(p):24} {len(ids):>3} 筆  {ids[0]}～{ids[-1]}")
d = json.load(open("data/scheduler/directory.json", encoding="utf-8"))
print(f"[排會 data/scheduler/] 名錄 {len(d['people'])} 人、會議室 {len(d['rooms'])} 間")
EOF
```

```
[回饋 data/feedback/raw/]
  batch1       30 則  FB-01～FB-30  2026-10-01～2026-11-28  租戶 5 家
  batch2       30 則  FB-31～FB-60  2026-11-01～2026-11-30  租戶 5 家
  final_batch  30 則  FB-101～FB-130  2026-11-02～2026-11-30  租戶 5 家
[行事曆 data/]
  calendar.json          預約  16 筆  2026-12-02～2026-12-18
  calendar_dense.json    預約 168 筆  2026-12-02～2026-12-30
  calendar_testset.json  預約 170 筆  2026-12-02～2026-12-18
[請求 data/requests/]
  analysis_100.jsonl       100 筆  A001～A100
  calib_pool.jsonl         155 筆  v1-A001～v0-A100
  cost_20.jsonl             20 筆  K01～K20
  cost_hard_20.jsonl        20 筆  K21～K40
  poc_10.jsonl              10 筆  P01～P10
  sched_analysis_40.jsonl   40 筆  SA01～SA40
  sched_final_additions.jsonl   4 筆  SF01～SF04
  sched_poc_10.jsonl        10 筆  SP01～SP10
  sched_testset_20.jsonl    20 筆  ST01～ST20
  testset_50.jsonl          50 筆  TC-001～TC-050
[排會 data/scheduler/] 名錄 15 人、會議室 3 間
```

把它整理成一張清單。「哪一章用」這一欄就是你的閱讀地圖；後面章節才用到的資料，這裡只交代它是什麼，裡面有什麼要到那一章才看。

| 檔案 | 內容 | 怎麼來的 | 哪一章用 |
|---|---|---|---|
| `feedback/raw/batch1.csv` | 主線回饋 FB-01～FB-30 | 作者手寫（合成） | Ch 2–6 |
| `feedback/raw/batch2.csv` | 練習用回饋 FB-31～FB-60 | 作者手寫（合成） | 練習 A |
| `feedback/raw/final_batch.csv` | 另一批租戶 FB-101～FB-130 | 作者手寫（合成） | Final Project |
| `feedback/deid/*.csv` | 上面三批的去識別版 | `scripts/deid.py` | Ch 3 產生，之後交給 Claude 的都是這一版 |
| `feedback/private/` | 名冊、人工複核清單、允許清單、代號對照表、替換紀錄 | 名冊作者虛構；複核清單與允許清單是人工複核時寫的；對照表與紀錄由 `deid.py` 產生 | Ch 3 |
| `calendar.json` | 北辰設計三間房、規則、現在、已存在的預約 | 作者寫定（合成） | Ch 7–9 |
| `calendar_dense.json`、`calendar_testset.json` | 同樣三間房、接近真實密度的行事曆；後者是測試集專用的另一份 | `scripts/gen_calendar_dense.py`，兩個不同的固定 seed | Ch 28 起（Ch 7 的日期實驗先借用前者）、Ch 30 起 |
| `requests/poc_10.jsonl` | 10 句難例與 gold | 作者手寫 | Ch 8 |
| `requests/cost_20.jsonl`、`cost_hard_20.jsonl` | 成本實驗的兩組請求 | 作者手寫 | Ch 9 |
| `requests/analysis_100.jsonl`、`testset_50.jsonl`、`calib_pool.jsonl` | 錯誤分析、測試集、評審校準池的請求 | 前兩份作者手寫；校準池由 `scripts/make_calib_pool.py` 從既有請求組合 | Ch 28、Ch 30、Ch 31（Ch 7 的重跑與日期實驗先借用 analysis_100 的一部分） |
| `requests/sched_*.jsonl` | 第二個功能「AI 排會建議」的請求（`sched_final_additions` 是 Final 的 4 題補題） | 作者手寫 | 練習 B～E、Final Project |
| `scheduler/` | 排會功能的名錄與忙碌資料 | `scripts/gen_scheduler_data.py`，固定 seed | 練習 B 起 |
| `events.db` | 產品事件資料庫 | `scripts/gen_events.py`，固定 seed | Ch 9 起（Ch 9 用它算每月預約量、Ch 11 用它算出的基準數字；之後是指標、排序、試點、SQL） |
| `demo_skill/`、`skill_prompts/`、`sql_samples/` | Ch 0 的示範 skill、Ch 21 的觸發測試句、Ch 39 的 SQL 小樣本 | 作者寫定 | Ch 0、Ch 21、Ch 39 |

每個資料夾都有自己的 README，寫明合成方式與欄位：[data/README.md](./lab/data/README.md)（events.db）、[data/feedback/README.md](./lab/data/feedback/README.md)、[data/requests/README.md](./lab/data/requests/README.md)、[data/scheduler/README.md](./lab/data/scheduler/README.md)。其中有幾段等於答案：回饋與排會 README 標成「作者筆記」的主題設計、陷阱清單，`data/README.md` 的「刻意放的訊號」，`requests/README.md` 的「判斷空間比較大的幾筆」。**先不要讀那幾段**。Ch 4 要你自己從回饋裡找主題，Ch 5 要你自己核對 Claude 有沒有被陷阱騙到；先看了答案，練習就沒有意義了。

回饋的欄位是 `id,date,channel,tenant,role,text`。`id` 是回饋編號；`channel` 是來源（`app_feedback` App 內回饋、`support_email` 客服信、`sales_note` 業務拜訪紀錄、`app_store_review` 商店評論、`interview` 使用者訪談）；`tenant` 是哪一家客戶；`role` 是回饋者的角色（員工、行政、IT 管理員、主管，或我們自己的業務）；`text` 是原文，一字不改。

其中 `業務` 只出現在 `sales_note`，內容是轉述客戶的話。保留 `channel` 與 `role` 是為了之後能問「這個主題是誰說的」：同一句抱怨，來自每天訂房的行政，和來自業務轉述，份量不一樣。

## 四、合成資料怎麼做、怎麼驗

真實工作裡的回饋散在客服系統、試算表與業務週報，來源要靠 PM 自己記；這門課的資料沒有一筆來自真實使用者，不同的資料用不同的方法合成。用任何一份資料之前，要說得出它怎麼來的，因為這決定了它能證明什麼。

**回饋（作者手寫）。** 作者先定好主題設計與陷阱，再逐則手寫原文，最後用 Python 的 `csv` 模組寫成檔。人名、公司、電話、員工編號都是虛構的，email 一律用 `@example.com`；少數地址片段借用真實街道名，只取樣子，和任何真實公司無關。手寫的好處是陷阱是事先設計、事先知道的，Ch 5 才能檢查 Claude 有沒有落入陷阱；代價是 30 則都出自同一個作者的手，句子比真實使用者整齊，量也小。

**請求（作者手寫，附 gold）。** 每一句都是作者依案例逐筆寫的，同時寫下期望答案與推算理由（日期怎麼推、時區怎麼換、對行事曆查了什麼），沒有用模型批次生成。寫完用評分腳本檢查每一筆 gold 本身成不成立：

```bash
uv run python scripts/grade.py --requests data/requests/poc_10.jsonl --validate-gold
uv run python scripts/grade.py --requests data/requests/cost_20.jsonl --validate-gold
```

```
10 requests, 0 gold problems
20 requests, 0 gold problems
```

`--validate-gold` 不呼叫模型，它拿 gold 的提案去對行事曆與規則，確認標準答案沒有自相矛盾（例如 gold 提的時段本身就撞到別人）。標準答案是人寫的，一樣會錯，所以要先驗它。

**行事曆、排會資料、事件資料庫（腳本產生，固定 seed）。** 這三類用亂數產生，再加上寫死的規則與限制。固定 seed 的意思是：同一支腳本、同一個 seed，每次產生的內容完全相同。事件資料庫把合成聲明、seed 與兩段期間寫在自己的 `_meta` 表裡：

```bash
sqlite3 data/events.db "SELECT key || '：' || value FROM _meta WHERE key IN ('synthetic_notice','seed','baseline_window','pilot_window') ORDER BY key;"
```

```
baseline_window：2026-09-01 ~ 2026-11-30（功能上線前，created_via 全是 form）
pilot_window：2027-01-04 ~ 2027-01-29（模擬的未來試點，不是實際發生的資料）
seed：20261202
synthetic_notice：本資料庫全部是合成資料：由 scripts/gen_events.py 用固定 seed 產生，租戶、使用者、會議室、預約與事件都不來自真實系統；公司名稱皆為虛構。
```

兩段期間要分清楚：**基準期**是功能上線前三個月，用來算「現在的狀況」；**試點期**是模擬的未來情境，不是實際發生的資料，只拿來練習試點分析（Ch 27）與上線後觀測（Ch 33）。任何從試點期算出的數字都不能拿去說「功能有效」。

### 邊界例子：`wc -l` 不是則數

清點回饋時，最直覺的指令是 `wc -l`：

```bash
wc -l data/feedback/raw/batch1.csv
uv run python - <<'EOF'
import csv
rows = list(csv.DictReader(open("data/feedback/raw/batch1.csv", encoding="utf-8")))
multi = [r for r in rows if "\n" in r["text"]]
print(len(rows), "則；內文有換行的", len(multi), "則，來源", sorted({r["channel"] for r in multi}))
EOF
```

```
      39 data/feedback/raw/batch1.csv
30 則；內文有換行的 7 則，來源 ['sales_note', 'support_email']
```

39 行減掉 1 行標頭是 38，不是 30。多出來的 8 行來自那 7 則客服信與業務紀錄：原文有換行和署名，CSV 用雙引號把整段包起來，一則回饋就跨了好幾行。用 `wc -l`、`grep -c` 或試算表的「列數」去數，都會數錯。這門課所有算則數的腳本都用 `csv` 模組讀；你自己貼給 Claude 時也一樣，請它回報「幾則」之前，先確認它是照 `id` 數，不是照行數。

## 五、編號規則：每一筆都要回得去

全課靠編號把產物串起來。資料這一層的編號規則：

| 編號 | 範圍與第一次用 | 誰給的 |
|---|---|---|
| 回饋 `FB-` | batch1 `FB-01`～`FB-30`（Ch 3）；batch2 `FB-31`～`FB-60`（練習 A）；final `FB-101`～`FB-130`（Final） | 收進來時給，去識別時不改 |
| NLB 請求 | `P01`～`P10`（Ch 8）；`K01`～`K20` 與 `K21`～`K40`（Ch 9）；`A001`～`A100`（Ch 7 先借用一部分，Ch 28 全部用；校準池加前綴 `v1-`／`v0-`，Ch 31）；`TC-001`～`TC-050`（Ch 30） | 作者 |
| 排會請求 | `SP`、`SA`、`ST` 開頭（練習 B～E）；`SF` 開頭（Final Project 的補題） | 作者 |

三條原則：
1. **編號跨批不重複、永不重用。** batch2 從 FB-31 接著編，Final 跳到 FB-101，任何一個 FB 編號只會指到一則回饋。刪掉一則也不補號。
2. **去識別不改編號。** `deid.py` 把人名換成代號，但 `id`、`date`、`channel`、`role` 原樣保留，所以 Claude 在去識別版上寫的「FB-12」，回到原始檔還是同一則。
3. **後面的產物用前面的編號當引用。** 主題、洞察、需求、驗收情境各有自己的編號，每一個都要指回 FB 或請求編號。完整的編號鏈在 [Ch 1](./01-course-map.md)，它們第一次出現的章節會定義，現在先當名字讀。

### 失敗例子：去識別代號只在同一批有效

回饋編號全域唯一，去識別代號卻不是。對照表（`private/mapping.csv`）記錄每一批的代號 ↔ 原名，我們只數「同一個代號在各批是不是同一個人」，不印出原名：

```bash
uv run python - <<'EOF'
import csv
from collections import defaultdict
names = defaultdict(set)          # (代號, 批次) -> 原名集合（別名會有多列）
for r in csv.DictReader(open("data/feedback/private/mapping.csv", encoding="utf-8")):
    if r["kind"] in ("person", "company"):
        names[(r["code"], r["batch"])].add(r["original"])
for code in ["人員A", "客戶甲"]:
    per = {b: n for (c, b), n in names.items() if c == code}
    same = len({frozenset(n) for n in per.values()}) == 1
    print(f"{code}：出現在 {len(per)} 批（{'、'.join(sorted(per))}），各批指的是同一個人或公司嗎？{'是' if same else '否'}")
EOF
```

```
人員A：出現在 3 批（batch1、batch2、final_batch），各批指的是同一個人或公司嗎？否
客戶甲：出現在 3 批（batch1、batch2、final_batch），各批指的是同一個人或公司嗎？否
```

想像你為了省事，把 batch1 和 batch2 的去識別版接成一個檔交給 Claude，請它「整理客戶甲的所有意見」。它會很認真地把兩家不同公司的話合成一個客戶的畫像，而檔案裡沒有任何線索能讓它發現。這不是 Claude 的錯，是命名的錯：代號的有效範圍是「一批」，檔名卻沒有說清楚它屬於哪一批。兩條規則可以擋住它：一次分析只交一批；真的要跨批，用 `role`、`channel` 這些原樣保留的欄位比較，不用代號（去識別版的 `tenant` 欄也換成了只在同一批有效的「客戶甲」這類代號）。

## 六、PM 工作資料夾：分層與命名

`lab/` 為了讓你能重現每一步，把三層放在同一個 `data/feedback/` 底下：`raw/`、`deid/`、`private/`。這只因為裡面全是合成資料。真實工作時，原始回饋與對照表**不能**出現在 Claude 讀得到的地方：配方 P（Ch 0）讓 Claude 在工作目錄裡讀寫檔案、跑指定的腳本，工作目錄裡有什麼，它就可能讀到什麼。所以我們把工作資料夾拆成兩個根目錄：

```
$W/
├── vault/                 只在本機，不進 Claude 的工作目錄，不進共用雲端與版控
│   ├── raw/               原始回饋，一字不改，收進來之後不再編輯
│   └── private/           名冊、人工複核清單、允許清單、代號對照表、替換紀錄
└── work/                  Claude Code 的工作目錄（在這裡才啟動 claude）
    ├── context/           案例卡這類每次都要附上的背景
    ├── deid/              去識別版，和 raw/ 同檔名
    └── outputs/
        ├── drafts/        Claude 的原始輸出，存檔後不改
        └── final/         人定案的版本，旁邊放一份 *-review.md 記錄改了什麼
```

`outputs/drafts/` 對應 lab 的 `runs/`（凍結的模型輸出），`outputs/final/` 對應 lab 的 `artifacts/`（作者定案的參考產物）。分兩層的理由和實驗室一樣：原始紀錄不能被事後改寫，否則你再也說不清 Claude 當初寫了什麼、人又改了什麼。在暫存目錄建一次：

```bash
# 在 ai/ai_pm/lab/ 底下
W=/tmp/aipm/ch02
mkdir -p $W/vault/raw $W/vault/private $W/work/deid $W/work/context $W/work/outputs/drafts $W/work/outputs/final $W/upload
cp data/feedback/raw/batch1.csv $W/vault/raw/
cp data/feedback/private/roster.csv data/feedback/private/review_terms.csv data/feedback/private/check_allow.csv $W/vault/private/
cp data/feedback/deid/batch1.csv $W/work/deid/
find $W -type f | sed "s#$W#\$W#" | sort
```

```
$W/vault/private/check_allow.csv
$W/vault/private/review_terms.csv
$W/vault/private/roster.csv
$W/vault/raw/batch1.csv
$W/work/deid/batch1.csv
```

`vault/private/` 這幾份是示範擺放位置；本章的 `--check` 仍讀 lab 預設的名冊與允許清單，真實使用時用 `--roster`、`--review`、`--allow` 指向 vault 裡的檔。`$W/upload/` 第七節才用。接著寫案例卡，之後每次請 Claude 幫忙都附上它：

```bash
cat > $W/work/context/case-card.md <<'EOF'
# 案例卡：預約系統 × 一句話訂會議室（NLB）

- 產品：會議室預約 SaaS「預約系統」（虛構），賣給中型公司；我是它的 PM。
- 示範租戶：北辰設計（虛構），台北辦公室，Asia/Taipei（UTC+8）。
- 會議室（都在台北辦公室，以城市命名）：Taipei 6 人／螢幕；Tokyo 12 人／視訊設備、白板；Seoul 4 人／無設備。
- 規則：R1 同房時段不重疊，半開區間 [start, end)；R2 結束晚於開始；R3 只能訂 08:00–20:00；R4 只有預約人能取消；P1 單筆最長 4 小時。
- 情境的「現在」：2026-12-02（三）14:05 台北時間。
- AI 功能 NLB：使用者打一句中文，系統回 propose（提案，使用者確認才成立）、clarify（只問一個問題）或 decline（婉拒並說明能怎麼做）。
- 時區（12 月）：東京、首爾比台北快 1 小時；倫敦慢 8 小時；紐約慢 13 小時。
- 編號：回饋 FB-01 起；請求 P／K／A／TC 開頭；其餘編號第一次出現時再定義。
- 資料：所有回饋、請求、事件都是合成的；交給 Claude 的只有去識別版（deid）。
EOF
```

### 失敗例子：檔名一樣，層拿錯了

`raw/batch1.csv` 和 `deid/batch1.csv` 同名、同樣 30 則、同樣的 FB 編號，差別只在內文。從檔案總管拖檔案時，拿錯的機率不低。模擬一次：

```bash
cp data/feedback/raw/batch1.csv $W/work/deid/batch1.csv      # 故意拿錯層
uv run python scripts/deid.py --check $W/work/deid/batch1.csv; echo "exit=$?"
cp data/feedback/deid/batch1.csv $W/work/deid/batch1.csv     # 放回正確的那份
```

```
== $W/work/deid/batch1.csv（30 列）
確定殘留（規則或名冊抓得到卻還在）：60
  FB-01   名冊／複核  「北辰設計」  …北辰設計…
  FB-02   名冊／複核  「遠岫物流」  …遠岫物流…
  FB-02   email  「shufen.wu@example.com」  …345678，或回信到 shufen.wu@example.com。…
（略：其餘殘留與「疑似」清單；每一項是什麼、規則為什麼抓得到或抓不到，Ch 3 逐條讀）
exit=1
```

`deid.py --check` 是 Ch 3 的主角，這裡只借它當**貼上前檢查**：它掃一份「應該已經去識別」的檔案，任何殘留都讓它以 exit 1 結束。檔名騙得過人，騙不過這個檢查。所以規則是：**任何檔案交給 Claude 之前，先過 `--check`，exit 0 才送。**

### 命名慣例

| 東西 | 命名 | 理由 |
|---|---|---|
| 原始與去識別的回饋 | `<批次>.csv`，層由資料夾決定（`raw/`、`deid/`） | 和 lab、Ch 3 以後的腳本一致；同名讓「這份 deid 是從哪份 raw 來的」一眼對得上 |
| 離開資料夾的副本（上傳、附件） | `<批次>_deid.csv` | 檔案一離開資料夾，跟著走的只剩檔名，層要寫進名字裡 |
| Claude 的草稿 | `drafts/<YYYYMMDD>_<產物>_<批次>.md`，重跑加 `_2`、`_3` | 依日期排得出先後；存檔後不改，重跑就是新檔 |
| 人定案的產物 | `final/<產物>.md` 與 `final/<產物>-review.md` | 定案版只有一份；改了什麼、為什麼改，寫在 review 裡（lab 的 `artifacts/themes.md` 與 `themes-review.md` 就是這個形狀）；版本號與變更紀錄的規則在 Ch 22 |

## 七、哪些放進 claude.ai 的 Project

如果你用 claude.ai 而不是 Claude Code，Project 就是你的 `work/`。下面每一條都來自 [事實表](./lab/facts/claude-ai-facts.md)（查證日 2026-12-02，條目編號寫在括號裡）；上傳檔案的點擊步驟事實表沒有收，**未實測**，這裡不寫路徑。所有方案都有 Projects，Free 最多 5 個（P-01）。

- 同一個 Project 裡的不同對話**不共享** context，除非內容放進 project knowledge（P-09）。這就是案例卡要放進 knowledge 的理由：不放，每段新對話都要重貼。
- Project 的名稱與描述 Claude 讀不到（P-08）。規則、案例設定不要寫在描述欄，寫成檔案或 Project 指示。
- 容量的說法有**來源矛盾**：上傳檔案的說明文章寫每檔 30MB、檔案數不限但總量要放得進 context window（P-04）；Projects 的說明文章寫付費方案接近上限時自動改用 RAG，容量最多擴到 10 倍（P-05）。啟用 RAG 後 Claude 改用搜尋工具取相關片段，不再整份載入（P-06），所以案例卡要短、標題要清楚。
- 新版 Projects（beta）在 Pro、Max、Ultra 分階段推出，一個 project 就是一段對話，檔案收在「Context」，不叫 project knowledge（P-02）。上面幾條描述的是 classic projects。
- Team 與 Enterprise 可以分享 classic projects（P-13）；Public 專案組織裡所有人都能看、能用（P-14），只有檢視權限的成員也看得到 knowledge 與指示（P-15）。

我們要上傳的兩個檔案先量一下大小，順便對上傳副本再跑一次貼上前檢查：

```bash
cp $W/work/context/case-card.md $W/upload/
cp $W/work/deid/batch1.csv $W/upload/batch1_deid.csv
uv run python scripts/deid.py --check $W/upload/batch1_deid.csv; echo "exit=$?"
wc -c $W/upload/*
```

```
== $W/upload/batch1_deid.csv（30 列）
確定殘留（規則或名冊抓得到卻還在）：0
疑似（需要人判斷）：0
已列入允許清單而略過：1（12 樓）
exit=0
    7260 $W/upload/batch1_deid.csv
    1148 $W/upload/case-card.md
    8408 total
```

（「允許清單」那一行是什麼意思，Ch 3 會講。）兩個檔加起來 8KB 左右，離 P-04 的單檔上限很遠；這門課的瓶頸從來不是容量，而是「放進去的東西對不對」。

| 放進 Project | 不放 |
|---|---|
| 案例卡（`context/case-card.md`） | `raw/` 原始回饋 |
| 去識別版回饋，改名帶層（`batch1_deid.csv`），一個 Project 一批 | `private/` 的名冊、對照表、替換紀錄 |
| 人定案的產物（`final/`），讓後面的對話引用定案版 | Claude 的草稿（`drafts/`）：沒經過人審，放進 knowledge 等於讓之後每段對話都把它當成事實 |

**失敗例子：把 raw 直接放進 knowledge。** 這個實驗我們不做，用事實表推它的後果：這個 Project 之後的每一段對話都取用得到它（P-09）；如果是 Team 或 Enterprise 的 Public 專案，全組織都看得到（P-14、P-15）。至於檔案上傳之後的保留與訓練用途：事實表寫的是消費方案的「對話與 coding session」在你允許等三種情況下會被使用（D-02）、商業方案預設不用於訓練（D-13）；**knowledge 檔案是不是算在這些「對話」裡、刪掉 knowledge 檔案之後後端保留多久，事實表沒有收，未查證（未實測）**。查不到就當最壞情況處理，這是 Ch 3 的起點：貼上之前就決定好，因為貼上之後收不回來。

## 底層機制：合成資料為什麼要能重現

這門課的每一個數字都要能被讀者重算，所以「能重現」是資料的一部分，不是工程細節。三個機制：
1. **固定 seed。** 亂數產生器給同一個 seed，就吐出同一串數字。`gen_events.py` 的 seed 寫在 `_meta`；換 seed，整個資料庫連同之後所有的基準數字都會變。
2. **內容雜湊，不只比位元組。** 同一個資料庫在不同版本的 SQLite 底下，檔案位元組可能不同、內容卻相同。`--verify` 在暫存目錄重建一次，兩種都比：

```bash
uv run python scripts/gen_events.py --verify
```

```
{
 "content_sha256_existing": "e23217bc25d644f8e7e81b34ba7bf6e68daf13ce6b19e86532a89eb55bb45ddb",
 "content_sha256_rebuilt": "e23217bc25d644f8e7e81b34ba7bf6e68daf13ce6b19e86532a89eb55bb45ddb",
 "content_identical": true,
 "bytes_identical": true,
 "sqlite": "3.53.1"
}
```

`content_sha256` 是每張表依主鍵排序、逐列轉成 JSON 後算的雜湊，跨機器、跨 SQLite 版本都該相同；`bytes_identical` 只在同一個 SQLite 函式庫版本下成立（這裡的 3.53.1 是 uv 的 Python 內建的版本，不是命令列的 `sqlite3`）。如果你的 `bytes_identical` 是 false 而 `content_identical` 是 true，資料仍然一樣。

3. **手寫資料靠「附理由」重現。** 每筆請求都附 `why`，任何人都能照著重算，`--validate-gold` 再對一次規則與行事曆。手寫和亂數各管一塊：**需要事先知道答案的地方手寫**（陷阱、gold），**需要量與分布的地方用腳本**（行事曆密度、三個月的事件）。

## 對比與取捨

| 資料來源 | 好處 | 壞處 | 這門課用在哪 |
|---|---|---|---|
| 真實使用者資料 | 最像真的；分布、語氣、錯字都是真的 | 要先去識別才能進教材；不能公開；沒有標準答案 | 不用（我們沒有，也不該有） |
| 作者手寫 | 陷阱與答案事先知道、逐筆有理由；可以精準控制難點 | 量小；句子出自同一個人，比真實使用者整齊 | 回饋、請求與 gold |
| 腳本＋固定 seed | 量大、可重現、分布可調 | 只會產生你寫進機率模型的行為，模型外的怪事不會出現 | 行事曆、排會資料、事件資料庫 |
| 讓模型批次生成 | 快、多樣 | 用 Claude 寫的句子考 Claude；陷阱是不是真的存在要逐筆再查 | 不用 |

**為什麼不讓 Claude 批次生成回饋？** 延伸閱讀的 Field Guide 認為用合成資料起步是有效的，我們同意，差別在誰來寫。這門課後面要檢查 Claude 有沒有被陷阱騙到，陷阱必須是作者事先放進去、事先知道位置的；讓模型生成，就得再花一輪人工去確認每個陷阱真的在、也沒有多出意外的陷阱，省下的時間又還回去了。另一個顧慮是用 Claude 寫的文字評估 Claude 的整理能力，可能偏向它熟悉的寫法；這一點我們沒有實測，列為顧慮，不當結論。

**為什麼不把三層放在同一個資料夾？** lab 這樣放是因為資料是合成的、要讓你重現每一步；真實資料這樣放，等於把對照表擺在 Claude 的工作台上。

## 踩雷集錦

1. **用行數當則數。** `wc -l` 數到 39，回饋是 30 則。CSV 的一格可以跨行；一律用 `csv` 模組照 `id` 數，請 Claude 回報則數時也要它列出 FB 編號。
2. **只看檔名判斷是哪一層。** `raw/batch1.csv` 和 `deid/batch1.csv` 同名、同則數、同編號。檔名騙得過人，`deid.py --check` 騙不過；交給 Claude 之前一律先跑。
3. **把不同批的去識別版接在一起。** 「人員A」「客戶甲」在三批各指不同的人和公司。一次分析一批；跨批比較用保留下來的欄位，不用代號。
4. **讓 Claude 的工作目錄看得到 raw 或 private。** 「我只會叫它讀 deid」不是防護；工作目錄裡有的東西，它都可能讀到。原始檔與對照表放在工作目錄外面。
5. **把模擬的試點資料當成真實結果。** `events.db` 的試點期是機率模型產生的未來情境，只能練習分析方法，不能當功能成效的證據。

## 進階：再往深一層

- **把貼上前檢查做成習慣，而不是記憶。** 動手練習第 2 題會寫一支 preflight：確認 `work/` 底下沒有 `raw`、`private` 目錄，再對 `work/deid/` 的每個 CSV 跑 `--check`。Ch 21 把整條流程包成 skill 時，這一步會變成第一站的閘門。
- **合成資料只有你建模時想到的性質。** 這是我們自己的觀察：`events.db` 的 session 由產生器直接決定，沒有模擬「閒置 30 分鐘切新 session」（`data/README.md` 的已知限制），所以任何和 session 邊界有關的問題它都答不了。用任何合成資料之前，先讀它的「已知限制」；NIST SP 800-188 有一節專談合成資料（4.4 Synthetic Data），可以當背景讀。

## 動手練習

1. **重新數一次。** 用 `csv` 模組算 batch2 與 final_batch 各有幾則內文帶換行，再各跑一次 `wc -l`，解釋差距。
2. **寫一支 preflight。** 在 `$W` 寫兩行檢查：`work/` 底下不得有名為 `raw` 或 `private` 的目錄；`work/deid/` 底下每個 CSV 都要過 `deid.py --check`。先在乾淨的 `work/` 跑一次（應該通過），再把 `vault/private/roster.csv` 複製到 `work/private/` 跑一次（應該抓到），最後刪掉。
3. **城市名分類。** 從 `poc_10`、`cost_20`、`cost_hard_20` 找出所有含「東京、Tokyo、首爾、Seoul、台北、Taipei」的句子，先自己把每個城市名標成房間、時區、與會者或目的地，再對照 gold 的 `why`。哪一句你標錯了？錯在哪種讀法？
4. **你自己的案例卡。** 替你手上的一個產品寫一張案例卡，限 12 行：哪些是 AI 功能一定要知道的規則？哪些是你習以為常、但新同事（或 Claude）不會知道的事？

<details>
<summary>練習 2 的提示</summary>

```bash
W=/tmp/aipm/ch02
find "$W/work" -type d \( -name raw -o -name private \) -print      # 應該沒有輸出
uv run python scripts/deid.py --check $(find "$W/work/deid" -name '*.csv'); echo "exit=$?"
```

乾淨的 `work/` 第一行沒有輸出、`--check` 是 exit 0。把名冊放進 `work/private/` 之後，`find` 會印出 `$W/work/private`。注意 `--check` 是為回饋格式（有 `id`、`text` 欄）的 CSV 寫的，遇到名冊這種別的格式會印「不是回饋格式」並判不通過，所以這裡只掃 `work/deid/`；名冊放錯位置交給 `find` 那一行，兩行各管一種錯。

</details>

## 本章重點整理

- 案例：預約系統、北辰設計、Taipei／Tokyo／Seoul 三間房（都在台北，以城市命名）、R1–R4 與 P1、固定的「現在」2026-12-02 14:05；AI 功能 NLB 回 propose／clarify／decline 三種之一，提案要使用者確認才成立。
- 房名與城市的歧義是刻意保留的：同一個「東京」可以是房間、時區、與會者或目的地。
- 每份資料都說得出怎麼來的：回饋與請求是作者手寫（請求附 gold 與理由，用 `--validate-gold` 驗），行事曆、排會資料、事件資料庫是腳本加固定 seed，`--verify` 可以重建比對。
- FB 編號全域唯一、去識別不改；去識別代號只在同一批有效，不能混批。
- 工作資料夾拆兩個根目錄：`vault/`（raw、private）不進 Claude 的工作目錄，`work/`（context、deid、outputs）才是 Claude 的工作台；草稿不改，定案附 review。
- 交給 Claude 或上傳 Project 之前先跑 `deid.py --check`，exit 0 才送；Project 放案例卡、單批去識別版、定案產物，不放 raw、private 與未審的草稿。

## 自我檢核

- [ ] 不看本章，說出三間會議室的容量與設備，以及哪一間是唯一有視訊設備的。
- [ ] 「Tokyo 時間 12/9 早上 10 點，訂 Seoul 一小時」：要訂的是哪一間、台北幾點？
- [ ] `wc -l` 和 `csv` 模組數出來的則數為什麼不同？哪一種回饋最容易造成差異？
- [ ] batch1 的「人員A」和 batch2 的「人員A」可以當成同一個人分析嗎？為什麼代號只在同一批有效，而 FB 編號全域唯一？
- [ ] 為什麼 `raw/` 與 `private/` 不能放在 Claude 的工作目錄，就算你從沒叫它讀那些檔？
- [ ] `events.db` 的試點期資料可以拿來證明功能有效嗎？它能拿來做什麼？

## 延伸閱讀

- **[Customer Interviews: How to Recruit, What to Ask, and How to Synthesize What You Learn](https://www.producttalk.org/customer-interviews/)** — Teresa Torres，Product Talk（2022，頁面標示 2026-09-29 更新）
  - **讀哪裡**：「How do you collect a specific story?」與「How do you synthesize what you are learning across your customer interviews?」兩段
  - **學到什麼**：回饋是怎麼收進來的、為什麼要記下來源與情境；對照本章回饋欄位裡的 `channel` 與 `role`
  - **前提知識**：無
- **[De-Identification of Personal Information（NIST IR 8053）](https://csrc.nist.gov/pubs/ir/8053/final)** — Simson Garfinkel，NIST（2015）
  - **讀哪裡**：1.4.1（de-identification、pseudonymization 等四個詞的區別）、3.2 Pseudonymization
  - **學到什麼**：代號對照表屬於假名化，對照表一外流去識別就等於沒做；這是 `private/` 要和 `raw/` 一樣保護的理由，Ch 3 會接著用
  - **前提知識**：無
- **[De-Identifying Government Datasets: Techniques and Governance（NIST SP 800-188）](https://csrc.nist.gov/pubs/sp/800/188/final)** — Simson Garfinkel 等，NIST（2023）
  - **讀哪裡**：3.5 The Five Safes、4.4 Synthetic Data（含 4.4.3 Realistic Test Data）
  - **學到什麼**：合成資料在去識別技術裡的位置；拿 3.5 的 Five Safes 框架對照本章 vault／work 的分層，看看我們只管了哪幾個面向
  - **前提知識**：先讀上一條 IR 8053 的術語
- **[A Field Guide to Rapidly Improving AI Products](https://hamel.dev/blog/posts/field-guide/)** — Hamel Husain，個人部落格（2025）
  - **讀哪裡**：「4. Bootstrapping Your AI With Synthetic Data Is Effective」
  - **學到什麼**：沒有真實流量時怎麼用合成請求起步；對照本章「為什麼不讓 Claude 批次生成」的取捨，想想你的產品適合哪一種
  - **前提知識**：知道 prompt 與模型呼叫是什麼

案例和資料清點完了，資料夾也分好層。下一章回到那個最危險的動作：把回饋交給 Claude 之前，原始檔裡的名字、電話、客戶名要怎麼處理，規則抓得到什麼、抓不到什麼，人要補哪一段。

→ [Ch 3 — 交給 AI 之前：資料安全與去識別化](./03-deidentify-before-ai.md)

# Ch 19 — 事件規格

> **目標**：從 [Ch 18](./18-metrics-dictionary.md) 的指標字典倒推出「一句話訂會議室」要埋的 14 個事件，替每個事件寫清楚名稱、觸發時機（「真的出現在畫面上才算 shown」）、誰送、必帶屬性（`request_id`、`prompt_version`、`latency_ms`、`cost_usd`）與對應指標；用 `trace.py metrics` 確認每個指標都算得出來、每一列事件都符合規格；再用交叉檢查找出規格沒寫到的地方：降級情境沒有事件，每次成功任務成本因此漏算失敗呼叫的錢。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15、sqlite3 3.51.0（macOS 內建的 `/usr/bin/sqlite3`）。本章**沒有新的模型呼叫**。事件資料是 `data/events.db`：**合成資料**，由 `scripts/gen_events.py` 用固定 seed 20261202 產生，不來自任何真實系統。唯一引用的模型輸出是 Ch 9 凍結的 `runs/costhard_v0_haiku`（2026-12-02，`claude-haiku-5-5`，prompt v0，Claude Code 2.1.333）。指令都在 `ai/ai_pm/lab/` 底下執行，輸出是作者實跑貼上的。

## 為什麼需要這個？

[Ch 18](./18-metrics-dictionary.md) 交出了指標字典 [metrics.md](./lab/artifacts/metrics.md)：16 個 MET，每個寫了分子、分母、來源事件。前端工程師讀完，會帶著一串問題來找 PM：

- 「`nl_response_shown` 是後端回應的時候送，還是畫面畫完才送？兩個時間點不一樣，延遲指標就差一截。」
- 「使用者按了確認，算不算訂成？確認之後後端寫入失敗呢？」
- 「每一筆要帶哪些欄位？使用者打的那句話要不要一起送？」
- 「模型逾時，畫面上什麼都沒出現，要送什麼？」

資料團隊接著問：「事件名稱誰定？哪天 App 改版把 `turn` 改成 `round`，我們的查詢誰負責？」

指標字典說的是**要算什麼**；這些問題問的是**每一筆資料在哪一刻、由誰、帶著什麼寫進資料庫**。兩者中間缺的那份文件就是事件規格（event spec，也叫追蹤計畫 tracking plan）。沒有它，三個工程師會埋出三種 `shown`，算出三個 p95 延遲，而且每一個都「有資料」。

這一章 PM 要交出 [events.md](./lab/artifacts/events.md)：14 個事件（EVT-01～EVT-14），每個對到 MET，再加上交叉檢查後補的一個「待加」事件。這份規格是作者（寫這門課的 Claude）扮演 PM 依指標字典寫的參考版本，沒有另外的 Claude 草稿 run；範例 JSON 全部取自合成的 `events.db`。

## 先建立直覺：籃球記錄台的記分表

籃球比賽場邊有一張記錄台。一場比賽結束後，每個人的命中率、每節得分、犯規次數，全部從記錄台的記分與數據統計算出來。記錄台上的人每一球都要回答三個問題：

- **什麼算一次出手**：球員投籃時被犯規、球沒進，不記為一次投籃出手，改記罰球。這條規則寫錯，命中率就跟著錯。
- **誰記**：記錄台記的才算數。觀眾席上有人自己也在記分，那份不算；兩邊對不上時以記錄台為準。
- **什麼時候記**：球進了，要等裁判示意是兩分還是三分才記上去，不是球出手那一刻就記。

```
  記錄台的記分表                          一句話訂會議室的事件規格
  ──────────────                          ────────────────────────
  欄位：出手、命中、罰球、犯規、暫停          事件：nl_request_submitted、nl_response_shown、
                                              booking_created……共 14 個
  什麼算一次出手：被犯規沒進不算             什麼算一次 shown：畫面真的顯示才算；
                                              逾時、沒顯示出來的不送
  誰記：記錄台記的才算，觀眾記的不算          誰送：預約成立只認後端的 booking_created，
                                              前端「按了確認」不算
  什麼時候記：等裁判示意兩分或三分            什麼時候送：回應渲染完成那一刻，
                                              latency_ms 量到畫面上
  每一筆寫背號、節次                         每一筆帶 request_id、prompt_version、model
  賽後的命中率從記分表算                      MET-01～MET-16 從事件算
```

這個類比有兩個地方會失準：

1. 籃球規則書替所有球隊定好了「出手」是什麼；產品事件沒有規則書，`shown` 的定義要我們自己寫，**沒寫進規格就不存在**。
2. 記錄台記漏了，教練會當場跳起來抗議；埋點漏送，沒有人會抗議。指標只會安靜地變好看。本章第五節的主角就是這種沒人抗議的漏記：模型逾時、後端擋下提案時，沒有任何事件。

## 橋接：工程 trace 已經講過，產品埋點沒有

> 這一節的機制在 [AI 應用 Ch 21](../ai_applications/21-observability.md) 的「Correlate to user」與 [harness Ch 35](../harness_engineering/35-observability.md) 的「二、結構化 log，不是 print」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：**使用者行為事件**（看到回應、修改、確認、婉拒後去哪）的命名、觸發時機與屬性表，以及每個事件對到哪個指標。

兩個舊章給了我們兩樣東西：

- AI 應用 Ch 21 教每次 LLM 呼叫記 token、成本、延遲，並用 `request_id` 把使用者回報對回那一次請求。我們照用 `request_id`，而且讓它從使用者送出那一刻一路帶到預約建立。
- harness Ch 35 教把每一步寫成帶 `run_id`、事件類型與屬性的 JSON，而不是 print。我們的事件也是一列一筆 JSON（`props` 欄）。

差別在於**誰讀、一列代表什麼**。那兩章的事件是工程 trace：一列是一次模型呼叫或 agent 的一步，給工程師除錯用，可以記 prompt 全文或 hash。產品埋點的一列是**使用者經歷的一個時刻**，給 PM 與資料團隊算指標用，名稱與屬性是跨團隊的契約，改名就會打斷一年的趨勢圖。回到籃球：球隊的影像追蹤系統記下每個球員每一步的跑位，那是給教練拆戰術的（工程 trace）；記分表只記算數的事，聯盟排名從它來（產品事件）。兩者用同一個 `request_id` 對得起來，但不能互相取代，第三節會把它們並排看。

## 一、從指標倒推事件

寫事件規格最常見的錯，是從畫面出發：「這頁有五個按鈕，每個都埋一個 click」。埋完一堆事件，算指標時才發現缺屬性。我們反過來，從指標字典的分子、分母倒推：**名詞是事件，條件是屬性。**

| 指標 | 分子／分母裡的條件 | 需要的事件 | 需要的屬性 |
|---|---|---|---|
| MET-01 一句話 2 分鐘完成率 | 送出後 120 秒內、同一個請求、用一句話建立的預約 | EVT-01、EVT-11（品質調整版 `value_kept` 另用 EVT-12） | `ts`、`request_id`、`created_via` |
| MET-03 首次提案接受率 | 第 1 輪回應是提案；確認時沒改過欄位 | EVT-02、EVT-03 | `turn`、`action`、`edited` |
| MET-07 婉拒後改用表單完成率 | 婉拒之後、同一個 session、用表單建立 | EVT-06、EVT-11 | `session_id`、`created_via` |
| MET-08 每次成功任務成本 | 所有回應的成本加總；不重複的成功請求 | EVT-02、EVT-11 | `cost_usd`、`request_id`、`created_via` |
| MET-09 p95 延遲 | 每一筆回應的延遲排序 | EVT-02 | `latency_ms` |

倒推出來的第一個發現：既有的 `booking_created`（EVT-11）本來只有 `created_via = form`，MET-01、MET-05、MET-08 都要它分得出「用一句話建立的」，還要帶 `request_id` 才串得回那句話。所以 events.md 有一節「上線時既有事件要改的地方」，寫明 `created_via` 多一個值 `nl`、並在 `nl` 時帶 `request_id`，還提醒舊查詢寫死 `created_via = 'form'` 會漏掉新的預約。

倒推出名詞之後，名字照 events.md 的規則 1 取：全小寫、底線分隔、`物件_動作的過去式`（`booking_created`，不寫 `create_booking` 或 `BookingCreated`），一句話功能的新事件一律加 `nl_` 前綴，查詢時一眼分得出新舊。唯一沒照這條的是 EVT-07 `nl_feedback`（沒有動作），資料已經照這個名字產生，寫規格時要當成待修的例外。

倒推的結果要雙向寫下來：metrics.md 每個 MET 有「來源事件」，events.md 每個 EVT 有「對應指標」。

```bash
grep -n '對應指標' artifacts/events.md
```

```
5:- 指標字典在 [metrics.md](./metrics.md)，每個 MET 的「來源事件」都指向這裡的 EVT 編號，每個 EVT 的「對應指標」也指回去。
67:- **對應指標**：MET-01
84:- **對應指標**：MET-03、MET-05、MET-06、MET-08、MET-09
（略：EVT-03～EVT-10）
253:- **對應指標**：MET-01、MET-02、MET-05、MET-07、MET-08、MET-10、MET-11、MET-12、MET-13、MET-15、MET-16
280:- **對應指標**：MET-01、MET-10、MET-11
299:- **對應指標**：MET-10
317:- **對應指標**：MET-10
```

EVT-02（第 84 行）撐五個指標，EVT-11（第 253 行）撐十一個。這兩個事件的定義只要有一點含糊，錯誤會同時擴散到一半的字典。下面兩節就盯著它們。

## 二、觸發時機：一個事件只描述一個時刻

events.md 開頭的八條規則（下文的規則編號都照它）裡，規則 2、3 和每個事件的「不算」段，管的是「什麼時候送」：

- **規則 2：一個事件只描述一個時刻**。`_shown`、`_viewed` 要等畫面真的顯示才送；請求逾時、回應沒顯示出來，就沒有 `nl_response_shown`。
- **規則 3：預約成立只認後端事件**。`booking_created`（EVT-11）是唯一依據；前端的「按了送出」（EVT-10）、「按了確認」（EVT-03）都不等於預約成立。
- **每個事件都寫「不算」**：例如 EVT-05 寫「使用者沒回答、改去用表單，不送」。

用一個真實（合成）的請求看這些時刻怎麼排在一起。北辰設計（`T01`）的 U00042 在模擬試點期送出一句話：

```bash
sqlite3 -header -column data/events.db "
SELECT event_id, ts, name,
       json_extract(props, '$.turn') AS turn, json_extract(props, '$.action') AS action,
       json_extract(props, '$.field') AS field, json_extract(props, '$.edited') AS edited,
       json_extract(props, '$.created_via') AS via
FROM pilot_events WHERE json_extract(props, '$.request_id') = 'req_b134151a2461'
ORDER BY event_id;"
```

```
event_id  ts                   name                   turn  action   field  edited  via
--------  -------------------  ---------------------  ----  -------  -----  ------  ---
41431     2027-01-12 10:15:30  nl_request_submitted                                    
41432     2027-01-12 10:15:31  nl_response_shown      1     propose                    
41433     2027-01-12 10:15:49  nl_proposal_edited     1              room              
41434     2027-01-12 10:15:52  nl_proposal_confirmed  1                     1          
41435     2027-01-12 10:15:53  booking_created                                      nl 
```

五個事件、五個時刻，用同一個 `request_id` 串起來：送出（10:15:30）、提案顯示（10:15:31）、使用者把房間改掉（10:15:49）、按確認（10:15:52）、後端寫入成功（10:15:53）。從這幾列就讀得出：它在 MET-03 的分母裡、但不進分子（改過欄位，`edited = 1`）；它進 MET-04 的分子；它也進 MET-01 的分子（23 秒內訂成）。

確認（EVT-03）和建立（EVT-11）分開埋，是因為兩者之間會失敗：[Ch 17](./17-acceptance-scenarios.md) 的 AC-23 寫的就是「確認時時段剛被訂走」，那時有 EVT-03、沒有 EVT-11。看一下整個模擬試點的計數：

```bash
sqlite3 -header -column data/events.db "
SELECT name, COUNT(*) AS rows, COUNT(DISTINCT json_extract(props, '$.request_id')) AS requests
FROM pilot_events
WHERE substr(name, 1, 3) = 'nl_' OR (name = 'booking_created' AND json_extract(props, '$.created_via') = 'nl')
GROUP BY name ORDER BY rows DESC;"
```

```
name                   rows  requests
---------------------  ----  --------
nl_response_shown      568   463     
nl_request_submitted   463   463     
nl_proposal_confirmed  326   326     
booking_created        326   326     
nl_clarify_answered    105   93      
nl_proposal_edited     60    57      
nl_feedback            56    55      
nl_declined_shown      51    51      
```

三件事值得停下來看：

- `nl_response_shown` 有 568 列、463 個請求：每一輪回應一筆，追問過的請求有兩輪以上。數「回應」和數「請求」要用不同的分母，MET-06 的分母是 568（每一輪），MET-01 的分母是 463（每個請求）。
- 確認 326 筆、用一句話建立的預約也是 326 筆：**這份模擬資料裡沒有任何一次確認後寫入失敗**。不是因為不會發生，是產生器沒有模擬它。真實資料裡這兩個數字對不上，差額就是 AC-23 發生的次數。
- `nl_declined_shown` 51 筆。它和同一輪 `action = decline` 的 EVT-02 同時送出，所以 events.md 在 EVT-06 寫了「算婉拒率請用 EVT-02 的 `action`，不要兩個加起來」。兩個事件描述同一個時刻，加總時很容易重複計算；events.md 在「為什麼另外埋」寫了它存在的理由：婉拒卡自己帶著退路按鈕（`fallback_offered`），MET-07 要知道當時給了哪些退路。

## 三、必帶屬性：串得起來、分得出版本、不記原文

EVT-02 是整份規格裡屬性最多的事件。下面是 events.md 裡的範例，它是 `events.db` 裡真的那一列（第四節的腳本會核對）：

```json
{"event_id": 41432, "user_id": "U00042", "tenant_id": "T01", "ts": "2027-01-12 10:15:31", "name": "nl_response_shown",
 "props": {"session_id": "ps000951", "device": "web", "app_version": "2027.01", "request_id": "req_b134151a2461", "turn": 1,
           "action": "propose", "prompt_version": "booking_v2", "model": "claude-haiku-5-5", "latency_ms": 1144,
           "cost_usd": 0.000269, "input_tokens": 1802, "output_tokens": 177}}
```

範例取自模擬的 2027-01 試點資料，那時已經是之後的 v2（[Ch 32](./32-version-comparison.md)），所以 `prompt_version` 是 `booking_v2`。`cost_usd` 是產生器依 Haiku 5.5 官方價目換算的合成值（以 2026-11 官方價目為準），不是實際帳單。

每個必帶屬性都說得出是哪個指標要用、少了會怎樣：

| 屬性 | 為什麼必帶 | 少了會怎樣 |
|---|---|---|
| `request_id` | 串起同一句話的所有事件，也能拿去後端呼叫紀錄找當時的輸入與輸出 | MET-01、MET-03 算不出來；使用者回報「剛剛訂錯」時找不到是哪一次 |
| `turn` | 分出第幾輪回應 | 「首次」提案接受率無從算起 |
| `prompt_version`、`model` | 換 prompt 或換模型之後，指標變了查得出是哪一版 | 兩版並存的那幾天，數字混在一起分不開 |
| `latency_ms` | 從送出到**畫面顯示**的毫秒數 | MET-09 只能用伺服器時間，看不到前端渲染 |
| `cost_usd` | 這一輪呼叫的等值金額 | MET-08 的分子要另外去帳單對 |

`prompt_version` 為什麼要放在**每一列**，而不是寫在部署紀錄裡？拿本課的凍結 run 對照就知道。下面這段把 Ch 9 凍結的一筆呼叫紀錄和 EVT-02 的屬性並排印出：

```bash
uv run python - <<'EOF'
import json, sqlite3
row = next(json.loads(l) for l in open("runs/costhard_v0_haiku/results.jsonl") if '"K31"' in l)
print("後端呼叫紀錄（runs/costhard_v0_haiku/results.jsonl 的 K31）：")
print("  ", ", ".join(row))
print("   output 裡有：", ", ".join(row["output"]), f"；reply 有 {len(row['output']['reply'])} 個字")
con = sqlite3.connect("file:data/events.db?mode=ro", uri=True)
props = json.loads(con.execute("SELECT props FROM pilot_events WHERE event_id = 41432").fetchone()[0])
print("產品事件（EVT-02 nl_response_shown，event_id 41432 的 props）：")
print("  ", ", ".join(props))
EOF
```

```
後端呼叫紀錄（runs/costhard_v0_haiku/results.jsonl 的 K31）：
   id, rep, ok, output, input_tokens, output_tokens, cost_usd, duration_ms, num_turns, model, attempts
   output 裡有： action, reply, date, room, start, end, assumptions ；reply 有 52 個字
產品事件（EVT-02 nl_response_shown，event_id 41432 的 props）：
   session_id, device, app_version, request_id, turn, action, prompt_version, model, latency_ms, cost_usd, input_tokens, output_tokens
```

兩個差別：

- **版本放哪裡**。凍結 run 的每一列沒有 prompt 版本，版本記在同目錄的 `MANIFEST.json`（`"prompt": "prompts/booking_v0.md"`）。實驗裡一個 run 只跑一個版本，這樣夠用。上線之後，同一天可能有一半租戶在新版、一半在舊版，或者新版出事、退回舊版；版本不跟著每一列走，事後就分不開。
- **原文放哪裡**。呼叫紀錄有完整的 `output`：reply 全文、`assumptions`。產品事件一個字都不記，只記 `char_count`、token 數與 `action`。這是 events.md 的規則 6，依據是 [Ch 10](./10-data-classification.md) 的資料分級：呼叫紀錄是唯一存原文的地方，30 天後刪除、存取限 on-call 工程師與 PM；事件表會被拿去做各種分析、沒有 30 天刪除的規定（保存依產品分析政策另定）、看得到的人多，不能放使用者打的那句話。要回查原文，就拿 `request_id` 去呼叫紀錄找。

## 四、用 `trace.py metrics` 檢查規格、指標與資料對得上

規格寫完，最怕的是它和指標字典、和資料庫各說各話。`scripts/trace.py metrics`（實作在 `scripts/trace_metrics.py`）一次檢查這幾項：

| 代號 | 檢查什麼 |
|---|---|
| M1 | 每個 MET 的「來源事件」引用的 EVT 都存在，名稱也和 events.md 一致 |
| M2 | 雙向對得上：MET 列了 EVT，那個 EVT 的「對應指標」也要列這個 MET；反之亦然 |
| M3、M4 | 每個 MET 的 SQL 在 `events.db` 跑得出數字；字典寫的基準值等於 SQL 算的 |
| E1 | events.md 的範例 JSON 都是資料庫裡真的那一列 |
| E2 | 資料庫每一列事件都符合 events.md：名稱、必帶、沒有規格外的屬性、型別、列舉、範圍、格式、條件屬性，以及事件之間的一致性 |
| B1 | `artifacts/baseline_numbers.json` 和 SQL 現算的一致（Ch 18 引用的基準數字從這裡來） |

這支腳本只讀不寫（資料庫以唯讀模式開），可以直接在 lab 跑：

```bash
uv run python scripts/trace.py metrics
```

```
metrics metrics.md ↔ events.md ← events.db（16 個 MET、14 個 EVT）
  [OK  ] M1 MET-01：引用 3 個 EVT
（略：M1 MET-02～MET-16）
  [OK  ] M2 全部：16 個 MET、14 個 EVT 雙向對得上
  [OK  ] M3 MET-01：sql/met01_nl_2min_completion.sql：pilot/treatment=66.1
  [OK  ] M4 MET-01：上線後才有；模擬試點 treatment = 66.1
（略：MET-02～MET-07）
  [OK  ] M3 MET-08：sql/met08_cost_per_success.sql：pilot/treatment=0.000469
  [OK  ] M4 MET-08：上線後才有；模擬試點 treatment = 0.000469
  [OK  ] M3 MET-09：sql/met09_p95_latency.sql：pilot/treatment=3676
  [OK  ] M4 MET-09：上線後才有；模擬試點 treatment = 3676
（略：MET-10～MET-16、E1 EVT-01～EVT-14）
  [OK  ] E2 events：37604 列事件都符合 events.md（名稱、屬性、型別、列舉、範圍、格式、條件、一致性）
  [OK  ] E2 pilot_events：12068 列事件都符合 events.md（名稱、屬性、型別、列舉、範圍、格式、條件、一致性）
  [OK  ] B1 baseline_numbers.json：16 個指標、10 支輔助查詢都和 SQL 現算的一致
總計：OK 66、WARN 0、FAIL 0
```

MET-01、MET-03～MET-09 的基準值都是「上線後才有」（MET-02 以 session 計，基準期就算得出 13.9%）：基準期功能還沒上線，沒有任何 `nl_` 事件，腳本反過來檢查「基準期真的沒有列、試點 treatment 真的算得出數字」。試點的數字（MET-08 的 $0.000469、MET-09 的 3676 ms，p95 用 SQL 的最近秩算法）來自**模擬**的試點，只證明「上線後量得到」，不是成效。

全綠的時候看不出腳本有沒有牙齒。弄壞一處試試：假設寫規格的人忘了婉拒，把 EVT-02 的 `action` 列舉只寫兩個值。改在暫存副本上，不動 LAB 的檔案：

```bash
W=/tmp/aipm/ch19; mkdir -p $W
sed 's/列舉：`propose`、`clarify`、`decline`/列舉：`propose`、`clarify`/' artifacts/events.md > $W/events_enum.md
uv run python scripts/trace.py metrics --events $W/events_enum.md | grep -v '\[OK'
```

```
metrics metrics.md ↔ events_enum.md ← events.db（16 個 MET、14 個 EVT）
  [FAIL] E2 pilot_events.nl_response_shown：action 的值 'decline' 不在列舉內（51 筆，例如 event_id 37845）
總計：OK 65、WARN 0、FAIL 1
```

E2 抓到了：資料裡有 51 筆婉拒，規格卻說只有兩種動作。規格和資料對不上時，要先問**哪一邊錯**；這一次是規格漏了，但如果是 App 送了規格外的值（例如前端自己發明了 `"retry"`），錯的就是埋點。

## 五、交叉檢查：降級情境沒有事件

第四節的檢查是「規格 ↔ 指標 ↔ 資料」三方對得上。它檢查不了規格**本身漏了什麼**。要找漏洞，得拿另一份文件來對：[Ch 17](./17-acceptance-scenarios.md) 的 [acceptance.md](./lab/artifacts/acceptance.md) 每條 AC 都有「上線後觀測」欄，我們逐條問「這一欄指得到事件嗎？」

大部分指得到。指不到的是降級情境：

| AC | 情境 | 上線後觀測欄寫的 |
|---|---|---|
| AC-19 | 模型逾時 | 後端呼叫紀錄（沒有 EVT-02）；MET-09 看不到逾時的請求 |
| AC-20 | 模型拒答或 API 錯誤 | 後端呼叫紀錄 |
| AC-21 | 輸出不合 schema | 後端呼叫紀錄 |
| AC-22 | 後端重驗沒過 | 後端呼叫紀錄 |

四種失敗，畫面上都沒有回應，所以依規則 2 都不送 `nl_response_shown`。在事件表裡，它們**完全不存在**。看模擬試點：

```bash
sqlite3 -header -column data/events.db "
WITH s AS (SELECT DISTINCT json_extract(props, '$.request_id') AS r FROM pilot_events WHERE name = 'nl_request_submitted'),
     shown AS (SELECT DISTINCT json_extract(props, '$.request_id') AS r FROM pilot_events WHERE name = 'nl_response_shown')
SELECT (SELECT COUNT(*) FROM s) AS submitted,
       (SELECT COUNT(*) FROM s WHERE r NOT IN (SELECT r FROM shown)) AS no_response;"
```

```
submitted  no_response
---------  -----------
463        0          
```

463 個請求，0 個沒有回應。讀儀表的人會以為「試點期間沒有失敗」。真正的原因是：模擬資料是照這份規格產生的，規格沒有失敗事件，產生器也就沒有產生失敗。真實上線時，「有送出、沒有任何回應」的請求數，是我們從事件表唯一看得到的失敗痕跡，而且分不出是逾時、拒答還是被後端擋下。

### 漏掉的不只是次數，還有錢

MET-08 每次成功任務成本的定義寫「失敗、放棄與追問的每一輪都算在分子裡，因為那些錢一樣花掉了」，這是 [Ch 9](./09-cost-per-successful-task.md) 的公式。可是它的 SQL 分子是「所有 `nl_response_shown` 的 `cost_usd` 加總」。逾時、拒答、被後端擋下的呼叫，錢花掉了，卻沒有 EVT-02，**不在分子裡**。

漏多少？用 Ch 9 凍結的難題組做一個思考實驗：把 `runs/costhard_v0_haiku` 的 20 次呼叫當成 20 次上線請求，假設後端照 [prd.md](./lab/artifacts/prd.md) 第 4 節重驗，被擋下的那幾筆就不會有 EVT-02。

```bash
uv run python - <<'EOF'
import json
rows = [json.loads(l) for l in open("runs/costhard_v0_haiku/results.jsonl")]
grades = {g["id"]: g for g in map(json.loads, open("runs/costhard_v0_haiku/grades.jsonl"))}
total = sum(r["cost_usd"] for r in rows)
succ = sum(g["det_pass"] for g in grades.values())
blocked = [r for r in rows if any(x.startswith(("P1_", "R1_", "R2_", "R3_", "in_the_past", "room_not_exist"))
                                  for x in grades[r["id"]]["reasons"])]
lost = sum(r["cost_usd"] for r in blocked)
print(f"嘗試 {len(rows)} 次、成功 {succ} 次、總成本 ${total:.5f}")
for r in blocked:
    print(f"後端會擋下：{r['id']} {grades[r['id']]['reasons']} 成本 ${r['cost_usd']:.5f} 延遲 {r['duration_ms']} ms")
print(f"含被擋下的呼叫：${total/succ:.5f}／success")
print(f"只加總有顯示的回應：${(total-lost)/succ:.5f}／success（少算 {lost/total:.1%}）")
EOF
```

```
嘗試 20 次、成功 17 次、總成本 $0.02088
後端會擋下：K31 ['wrong_action:decline->propose', 'P1_over_4h'] 成本 $0.00078 延遲 3013 ms
含被擋下的呼叫：$0.00123／success
只加總有顯示的回應：$0.00118／success（少算 3.8%）
```

$0.00123 就是 KEY_NUMBERS C 節 Ch 9 算出的難題組每次成功成本（成本是 `claude -p` 路徑的上界，以 2026-11 官方價目為準）。K31（「12/24 整天的 Tokyo」）被提了 12 小時，P1 檢查會擋下它，那 $0.00078 照 MET-08 的 SQL 就消失了。這一組只少算 3.8%，數字不大；問題在於**它是單向的**：失敗越多，少算越多，而失敗變多正是我們最想從護欄看到的事。這裡只是用 Ch 9 的題目當示範，不是上線後真的會漏這個比例（K32、K33 的錯是顯示出來的，照樣會有 EVT-02）。

### 補一個事件，但先不給編號

交叉檢查的結論寫在 events.md 末尾的「待加」節：下一版事件規格要加一個「請求失敗」事件，暫名 `nl_request_failed`，必帶 `request_id`、`prompt_version`、`error_type`（`timeout`／`refused`／`schema_invalid`／`backend_rejected`）、`latency_ms`、`cost_usd`，並把它的 `cost_usd` 併進 MET-08 的分子。`events.db` 裡沒有這個事件，因為模擬資料是在這次交叉檢查之前產生的。

為什麼刻意不給它一個 EVT 編號？在副本上試試看把它正式編成 EVT-15：

```bash
W=/tmp/aipm/ch19; mkdir -p $W/evt15 && cp artifacts/events.md artifacts/metrics.md $W/evt15/
uv run python - "$W/evt15/events.md" <<'EOF'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
section = """## EVT-15 nl_request_failed

- **觸發時機**：後端放棄這一次請求、改給使用者退路的那一刻。
- **送出端**：後端
- **對應指標**：MET-08

| 屬性 | 型別 | 必帶 | 允許值或格式 | 範例 |
|---|---|---|---|---|
| request_id | string | 是 | 同 EVT-01 | `"req_000000000000"` |
| prompt_version | string | 是 | `prompts/` 底下的檔名去掉 `.md` | `"booking_v2"` |
| error_type | string | 是 | 列舉：`timeout`、`refused`、`schema_invalid`、`backend_rejected` | `"timeout"` |
| latency_ms | integer | 是 | 範圍：≥ 0 | `8000` |
| cost_usd | number | 是 | 範圍：≥ 0 | `0.0008` |

"""
t = p.read_text(encoding="utf-8")
p.write_text(t.replace("## 上線時既有事件要改的地方", section + "## 上線時既有事件要改的地方"), encoding="utf-8")
EOF
uv run python scripts/trace.py metrics --events $W/evt15/events.md --metrics $W/evt15/metrics.md | grep -v '\[OK'
```

```
metrics metrics.md ↔ events.md ← events.db（16 個 MET、15 個 EVT）
  [FAIL] M2 EVT-15：MET-08 的「來源事件」沒有 EVT-15
總計：OK 65、WARN 0、FAIL 1
```

M2 要求雙向，那就把 MET-08 的來源事件也補上：

```bash
W=/tmp/aipm/ch19
uv run python - "$W/evt15/metrics.md" <<'EOF'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); t = p.read_text(encoding="utf-8")
old = "| 來源事件 | EVT-02 nl_response_shown、EVT-11 booking_created |"
p.write_text(t.replace(old, old[:-2] + "、EVT-15 nl_request_failed |"), encoding="utf-8")
EOF
uv run python scripts/trace.py metrics --events $W/evt15/events.md --metrics $W/evt15/metrics.md | grep 'MET-08\|總計'
```

```
  [OK  ] M1 MET-08：引用 3 個 EVT
  [OK  ] M3 MET-08：sql/met08_cost_per_success.sql：pilot/treatment=0.000469
  [OK  ] M4 MET-08：上線後才有；模擬試點 treatment = 0.000469
總計：OK 66、WARN 0、FAIL 0
```

全綠，可是 MET-08 還是 $0.000469：SQL 一個字沒改，從來沒讀 EVT-15；資料庫裡也沒有任何一列 EVT-15。腳本管的是「編號互相指得到、SQL 跑得出數字」，管不到「SQL 真的用了這個事件」。在 SQL 與資料跟上之前給它編號，等於讓檢查替一個還是錯的數字背書。所以參考版本把它留在「待加」：看得到、說得出缺什麼，但不假裝已經接上。

## 六、腳本全綠也抓不到的：送了幾次

events.md 的 EVT-09 寫「改一次送一筆」，並在「已知問題」記了一行：手機 App 5.4.0（2026-11-02 起）每次套用篩選會送兩筆一模一樣的事件。第四節 E2 對 `events` 表是全綠的，因為每一筆重複的事件，單看都完全合規格。重複要用另一支查詢找：

```bash
sqlite3 -header -column data/events.db < sql/dq_duplicate_events.sql
```

```
name              device  app_version  duplicated_events  extra_rows  first_seen           last_seen          
----------------  ------  -----------  -----------------  ----------  -------------------  -------------------
room_filter_used  mobile  5.4.0        594                594         2026-11-02 08:25:55  2026-11-30 19:01:06
```

594 列多出來的事件，全部在手機 5.4.0、從 11-02 開始。這是產生器刻意放的訊號（`data/README.md` 的 `mobile_dup`），模擬的是真實產品很常見的埋點錯誤。誰在數 `room_filter_used` 的列數，手機的篩選使用量從 11 月起就虛胖；漏斗一律以 session 去重，就不受影響（[Ch 38](./38-product-data-basics.md) 會再談事件層級與使用者層級的分母）。

E2 檢查的是**每一列長得對不對**；「什麼時候送、送幾次」是規格裡的時序與次數，要用資料品質查詢（`sql/dq_*.sql`）檢查。兩種檢查都要有：籃球記錄台上，每一筆記錄格式都對，同一球記兩次，命中率照樣是錯的。

## 底層機制：屬性表就是檢查規則

`trace_metrics.py` 沒有另外一份機器讀的 schema，它直接讀 events.md 的屬性表，用幾條規則把「允許值或格式」那一欄變成檢查（`compile_spec`）：

```python
enum = re.search(r"列舉：(.*?)(?:；|$)", rule)            # 列舉：`a`、`b` → 值必須在清單內
rng = re.search(r"範圍：\s*≥\s*(-?\d+)", rule)              # 範圍：≥ 0     → 下限
fmt = re.search(r"格式：`([^`]+)`", rule)                   # 格式：`YYYY-MM-DD HH:MM:SS`
cond = re.search(r"當\s*`(\w+)`\s*=\s*`(\w+)`", req)        # 必帶欄寫「當 `created_via` = `nl`」→ 條件屬性
```

好處是規格只有一份，人讀的和機器檢查的是同一張表。代價是**寫法變成契約**：不照這幾個關鍵字寫，檢查會安靜地跳過。把第四節的錯誤換個寫法：

```bash
W=/tmp/aipm/ch19; mkdir -p $W
sed 's/列舉：`propose`、`clarify`、`decline`/可選值：`propose`、`clarify`/' artifacts/events.md > $W/events_wording.md
uv run python scripts/trace.py metrics --events $W/events_wording.md | grep -v '\[OK'
```

```
metrics metrics.md ↔ events_wording.md ← events.db（16 個 MET、14 個 EVT）
總計：OK 66、WARN 0、FAIL 0
```

一樣漏了 `decline`，只因為寫成「可選值」，51 筆婉拒就通過了。要嘛團隊約定好寫法（events.md 的屬性表就是範本），要嘛像 Segment Protocols 那樣把追蹤計畫寫成 JSON Schema，讓機器直接驗證。

PM 需要知道的就到這裡：屬性表的每一格都可能是一條檢查，寫的時候當成程式碼寫。

## 對比與取捨

三種紀錄，常被混成一種：

| | 工程 trace（AI 應用 Ch 21、harness Ch 35） | 後端呼叫紀錄 | 產品事件（本章） |
|---|---|---|---|
| 一列代表 | 一次模型呼叫、一個工具步驟 | 一次功能呼叫：情境、原句、完整輸出 | 使用者經歷的一個時刻 |
| 誰讀 | 工程師除錯 | on-call 工程師與 PM 回查 | PM、資料團隊算指標 |
| 記不記原文 | 視環境（全文、遮蔽或 hash） | 記，唯一存原文的地方 | 不記，只記字數與列舉值 |
| 留多久 | 依工程政策 | 30 天（Ch 10） | 依產品分析政策（Ch 10） |
| 改名的代價 | 低 | 低 | 高：查詢、儀表、趨勢全斷 |
| 失敗時 | 有（錯誤 span） | 有 | **這版規格沒有**（第五節） |

三者用 `request_id` 串起來。指標從事件算，數字怪了用 `request_id` 去呼叫紀錄看原文，還看不懂再去 trace 看每一步。

**為什麼不選 B：自動埋點（autocapture），每個點擊都記。** 它省掉寫規格的功夫，可是「點擊」不是我們要的時刻：`shown` 是渲染完成、`booking_created` 是後端寫入成功，這兩個時刻都不是點擊，自動埋點捕捉不到。自動埋點適合探索「使用者點了什麼」，不適合當指標的來源。

**為什麼不選 B：讓前端在確認後送「預約成功」。** 前端不知道後端寫入有沒有成功（AC-23）。觀眾記的分數再準，也不能拿來排名。

**為什麼不選 B：把 reply 原文放進事件，分析起來方便。** 事件表留得久、看得到的人多；原文可能有客戶名、預約人姓名（Ch 10 列的未解風險）。要讀原文，去 30 天就刪的呼叫紀錄讀。

**這一版沒收的兩件事。** 一是起點卡的成功指標 S2（操作次數）：要記開啟輸入框到預約成立之間每一次點擊與輸入，等於上面不選的自動埋點；[prd.md](./lab/artifacts/prd.md) 第 5 節的對照表已經把 S2 的指標標成「無」，這一版接受它沒有指標，真要量，在試用時由人計比在正式環境記每次點擊便宜。二是「想要的房或時段不可行」：表單那一側只有 EVT-09 的 `result_count = 0` 當代理（[Ch 14](./14-prioritization.md) 用過，[Ch 18](./18-metrics-dictionary.md) 寫了它的三個偏差）；一句話那一側，EVT-06 婉拒卡不帶原因，分不出「沒有房」和「不在功能範圍」。要直接量，最小的改動是替 EVT-06 加一個原因列舉，但原因是模型判的，得先有評測量它判得準不準。兩件都沒有進 events.md 的「待加」，只在檔尾記成已知缺口。

## 踩雷集錦

1. **在發出請求或收到 API 回應時就送 `shown`**：延遲看起來快一截，逾時的請求也被算成「顯示了」。`shown` 要等畫面渲染完成，`latency_ms` 量到畫面。
2. **拿前端事件當預約成立**：按了確認（EVT-03）不等於訂成（EVT-11）。所有成功類指標只認後端事件。
3. **版本只記在部署紀錄**：新舊版並存或退回舊版的那幾天，數字分不開。`prompt_version`、`model`、`app_version` 每一列都帶。
4. **失敗沒有事件**：逾時、拒答、被後端擋下都不送 `shown`，事件表裡看起來零失敗，MET-08 的分子也漏掉那些錢。每條降級 AC 都要問「上線後在事件表看得到嗎」。
5. **屬性表寫成自己的格式**：寫「可選值」而不是「列舉：」，檢查會安靜地跳過。規格的寫法照範本，改完用弄壞的副本試一次腳本有沒有牙齒。
6. **數事件列數，不數 session 或請求**：手機 5.4.0 的重複送出讓 `room_filter_used` 多了 594 列，每一列都合規格。先決定分母是什麼，再決定怎麼去重。

## 進階：再往深一層

- **事件也要版本**。要改一個屬性的意思（例如 `latency_ms` 從「到伺服器回應」改成「到畫面顯示」），不要沿用舊名，加一個新屬性或新事件，讓舊查詢繼續算舊的東西。Segment Protocols 的 Tracking Plan Event Versioning 是一種做法。
- **`request_id` 誰產生**。前端產生的好處是請求還沒到後端就有 id，逾時也串得起來；後端產生比較不會重複。AC-19 寫「不自動重試」，重試時要不要沿用同一個 id，是加 `nl_request_failed` 時要一起決定的事。
- **多輪追問的 `turn`**。events.md 讓每一輪回應各送一筆 EVT-02，追問、回答、再回應都帶同一個 `request_id`。但 23 條 AC 與評測都是單輪，多輪的事件在模擬資料裡有（`turn` 最大到幾，可以自己查），評測卻還沒涵蓋；Ch 17 進階已經記下這個限制。
- **上線後抽樣複評靠 `request_id`**。事件表沒有原文，所以 [Ch 33](./33-launch-gates-monitoring.md) 的觀測計畫要從事件挑出樣本，再拿 `request_id` 回呼叫紀錄取輸出給評審讀。事件規格沒有串接用的 id，之後的品質觀測就接不上。
- **工程 trace 的標準化**。AI 應用 Ch 21 的「2. OpenTelemetry + 任何後端」談的是 trace 的通用格式；產品事件沒有對應的業界標準，各家分析工具各有規範。這也是為什麼事件規格要自己寫成文件，並用腳本守住。

## 動手練習

1. **把 `nl_request_failed` 寫完整**：照 events.md 的格式寫出觸發時機、「不算」、送出端、屬性表與一筆範例 JSON（`event_id` 自己編，標明是示意）。再寫一版 MET-08 的 SQL 草稿，把它的 `cost_usd` 併進分子，在 `events.db` 上跑一次，預測結果會不會變。
2. **再倒推一個指標**：只看 metrics.md 的 MET-05（追問後完成率）的分子與分母，列出需要的事件與屬性，再和 events.md 對照，看有沒有你多列或漏列的。
3. **條件屬性改成必帶**：把 EVT-11 的 `request_id` 從「當 `created_via` = `nl`」改成「是」，存到 `$W`，跑 `trace.py metrics --events`。先預測哪一項 FAIL、兩張表各有幾筆，再跑。
4. **關掉重複送出**：`uv run python scripts/gen_events.py --out $W/events_nodup.db --off mobile_dup` 另產一份資料庫（約 1 秒），對它跑 `sql/dq_duplicate_events.sql`，再比較兩份 `events` 表的列數。

<details>
<summary>練習 1、3、4 的提示</summary>

練習 1：分子可以寫成 `nl_response_shown` 與 `nl_request_failed` 兩者 `cost_usd` 的 UNION ALL 再加總。`events.db` 裡沒有任何 `nl_request_failed`，所以數字不會變，這正是第五節的重點：SQL 改對了，資料還沒跟上，指標依然少算。

練習 3：表單建立的預約沒有 `request_id`。作者實跑的結果是兩筆 FAIL：`events.booking_created` 缺必帶屬性 `request_id`（6293 筆，基準期的預約全部是表單）、`pilot_events.booking_created`（1618 筆）。

練習 4：重複查詢沒有任何輸出列；`events` 表從 37604 列變成 37010 列，差 594，正好是多送的那些。

</details>

## 本章重點整理

- 事件規格從指標倒推：分子分母裡的名詞是事件，條件是屬性；EVT-02、EVT-11 撐起大半的字典，定義要最清楚。
- 一個事件只描述一個時刻；`shown` 要畫面真的顯示才送，預約成立只認後端的 `booking_created`。
- 必帶屬性各有用途：`request_id` 串起一句話的一生、`prompt_version` 與 `model` 讓版本跟著每一列走、`latency_ms` 量到畫面、`cost_usd` 給成本護欄；原文不進事件表。
- `trace.py metrics` 守住規格、指標、資料三方一致，但它管編號與每一列的形狀，不管規格漏了什麼、SQL 有沒有真的讀到事件、同一件事送了幾次。
- 交叉檢查 AC 的「上線後觀測」欄找得到規格的洞：降級情境沒有事件，MET-08 的分子漏掉失敗呼叫的錢，而且失敗越多漏越多。
- 工程 trace、後端呼叫紀錄、產品事件是三種紀錄，用 `request_id` 串起來，不能互相取代。

## 自我檢核

- [ ] 不看本章，說出 `nl_response_shown` 在哪四種降級情境下不送，以及這會讓哪兩個指標看不到什麼。
- [ ] `nl_proposal_confirmed` 與 `booking_created` 的筆數在真實資料裡對不上時，差額代表什麼？在模擬資料裡為什麼相等？
- [ ] 為什麼凍結 run 的每一列可以不記 prompt 版本，上線後的事件卻一定要記？
- [ ] 把 `nl_request_failed` 正式編成 EVT-15、雙向補齊後 `trace.py metrics` 全綠，這時 MET-08 的數字對了嗎？為什麼？
- [ ] 同事把屬性表的「列舉：」改成「可選值：」，說只是措辭。你會怎麼證明不只是措辭？
- [ ] 想一個你負責的功能裡的「看到」事件：它現在是在哪一刻送的？如果失敗了，事件表裡留下什麼？

## 延伸閱讀

- **[Data Collection Best Practices](https://www.twilio.com/docs/segment/protocols/tracking-plan/best-practices)** — Twilio Segment 官方文件（持續更新）
  - **讀哪裡**：「Formalize your naming and collection standards」「Create a Tracking Plan」「Define your Track events」「Define your Track event properties」
  - **學到什麼**：先定業務目標再定事件、命名規範要統一；對應本章第一節的倒推與 events.md 的命名規則
  - **前提知識**：無
- **[Spec: Track](https://www.twilio.com/docs/segment/connections/spec/track)** — Twilio Segment 官方文件（持續更新）
  - **讀哪裡**：「Event」底下的「Segment recommends event names built from a noun and past-tense verb」，以及「Properties」「Context」
  - **學到什麼**：事件名稱用「名詞＋過去式動詞」、哪些資訊放屬性、哪些放 context；對應 `booking_created` 這種命名，以及前端共同屬性（`session_id`、`device`、`app_version`）
  - **前提知識**：無
- **[Protocols Tracking Plan](https://www.twilio.com/docs/segment/protocols/tracking-plan/create)** — Twilio Segment 官方文件（持續更新）
  - **讀哪裡**：「Edit underlying JSON Schema」與「Track event JSON schema」、「Tracking Plan Event Versioning」
  - **學到什麼**：追蹤計畫寫成 JSON Schema 讓機器驗證、事件也要有版本；和本章「屬性表就是檢查規則」是同一個想法的另一種做法
  - **前提知識**：看得懂 JSON Schema（本課 `schema/booking.schema.json` 就是一例）
- **[Trustworthy Online Controlled Experiments](https://www.cambridge.org/core/books/trustworthy-online-controlled-experiments/D97B26382EB0EB2DC2019A7A7B518F59)** — Ron Kohavi、Diane Tang、Ya Xu，Cambridge University Press（2020）
  - **讀哪裡**：第 13 章 Instrumentation（只核對到書目與目錄）
  - **學到什麼**：這本書把埋點（Instrumentation）獨立成一章，和指標（第 6–7 章）、可信度護欄（第 21 章）分開講；可以當作本章到 Ch 33 這一段的對照地圖
  - **前提知識**：讀過 Ch 18 的指標字典更好

指標字典、事件規格、驗收情境、PRD 都寫完了，而且彼此用腳本對過編號。但這些全是我們寫給自己看的，我們知道的事會自動補上文件沒寫的地方。下一章找一個完全沒有上下文的讀者，看他讀完這一包，有哪些地方只能用猜的。

→ [Ch 20 — 冷讀：讓沒有上下文的讀者找缺口](./20-cold-read.md)

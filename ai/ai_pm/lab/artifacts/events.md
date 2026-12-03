# 事件規格（EVT）：一句話訂會議室

作者的參考版本（Ch 19 的參考答案）。章節會教怎麼從指標字典倒推出這份規格；這裡給你對答案。

- 指標字典在 [metrics.md](./metrics.md)，每個 MET 的「來源事件」都指向這裡的 EVT 編號，每個 EVT 的「對應指標」也指回去。
- 資料在 `data/events.db`（**合成資料**，由 `scripts/gen_events.py` 用固定 seed 產生，說明見 [data/README.md](../data/README.md)）：基準期的 `events` 表只有 EVT-08～EVT-14（功能還沒上線），模擬試點期的 `pilot_events` 表有全部 14 個事件（control 組沒有 `nl_` 事件）。
- 檢查：`uv run python scripts/trace.py metrics`（實作在 `scripts/trace_metrics.py`）會核對 MET 與 EVT 的編號互相對得上、每支指標 SQL 跑得出數字、這裡的範例 JSON 是資料庫裡真的那一列，並逐筆檢查資料庫裡的事件屬性符合這份規格（必帶、型別、列舉、範圍、格式、條件屬性）。

## 命名與觸發的規則

1. **名稱**：全小寫、底線分隔，`物件_動作的過去式`（`booking_created`，不寫 `create_booking` 或 `BookingCreated`）。一句話功能的新事件一律加 `nl_` 前綴，查詢時一眼分得出新舊。
2. **一個事件只描述一個時刻**。「看到」類事件（`_shown`、`_viewed`）要等畫面真的顯示才送：請求逾時、回應沒顯示出來，就沒有 `nl_response_shown`。
3. **預約成立只認後端事件**：`booking_created`（EVT-11）是預約成立的唯一依據。前端的「按了送出」（EVT-10）、「按了確認」（EVT-03）都不等於預約成立。
4. **串接用的 id**：`session_id` 串起一次造訪；`request_id` 串起同一句話的所有事件（追問、回應、修改、確認、建立），也能拿去後端的呼叫紀錄找當時的輸入與輸出；`booking_id` 串起一筆預約的一生（建立、取消、報到、釋放）。
5. **版本要跟著事件走**：每個回應都帶 `prompt_version` 和 `model`，每個前端事件都帶 `app_version`。換 prompt、換模型、App 改版之後，指標變了才查得出是哪一版造成的。
6. **不記原文**：使用者打的那句話和模型的輸出不進事件表，事件只記字數（`char_count`）。需要回查時用 `request_id` 到後端的呼叫紀錄找；那份紀錄能放什麼、留多久、誰能看，依 Ch 10 的資料分級。
7. **時間**：`ts` 一律是事件發生的台北時間（UTC+8），格式 `YYYY-MM-DD HH:MM:SS`。屬性裡的會議時間（`start_ts`、`end_ts`）也是台北時間；使用者講的別的時區，在模型那一層就換算完（行為規則 B1）。
8. **系統事件記預約人**：報到、自動釋放這類沒有操作者的事件，`user_id` 記預約人，才能按人、按租戶分析。

## 共同欄位（每一列事件都有）

| 欄位 | 型別 | 說明 |
|---|---|---|
| event_id | integer | 事件流水號，越大越晚寫入 |
| user_id | string | 使用者（`users.user_id`）；系統事件記預約人 |
| tenant_id | string | 租戶（`tenants.tenant_id`） |
| ts | string | 事件發生時間，台北時間 `YYYY-MM-DD HH:MM:SS` |
| name | string | 事件名稱，下面 14 個之一 |
| props | string（JSON 物件） | 事件屬性，依事件不同，見各節 |

## 前端共同屬性

送出端寫「前端」的事件，`props` 除了各節列的屬性，一律還要帶這三個：

| 屬性 | 型別 | 必帶 | 允許值或格式 | 範例 |
|---|---|---|---|---|
| session_id | string | 是 | 同一個分頁或 App 前景期間的 id，閒置超過 30 分鐘換新的 | `"ps000951"` |
| device | string | 是 | 列舉：`web`、`mobile` | `"web"` |
| app_version | string | 是 | 網頁版是 `YYYY.MM`，App 是語意版本 | `"2027.01"`、`"5.5.0"` |

## 事件總表

| 編號 | 事件 | 送出端 | 什麼時候送 |
|---|---|---|---|
| EVT-01 | nl_request_submitted | 前端 | 使用者送出一句話 |
| EVT-02 | nl_response_shown | 前端 | 模型的回應顯示在畫面上（每一輪一筆） |
| EVT-03 | nl_proposal_confirmed | 前端 | 使用者在提案卡按「確認預約」 |
| EVT-04 | nl_proposal_edited | 前端 | 使用者在提案卡上改了一個欄位 |
| EVT-05 | nl_clarify_answered | 前端 | 使用者回答追問並送出 |
| EVT-06 | nl_declined_shown | 前端 | 婉拒卡顯示在畫面上 |
| EVT-07 | nl_feedback | 前端 | 使用者在回應卡按讚或倒讚 |
| EVT-08 | booking_page_viewed | 前端 | 預約頁載入完成、看得到 |
| EVT-09 | room_filter_used | 前端 | 套用篩選、結果列表更新完成 |
| EVT-10 | booking_form_submitted | 前端 | 在表單按「送出預約」 |
| EVT-11 | booking_created | 後端 | 預約寫入成功（預約成立的唯一依據） |
| EVT-12 | booking_cancelled | 後端 | 預約取消成功 |
| EVT-13 | checkin_recorded | 後端 | 報到成功 |
| EVT-14 | no_show_released | 後端 | 開始後 15 分鐘沒報到，系統釋放會議室 |

EVT-01～EVT-07 是一句話功能上線時新埋的；EVT-08～EVT-14 是既有的表單與預約事件，其中 EVT-11 上線時要加屬性（見文末）。

## EVT-01 nl_request_submitted

- **觸發時機**：使用者在一句話輸入框按「送出」或 Enter，前端把請求送往後端的那一刻。
- **不算**：輸入框是空的、被前端擋下（超過字數上限）的不送；回答追問不是新的請求（那是 EVT-05）。
- **送出端**：前端
- **對應指標**：MET-01

| 屬性 | 型別 | 必帶 | 允許值或格式 | 範例 |
|---|---|---|---|---|
| request_id | string | 是 | 這一句話的 id；同一個請求後續的追問、回應、修改、確認與建立都帶同一個 | `"req_b134151a2461"` |
| char_count | integer | 是 | 範圍：≥ 1；只記字數，不記原文 | `29` |

```json
{"event_id": 41431, "user_id": "U00042", "tenant_id": "T01", "ts": "2027-01-12 10:15:30", "name": "nl_request_submitted",
 "props": {"session_id": "ps000951", "device": "web", "app_version": "2027.01", "request_id": "req_b134151a2461", "char_count": 29}}
```

## EVT-02 nl_response_shown

- **觸發時機**：模型的回應渲染在畫面上、使用者看得到的那一刻；同一個請求每一輪回應各送一筆（追問後再回一次，`turn` 就是 2）。
- **不算**：請求失敗或逾時、畫面上沒有任何回應時不送（錯誤由後端的呼叫紀錄記）。所以這個事件算出的延遲看不到逾時的請求。
- **送出端**：前端（`cost_usd`、`input_tokens`、`output_tokens` 由後端算好，隨回應一起傳回前端）
- **對應指標**：MET-03、MET-05、MET-06、MET-08、MET-09

| 屬性 | 型別 | 必帶 | 允許值或格式 | 範例 |
|---|---|---|---|---|
| request_id | string | 是 | 同 EVT-01 | `"req_b134151a2461"` |
| turn | integer | 是 | 範圍：≥ 1；這是同一個請求的第幾輪回應 | `1` |
| action | string | 是 | 列舉：`propose`、`clarify`、`decline` | `"propose"` |
| prompt_version | string | 是 | `prompts/` 底下的檔名去掉 `.md` | `"booking_v2"` |
| model | string | 是 | 模型 ID，不帶日期後綴 | `"claude-haiku-5-5"` |
| latency_ms | integer | 是 | 範圍：≥ 0；從送出（或回答追問）到回應顯示在畫面上的毫秒數 | `1144` |
| cost_usd | number | 是 | 範圍：≥ 0；這一輪呼叫依官方價目換算的等值金額（美元） | `0.000269` |
| input_tokens | integer | 是 | 範圍：≥ 0 | `1802` |
| output_tokens | integer | 是 | 範圍：≥ 0 | `177` |

```json
{"event_id": 41432, "user_id": "U00042", "tenant_id": "T01", "ts": "2027-01-12 10:15:31", "name": "nl_response_shown",
 "props": {"session_id": "ps000951", "device": "web", "app_version": "2027.01", "request_id": "req_b134151a2461", "turn": 1,
           "action": "propose", "prompt_version": "booking_v2", "model": "claude-haiku-5-5", "latency_ms": 1144,
           "cost_usd": 0.000269, "input_tokens": 1802, "output_tokens": 177}}
```

## EVT-03 nl_proposal_confirmed

- **觸發時機**：使用者在提案卡按「確認預約」的那一刻。
- **不算**：確認之後預約有沒有成立，看 EVT-11；按了確認但後端寫入失敗（例如時段剛被別人訂走）就沒有 EVT-11。
- **送出端**：前端
- **對應指標**：MET-03、MET-04

| 屬性 | 型別 | 必帶 | 允許值或格式 | 範例 |
|---|---|---|---|---|
| request_id | string | 是 | 同 EVT-01 | `"req_b134151a2461"` |
| turn | integer | 是 | 範圍：≥ 1；被確認的是第幾輪的提案 | `1` |
| edited | boolean | 是 | 確認前有沒有改過任何欄位；必須和同一輪有沒有 EVT-04 一致 | `true` |

```json
{"event_id": 41434, "user_id": "U00042", "tenant_id": "T01", "ts": "2027-01-12 10:15:52", "name": "nl_proposal_confirmed",
 "props": {"session_id": "ps000951", "device": "web", "app_version": "2027.01", "request_id": "req_b134151a2461", "turn": 1, "edited": true}}
```

## EVT-04 nl_proposal_edited

- **觸發時機**：使用者在提案卡上改了一個欄位、離開那個欄位時；改了幾個欄位就送幾筆。
- **不算**：同一個欄位改了又改只送一筆；點進欄位沒改就離開不送。
- **送出端**：前端
- **對應指標**：MET-04

| 屬性 | 型別 | 必帶 | 允許值或格式 | 範例 |
|---|---|---|---|---|
| request_id | string | 是 | 同 EVT-01 | `"req_b134151a2461"` |
| turn | integer | 是 | 範圍：≥ 1；被修改的是第幾輪的提案 | `1` |
| field | string | 是 | 列舉：`room`、`date`、`start`、`end`、`attendees` | `"room"` |

```json
{"event_id": 41433, "user_id": "U00042", "tenant_id": "T01", "ts": "2027-01-12 10:15:49", "name": "nl_proposal_edited",
 "props": {"session_id": "ps000951", "device": "web", "app_version": "2027.01", "request_id": "req_b134151a2461", "turn": 1, "field": "room"}}
```

## EVT-05 nl_clarify_answered

- **觸發時機**：模型追問之後，使用者打了回答並送出的那一刻。
- **不算**：使用者沒回答、改去用表單，不送（那是 MET-05 的失敗）。
- **送出端**：前端
- **對應指標**：MET-05

| 屬性 | 型別 | 必帶 | 允許值或格式 | 範例 |
|---|---|---|---|---|
| request_id | string | 是 | 同 EVT-01 | `"req_5b5fa9fe01aa"` |
| turn | integer | 是 | 範圍：≥ 1；被回答的是第幾輪的追問 | `1` |
| char_count | integer | 是 | 範圍：≥ 1；只記字數，不記原文 | `7` |

```json
{"event_id": 39837, "user_id": "U00042", "tenant_id": "T01", "ts": "2027-01-07 14:43:43", "name": "nl_clarify_answered",
 "props": {"session_id": "ps000560", "device": "mobile", "app_version": "5.5.0", "request_id": "req_5b5fa9fe01aa", "turn": 1, "char_count": 7}}
```

## EVT-06 nl_declined_shown

- **觸發時機**：婉拒卡顯示在畫面上的那一刻。它和同一輪 `action = decline` 的 EVT-02 同時送出。
- **為什麼另外埋**：婉拒卡是獨立元件，帶著自己的退路按鈕（改用表單；租戶設定了行政窗口時多一個「聯絡行政」）。MET-07 要追的是「婉拒之後使用者去哪了」，需要知道當時給了哪些退路。
- **不算**：算婉拒率請用 EVT-02 的 `action`，不要把 EVT-02 和 EVT-06 加起來，會重複計算。
- **送出端**：前端
- **對應指標**：MET-07

| 屬性 | 型別 | 必帶 | 允許值或格式 | 範例 |
|---|---|---|---|---|
| request_id | string | 是 | 同 EVT-01 | `"req_ac0f18975556"` |
| turn | integer | 是 | 範圍：≥ 1 | `1` |
| fallback_offered | string[] | 是 | 列舉：`form`、`contact_admin` | `["form", "contact_admin"]` |

```json
{"event_id": 38515, "user_id": "U00049", "tenant_id": "T01", "ts": "2027-01-05 11:08:00", "name": "nl_declined_shown",
 "props": {"session_id": "ps000228", "device": "web", "app_version": "2027.01", "request_id": "req_ac0f18975556", "turn": 1,
           "fallback_offered": ["form", "contact_admin"]}}
```

## EVT-07 nl_feedback

- **觸發時機**：使用者在回應卡按讚或倒讚的那一刻；倒讚時可以再選一個原因。
- **不算**：同一輪回應改按另一個，以最後一次為準（後端去重）；沒按不送，所以「沒倒讚」不等於「滿意」。
- **送出端**：前端
- **對應指標**：MET-06

| 屬性 | 型別 | 必帶 | 允許值或格式 | 範例 |
|---|---|---|---|---|
| request_id | string | 是 | 同 EVT-01 | `"req_27da53ad1ec1"` |
| turn | integer | 是 | 範圍：≥ 1；被評的是第幾輪的回應 | `1` |
| rating | string | 是 | 列舉：`up`、`down` | `"down"` |
| reason | string | 否 | 列舉：`wrong_time`、`wrong_room`、`misunderstood`、`too_slow`、`other`；只有倒讚時可選 | `"misunderstood"` |

```json
{"event_id": 41226, "user_id": "U01086", "tenant_id": "T16", "ts": "2027-01-11 17:49:37", "name": "nl_feedback",
 "props": {"session_id": "ps000901", "device": "web", "app_version": "2027.01", "request_id": "req_27da53ad1ec1", "turn": 1,
           "rating": "down", "reason": "misunderstood"}}
```

## EVT-08 booking_page_viewed

- **觸發時機**：預約頁載入完成、畫面看得到的那一刻；每次進入預約頁送一筆（一句話輸入框也在這一頁）。
- **不算**：從「我的預約」頁取消預約不經過預約頁，不送這個事件；所以只有取消動作的 session 不在漏斗的分母裡。
- **送出端**：前端（只有前端共同屬性）
- **對應指標**：MET-02、MET-12、MET-13、MET-14、MET-15

```json
{"event_id": 5905, "user_id": "U00037", "tenant_id": "T01", "ts": "2026-09-16 13:51:58", "name": "booking_page_viewed",
 "props": {"session_id": "s001689", "device": "web", "app_version": "2026.09"}}
```

## EVT-09 room_filter_used

- **觸發時機**：使用者套用篩選（日期、時段、人數、設備），結果列表更新完成的那一刻；改一次送一筆。
- **已知問題**：手機 App 5.4.0（2026-11-02 起）每次套用篩選會送兩筆一模一樣的事件。數漏斗一律以 session 去重；找重複的查詢在 `sql/dq_duplicate_events.sql`。
- **送出端**：前端
- **對應指標**：MET-12

| 屬性 | 型別 | 必帶 | 允許值或格式 | 範例 |
|---|---|---|---|---|
| filters | string[] | 是 | 列舉：`date`、`time`、`capacity`、`equipment` | `["date", "time", "equipment"]` |
| result_count | integer | 是 | 範圍：≥ 0；套用篩選後畫面上可訂的房間數 | `1` |

```json
{"event_id": 5909, "user_id": "U00037", "tenant_id": "T01", "ts": "2026-09-16 13:52:19", "name": "room_filter_used",
 "props": {"session_id": "s001689", "device": "web", "app_version": "2026.09", "filters": ["date", "time", "equipment"], "result_count": 1}}
```

## EVT-10 booking_form_submitted

- **觸發時機**：使用者在表單按「送出預約」、請求送往後端之前。
- **不算**：這不是預約成立。被前端欄位檢查擋下（漏填）也會送，所以一個 session 可能有好幾筆；成立與否看 EVT-11。
- **送出端**：前端
- **對應指標**：MET-12

| 屬性 | 型別 | 必帶 | 允許值或格式 | 範例 |
|---|---|---|---|---|
| room | string | 是 | 會議室名稱（`rooms.room`） | `"Tokyo"` |
| start_ts | string | 是 | 格式：`YYYY-MM-DD HH:MM:SS` | `"2026-09-17 16:30:00"` |
| end_ts | string | 是 | 格式：`YYYY-MM-DD HH:MM:SS` | `"2026-09-17 17:30:00"` |
| attendees | integer | 是 | 範圍：≥ 1 | `12` |

```json
{"event_id": 5913, "user_id": "U00037", "tenant_id": "T01", "ts": "2026-09-16 13:55:06", "name": "booking_form_submitted",
 "props": {"session_id": "s001689", "device": "web", "app_version": "2026.09", "room": "Tokyo",
           "start_ts": "2026-09-17 16:30:00", "end_ts": "2026-09-17 17:30:00", "attendees": 12}}
```

## EVT-11 booking_created

- **觸發時機**：後端把一筆預約寫入成功的那一刻。這是「預約成立」的唯一依據，所有指標都用它，不用前端的 EVT-10 或 EVT-03。
- **不算**：寫入失敗（R1 衝突、超出 08:00–20:00、超過 4 小時）不送。
- **送出端**：後端（`session_id`、`device` 由前端請求帶來）
- **對應指標**：MET-01、MET-02、MET-05、MET-07、MET-08、MET-10、MET-11、MET-12、MET-13、MET-15、MET-16

| 屬性 | 型別 | 必帶 | 允許值或格式 | 範例 |
|---|---|---|---|---|
| booking_id | string | 是 | 對應 `bookings.booking_id` | `"PB000639"` |
| session_id | string | 是 | 建立這筆預約的 session | `"ps000951"` |
| device | string | 是 | 列舉：`web`、`mobile` | `"web"` |
| room | string | 是 | 會議室名稱（`rooms.room`） | `"Seoul"` |
| start_ts | string | 是 | 格式：`YYYY-MM-DD HH:MM:SS` | `"2027-01-13 10:00:00"` |
| end_ts | string | 是 | 格式：`YYYY-MM-DD HH:MM:SS` | `"2027-01-13 11:00:00"` |
| attendees | integer | 是 | 範圍：≥ 1 | `3` |
| created_via | string | 是 | 列舉：`form`、`nl` | `"nl"` |
| has_remote_tz | boolean | 是 | 與會者是否有人在其他時區（由邀請名單的時區推得） | `false` |
| request_id | string | 當 `created_via` = `nl` | 用一句話建立的預約才有，和 EVT-01 的 `request_id` 相同 | `"req_b134151a2461"` |

```json
{"event_id": 41435, "user_id": "U00042", "tenant_id": "T01", "ts": "2027-01-12 10:15:53", "name": "booking_created",
 "props": {"booking_id": "PB000639", "session_id": "ps000951", "device": "web", "room": "Seoul",
           "start_ts": "2027-01-13 10:00:00", "end_ts": "2027-01-13 11:00:00", "attendees": 3,
           "created_via": "nl", "has_remote_tz": false, "request_id": "req_b134151a2461"}}
```

## EVT-12 booking_cancelled

- **觸發時機**：後端把一筆預約取消成功的那一刻（規則 R4：只有預約人能取消）。
- **不算**：系統因為沒人報到而釋放，不是取消（那是 EVT-14）。
- **送出端**：後端（`session_id`、`device` 由前端請求帶來；多半來自「我的預約」頁，那種 session 沒有 EVT-08）
- **對應指標**：MET-01、MET-10、MET-11

| 屬性 | 型別 | 必帶 | 允許值或格式 | 範例 |
|---|---|---|---|---|
| booking_id | string | 是 | 被取消的預約 | `"B000314"` |
| session_id | string | 是 | 取消動作所在的 session | `"s000556"` |
| device | string | 是 | 列舉：`web`、`mobile` | `"web"` |
| minutes_before_start | integer | 是 | 範圍：≥ 0；取消時距離會議開始還有幾分鐘 | `3352` |

```json
{"event_id": 1899, "user_id": "U00042", "tenant_id": "T01", "ts": "2026-09-05 08:07:09", "name": "booking_cancelled",
 "props": {"booking_id": "B000314", "session_id": "s000556", "device": "web", "minutes_before_start": 3352}}
```

## EVT-13 checkin_recorded

- **觸發時機**：在會議室門口的平板或 App 報到成功的那一刻（開始前 5 分鐘到開始後 15 分鐘可報到）。
- **不算**：同一筆預約重複報到只記第一次。
- **送出端**：後端
- **對應指標**：MET-10

| 屬性 | 型別 | 必帶 | 允許值或格式 | 範例 |
|---|---|---|---|---|
| booking_id | string | 是 | 報到的預約 | `"B000045"` |
| method | string | 是 | 列舉：`tablet`、`app` | `"app"` |
| minutes_from_start | integer | 是 | 報到時間減開始時間（分鐘；提早報到是負數） | `8` |

```json
{"event_id": 431, "user_id": "U00021", "tenant_id": "T01", "ts": "2026-09-01 16:08:48", "name": "checkin_recorded",
 "props": {"booking_id": "B000045", "method": "app", "minutes_from_start": 8}}
```

## EVT-14 no_show_released

- **觸發時機**：會議開始後 15 分鐘仍沒有人報到，系統自動釋放會議室的那一刻。`user_id` 記預約人。
- **不算**：已取消的預約不會再被釋放；被釋放的預約就是「幽靈預約」（訂了沒來、也沒取消）。
- **送出端**：後端
- **對應指標**：MET-10

| 屬性 | 型別 | 必帶 | 允許值或格式 | 範例 |
|---|---|---|---|---|
| booking_id | string | 是 | 被釋放的預約 | `"B000256"` |
| room | string | 是 | 會議室名稱 | `"Tokyo"` |
| release_after_min | integer | 是 | 範圍：≥ 1；開始後幾分鐘釋放（目前固定 15） | `15` |

```json
{"event_id": 1685, "user_id": "U00064", "tenant_id": "T01", "ts": "2026-09-04 11:45:00", "name": "no_show_released",
 "props": {"booking_id": "B000256", "room": "Tokyo", "release_after_min": 15}}
```

## 上線時既有事件要改的地方

- **EVT-11 booking_created**：`created_via` 多一個值 `nl`，並在 `created_via = nl` 時帶 `request_id`。舊查詢如果寫死 `created_via = 'form'` 會漏掉一句話建立的預約；只想看表單的查詢，要明確寫出條件。
- 其他既有事件的屬性不變。一句話輸入框放在預約頁上，所以用一句話的 session 一樣從 EVT-08 開始，漏斗的分母不用改。

## 和 events.db 的對應

| 表 | 期間 | 有哪些事件 |
|---|---|---|
| `events` | 2026-09-01～2026-11-30（基準期，功能上線前） | EVT-08～EVT-14；`created_via` 全是 `form` |
| `pilot_events` | 2027-01-04～2027-01-29（**模擬的**試點期） | treatment 組 14 個都有；control 組只有 EVT-08～EVT-14 |

`metric_events` 這個 view 把兩張表疊在一起，多兩欄 `period`（`baseline`／`pilot`）與 `arm`（基準期是 `all`，試點期是 `treatment`／`control`），`sql/met*.sql` 都從它查。

## 待加：交叉檢查後補的事件（2026-12-03，Part 4）

PRD v1.0 與驗收情境寫完後做交叉檢查（每條 AC 的觀測方式都要指得到事件），發現降級情境（AC-19～AC-22：模型逾時、拒答、輸出不合 schema、後端驗證失敗）**沒有任何事件**：失敗的呼叫不會送出 `nl_response_shown`，所以它的成本也沒算進每次成功任務成本的分子。下一版事件規格要加一個「請求失敗」事件（暫名 `nl_request_failed`，編號待定為下一個 EVT 號），必帶 `request_id`、`prompt_version`、`error_type`（timeout／refused／schema_invalid／backend_rejected）、`latency_ms`、`cost_usd`，並把它的 `cost_usd` 併進每次成功任務成本的分子。

這個事件還不在 `data/events.db` 裡：模擬資料是在這次交叉檢查之前產生的。指標與 SQL 照舊，不另改。

## 已知沒有事件的兩件事（2026-12-03 補記）

- **S2 操作次數**（起點卡的成功指標）：要記每一次點擊與輸入，等於自動埋點；prd.md 第 5 節已標「無」。這一版不收。
- **「想要的房或時段不可行」**：表單側只有 EVT-09 `result_count = 0` 當代理（偏差見 metrics.md 與 Ch 18）；EVT-06 不帶婉拒原因。要直接量，候選做法是替 EVT-06 加原因列舉，原因由模型判，要先有評測。這一版不收。

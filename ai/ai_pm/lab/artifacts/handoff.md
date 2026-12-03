# 工程交付文件：一句話訂會議室（NLB）v1.0

> 狀態：PM 定稿，交付版 **HO-1.0（2026-12-03，Part 6，Ch 25；冷讀後修訂，冷讀前的版本是 `runs/ch25_coldread/handoff_r0.txt`）**，待第 8 節的簽核。依據 [prd.md](prd.md) **v1.0**（第 1–9 節）、[acceptance.md](acceptance.md)、[data-classification.md](data-classification.md)、[events.md](events.md)、Ch 23 原型（[prototype/README.md](prototype/README.md)）與 Ch 24 設計回饋（[design-feedback.md](design-feedback.md)）。
> 文件演進線：一頁需求（Ch 6）→ PRD（Ch 16，只加一頁需求沒有的）→ **這份交付文件（只加 PRD 沒有、RD 開工需要的）**。PRD 寫過的不重抄，用「PRD §n」指回去。兩者衝突時以 PRD v1.0 為準，並回報 PM；**例外是本文明列為「補 PRD」的三處**（HO-E14 的帶入條件、HO-E20 的「已預約」寫法、HO-Q11 的結論），這三處以本文為準，PRD 下次修訂時併入。
> 本文由 PM 撰寫（沒有 Claude 起草）；寫完後用配方 P 請全新 context 的 Claude 冷讀一次（`runs/ch25_coldread/`），結果與處理在第 11 節。
> 寫的人是作者（寫這門課的 Claude），扮演 PM，不是真人 PM。回饋、請求與事件資料都是**合成**的。

## 0. 這份文件給誰、怎麼讀

- **讀者**：要開工的後端、前端、資料工程師與 QA。假設你讀過 PRD v1.0。
- **編號**：這份文件自己的編號都帶 `HO-` 前綴（EARS 需求 `HO-E01`…、契約 `HO-C`…、schema 變更 `HO-SC1`…、待決問題 `HO-Q01`…），只在這份文件裡有效。**不新增 REQ 或 AC 編號**：需求與驗收情境仍以 PRD 的 REQ、acceptance.md 的 AC 為準；這裡找不到對應 AC 的，寫「AC 缺」並列進待決問題，由 PM 在 acceptance.md 補。
- **開工前必讀的三件事**：「HO-SC schema 缺口」一節（有一個阻擋項）、第 6 節的待決問題（多條期限在試點的影子模式或小群體顯示之前）、第 3 節的 `HO-E` 需求（每條對到 REQ；有 AC 的寫 AC，沒有的標「AC 缺」，QA 的測試從這裡展開）。
- **開工包**：第 5 節表上的檔案（`prompts/booking_v1.md`、`schema/booking.schema.json`、`scripts/grade.py`、`scripts/run_feature.py`、`scripts/deid.py`、`data/calendar.json`、`data/requests/*.jsonl`）與 [acceptance.md](acceptance.md)、[events.md](events.md)、[data-classification.md](data-classification.md) 隨這份文件一起交付；本文只引用、不重抄它們的內容。

## 1. 詞彙表

同一個詞全文件只有一個意思。右欄是不要用的說法，code review 看到就改。

| 詞 | 定義 | 程式裡的名字 | 不要說 |
|---|---|---|---|
| 一句話請求 | 使用者在輸入框送出的一句話，連同它後續的追問、回應、修改、確認，算同一個請求 | `request`、`request_id` | 對話、session（session 是一次造訪，events.md 規則 4） |
| 輪 | 同一個請求裡的一次模型呼叫與它的回應；第一次是 1，追問後回答再呼叫加 1 | `turn` | 回合、round |
| 回應 | 模型一次呼叫的結構化輸出，`action` 是 `propose`／`clarify`／`decline` 之一 | `response` | 答案 |
| 提案 | `action = propose` **而且**通過後端檢查、顯示在畫面上的回應；沒通過檢查的 `propose` 不叫提案 | `proposal` | 預約（還沒成立） |
| 預約 | 後端寫入成功的一筆會議室占用；唯一依據是 EVT-11 | `booking` | 提案、訂單 |
| 確認 | 使用者在提案卡或修改表單按「確認預約」（兩處同一個按鈕文字、同一個後端動作） | `confirm` | 送出（送出是送一句話，或在退路之後送表單） |
| 修改 | 使用者在提案卡按「修改」，表單在原位展開；仍是同一個請求 | `edit` | 重訂 |
| 退路 | 不顯示模型回應、改給使用者表單入口的處理（逾時、錯誤、不合 schema、後端檢查沒過、追問上限）；婉拒不是退路，是一種回應 | `fallback` | 降級（PRD 用過，同義；本文件統一用退路） |
| 後端檢查 | PRD §4 的確定性重驗，規則和 `scripts/grade.py` 的 `hard_checks` 相同 | `backend_check` | 驗證（太泛） |
| 情境 | 附在使用者句子前面送給模型的「現在時間＋已存在的預約」，格式見 HO-C1 | `context` | prompt（prompt 指 system prompt） |
| 台北時間 | Asia/Taipei，UTC+8；所有儲存與 `date`、`start`、`end` 都是它 | — | 本地時間 |
| 對方時區 | 使用者句子裡講的別的時區（東京、首爾 UTC+9；倫敦 12 月 UTC+0；紐約 12 月 UTC−5） | `source_tz`（HO-SC2 提案） | 外地時間 |
| 房間名 | 租戶設定裡的會議室名稱（Taipei、Tokyo、Seoul）；和城市同名是本產品的已知歧義（PRD B2） | `room` | 地點 |
| 預約人 | 已存在預約的建立者，情境裡括號內的名字 | `booker` | 使用者（使用者是提出請求的人） |
| 請求者 | 送出這句話的登入使用者；**不送給模型** | `user_id` | — |
| 呼叫紀錄 | 後端保存每一輪的輸入、原始輸出、狀態、成本的紀錄；唯一存原文的地方，30 天刪除 | `call_log` | log（太泛）、事件 |
| 事件 | events.md 的 EVT-01～14，不含原文 | `event` | 埋點紀錄 |
| prompt 版本 | system prompt 檔名去掉副檔名，例如 `booking_v1`；寫進 EVT-02 的 `prompt_version` | `prompt_version` | — |

## 2. 領域模型

```
Tenant 1 ──< Room                 Room：name、capacity、equipment[]（screen／video／whiteboard）
   │  1                           Tenant：timezone、nl_enabled（關閉開關）、show_booker（顯示預約人）、admin_contact（行政窗口，可空）
   └──< User 1 ──< NLRequest      NLRequest：request_id、user_id、tenant_id、created_at、status（見下）
                       │ 1
                       └──< Turn  Turn：turn、user_text_masked（這一輪新輸入的那句，遮蔽後）、context、prompt_version、model、
                       │            raw_output、parse_status、backend_check{passed, failed[]}、
                       │            latency_ms、input_tokens、output_tokens、cost_usd
                       │ 0..1
                       └──── Booking（created_via = nl、request_id）
Booking（created_via = form）不帶 request_id；退路之後用表單訂成的屬於這一類（PRD §6）
Event 以 request_id、booking_id、session_id 串到上面三者；Event 不存原文（events.md 規則 6）
```

NLRequest 的狀態（一個請求同時只在一個狀態；`→` 是唯一允許的轉移）：

```
submitted ─→ waiting ─┬→ shown_proposal ─┬→ confirming ─┬→ booked（EVT-11，created_via = nl）
                      │                  │              └→ write_failed（EVT-03 有、EVT-11 沒有）
                      │                  ├→ editing ─→ confirming
                      │                  └→（使用者離開，不另記狀態）
                      ├→ shown_clarify ─→ waiting（使用者回答；turn + 1）
                      ├→ shown_decline
                      └→ fallback_timeout ｜ fallback_api_error ｜ fallback_schema_invalid ｜ fallback_backend_rejected
                         ｜ fallback_clarify_limit（turn = 3 的回應仍是 clarify）
submitted ─→ rejected_input（空字串或超過字數上限；不呼叫模型，HO-E24）
editing ─→ shown_proposal（「回到提案卡」）
```

- `waiting` 只有 `shown_*` 這組出口會顯示模型的話，並送 EVT-02（每一輪一筆，三種 `action` 都送，events.md 的 EVT-02）。五個 `fallback_*` 都不顯示模型的回應、不送 EVT-02（PRD §6）。狀態名去掉 `fallback_` 前綴就是呼叫紀錄的 `parse_status`。
- 任何 `shown_*` 狀態下使用者送出一句新的話＝**新的請求**；舊請求停在原狀態，不再改變。`shown_clarify` 的回答框送出的才是 `turn + 1`。
- 終點：`booked`、`write_failed`、`shown_decline`、五個 `fallback_*`、`rejected_input`。`write_failed` 之後不能回到同一個請求的 `editing`。
- 逾時之後回應才到：丟棄，不改狀態、不顯示；若帶 `usage`，補記在那一輪的呼叫紀錄（HO-C6）。
- 租戶設定（`nl_enabled`、`show_booker`）每一輪呼叫前與確認時重讀；請求途中被關閉，下一輪與確認都走 HO-E19。
- `write_failed` 之後重新送出原句是**新的請求**（新的 `request_id`，PRD §6）。
- 一個請求最多一筆 Booking（PRD B6：一次只處理一筆）；冪等規則見 HO-E23。

## 3. EARS 需求（含異常）

句型：**Ubiquitous**「系統應……」；**Event-driven**「當……時，系統應……」；**Unwanted**「如果……，則系統應……」；**State-driven**「在……期間，系統應……」；**Optional**「在……的租戶／設定下，系統應……」。每條對到 PRD 的 REQ；有對應 AC 的寫 AC，沒有的標「AC 缺」並列進 HO-Q16。REQ-06（房名與城市）與 REQ-09（最接近的替代）沒有自己的 HO-E：它們是模型的行為（B2、B4），後端不做語意判斷，由評測負責；後端只保證 REQ-09 提出的替代仍過 HO-E04 的檢查。

### 3.1 一般行為

| 編號 | 句型 | 需求 | REQ | AC |
|---|---|---|---|---|
| HO-E01 | Ubiquitous | 系統應以 Asia/Taipei 儲存預約的日期與起訖，並在提案卡、成功畫面、表單上標明「台北時間」。 | REQ-04 | AC-08 |
| HO-E02 | Ubiquitous | 系統應只在使用者按「確認預約」（提案卡或修改表單）**且**後端寫入成功時建立預約；模型的任何輸出都不直接建立預約。 | REQ-02 | AC-02 |
| HO-E03 | Event-driven | 當使用者送出一句話時，系統應先以 HO-C2 的規則遮蔽個資，再組成 HO-C1 的情境，以 `prompts/booking_v1.md` 作為 system prompt（逐字使用；唯一依租戶產生的是「會議室」那一段，PRD §3.2）呼叫 `claude-haiku-5-5`（structured outputs，HO-C3 的 schema），並送 EVT-01。 | REQ-01 | AC-01 |
| HO-E04 | Event-driven | 當模型回 `propose` 時，系統應執行後端檢查（PRD §4 表中的房間存在、R2、R3、P1、R1、不是過去的時段六項，加上模型填了 `attendees` 時的容量）；全部通過才顯示提案卡並送 EVT-02。 | REQ-03 | AC-03、AC-05、AC-06、AC-07、AC-15 |
| HO-E05 | Event-driven | 當提案卡顯示時，系統應同時顯示這間房的容量與全部設備（取自租戶設定，不取自模型輸出）。 | REQ-08（Should；PRD §2 寫「Ch 15 測試通過時一起排進第一版」，排進後屬第 9 節的第 ② 段） | AC-04（間接） |
| HO-E06 | Event-driven | 當使用者按「確認預約」時，系統應在寫入前把 HO-E04 的檢查全部再跑一次，並用使用者在卡上填的人數（若模型沒填）檢查容量；同一個 `request_id` 已建立預約時不重複寫入（HO-E23）。 | REQ-02、REQ-03 | AC-02、AC-23 |
| HO-E07 | Event-driven | 當使用者按「修改」時，系統應在提案卡的位置展開表單，帶好房間、日期、開始、結束、人數，沿用原本的 `request_id`；表單的按鈕是「確認預約」（走 HO-E06，EVT-03 的 `edited = true`），另有「回到提案卡」；EVT-04 的觸發時機照 events.md（離開欄位時送、同一欄改多次只送一筆）。 | REQ-02 | AC-02 |
| HO-E08 | Event-driven | 當模型回 `clarify` 時，系統應顯示 `reply`、`question` 與回答框；顯示時送 EVT-02；使用者回答後，系統應先以 HO-C2 遮蔽回答，再以同一個 `request_id`、`turn + 1` 呼叫一次，使用者訊息依序帶原句與之前每一輪的 question 與回答（PRD §3.3；確切的行格式見 HO-Q17），並送 EVT-05。 | REQ-07 | AC-10、AC-12、AC-17 |
| HO-E09 | Event-driven | 當模型回 `decline` 時，系統應顯示婉拒卡（`reply`）與「改用表單」，並送 EVT-02 與 EVT-06。 | REQ-07 | AC-13、AC-14、AC-18 |
| HO-E10 | State-driven | 在等待模型回應期間，系統應顯示帶 `role="status"` 的載入訊息，輸入框唯讀、「送出」停用（避免同一句話重送）。 | REQ-01 | AC 缺（HO-Q16） |

### 3.2 異常

| 編號 | 句型 | 需求 | REQ | AC |
|---|---|---|---|---|
| HO-E11 | Unwanted | 如果模型在逾時秒數（設定值，HO-Q02）內沒有回應，則系統應放棄這次回應、不顯示任何提案，顯示「這句話沒有及時處理完」、說明沒有建立任何預約、提供表單入口；寫呼叫紀錄（`parse_status = timeout`），不送 EVT-02。 | REQ-01、REQ-07 | AC-19 |
| HO-E12 | Unwanted | 如果 API 回錯誤或模型拒答，則系統應顯示「這句話目前無法處理」與表單入口；寫呼叫紀錄（`api_error`），不送 EVT-02。 | REQ-01、REQ-07 | AC-20 |
| HO-E13 | Unwanted | 如果輸出不合 schema（缺 `action`、`propose` 缺 `room`／`date`／`start`／`end`、`clarify` 缺 `question`、時間不是 `HH:MM`），則系統應當作 HO-E12 處理；寫呼叫紀錄（`schema_invalid`）。 | REQ-01、REQ-03 | AC-21 |
| HO-E14 | Unwanted | 如果 `propose` 沒通過後端檢查，則系統應不顯示這筆提案，一律說「找不到符合條件的時段」；提供表單，帶入模型解析出的日期，**只有在沒過的檢查不含 P1、R2、R3 時**才帶入開始與結束時間，模型填了人數也帶入（照 PRD §6），不帶房間；寫呼叫紀錄（`backend_rejected`、哪幾條沒過、這次的成本），不送 EVT-02。 | REQ-03、REQ-07 | AC-22 |
| HO-E15 | Unwanted | 如果按確認時寫入失敗，則系統應不建立預約：原因是 R1 衝突（時段剛被訂走）時顯示「這段剛被訂走」；其他重驗沒過（時段已經過去、卡上填的人數超過容量、修改表單填的時段違反 R2／R3／P1）時顯示「這個時段現在不能訂」並讓使用者回到修改表單。使用者重新送出原句時，系統應產生新的 `request_id`。 | REQ-02 | AC-23（只涵蓋剛被訂走）；其他原因 AC 缺（HO-Q16） |
| HO-E16 | Unwanted | 如果同一個請求的第 3 輪仍是 `clarify`，則系統應不顯示這一輪的回應、不送 EVT-02，只顯示「請改用表單」與表單入口；寫呼叫紀錄（`clarify_limit`）。 | REQ-07 | AC 缺（HO-Q16） |
| HO-E17 | Unwanted | 如果模型沒填 `attendees`，則系統應在提案卡把人數欄留空並標必填，使用者填了才能按確認。 | REQ-03 | AC-03（間接）；人數空白的畫面 AC 缺（HO-Q16） |
| HO-E18 | Unwanted | 如果模型的 `reply`、`question` 向使用者索取姓名或身分，則系統**仍照樣顯示**（v1.0 無法事前過濾）；這是 prompt v1 的已知缺口（PRD §9 最後一列），由評測觀察，不由後端攔截。 | REQ-07 | AC 缺（HO-Q16） |
| HO-E23 | Unwanted | 如果同一個 `request_id` 已經建立過預約，則系統應不再寫入，回傳那一筆（使用者連按兩次確認不會變成「剛被訂走」）。 | REQ-02 | AC 缺（HO-Q16） |
| HO-E24 | Unwanted | 如果送出的是空字串或超過字數上限，則系統應不呼叫模型、不送 EVT-01，在輸入框旁提示原因。 | REQ-01 | AC 缺（HO-Q16） |

HO-E14 的時間條件是 PM 依 Ch 24 設計回饋 DF-12 補的（第 0 節的「補 PRD」三處之一）：K31「12/24 整天」被提成 08:00–20:00，照 PRD §6 原文帶入時間，表單會預填一個本身就違反 P1 的時段。這一點補在交付文件、沒有回頭改 PRD 的字；PRD 下次修訂時併入。

退路之後的表單：只有 HO-E14 帶入資料；HO-E11、HO-E12、HO-E13、HO-E16 給空白表單（模型的輸出不存在或不可靠）；婉拒後帶什麼是 HO-Q13。

HO-E18 寫成「照樣顯示」是誠實寫出 v1.0 做不到的事，不是要求：RD 不要自己加過濾器去攔它（攔了就會在評測看不到的地方改變產品行為）。

### 3.3 狀態與設定

| 編號 | 句型 | 需求 | REQ | AC |
|---|---|---|---|---|
| HO-E19 | State-driven | 在租戶關閉這個功能（`nl_enabled = false`）期間，系統應不顯示一句話輸入框、不呼叫模型。**試點前提**（PRD §7）。 | REQ 待補（PRD 待解 3，HO-Q03） | AC 缺（HO-Q16） |
| HO-E20 | Optional | 在設定「行事曆不顯示預約人」（`show_booker = false`）的租戶，系統應在情境裡把預約人換成「已預約」，不送姓名（HO-C1）。 | REQ 待補（HO-Q03） | AC 缺（HO-Q16） |
| HO-E21 | Optional | 在時區不是 Asia/Taipei 的租戶，系統應不開放這個功能（PRD §3.2）。 | REQ-04 | AC 缺（HO-Q16） |
| HO-E22 | Optional | 在設了行政窗口的租戶，婉拒卡應多一個聯絡行政的入口，EVT-06 的 `fallback_offered` 照實際顯示的按鈕填（PRD §6）。 | REQ-07 | AC-18（間接） |

## 4. 輸入／輸出契約

### HO-C1 送給模型的東西（依 data-classification.md 的欄位表）

| 欄位表 # | 欄位 | 送不送（v1.0） | 格式 | 來源 |
|---|---|---|---|---|
| 1 | 使用者的那句話 | 送，**遮蔽後**（HO-C2） | 接在情境最後一行「使用者：」之後 | 輸入框 |
| 2 | 現在時間與時區 | 送 | 第一行「現在時間：2026-12-02 14:05（星期三），Asia/Taipei。」 | 伺服器時鐘（**不是** `claude -p` 注入的日期；正式路徑直接打 Messages API，沒有那個注入，也不加評測用的 NOW_NOTE，PRD §3.2） |
| 3 | 房間設定 | 送（在 system prompt 的「會議室」段） | `booking_v1.md` 的格式，依租戶產生 | 租戶設定 |
| 4 | 已存在預約：房間、日期、起訖 | 送，從今天起一段期間（長度見 HO-Q06） | 「已存在的預約：」後每筆一行「- 2026-12-04 Tokyo 10:00–12:00（Alice）」 | 預約表：未取消、**結束時間晚於現在**（正在進行的那筆也要送，否則模型會提一個後端 R1 會擋下的時段）；排序與行格式照 `render_context` |
| 5 | 預約人姓名 | 送；`show_booker = false` 的租戶改成「（已預約）」 | 括號內 | 預約表 |
| 6、7、8 | 會議主旨、請求者身分、租戶名稱 | **不送** | — | — |

組法和評測時一樣（`scripts/run_feature.py` 的 `render_context`）：Part 2 與之後所有評測的輸入都是這個格式，正式路徑不得改格式（改了評測結果就不適用）。

### HO-C2 送出前遮蔽

- 規則同 `scripts/deid.py` 的規則層 `RULES`：email、身分證／居留證、員工編號、手機、市話，換成類型標記（例如 `〔email〕`）。名冊層與人工複核層**不**用在線上（那是回饋整理用的）。**每一輪**使用者送出的文字都遮蔽，包括追問的回答。
- 輸入字數上限：設定值，預設值由後端負責人提出、PM 核可（PRD §6、HO-Q02）；超過時走 HO-E24。
- **呼叫紀錄只存遮蔽後的句子**（HO-Q11 的決定，見第 6 節）。

### HO-C3 模型輸出

`schema/booking.schema.json`（sha256 前 12 碼 `b32d13df587e`），欄位與必填規則見 PRD §3.1。後端在 schema 之外再檢查：`propose` 必有 `room`、`date`、`start`、`end`；`clarify` 必有 `question`（HO-E13）。分類規則：值的格式或型別錯（日期不存在如 02-30、`24:00`、`attendees` ≤ 0、多出 schema 沒有的欄位）一律 `schema_invalid`；格式對、但違反 PRD §4 的規則（含房名不完全相符，比對區分大小寫，同 `grade.py`）一律 `backend_rejected`。`assumptions` 在 v1.0 的提案卡**會顯示**（REQ-01）。

### HO-C4 前端顯示的資料從哪來

Ch 23 原型做完才發現：提案卡上有三樣東西 schema 給不出來（[prototype/README.md](prototype/README.md)「畫面上哪些資訊不是來自 schema」）。

| 提案卡上的資訊 | v1.0 的來源 | 備註 |
|---|---|---|
| 房間、日期、台北時間、人數 | 模型輸出 `room`、`date`、`start`、`end`、`attendees` | 人數空白時見 HO-E17 |
| 容量、設備 | 租戶房間設定 | HO-E05 |
| 「為什麼推薦這間」 | 模型的 `reply` 原文 | schema 沒有理由欄位 |
| 系統替你做的假設 | 模型的 `assumptions` 原文 | |
| 對方時區的時間（REQ-05） | **沒有來源** | 要 HO-SC2；在它通過前，REQ-05 做不出來（REQ-05 是 Could，不擋開工） |
| 句子要求的設備 | **沒有來源** | 要 HO-SC1 |

### HO-C5 呼叫紀錄（call_log）

每一輪一筆：`request_id`、`turn`、`tenant_id`、`user_id`（沿用事件表的假名 `user_id`）、`user_text_masked`（這一輪新輸入的那句，遮蔽後）、`context`（HO-C1 組出的全文）、`prompt_version`、`model`、`raw_output`、`parse_status`（`ok`／`timeout`／`api_error`／`schema_invalid`／`backend_rejected`／`clarify_limit`）、`backend_check`（`{passed, failed[]}`，`failed` 是 `hard_checks` 的原因代碼）、`latency_ms`、`input_tokens`、`output_tokens`、`cost_usd`。保存 30 天；存取限 on-call 工程師與 PM（data-classification.md 第 6 節）。

### HO-C6 `cost_usd` 怎麼算（PRD §8「明確不做」交給這份文件的）

- `cost_usd = input_tokens × 輸入單價 + output_tokens × 輸出單價`，單價取自設定檔（例如 `pricing.json`：模型 ID、每百萬 token 輸入／輸出單價、價目日期）。v1.0 的值：`claude-haiku-5-5` 每百萬 token 輸入 $0.10、輸出 $0.50（以 2026-11 官方價目為準，和 [cost-model.md](cost-model.md) 同一份價目）。
- 用 Messages API 回傳的 `usage` 計，**每一輪都算**，包括逾時、`schema_invalid`、`backend_rejected`、`clarify_limit` 那幾輪：它們都花了錢。逾時時拿不到 `usage`，`cost_usd` 記 `null`（不是 0），回應晚到帶了 `usage` 再補記；統計時把 `null` 的筆數另外列出，不當成 0 加總。
- v1.0 **不開** prompt caching；要開，先補 cache 寫入與讀取的單價（目前的價目資料沒有，HO-Q12）。
- 和 Part 2 實測的差別：cost-model.md 的數字是 `claude -p` 回報的等值金額，含結構化輸出工具的額外往返；正式路徑一次往返，每次呼叫的成本會低一些（單價不變，額外往返的 token 沒了）。MET-08 和 cost-model.md 的參考值比較時要記得這個方向（正式路徑偏低，不是偏高）。
- EVT-02 的 `cost_usd` 填這一輪的值。MET-08 的分子只加總 EVT-02，退路那幾輪不在裡面（PRD 待解 9，期限是 Ch 27 試點計畫前，見 HO-Q09）。

### HO-SC schema 缺口：變更提案與阻擋項

PRD 待解問題 1 的期限是「工程開工前（Ch 25 交付文件）」。結論：**提出變更提案、列為阻擋項；但阻擋的是「試點的小群體顯示」，不是開工。**

**問題**：v1.0 的 schema 沒有「句子要求的設備」與「原始時間與時區」，後端因此重驗不了 B3 的設備與 B1 的時區（PRD §4 最後兩列）。Ch 23 原型把它變得很具體：Part 2 的 P03（要跟紐約視訊）模型提了只有螢幕的 Taipei，`grade.py` 判 `missing_equipment`，但在不知道句子要求的條件下重算，後端檢查是通過的（`artifacts/prototype/fixtures.json` 的 `backend_check_v1_0`），這筆會直接到使用者面前。

| 編號 | 變更 | 型別 | 後端拿它做什麼 |
|---|---|---|---|
| HO-SC1 | 新增 `requested_equipment` | 陣列，元素只能是 `screen`、`video`、`whiteboard`；句子沒提就是空陣列；`propose` 必填 | `hard_checks` 的 `needs` 改用它；房間缺任一項 → `missing_equipment`，走 HO-E14 |
| HO-SC2 | 新增 `source_time` | 物件 `{tz: IANA 名稱, date, start}`；句子用別的時區講時間才填 | 用時區資料庫把 `source_time` 換成台北時間，和 `date`、`start` 比；不一致 → 新的原因代碼 `tz_mismatch`，走 HO-E14；同時是提案卡對方時區那一欄（REQ-05）的資料來源 |
| HO-SC3 | `attendees` 的規則改成「句子講了才填，否則不填」 | 不改型別，改 prompt | Ch 24 DF-02：P04 的使用者沒講人數，模型填了 1 並在假設裡寫「暫以 1 人填寫」，容量檢查拿 1 當真。不填就會走 HO-E17 |

**加了之後驗的是什麼**（PRD 待解 1 自己點出來的）：這三個欄位也是模型抽出來的，後端驗的是「模型自洽」：模型說要視訊、卻提了沒視訊的房，抓得到（P03 就是這種）；模型根本沒注意到「視訊」兩個字，抓不到。時區同理：抽對了時區、算錯了時間，抓得到；把「Tokyo 三點」讀成房間，抓不到（那是 B2，交給評測）。所以這是減少一類錯誤，不是消滅。

**代價**：HO-SC1～3 要改 prompt（`booking_v1.md` 要求輸出新欄位），prompt 一改就是新版本，Part 2 的實測與之後依 v1 做的評測都不再適用，要在新版本上重跑。

**決定與阻擋範圍**：

- **不擋開工**：後端檢查、退路、事件、呼叫紀錄、表單、提案卡（不含對方時區）都可以照 v1.0 的 schema 開工；`hard_checks` 的 `needs` 參數先傳空陣列，介面保留。
- **阻擋項 B-1：試點從影子模式進入小群體顯示之前**，HO-SC1～3 要有結論（加或不加，不加要寫明接受的風險與 Ch 23 原型試用的結果）。理由：影子模式不顯示給使用者，設備錯的提案不會造成傷害；一顯示，P03 這種錯就會到使用者面前，而 v1.0 只能靠使用者自己從設備清單看出來（Ch 24 DF-03、DF-04）。
- owner：後端工程負責人（schema 與檢查）＋PM（prompt 與評測範圍）。簽核人見第 8 節。

## 5. prompt 版本與測試素材的位置

| 東西 | 位置 | 版本識別 | 誰能改 |
|---|---|---|---|
| system prompt | `prompts/booking_v1.md` | sha256 前 12 碼 `ef38bea2218a`；事件與呼叫紀錄的 `prompt_version = booking_v1` | PM；改了就是新檔 `booking_v2.md`，不覆寫 |
| 輸出 schema | `schema/booking.schema.json` | `b32d13df587e` | 後端負責人＋PM；HO-SC1～3 若通過，同樣另存新版本 |
| 確定性檢查 | `scripts/grade.py` 的 `hard_checks` | 和後端檢查同一套規則與邊界（PRD §4） | 後端負責人；改規則要兩邊一起改 |
| 示範租戶行事曆 | `data/calendar.json`（16 筆預約） | — | — |
| Part 2 的請求集（含 gold） | `data/requests/poc_10.jsonl`、`cost_20.jsonl`、`cost_hard_20.jsonl` | 合成，作者手寫 | — |
| Part 2 的凍結輸出 | `runs/poc_v0`、`runs/cost_v0_*`、`runs/costhard_v0_*` | 都是 `booking_v0` 的輸出，**不是 v1** | 不改 |
| 錯誤分析集、正式測試集 | **Part 7 建**（Ch 28 錯誤分析、Ch 30 測試集） | 和 Part 2 的請求不重疊 | PM 寫 gold；Claude 不得改 gold |

RD 要知道的一件事：v1.0 上線用的 prompt 是 `booking_v1`，但到這份文件為止，有凍結評測的只有 v0（Part 2）。v1 的評測在 Part 7。所以「HO-SC schema 缺口」一節的 B-1 和 Part 7 的結果會一起決定試點能不能進入顯示階段。

## 6. 待決問題表

PRD §8 期限寫「Ch 25 交付文件」或「交付文件前」的四條（1、3、6、11）在這裡逐條結案或重新排期；其餘照原期限帶過來；Ch 23–24 新冒出來的接在後面。

| 編號 | 問題 | 來源 | 處理 | owner | 期限 |
|---|---|---|---|---|---|
| HO-Q01 | schema 要不要加設備與時區欄位 | PRD 待解 1 | **開工前的結論（本文決定）：開工不等它**，後端照 v1.0 的 schema 開工、`needs` 介面保留；PRD 期限「工程開工前」要的是這個結論。加不加的最終決定是阻擋項 B-1，提案 HO-SC1～3 已寫（「HO-SC schema 缺口」一節） | 後端工程負責人＋PM | 試點進入小群體顯示前（Ch 27） |
| HO-Q02 | 逾時秒數、輸入字數上限；逾時在前端還是後端計時 | PRD 待解 2 | 帶過來；實作成設定值。計時位置開工第一週就要選，先由後端計時（MET-09 量的是到畫面顯示，兩者的差另外記） | 後端工程負責人提出、PM 核可 | Ch 33 用正式路徑量 p95 之後 |
| HO-Q03 | 送出前遮蔽、租戶關閉開關、送出欄位清單頁、輸入框提示的 REQ 編號與人週 | PRD 待解 3 | **延期（PM 決定）**，理由：REQ 編號要重跑排序、人週要工程估，都不是交付文件能單方面給的。這份文件先用 HO-E03、HO-C2（遮蔽）、HO-E19（關閉開關）把行為寫清楚，不另編 REQ；REQ 編號由 PM 在 `prioritization.csv` 補列並重跑 `scripts/rice.py`，人週由工程估。前兩項仍是試點前提 | PM（編號）、後端工程負責人（人週） | 影子模式開始前 |
| HO-Q06 | 情境送多長期間的已存在預約；不顯示預約人時那一行怎麼寫 | PRD 待解 6 | **部分結案**：不顯示預約人時寫「（已預約）」（HO-C1、HO-E20）。期間長度**延期（PM 決定）**：要在「句子可能指到的最遠日期」與情境長度之間取捨，Part 2 只用了 16 筆的稀疏行事曆，量不出長度的影響 | 後端工程負責人 | 影子模式開始前（影子模式本身可以量情境長度） |
| HO-Q08 | MET-16 的 `has_remote_tz` 對一句話預約怎麼填 | PRD 待解 8 | 帶過來 | 資料負責人 | Ch 27 試點計畫前 |
| HO-Q09 | MET-08 的分子要不要補退路那幾輪的成本 | PRD 待解 9 | 帶過來；呼叫紀錄已有每一輪的 `cost_usd`（HO-C5），補得起來 | 資料負責人＋PM | Ch 27 試點計畫前 |
| HO-Q10 | 卡上把空白人數填上算不算修改 | PRD 待解 10 | 帶過來 | 資料負責人＋PM | Ch 27 試點計畫前 |
| HO-Q11 | 呼叫紀錄存遮蔽前還是遮蔽後的句子 | PRD 待解 11 | **結案：只存遮蔽後**（HO-C2）。理由：資料最小化；代價是 on-call 看不到被遮掉的 email 或電話，這些本來就不是功能需要的資訊 | PM（決定）、資料負責人（實作） | 已結案 2026-12-03 |
| HO-Q12 | prompt caching 要不要開、cache 單價 | HO-C6 | v1.0 不開；要開先補單價 | 後端工程負責人 | 上線後成本檢討 |
| HO-Q13 | 婉拒後的表單要帶什麼 | Ch 24 DF-10 | 新增；PRD §6 只寫了後端檢查沒過時帶什麼 | PM＋設計 | 試點進入小群體顯示前 |
| HO-Q14 | 逾時後使用者手動重送，算同一個請求還是新的 | Ch 24 DF-11 | 新增；PRD 只寫了「寫入失敗後重送是新請求」 | PM＋資料負責人 | Ch 27 試點計畫前（影響 MET-01 分母） |
| HO-Q15 | 後端檢查沒過時，哪些原因可以告訴使用者 | Ch 24 DF-14 | 新增；PM 的傾向：只有 R1 衝突牽涉別人，P1、R2、R3、已過去可以說。改的是 PRD §6 的刻意取捨，要 PRD 修訂 | PM | 試點進入小群體顯示前 |
| HO-Q16 | 交付文件裡標「AC 缺」的情境（載入中、追問上限、人數空白、索取姓名、關閉開關、不顯示預約人、非台北時區、確認時的非衝突失敗、重複確認、空白或過長輸入）要不要補 AC | 本文件 | PM 在 acceptance.md 補；補之前 QA 依 HO-E 條文寫測試 | PM＋QA | 開工後第一次 spec review |
| HO-Q17 | 第二輪起「使用者：」後面的確切行格式（原句、每輪的 question 與回答怎麼標示） | 冷讀 G4 | 新增；PRD §3.3 只有文字描述，prompt v1 與評測都是單輪 | PM | 影子模式開始前（影子模式會產生真實的第二輪，可以抽讀） |
| HO-Q18 | 怎麼判斷「模型拒答」（HO-E12） | 冷讀 G11 | 新增；判不出來時先記 `api_error`，使用者看到的字一樣 | 後端工程負責人 | 開工後第一週 |
| HO-Q19 | 評測只涵蓋示範租戶的三間房（PRD §3.2）；試點租戶的房間名與命名風格不同，v1 在它們身上沒驗過 | 冷讀 G19 | 新增；交給試點計畫：影子模式每家租戶都要抽讀 | PM | 影子模式開始前（[pilot-plan.md](pilot-plan.md)） |

PRD 待解 4、5、7（是否比簡化表單省事、使用者會不會講出設備與人數、提案卡版面）屬於驗證與設計，不擋工程開工，期限照 PRD；Ch 23 原型與 Ch 37 試用會回答其中的 5 與 7。

## 7. 接到 ai_bdd 的 Example Mapping

ai_bdd [Ch 29](../../../ai_bdd/29-example-mapping.md) 用四色卡片（黃 story、藍規則、綠例子、紅問題）把一張 story 排到 `READY`，再產生 rule 型情境。這份交付文件的東西可以一一放上桌：

| 卡片 | 在這裡是什麼 | 例子 |
|---|---|---|
| 黃（story） | PRD 的一條 REQ | REQ-03 沒通過確定性檢查的提案不出現 |
| 藍（規則） | 這條 REQ 底下的 B 規則、R 規則與 `HO-E` 需求 | B3、HO-E04、HO-E14 |
| 綠（例子） | acceptance.md 的 AC（Given/When/Then）＋請求集裡帶 gold 的句子 | AC-04；P03「紐約時間週四晚上 9 點，跟紐約視訊一小時」 |
| 紅（問題） | 第 6 節的待決問題，`owner` 照填，`blocks` 指向被擋住的規則 | HO-Q01 擋住「設備重驗」 |

用 ai_bdd Ch 8 的 `example_map.py` 的 YAML 格式寫 REQ-03 的一角（示意，沒有在本課 lab 實跑）：

```yaml
story: REQ-03 沒通過確定性檢查的提案不出現在使用者面前
source: artifacts/prd.md §4、artifacts/handoff.md HO-E04、HO-E14
rules:
  - id: HO-E14
    text: 後端檢查沒過的 propose 不顯示，一律說找不到符合條件的時段
    examples:
      - id: K31
        title: The one where "a whole day" becomes 08:00-20:00
        given: Tokyo has no booking on 2026-12-24
        when: the model proposes Tokyo 2026-12-24 08:00-20:00
        then: no proposal is shown and the form has the date but no time and no room
  - id: B3-equipment
    text: 需要的設備該房沒有，不得提案該房
    examples:
      - id: P03
        title: The one where a video call gets a screen-only room
        given: the sentence asks for a video call
        when: the model proposes Taipei
        then: the proposal is rejected as missing_equipment
questions:
  - id: HO-Q01
    text: schema 要不要加 requested_equipment？
    owner: 後端工程負責人＋PM
    blocks: [B3-equipment]
    answer:
```

這張 map 會是 `NOT READY`：B3-equipment 的例子在 v1.0 根本跑不出 `then`（後端不知道句子要求視訊），紅卡 HO-Q01 擋著它。這正是「HO-SC schema 缺口」一節的阻擋項，用 Example Mapping 的語言再說一次。

和 ai_bdd 的差別有兩點，照搬會出錯：

1. **AI 的行為規則不是每個例子都必須通過。** ai_bdd 的 rule 型情境紅了就是 bug；這裡 B 規則的例子是測試集的題目，看的是通過率與門檻（PRD §5，數字在 Ch 33）。可以照 Example Mapping 的格式寫成 pytest-bdd 情境的，只有不靠模型的部分：HO-E 的後端檢查、退路、事件、狀態轉移。
2. **journey 型對應原型的單一路徑。** ai_bdd Ch 29 的 journey 是「一個目標走過幾條規則」；這裡就是 Ch 23 原型的「輸入 → 載入中 → 提案卡 → 確認」，`artifacts/prototype/check_prototype.py` 是它在原型上的版本，正式前端的 E2E 測試從它改寫。

## 8. 起草、審查、簽核分工

| 產物 | 起草 | 審查 | 簽核 | Claude 不可以 |
|---|---|---|---|---|
| 這份交付文件 | PM | 後端、前端、資料工程、QA；配方 P 冷讀（第 11 節） | PM＋後端工程負責人 | 簽核；在簽核後改 HO-E 條文 |
| HO-SC1～3 schema 變更 | PM 提案（本文） | 後端工程負責人 | 後端工程負責人＋PM | 直接改 `schema/` |
| `prompts/booking_v*.md` | PM（可請 Claude 起草） | PM 用評測驗 | PM | 改已定版的檔；改了要另存新版本 |
| 後端檢查（`hard_checks` 的線上版） | RD（可用 Claude Code） | 後端工程負責人 code review | CI：和 `scripts/grade.py` 跑同一批請求，判定要一致 | 為了讓測試過而改規則或邊界 |
| AC 補件（HO-Q16） | PM | QA、RD | PM＋QA | 寫 gold、改 gold |
| 測試集與 gold（Part 7） | PM | QA | PM | 寫或改 gold |
| 事件實作 | RD | 資料負責人 | `uv run python scripts/trace.py metrics` 全過 | 改 events.md 的定義去迎合實作 |

「Claude 不可以」那一欄的共同原則，和 ai_bdd Ch 29 的導入流程同一個：人負責目標、取捨與驗收；Claude 可以起草任何東西，但簽核與 gold 一律是人。

## 9. 用 SDD Ch 43 的 Spec Review Checklist 自查

清單來自 SDD [Ch 43](../../../spec_driven_development/43-sdd-in-teams.md) 的「spec review 的 PR template」。

| 清單項 | 結果 | 證據或缺口 |
|---|---|---|
| 所有 user story 都有 EARS 格式的驗收條件 | **部分** | Must 的 REQ 裡，REQ-06、REQ-09 沒有 HO-E（第 3 節開頭說明理由：模型行為，交給評測）；其他 Must 至少一條。另外 EARS 是本文新寫的，acceptance.md 的 AC 仍是 Given/When/Then。兩者並存，對照在第 3 節的 AC 欄 |
| 有明確定義「不在範圍內」的邊界 | 通過 | PRD §8「明確不做」；本文 HO-E18（不攔截索取姓名）、HO-E21（非台北時區不開放）、HO-C6（不開 caching） |
| 術語與 Ubiquitous Language 一致 | 通過（本文內） | 第 1 節詞彙表；PRD 用的「降級」在本文統一成「退路」，已註明 |
| 每條 acceptance criteria 可以獨立被測試 | 部分 | HO-E 條文都可以單獨寫成整合測試；B 規則的品質部分（AC-16～18）要評審，不是單條可測 |
| 沒有模糊條件 | 部分 | 逾時秒數、輸入字數上限、情境期間仍是設定值（HO-Q02、HO-Q06），條文寫成「設定值」而不是「合理的時間」 |
| 包含錯誤路徑 | 通過 | 第 3.2 節十條 Unwanted（HO-E11～18、HO-E23、HO-E24）；退路之後表單帶什麼見第 3.2 節表後 |
| 解釋了「為什麼」 | 通過 | HO-E14 的時間條件、HO-E18、HO-SC 的代價與阻擋範圍、HO-Q11 的理由都寫了 |
| 有意的取捨被明確記錄 | 通過 | 「HO-SC schema 缺口」一節「不擋開工、擋顯示」；HO-Q11「只存遮蔽後」 |
| 能被一個 sprint 完成嗎 | **不通過** | Must 工作量 19 人週（假設，[prioritization.md](prioritization.md)），一個 sprint 做不完 |
| 如果不行，建議如何拆分 | 通過 | 依阻擋關係拆三段：① 後端檢查＋退路＋呼叫紀錄＋事件（影子模式就需要）；② 提案卡（含 REQ-08 的容量與設備，若 Ch 15 測試通過）、修改、確認（小群體顯示需要）；③ HO-SC1～3、REQ-05 雙時區、「要求的設備 → 這間有沒有」的對照（看 B-1 的結論） |

Definition of Ready 的對應（SDD Ch 43「Definition of Ready 整合 SDD」）：spec 裡不能有沒處理的待澄清標記。本文的「AC 缺」與 HO-Q 都有 owner 與期限，但 HO-Q01（B-1）在小群體顯示前必須結案，否則第 ② 段的 story 不算 Ready。

## 10. 和其他文件的關係

- 和 PRD 衝突以 PRD v1.0 為準；本文補的（HO-E14 的時間條件、HO-E20 的「已預約」寫法、HO-Q11 的結論）在 PRD 下次修訂時併入，修訂要有日期。
- 試點計畫（[pilot-plan.md](pilot-plan.md)）引用這份文件的 B-1、HO-Q08、HO-Q09、HO-Q10、HO-Q14、HO-Q19。
- 之後：Part 7 的錯誤分析會讀 v1 的真實輸出，可能改變第 4 節的情境內容（例如送不送預約人姓名）與 schema；到時候以有日期的 PRD 修訂為準，這份交付文件跟著出新版。

## 11. 冷讀結果與處理

冷讀：`runs/ch25_coldread/`（配方 P、claude-opus-5-5、`--tools "Read"`；工作目錄只有這份文件的冷讀前版本與 PRD v1.0 第 1–9 節）。工作目錄的兩份檔存成 `handoff_r0.txt`、`prd_v1_0_s1-9.txt`（PRD 刪掉第 10 節，冷讀者看不到 Part 7 才有的修訂）。請 Claude 以剛加入、沒參與過任何討論的後端工程師身分讀，三句話重述、列出必須用猜的地方與各自可能的錯誤實作。

冷讀者讀了兩份文件（3 輪），沒有讀到開工包裡的其他檔案，照 prompt 的要求把「手上沒有」造成的影響寫出來。三句話重述和本文的意圖一致，連「B-1 擋的是小群體顯示、不擋開工」都說對了。它列了 21 處必須用猜的（G1～G21）、12 處前後不一致（I1～I12）、19 個契約與狀態的漏洞、11 項第一週做不下去的事。

PM 分三桶處理（同 Ch 20 的做法）：**改文件**、**列待決問題（附 owner 與期限）**、**不改（寫理由）**。

| 冷讀項 | 內容 | 處理 | 桶 |
|---|---|---|---|
| I1、G2 | HO-E14 和 PRD §6 衝突，本文又說衝突以 PRD 為準；HO-E14 沒提人數 | 第 0 節加「補 PRD 的三處例外」；HO-E14 補「模型填了人數也帶入」 | 改文件 |
| I2 | 寫「四個 fallback」，圖上有五個 | 改成五個 | 改文件 |
| I3 | 寫「每條都對到 AC」，實際很多「AC 缺」 | 改成「每條對到 REQ；AC 缺的列 HO-Q16」 | 改文件 |
| I4 | REQ-06、REQ-09 沒有任何 HO-E，自查卻寫通過 | 第 3 節開頭說明理由（模型行為，後端不做語意判斷）；自查改成「部分」 | 改文件 |
| I5 | REQ-08 在第 ② 段還是第 ③ 段 | REQ-08 的容量與設備顯示歸第 ②；第 ③ 段只剩要 schema 的對照與雙時區 | 改文件 |
| I6 | PRD 待解 1、3、6 的期限被往後移 | 待解 1：寫明「開工不等它」就是 PRD 要的開工前結論；3、6 寫明是 PM 決定延期與理由 | 改文件（決定不變） |
| I7 | HO-E03 寫「逐字」，漏了「會議室段依租戶產生」 | 補上例外 | 改文件 |
| I8 | 修改表單的按鈕叫「送出預約」，和詞彙表的「確認」衝突 | 統一叫「確認預約」，走 HO-E06。原型的按鈕還叫「送出預約」，記給下一版原型（Ch 37） | 改文件 |
| I9 | 狀態名、`parse_status`、`backend_check` 的名字不一致 | 狀態名＝`fallback_`＋`parse_status`；呼叫紀錄也叫 `backend_check` | 改文件 |
| I10、G15 | HO-E15 把重驗沒過也說成「剛被訂走」 | 拆成兩種文案；非衝突的失敗標 AC 缺 | 改文件 |
| I11 | 「單價會低一些」說錯，單價不會變 | 改成「每次呼叫的成本會低一些」 | 改文件 |
| I12 | 逾時與字數上限少了 PM 核可 | 補上 | 改文件 |
| G3 | clarify、decline 送不送 EVT-02 | 送；events.md 的 EVT-02 本來就這樣定義（每一輪一筆），交付文件漏寫 | 改文件 |
| G5 | 追問的回答要不要遮蔽 | 每一輪都遮蔽 | 改文件 |
| G6 | `user_text_masked` 存這一輪還是累積 | 存這一輪新輸入的那句；完整訊息在 `context` | 改文件 |
| **G7** | 情境只送「開始時間不早於現在」的預約，正在進行的那筆會漏掉，模型可能提出後端 R1 會擋下的時段 | 改成「結束時間晚於現在」。**這是冷讀抓到的真錯**：照原文實作，14:05 時 14:00–15:00 那筆不會送給模型 | 改文件 |
| G10 | 逾時那輪的成本記 0 還是 null | 記 `null`，晚到補記；統計另列 | 改文件 |
| G17、G18、G20 | 假名 ID 從哪來；Tenant 沒有行政窗口欄位；「七項」是哪七項 | 沿用事件表的 `user_id`；Tenant 加 `admin_contact`；HO-E04 列出七項 | 改文件 |
| G21、狀態 7 | 連按兩次確認沒有冪等規則 | 新增 HO-E23 | 改文件 |
| 狀態 1 | 空字串、超過字數上限沒有狀態 | 新增 HO-E24 與 `rejected_input` | 改文件 |
| 狀態 2～6、9、10、12 | clarify_limit 畫錯位置；新句子算不算新請求；editing 不能回提案卡；write_failed 是不是終點；逾時後回應晚到；請求途中設定被改；其他退路的表單帶什麼 | 狀態圖與圖下說明逐條補上；退路之後的表單寫在第 3.2 節表後 | 改文件 |
| 契約 16 | 不合法的值算 schema_invalid 還是 backend_rejected | HO-C3 補分類規則 | 改文件 |
| G4、契約 14 | 第二輪起的行格式 | 新增 HO-Q17 | 待決 |
| G11 | 怎麼判斷模型拒答 | 新增 HO-Q18 | 待決 |
| G19 | 評測只涵蓋示範租戶的房間，其他租戶沒驗過 | 新增 HO-Q19，交給試點計畫 | 待決 |
| G8、G9、G12、G13、G14、狀態 11 | 情境期間、計時位置、逾時重送、填人數算不算修改、婉拒後的表單 | 已在待決表（HO-Q06、Q02、Q14、Q10、Q13）；Q02 補「計時位置第一週先由後端計時」 | 待決（已有） |
| G1 | HO-E14 照哪個做 | 同 I1 | 改文件 |
| G16 | EVT-04 什麼時候送 | events.md 的 EVT-04 已定義（離開欄位時、同一欄只送一筆）；HO-E07 改成指向它 | 改文件（指向） |
| 契約 13、15、19；第一週 1～6、9、10 | `render_context`、`deid.py` 的規則、events.md、prompt、schema、`grade.py`、acceptance.md、請求集都讀不到 | 冷讀刻意只給兩份文件；真實交付會附這些檔。第 0 節補「開工包」清單 | 改文件（補清單），內容不重抄 |
| 契約 17、18 | 30 天刪除的機制、`pricing.json` 的格式與位置、`cost_usd` 的精度 | 實作細節，由後端負責人定，不寫進交付文件 | 不改 |
| 第一週 8 | 資料表哪些欄位既有、哪些要新增 | 由後端負責人對照現有資料表盤點；交付文件寫的是需要什麼，不寫遷移 | 不改 |
| 第一週 11 | 簽核前先修 I1、I2 | 已修 | 改文件 |

統計：「改文件」26 列（含指向既有定義、補清單、只改說法的各 1 列）、「待決」4 列（其中 1 列是已有的待決問題）、「不改」2 列；一列可能合併好幾個冷讀項。改完沒有再冷讀第二輪：這一步的呼叫預算只有一次（Ch 20 示範過兩輪），PM 自己對照冷讀清單逐條核過。第二輪冷讀列為簽核前的建議動作，由後端工程負責人做（他就是真正的冷讀者）。

最有價值的三項：G7（真錯，照原文會漏送正在進行的預約）、I1（文件自己的衝突規則讓最重要的補充失效）、G19（評測範圍只有示範租戶，直接影響試點計畫）。冷讀者把讀不到的檔案當作「沒有」而不是去猜，這讓第一週做不下去的清單變成交付時該附的開工包清單。

## 審查紀錄

- 本文沒有 Claude 草稿：PM 依 PRD v1.0、acceptance.md、data-classification.md、events.md、Ch 23 原型與 Ch 24 設計回饋寫成；唯一的模型呼叫是第 11 節的冷讀（`runs/ch25_coldread/`）。冷讀後的修改逐條記在第 11 節的表。
- 沒有改動 `prd.md`、`acceptance.md`、`schema/`、`prioritization.csv`：交付文件提出的變更（HO-SC1～3、HO-E14 的時間條件、AC 補件、REQ 編號）都寫成提案或待決問題，由各自的 owner 在原檔處理。
- 結案或重新排期了 PRD 期限在 Ch 25 的四條待解（1、3、6、11）；`cost_usd` 的換算（PRD「明確不做」交給本文的）寫在 HO-C6。

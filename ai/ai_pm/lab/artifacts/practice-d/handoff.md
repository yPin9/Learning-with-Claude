# 練習 D 參考解答：工程交付文件——AI 排會建議的 AI 層（差額版）

> 狀態：PM 定稿，交付版 **SH-1.0（2026-12-03，練習 D）**，待第 8 節的簽核。依據 [練習 C 的 PRD v1.0](../practice-c/prd.md)（冷讀後版本）、[acceptance.md](../practice-c/acceptance.md)、[練習 B 的資料分級](../practice-b/data-classification.md)、[驗證計畫](../practice-b/validation-plan.md)、這一包的[原型](prototype/README.md)。
> 文件演進線：一頁需求（練習 A）→ PRD（練習 C，只加一頁需求沒有的）→ **這份交付文件（只加 PRD 沒有、RD 開工需要的）**。PRD 寫過的不重抄，用「PRD §n」指回去；兩者衝突時以 PRD 為準並回報 PM。例外：本文明列「補 PRD」的三處（SH-C3 不在 schema 加候選理由、SH-C4 的 OPT-B 參數、SH-E05 的點選時即時重查），以本文為準，PRD 下次修訂時併入。
> 本文由 PM 撰寫，**沒有 Claude 草稿，也沒有冷讀**（這一包的呼叫預算只有原型的 1 次 Opus）；冷讀列為簽核前的建議動作，見第 9 節。
> 寫的人是作者（寫這門課的 Claude），扮演 PM，不是真人 PM。名錄、忙碌資料、請求都是**合成**的。
> 編號：本文自己的編號帶 `SH-` 前綴（詞彙 `SH-G`、EARS `SH-E`、契約 `SH-C`、待決 `SH-Q`），只在這份文件有效；刻意不用 NLB 交付文件的 `HO-`，兩份文件同時存在時不會撞名。不新增 REQ、AC；找不到 AC 的寫「AC 缺」並併進 SH-Q09。

## 0. 這份文件補了什麼

PRD 已經寫清楚 AI 層的行為（§3 規則 S1～S11、§3.2 一次呼叫與情境的七點、§3.2.1 冷讀後的九條實作細節、§4 重驗、§6 退路、§7 資料）。RD 開工時還缺四件事，這份文件只寫這四件：

1. **詞彙**：PRD、AC、評測腳本、原型各自用了不同的詞指同一件事（「區段」「時段」「候選」「卡片」）。第 1 節。
2. **候選計算的契約**：PRD 說「後端照 OPT-B 的同一套計算」，但那套計算還不存在，它的輸入、輸出、邊界只散在 PRD §3.2、§3.2.1、§4 與 `scripts/sched_candidates.py` 裡。第 3 節把它寫成一個介面，四個呼叫端共用。
3. **和 OPT-B 規則式查詢的介面**：AI 層的情境、重驗、退路、改條件，全部呼叫 OPT-B 的計算；OPT-B 收不收 AI 層需要的參數是 PRD 的待解 Q20。第 4 節。
4. **行事曆同步與新鮮度**：練習 B 驗證計畫的最危險假設（讀不讀得到 free/busy、系統說有空時那個人是不是真的有空）。PRD 只寫了「結果頁標出資料更新時間」（REQ-01）與「點選時重查」（REQ-03）。第 5 節。

**開工包**（隨本文交付、本文只引用）：`prompts/scheduler_v1.md`、`schema/scheduler_v1.schema.json`、`scripts/sched_candidates.py`、`scripts/grade_scheduler.py`、`scripts/run_scheduler.py`、`data/scheduler/`、PRD 與 AC、原型 `prototype/index.html`。版本與 sha 見第 6 節。

## 1. 詞彙表

同一個詞全文件只有一個意思。右欄是不要用的說法。

| 編號 | 詞 | 定義 | 程式裡的名字 | 不要說 |
|---|---|---|---|---|
| SH-G01 | 排會請求 | 主辦人送出的一句話，連同之後的追問、回答、選定，算同一個請求（PRD §3.2.1 第 8 點：以第一輪的 request_id 計） | `sched_request`、`request_id` | 對話、session |
| SH-G02 | 輪 | 同一個請求裡的一次模型呼叫與回應 | `turn` | 回合 |
| SH-G03 | 查詢條件 | 模型輸出的 `query`（九個欄位）加 `attendees`；也是 OPT-B 表單送出的同一組參數（第 4 節） | `query` | 需求、意圖 |
| SH-G04 | 與會者組合 | 後端名字比對後的一組 person_id；同名別名會產生多組（PRD §3.2 第 1 點） | `combo` | 名單 |
| SH-G05 | 可行區段 | 某一組合在範圍內、15 分鐘一格、每個人都沒忙碌、都在當地工作時間內的連續時段（PRD §3.2 第 3 點）；**不是候選** | `block` | 空檔、時段 |
| SH-G06 | 延伸區段 | 整組一格可行區段都沒有時另列、需要有人在工作時間外配合的區段（PRD §3.2 第 4 點、§3.2.1 第 4 點） | `ext_block` | 加班時段 |
| SH-G07 | 候選 | 模型從區段裡定出的 1～3 個時段（`candidates[]`），重驗通過後才給使用者看 | `candidate` | 建議、提案 |
| SH-G08 | 候選卡 | 前端依**後端的資料**畫的一張卡：台北日期與時間、每位與會者當地時間、會議室或純線上、為什麼列這個時段；不取自 reply（PRD §3.1） | `card` | 推薦 |
| SH-G09 | 說明 | 模型的 `reply`，結果畫面只顯示一次，不拆進卡片 | `reply` | 理由 |
| SH-G10 | 候選計算 | 第 3 節的確定性介面；OPT-B 表單、AI 層情境、重驗、退路清單、改條件都呼叫它 | `feasible_slots` | 演算法、AI 計算 |
| SH-G11 | 情境快照 | 這一輪送給模型的情境全文與它根據的 free/busy 版本，每輪存一份（PRD §4） | `context_snapshot` | prompt |
| SH-G12 | 重驗 | 模型輸出後、顯示前的確定性檢查（PRD §4） | `recheck` | 驗證（太泛） |
| SH-G13 | 選定 | 主辦人在候選卡按「選這個時段」；後端再查一次（SH-E05），通過才訂房並發邀請 | `pick` | 確認（NLB 的詞） |
| SH-G14 | 退路 | 不顯示模型輸出、改給 OPT-B 表單或 OPT-B 清單的處理（PRD §6 各列）；婉拒不是退路 | `fallback` | 降級（PRD 用過，同義） |
| SH-G15 | 資料時間 | 某一位與會者的 free/busy 最後一次同步完成的時間 | `synced_at` | 更新時間（太泛） |
| SH-G16 | 資料時差 | 現在減資料時間；一組與會者取最大的那一位 | `staleness` | 延遲（和回應延遲混淆） |

## 2. 領域模型（只畫 AI 層新增或改動的）

```
Tenant 1 ──< Person（名錄：person_id、姓名、別名、辦公室、IANA 時區、工作時間）
   │            1 ──1 FreeBusySync：source（google／microsoft／none）、scope（freebusy_only）、synced_at、status（ok／stale／unreadable）
   │1
   ├──< Room（容量、設備、可預約 08:00–20:00）
   └──< SchedRequest：request_id、organizer_id、created_at、status
            │1
            └──< Turn：turn、text_masked、context_snapshot{text, combos[], synced_at_by_person{}, built_at}、prompt_version、
            │          raw_output、parse_status、recheck{passed, reasons[]}、latency_ms{build, model, recheck}、cost_usd
            │0..1
            └──── Pick：candidate、picked_at、live_check{passed, reasons[], synced_at_by_person{}} ─→ Booking（若有房）＋ Invite
```

狀態（PRD §6 的每一列都對到一個終點；`→` 是唯一允許的轉移）：

```
submitted ─→ building ─┬→ calling ─┬→ shown_suggest ─┬→ picking ─┬→ invited
                       │           │                 │           └→ pick_failed（SH-E05，回到 shown_suggest，失效的卡移除）
                       │           │                 └→ editing（改條件）─→ optb_results（不再呼叫模型）
                       │           ├→ shown_clarify ─→ building（turn + 1，重新比對名字、重組情境）
                       │           ├→ shown_decline
                       │           └→ fallback_call_failed ｜ fallback_schema_invalid ｜ fallback_query_rejected ｜ fallback_candidate_rejected（→ optb_results）
                       │              ｜ fallback_clarify_limit
                       └→ fallback_unreadable（SH-E02：有人的 free/busy 讀不到，不呼叫模型）
```

- `fallback_candidate_rejected` 之後顯示的是 OPT-B 用模型的 `attendees` 與 `query` 算出的清單（PRD §6、PD-11）；其他 `fallback_*` 給 OPT-B 表單，帶入規則照 PRD §6。
- `pick_failed` 不是終點：主辦人回到候選清單，清單重驗一次、失效的卡移除、不再顯示 reply（PRD §6 最後一列）。

## 3. 候選計算的契約（`feasible_slots`）

AI 層所有「誰什麼時候有空」的判斷都從這一個介面來。**評測時的參考實作是 `scripts/sched_candidates.py`**（`blocks_for`、`rooms_in`、`no_slot_reason`、`local_span`）與 `scripts/grade_scheduler.py` 的 `backend_reasons`；正式後端要產出相同的結果，換實作之後用 `sched_candidates.py --check` 的三份請求集比對（第 6 節）。

### SH-C1 輸入

| 參數 | 型別 | 來源與預設 | PRD |
|---|---|---|---|
| `combos` | person_id 陣列的陣列 | 名字比對與辦公室展開（AI 層）；表單直接選的人（OPT-B）。主辦人本人一律在內 | §3.2 第 1 點、§3.2.1 第 3 點 |
| `date_from`、`date_to` | 台北日期 | 沒給 → 現在起到下下週五（週一為一週第一天） | §3.2 第 2 點、§3.2.1 第 5 點 |
| `not_before`、`not_after` | 台北 `HH:MM` 或 null | 時段詞表（PRD §3.3） | §3.3 |
| `duration_min` | 整數或 null | **建情境時是 null**（區段不是固定長度）；重驗、OPT-B 清單時必填 | §3.2 第 3 點 |
| `onsite` | 整數或 null | null → 依名錄推估（組合裡辦公室在台北的人數） | §3.2 第 5 點 |
| `needs` | `video`／`screen`／`whiteboard` 子集合 | 有人不在台北時自動加 `video` | §3.2 第 5 點、S4 |
| `hours_override` | `{person_id, start, end}`（當地） | 只有使用者明說時才有 | S2、PD-13 |
| `now` | 台北時間 | 伺服器時鐘；第一格是下一個 15 分鐘整點 | §3.2.1 第 5 點 |
| `freebusy_view` | 每人的忙碌區段＋`synced_at` | 第 5 節；建情境時讀快取，選定時讀即時（SH-E05） | §4 |

### SH-C2 輸出

| 欄位 | 內容 | 誰用 |
|---|---|---|
| `blocks[combo]` | 每一組合的可行區段：台北起訖、每個遠端辦公室的當地起訖、可用的房間與房間在區段內的空檔（推估現場 ≥ 2 才列） | 情境（AI 層）；OPT-B 清單 |
| `ext_blocks[combo]` | 只在 `blocks` 整組為空時：延伸區段與「誰在工作時間外、當地幾點」 | 情境；OPT-B 的放寬選項（REQ-06） |
| `no_slot_reason[combo]` | 只在兩者都空時：擋住的條件（工作時間不重疊、範圍內沒有空檔、只能跨台北午夜），**不含誰在什麼時候忙** | 情境；PRD §6「沒有任何可行區段」的固定文案 |
| `synced_at_min[combo]` | 這組與會者裡最舊的資料時間 | 卡片的資料時間（REQ-01）；SH-E04 |
| `card_facts(candidate)` | 給一個候選，回傳卡片要畫的事實：每位與會者的當地日期與時間、是否在工作時間內（`hours_override` 放寬的標出來）、房間規格或純線上、後端算的 `online`（PRD §4 的算法）、「為什麼列這個時段」的事實句 | 前端畫卡片；原型的 `backend.cards` 就是它的示範輸出 |
| `recheck(candidate, attendees, query, snapshot)` | PRD §4「候選」表逐條，回傳原因代碼（同 `grade_scheduler.py` 的 `backend_reasons`）；比對情境快照**和**當下的 free/busy，兩者都要過 | 重驗 |

**邊界（全部沿用 PRD，集中寫在這裡讓實作者不用翻三處）**：半開區間；15 分鐘格；工作時間依名錄、週一到週五依**當地**日期；會議室只看 08:00–20:00，純線上候選不受這個限制；候選最晚 23:30 結束、不跨台北午夜；延伸區段的當地與台北時間都在 07:00–23:30；結果依（日期、開始時間）排序，同一組輸入一定產出相同的順序。

### SH-C3 卡片上的「為什麼列這個時段」從哪來（原型的發現，補 PRD）

schema 沒有「每個候選的推薦理由」欄位，模型只有一段 `reply`。原型（[prototype/README.md](prototype/README.md)）的做法是：卡片上的理由由 `card_facts` 用後端驗過的事實組句（「3 位這段都沒有忙碌，也都在各自當地的工作時間內」「Tokyo 房容量 12 人，夠台北現場 4 人；有視訊設備」），`reply` 只在卡片上方顯示一次。**決定：不在 schema 加每個候選的理由欄位**。理由：加了就是又一段要重驗、要評測的模型文字，而卡片要說的都是後端本來就知道的事實。代價：模型挑這幾個而不挑別的的理由（例如 S11「有房優先」）不會出現在卡片上，只能靠 reply。

## 4. 和 OPT-B 規則式查詢的介面

AI 層不另做任何「算空檔」的程式，它呼叫 OPT-B 的同一個 `feasible_slots`。四個呼叫點：

| 呼叫點 | 誰呼叫 | 參數從哪來 | PRD |
|---|---|---|---|
| 建情境 | AI 層 | 名字比對的組合＋預設範圍；`duration_min` 為 null | §3.2 |
| 重驗 | AI 層 | 模型的 `attendees` 與 `query` | §4 |
| 退路清單 | AI 層把結果交給 OPT-B 的結果頁 | 模型的 `attendees` 與 `query`（只帶通過檢查的欄位，成對規則照 PRD §6） | §6、PD-11 |
| 改條件 | OPT-B 表單 | 主辦人在結果畫面改過的欄位 | REQ-09.2 |

**SH-C4 補 PRD（Q20 的 PM 提案，待 OPT-B 後端負責人簽核）**：PRD Q20 問 OPT-B 收不收 `not_before`／`not_after`、`needs`、`hours_override`。這份文件的提案分兩層回答：

- **計算層一律收**：`feasible_slots` 的參數是第 3 節那一整組，不管呼叫端是表單還是 AI 層。理由：退路清單與改條件都把模型的條件交給 OPT-B，計算層少收一個，降級清單就會多出「下午」以外的時段，或 SP04 那種靠例外才有的時段消失（Q20 的「為什麼重要」）。
- **表單層可以不顯示**：OPT-B 第一版的表單若沒有「時段」「例外」欄位，從 AI 層帶過去的值以唯讀標籤顯示（「只看 12:00 以後」「Alice 22:00–23:30 可以」），主辦人可以移除，但不能在表單裡新增。

PRD 的期限是「AI 層開工前」，所以這一條在簽核前一定要有答案（第 8 節的阻擋項 SB-1）。

**SH-C5 情境格式**：PRD §3.2.1 第 1 點已決定「正式後端要產出逐字相同的格式，或換格式之後用同一份測試集重跑評測」。這裡補一句實作者會問的：**格式的權威是 `sched_candidates.py` 的 `render_context`**（PRD §3.4 只是節錄）；改格式就是改 prompt 版本，`prompt_version` 與情境格式版本一起記在 Turn。

## 5. 行事曆同步與新鮮度

這是練習 B [驗證計畫](../practice-b/validation-plan.md)排第 1 的假設：讀不讀得到 free/busy、系統說有空時是不是真的有空。它錯了，OPT-B 與 AI 層一起做不成；它半對（讀得到但會延遲），AI 層會把延遲包裝成一段很有自信的說明。**驗證計畫的一週測試還沒有執行**，下面每一條都要能在測試結果出來之後只改設定值、不改設計。

### 5.1 PRD 已經有的

- REQ-01：只取忙碌起訖，結果頁標出資料更新時間（PRD §2.1 依賴欄）。
- PRD §4：重驗比對情境快照與重驗當下的 free/busy；選定時 REQ-03 重新檢查。
- PRD §3.2.1 第 7 點：有與會者的 free/busy 讀不到 → 不呼叫模型。
- PRD §7.2 第 8 點：同步延遲讓後端的「有空」不準，候選要寫明資料更新時間。

### 5.2 這份文件補的

| 編號 | 句型 | 需求 | REQ／AC |
|---|---|---|---|
| SH-E01 | Ubiquitous | 系統應在每一位與會者的 free/busy 上記 `synced_at`，`feasible_slots` 的每個組合回傳這組人裡最舊的那個（`synced_at_min`）。 | REQ-01；AC 缺 |
| SH-E02 | Unwanted | 如果組合裡任何一位與會者的 free/busy 讀不到（沒有同步、權限被撤銷、同步失敗），則系統應不呼叫模型，顯示 OPT-B 表單並說明哪幾位的行事曆目前讀不到（只說讀不到，不說原因）；呼叫紀錄記 `fallback_unreadable` 與讀不到的人數。 | REQ-09.6；AC-22 同畫面 |
| SH-E03 | Event-driven | 當候選卡顯示時，系統應在結果畫面標出這組與會者的資料時間（「大家的行事曆資料：12/02 13:50 更新」）。 | REQ-01；AC 缺 |
| SH-E04 | State-driven | 在資料時差超過設定值（SH-Q01）期間，系統應照樣算候選，但在卡片上方加一行「部分與會者的行事曆超過 N 小時沒更新，選定時會再確認一次」，並在呼叫紀錄記 `stale = true`；**不得**把這個狀況寫進情境讓模型去說明（模型不知道誰的資料舊，也不該知道）。 | REQ-01；AC 缺 |
| SH-E05 | Event-driven | 當主辦人選定一個候選時，系統應**向行事曆供應商即時重查**這幾位與會者在該時段的 free/busy（不用快取），並重查會議室；都通過才訂房並發邀請。**補 PRD**：PRD 寫「重新檢查」，沒寫要不要繞過快取；驗證計畫 B 的「中間」結果要求的正是這一條，這裡把它從「測試結果中間時才加」改成第一版就做（理由：成本是選定時多一次 API 呼叫，省下的是一張錯的邀請；FB-56 已經說同步會延遲半天）。 | REQ-03；AC-26 |
| SH-E06 | Unwanted | 如果選定時的即時重查發現有人已經忙了，則系統應不建立任何東西，顯示「這個時段剛剛不能用了」，回到候選清單（清單重驗一次，失效的移除、不顯示 reply），呼叫紀錄記 `pick_failed: busy_now` 與快照到選定之間的分鐘數。 | REQ-03；AC-26 |
| SH-E07 | Unwanted | 如果選定時行事曆供應商在設定的秒數內沒有回應，則系統應不建立任何東西，顯示「暫時無法確認大家的空檔，請稍後再選」，保留候選清單；不得退回用快取成立。 | REQ-03；AC 缺 |
| SH-E08 | Event-driven | 當邀請發出後 24 小時內，任何一位與會者回覆「不參加」或主辦人改期，系統應記一筆 `invite_rescheduled`（屬性：request_id、是否經 AI 層、快照時的 staleness）；這是試點在兩組都量得到的新鮮度護欄（[pilot-plan.md](pilot-plan.md) 第 6 節）。 | 無 REQ（觀測）；AC 缺 |

### 5.3 為什麼這樣分

- **讀不到 → 不呼叫模型**（SH-E02），**讀得到但舊 → 照算、加標示**（SH-E04），**選定時一律即時重查**（SH-E05）。三者的成本不同：讀不到時算出來的候選一定錯；舊的資料多半還是對的（驗證計畫 B 的通過門檻是 200 次比對裡「系統說有空、實際有約」≤ 3 次），擋掉會讓功能大半時間不能用；選定是唯一會產生外部效果（邀請）的一步，在這裡花一次 API 呼叫最划算。
- **資料舊不進情境**：模型拿到「Emma 的資料 9 小時前更新」這種資訊，會在 reply 裡寫出來，等於讓模型轉述別人的同步狀態。PRD 的分工是「後端知道的事後端說」，所以標示由前端依 `synced_at_min` 畫。
- **新鮮度不會出現在 AI 層對 OPT-B 的比較裡**：兩組讀的是同一份 free/busy，資料舊造成的錯邀請在兩組一樣多。試點要另外量它（SH-E08），不能從「treatment 比 control 好」推論資料沒問題。

## 6. prompt、測試素材、參考實作的位置

| 東西 | 位置 | 版本識別（sha256 前 12 碼，2026-12-03） | 誰能改 |
|---|---|---|---|
| system prompt | `prompts/scheduler_v1.md` | `59fb11a99a79`（和 `runs/sched_analysis_v1` 的 MANIFEST 相同） | PM；改了另存 `scheduler_v2.md` |
| 輸出 schema | `schema/scheduler_v1.schema.json` | `4c334eb1951a` | 後端負責人＋PM；PoC 的 `scheduler.schema.json` 被凍結 run 釘住，不改 |
| 情境與候選計算的參考實作 | `scripts/sched_candidates.py` | `3f1b1d3c25ce` | 後端負責人；改了要重跑 `--check` 與評測 |
| 重驗的參考實作 | `scripts/grade_scheduler.py` 的 `backend_reasons` | `a203098a6696` | 後端負責人；規則和正式後端要一致（CI 比對同一批輸出） |
| 合成名錄與 free/busy | `data/scheduler/directory.json`、`freebusy.json` | `443b675295d8`、`af7e9a6e00f3` | 由 `scripts/gen_scheduler_data.py` 產生，不手改 |
| 錯誤分析集（含 gold） | `data/requests/sched_analysis_40.jsonl` | `88074af994d6`（跑完 `runs/sched_analysis_v1` 之後改過 SA30 的 gold，所以和 MANIFEST 的 `c6e28f14dadf` 不同；見 `data/requests/GOLD_CHANGELOG.md`） | PM 寫 gold；Claude 不得改 |
| 測試集（含 gold） | `data/requests/sched_testset_20.jsonl` | `07f40028cdc7` | 同上；練習 E 用。作者寫 v1 與情境時讀過部分題目（[練習 C README](../practice-c/README.md)），不是完全沒看過的 |
| 凍結的 v1 輸出 | `runs/sched_analysis_v1` | 40 筆，確定性檢查 39/40 | 不改 |

RD 要知道的一件事：到這份文件為止，v1 只有錯誤分析集上的一次實跑，**還沒有過上線門檻**（練習 E）；PRD §2.3 的 C-6（先寫門檻、記雜湊、再跑沒看過的題目）與 C-9（表單是不是瓶頸）都還沒做。SB-1 簽核後可以開工（第 8 節），進試點的顯示階段不行（[pilot-plan.md](pilot-plan.md) 第 2 節）。

## 7. 其他 EARS（只列 PRD 沒寫到、RD 會問的）

| 編號 | 句型 | 需求 | REQ／AC |
|---|---|---|---|
| SH-E09 | Ubiquitous | 系統應以 `card_facts` 的輸出畫候選卡；卡上的任何時間、房間、當地時間、`online` 都不得取自 `reply` 或模型的 `candidates[].online`。 | REQ-09.3；AC-13、AC-17（間接） |
| SH-E10 | Event-driven | 當主辦人在結果畫面改任何一個查詢條件時，系統應以改過的參數呼叫 `feasible_slots`，顯示 OPT-B 的結果清單（沒有 AI 說明），這個請求之後不再呼叫模型。 | REQ-09.2；AC-15 |
| SH-E11 | Event-driven | 當系統建好情境時，應把情境快照（全文、組合、每人的 `synced_at`、建立時間）和這一輪的呼叫紀錄存在一起，保存期限同呼叫紀錄（30 天，PRD §7.2 第 5 點）。 | REQ-09.5；AC-24（間接） |
| SH-E12 | Unwanted | 如果名字比對產生的組合數超過上限（PRD Q21，暫定 4 組），則系統應不算區段，在情境標示「同名組合太多」，讓模型追問。 | REQ-09.4；AC-07（間接） |
| SH-E13 | Ubiquitous | 系統應分開記延遲的三段：組情境（`latency_ms.build`）、模型呼叫（`model`）、重驗（`recheck`）（PRD §5「p95 延遲」一列要求分開列）。 | REQ-09.3；AC 缺 |

## 8. 待決問題、阻擋項與分工

| 編號 | 問題 | 來源 | 處理 | owner | 期限 |
|---|---|---|---|---|---|
| SH-Q01 | 資料時差超過多少要加標示（SH-E04） | 本文 | 設定值；預設值等驗證計畫 B 量到的延遲分布再定，在那之前沒有預設值（不顯示標示比顯示一個亂訂的數字好） | 後端工程負責人提出、PM 核可 | 驗證計畫 B 之後 |
| SH-Q02 | 選定時即時重查的逾時秒數；供應商 API 的流量上限（每租戶每分鐘幾次） | SH-E05、SH-E07 | 設定值；流量上限查供應商文件，本課**未查證** | 後端工程負責人 | 開工第一週 |
| SH-Q03 | PRD Q20：OPT-B 收不收那幾個參數 | PRD Q20 | 本文提案 SH-C4（計算層一律收、表單層唯讀顯示）；**阻擋項 SB-1** | OPT-B 後端工程負責人＋PM | AI 層開工前 |
| SH-Q04 | PRD Q14、Q17、Q21：名字比對漏人、情境大小、同名組合上限 | PRD | 帶過來；Q21 先用 4 組（SH-E12） | 後端工程負責人；題目由評測負責人建 | 重測時（PRD C-6） |
| SH-Q05 | PRD Q11：模型呼叫的逾時秒數 | PRD Q11 | 帶過來 | 後端工程負責人提出、PM 核可 | 重測之後 |
| SH-Q06 | 試點需要的事件（排會開始、送出一句話、候選顯示、選定、選定失敗、退路、邀請後重排）沒有規格；練習 C 沒寫 SCH 的指標字典與事件規格（[acceptance.md](../practice-c/acceptance.md) 最後一節第 3 點） | 本文、AC | 試點計畫第 9 節列了暫名與必帶屬性，**刻意不給 EVT 編號**；正式規格由資料負責人寫 | 資料負責人＋PM | 影子模式開始前 |
| SH-Q07 | PRD Q15：資料控制功能（送出前遮蔽、關閉開關、欄位清單、輸入框提示）沒有人週 | PRD Q15 | 帶過來；試點的前提（[pilot-plan.md](pilot-plan.md) 第 2 節） | PM（編號）、後端工程負責人（人週） | 影子模式開始前 |
| SH-Q08 | 多個行事曆供應商的時區資料庫版本不同，夏令時間切換週（倫敦、紐約 3 月）當地時間可能差一小時 | 本文 | 後端一律用伺服器的 IANA 時區資料庫算當地時間，供應商回傳的時間先換成 UTC；測試集補一題跨夏令切換的（目前的合成資料都在 12 月，沒有這種題） | 後端工程負責人；題目由評測負責人建 | 試點前 |
| SH-Q09 | 本文標「AC 缺」的情境（SH-E01、E03、E04、E07、E08、E13）要不要補 AC | 本文 | PM 在 acceptance.md 補；補之前 QA 依 SH-E 條文寫測試 | PM＋QA | 開工後第一次 spec review |

**阻擋項 SB-1**：SH-Q03 沒有簽核，AI 層不開工（退路與改條件都依賴它）。**不阻擋開工、但阻擋試點顯示階段**：驗證計畫 A、B 的結果（第 5 節的設定值）、練習 E 的上線門檻判定、C-9 的原型試用。

**起草、審查、簽核**：本文 PM 起草，後端（AI 層與 OPT-B 兩位負責人）、前端、資料工程、QA 審查，PM＋兩位後端負責人簽核。Claude 可以起草 SH-E 的測試與 `feasible_slots` 的實作，不可以簽核、不可以改 gold、不可以為了讓 CI 綠而改 `backend_reasons` 的規則（和 NLB 交付文件第 8 節同一個原則）。

## 9. 自查與沒做的事

用 SDD Ch 43 的清單快速自查（NLB 的 [handoff.md](../handoff.md) 第 9 節有完整版）：

| 清單項 | 結果 | 說明 |
|---|---|---|
| 每條需求有驗收條件 | 部分 | SH-E01、E03、E04、E07、E08、E13 標 AC 缺（SH-Q09） |
| 有「不在範圍內」的邊界 | 通過 | 沿用 PRD §1「不在這一案」；本文另外決定不在 schema 加每個候選的理由（SH-C3） |
| 術語一致 | 通過（本文內） | 第 1 節；PRD 的「降級」在本文統一成「退路」，「確認」改叫「選定」（避免和 NLB 的「確認預約」混淆） |
| 沒有模糊條件 | 部分 | 資料時差門檻、即時重查逾時、模型逾時都是設定值，預設值待決（SH-Q01、Q02、Q05） |
| 錯誤路徑 | 通過 | 第 2 節狀態圖的每個 `fallback_*`、SH-E02、E06、E07 |
| 能被一個 sprint 完成 | 不通過 | REQ-09 是 3＋2 人週（假設，練習 B 的 prioritization.csv），加上 REQ-06、REQ-07 若 OPT-B 第一版沒做 |

**沒做的**：(1) 沒有冷讀。NLB 的交付文件冷讀抓到一個真錯（正在進行的預約沒送），這份很可能也有；簽核前請 OPT-B 後端負責人當冷讀者讀一次第 3、4 節。(2) 沒有接 ai_bdd 的 Example Mapping（NLB 交付文件第 7 節示範過）；SH-E05～E07 是最適合寫成 rule 型情境的三條，因為它們不靠模型。(3) 行事曆供應商的 API 行為（free/busy 範圍的權限名稱、流量上限、同步延遲的分布）一條都沒有查證，全部標成待決。

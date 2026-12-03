# data/events.db：合成的產品事件資料

**這個資料庫全部是合成的。** 36 家租戶、2,035 位使用者、會議室、預約與事件，都由 [scripts/gen_events.py](../scripts/gen_events.py) 用固定 seed 的亂數依寫明的機率模型產生，不來自任何真實系統；公司名稱都是虛構的（北辰設計是本課的示範租戶）。只用 Python 標準函式庫（`sqlite3`、`random`），沒有呼叫模型。

它服務 Ch 12、14、18、19、27、33、38、39：基準期的資料讓你算「功能上線前」的漏斗、幽靈預約、訂錯重訂這些數字；模擬的試點期讓你練習試點分析與上線後觀測。指標與事件的定義在 [metrics.md](../artifacts/metrics.md) 與 [events.md](../artifacts/events.md)，所有基準數字連同算出它的 SQL 檔名在 [baseline_numbers.json](../artifacts/baseline_numbers.json)。

## 產生與驗證

```bash
cd ai/ai_pm/lab
uv run python scripts/gen_events.py            # 產生 data/events.db（seed 20261202，約 1 秒）
uv run python scripts/gen_events.py --verify   # 在暫存目錄重建一次，和現有的 data/events.db 比對
uv run python scripts/trace.py metrics         # MET ↔ EVT ↔ 資料庫 ↔ baseline_numbers.json 一起檢查
```

- **seed**：`20261202`（`--seed` 可以換；換了之後所有數字都會變，`baseline_numbers.json` 要用 `uv run python scripts/trace.py metrics --write-baseline` 重算）。
- **可重現性**：同一個 seed、同一個 Python（3.12.15）每次產生的內容完全相同。`--verify` 印兩種比對：
  - `content_identical`：每張表依主鍵排序、逐列 JSON 化後取 SHA-256（`content_sha256`），跨 SQLite 版本、跨機器都成立。作者環境的值是 `e23217bc25d644f8e7e81b34ba7bf6e68daf13ce6b19e86532a89eb55bb45ddb`。
  - `bytes_identical`：連檔案位元組都相同，只在同一個 SQLite 函式庫版本下成立。uv 的 Python 內建 SQLite 3.53.1，macOS 的 `sqlite3` 命令列是 3.51.0；兩者讀同一個檔案、跑 `sql/` 底下 30 支查詢的結果，作者逐支比對過完全相同。
- **列數**（seed 20261202）：tenants 36、users 2,035、rooms 160、bookings 6,293、events 37,604、pilot_assignments 20、pilot_events 12,068。
- **不變條件**：寫檔前會檢查 R1（同房不重疊）、R2、R3（08:00–20:00）、P1（≤ 4 小時）、預約與事件一一對應、基準期沒有 `nl_` 事件、control 組沒有 `nl_` 事件、基準期幽靈預約率落在 15–20%；任何一條不過就不寫出資料庫。

## 兩段期間

| 期間 | 日期 | 表 | 說明 |
|---|---|---|---|
| 基準期 | 2026-09-01～2026-11-30 | `bookings`、`events` | 一句話功能還沒上線，`created_via` 全是 `form`，沒有任何 `nl_` 事件 |
| 試點期（**模擬**） | 2027-01-04～2027-01-29 | `pilot_assignments`、`pilot_events` | 未來情境，不是實際發生的資料；20 家租戶分 treatment／control 各 10 家，treatment 有一句話功能 |

所有時間欄位都是台北時間（UTC+8），格式 `YYYY-MM-DD HH:MM:SS`，不帶時區。

## 表與欄位

### tenants（36 列）

| 欄位 | 型別 | 說明 |
|---|---|---|
| tenant_id | TEXT | `T01`～`T36`；`T01` 是北辰設計 |
| name | TEXT | 虛構公司名 |
| seats | INTEGER | 買的授權席次（使用者數 × 1.05～1.30 的亂數，再無條件進位到 5 的倍數） |
| plan | TEXT | `basic`、`pro`、`enterprise` |
| region | TEXT | 台灣辦公室所在區域：`north`、`central`、`south` |
| offices | TEXT（JSON 陣列） | 據點城市；第一個是放會議室的台灣辦公室，其餘是海外據點（`Tokyo`、`Seoul`、`London`、`New York`）。19 家有海外據點；北辰設計是 `["Taipei", "Tokyo", "Seoul"]` |

其中 3 家（`T34`～`T36`）在基準期內才開通，可以拿來看新租戶的同期群。

### users（2,035 列）

| 欄位 | 型別 | 說明 |
|---|---|---|
| user_id | TEXT | `U00001` 起 |
| tenant_id | TEXT | 所屬租戶 |
| signup_date | TEXT | 註冊日 `YYYY-MM-DD`；約 10% 是基準期內註冊的新進員工 |
| role | TEXT | `employee`、`office_admin`（行政，訂得多）、`exec_assistant`（主管助理，訂得多） |
| office_tz | TEXT | 這位使用者所在的時區（IANA 名稱）；有海外據點的租戶約 9% 的員工在海外 |

### rooms（160 列）

| 欄位 | 型別 | 說明 |
|---|---|---|
| tenant_id、room | TEXT | 主鍵；房名依租戶的命名風格：城市（`Taipei`、`Tokyo`…）、山名、樓層編號、植物 |
| capacity | INTEGER | 容量 |
| equipment | TEXT（JSON 陣列） | `screen`、`video`、`whiteboard` 的子集合 |

北辰設計的三間房和 Ch 2 的貫穿案例一致：Taipei（6 人，螢幕）、Tokyo（12 人，視訊、白板）、Seoul（4 人，無設備）。用城市命名、又有同名海外據點的租戶，「Tokyo」是房間還是時區就會混淆，這是刻意的。

### bookings（6,293 列，只有基準期）

| 欄位 | 型別 | 說明 |
|---|---|---|
| booking_id | TEXT | `B000001` 起，依建立時間編號 |
| user_id、tenant_id、room | TEXT | 預約人、租戶、會議室 |
| start_ts、end_ts | TEXT | 會議時間（台北時間），都在 08:00–20:00、最長 4 小時 |
| created_ts | TEXT | 建立時間 |
| created_via | TEXT | 基準期全是 `form` |
| status | TEXT | `confirmed`（有報到）、`cancelled`（預約人取消）、`released`（沒報到也沒取消，開始後 15 分鐘被系統釋放＝幽靈預約） |
| checked_in | INTEGER | 1＝有報到；`status = confirmed` 的列都是 1 |
| cancelled_ts | TEXT | 取消時間；沒取消是 NULL |
| has_remote_tz | INTEGER | 1＝與會者有人在其他時區（跨時區會議） |
| attendees | INTEGER | 與會人數（任務規格以外多加的欄位，讓容量相關的問題查得到） |

試點期的預約**沒有**放進這張表，只以 `booking_created`／`booking_cancelled`／`checkin_recorded`／`no_show_released` 事件的形式存在 `pilot_events`。這是刻意的：`bookings` 是「現況表」，`events` 是「事件流」，Ch 39 拿兩者互相核對（`sql/dq_bookings_vs_events.sql`）；試點的指標一律從事件算。

### events（37,604 列）與 pilot_events（12,068 列）

| 欄位 | 型別 | 說明 |
|---|---|---|
| event_id | INTEGER | 流水號；`pilot_events` 接在 `events` 後面編，兩張表不重複 |
| user_id、tenant_id | TEXT | 操作者；報到、釋放這類系統事件記預約人 |
| ts | TEXT | 事件發生時間 |
| name | TEXT | 事件名稱，共 14 種，見 events.md 的 EVT-01～EVT-14 |
| props | TEXT（JSON 物件） | 事件屬性；用 `json_extract(props, '$.session_id')` 取值 |

`events` 只有表單與預約事件（EVT-08～EVT-14）。`pilot_events` 的 treatment 組 14 種都有，control 組只有 EVT-08～EVT-14。每一列的屬性都符合 events.md，`trace.py metrics` 會逐列檢查。

### pilot_assignments（20 列）

| 欄位 | 型別 | 說明 |
|---|---|---|
| tenant_id | TEXT | 參加試點的租戶 |
| arm | TEXT | `treatment`（有一句話功能）或 `control`（只有表單） |
| stratum | TEXT | `pair-1`～`pair-10`：依規模、有無海外據點、會議室命名風格配成 10 對，每對用 seed 抽一家進 treatment；北辰設計固定進 treatment |
| pilot_start、pilot_end | TEXT | `2027-01-04`、`2027-01-29` |

### metric_events（view）與 _meta

- `metric_events` 是 **view**，不是表：把 `events`（`period = 'baseline'`、`arm = 'all'`）和 `pilot_events`（`period = 'pilot'`、`arm` 取自 `pilot_assignments`）疊在一起。`sql/met*.sql` 都從它查，所以一支查詢同時算出基準期與試點兩組的數字。
- `_meta` 是鍵值表：合成聲明（`synthetic_notice`）、產生器、seed、開著的訊號、時區約定、兩段期間、試點用的 prompt 版本與模型、事件規格的位置。

## 合成方式

每位使用者每天的「進預約頁次數」是 Poisson 分布，平均值依角色（行政、主管助理訂得多）、星期幾、是否新註冊（前兩週比較活躍、約三成之後流失）而定。每一次進頁是一個 session，依時間先後模擬，先訂先贏（R1 不重疊）：

1. **表單流程**：`booking_page_viewed` → 想訂房的 session 約 94% 會用 `room_filter_used` → 找得到合適的房間時 `booking_form_submitted` → `booking_created`。手機的填表時間比較長、中途放棄比較多；有些人只是來看空檔。
2. **訂錯房**：送出時有一定機率訂錯（跨時區會議、手機、房名和海外據點同名、人在海外時機率較高）：時區換算錯一小時，或訂到和據點同名的房間。訂錯的人幾分鐘內取消，再訂同一天正確的那一筆。
3. **預約之後**：一部分被取消；沒取消的依「提前幾天訂」決定有沒有報到，提前越久越容易變幽靈預約（當天訂約 7%，提前一週以上約 31%），行政與主管助理略高、跨時區會議略低。
4. **試點的一句話流程**（只有 treatment）：`nl_request_submitted` → 每一輪 `nl_response_shown`（propose／clarify／decline，帶延遲、token 數與依 Haiku 5.5 官方價目換算的成本）→ 追問時 `nl_clarify_answered` → 提案時可能 `nl_proposal_edited` → `nl_proposal_confirmed` → `booking_created`（`created_via = nl`）；婉拒時 `nl_declined_shown`，一部分人改用表單；少數人按 `nl_feedback`。這些是依機率產生的行為，**不是**模型的真實輸出；模型的真實輸出在 `runs/`。

### 刻意放的訊號（`--off` 可以個別關掉，另存一份比較）

> **作者筆記（等於答案）**：做練習或跟著章節分析之前先不要讀這一節，讀完自己的結論再回來對照。

| 訊號 | 內容 | 讓哪一章有東西教 |
|---|---|---|
| `mobile_dup` | 2026-11-02 起手機 App 5.4.0 的 `room_filter_used` 每次送兩筆（埋點錯誤） | Ch 19、Ch 39：數事件列數和數 session 的差別，`sql/dq_duplicate_events.sql` 找得到 |
| `reschedule` | 約 1% 的預約被改期：提前訂好、後來取消，幾分鐘內改訂同一天另一個時段 | Ch 18：MET-11 的定義會誤收改期，`value_strict` 把它排除 |
| `jan_season` | 試點期兩組的會議與幽靈預約都變多（年初規劃加尾牙季） | Ch 27：只看 treatment 前後比會把季節算成功能效果，要用差中差 |
| `novelty` | treatment 的一句話使用率第 1 週最高，之後逐週下降 | Ch 27：新奇效應，`sql/pilot_weekly.sql` |
| `latency_incident` | 2027-01-20、01-21 模型延遲約 3 倍（模擬上游變慢） | Ch 33：每日儀表的 p95 警報，`sql/monitor_daily.sql` |

```bash
uv run python scripts/gen_events.py --out /tmp/events_nodup.db --off mobile_dup
```

此外，以下不是開關，是機率模型本身的設定：幽靈預約率隨提前天數上升、跨時區會議與手機的訂錯率較高、手機轉換率低於桌機、3 家基準期內開通的租戶。

## 查詢索引（`sql/`）

| 查詢 | 用途 | 章 |
|---|---|---|
| `met01`～`met16_*.sql` | 指標字典每個 MET 一支，基準期與試點兩組一起算 | Ch 18、27、33 |
| `funnel.sql` | 四步漏斗（嚴格與寬鬆兩種算法，附事件列數對照），全部／手機／桌機 | Ch 38、39 |
| `weekly_conversion_ci.sql` | 每週轉換率與 95% 信賴區間 | Ch 38 |
| `cohort_retention.sql` | 註冊週同期群的週留存 | Ch 38、39 |
| `dau_mau.sql` | DAU、MAU 與黏著度（含不含週末兩種平均） | Ch 38、39 |
| `ghost_by_lead_time.sql` | 幽靈預約率依提前天數 | Ch 12、14 |
| `rebook_by_segment.sql` | 訂錯重訂率依跨時區、裝置、房名命名分群 | Ch 12 |
| `problem_costs.sql` | 問題的代價（訂房時數、幽靈預約佔住的時數、重訂次數），逐月 | Ch 12 |
| `reach_segments.sql` | RICE 的 Reach：每個問題碰到多少使用者 | Ch 14 |
| `dq_bookings_vs_events.sql` | 資料品質：bookings 表和事件流互相核對 | Ch 39 |
| `dq_duplicate_events.sql` | 資料品質：找重複送出的事件 | Ch 19、39 |
| `pilot_did.sql` | 試點差中差（附信賴區間） | Ch 27 |
| `pilot_weekly.sql` | 試點逐週、逐組 | Ch 27 |
| `monitor_daily.sql` | 上線後每日儀表（拿模擬的試點資料示範） | Ch 33 |
| `pilot_nl_breakdown.sql` | 被改的欄位、倒讚原因 | Ch 28、33 |
| `ch38_event_vs_user_level.sql` | 同一份資料、三種分母（事件／session／使用者）的轉換率；手機篩選步驟的事件列數 vs session 數 | Ch 38 |
| `ch38_ratio_denominator.sql` | 都可能被叫成「手機轉換率」的六個數字（只有一個是 MET-15） | Ch 38 |
| `ch39_q1`～`ch39_q10_*.sql` | Ch 39 十題的參考答案（PM 定稿）；小樣本在 `data/sql_samples/`，作者反例（示意）在 `ch39_counterexamples/` | Ch 39 |

每支查詢都可以直接跑：`sqlite3 -header -column data/events.db < sql/funnel.sql`。

## 已知限制

- session 由產生器直接決定（一次進頁＝一個 session），沒有模擬「閒置 30 分鐘切新 session」的邊界情況。
- `has_remote_tz` 是產生器知道的真值；真實產品要從邀請名單推，外部來賓沒有時區資料時會被低估（metrics.md 的 MET-16 有寫）。
- 事件不記使用者打的原文與模型輸出（events.md 的規則 6），所以這個資料庫不能拿來做錯誤分析；Ch 28 的錯誤分析用 `runs/analysis_v1` 的真實輸出。
- 模擬試點的數字（包括 treatment 的幽靈預約率高於 control）是機率模型的結果，只能示範分析方法，不能當成功能成效的證據。

# events.db 表結構說明

> 摘自 data/README.md 的「兩段期間」與「表與欄位」兩節，原文未改。資料庫是 SQLite；所有時間欄位都是台北時間字串。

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

北辰設計的三間房和 BIBLE 的貫穿案例一致：Taipei（6 人，螢幕）、Tokyo（12 人，視訊、白板）、Seoul（4 人，無設備）。用城市命名、又有同名海外據點的租戶，「Tokyo」是房間還是時區就會混淆，這是刻意的。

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

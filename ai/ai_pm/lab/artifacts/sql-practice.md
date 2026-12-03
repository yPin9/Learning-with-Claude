# Ch 39 參考產物：用 SQL 回答產品問題（10 題、10 列小樣本手算、對照 Claude 寫的 SQL）

> 資料是**合成的**：`data/events.db` 由 [scripts/gen_events.py](../scripts/gen_events.py) 用固定 seed 產生（說明見 [data/README.md](../data/README.md)），試點期（2027-01）是模擬的未來情境。手算、參考 SQL 與審查是作者（寫這門課的 Claude，扮演 PM）做的，不是真人 PM。Claude 寫 SQL 的那十次呼叫是配方 P（`claude-opus-5-5`，`--tools "Read"`），凍結在 [runs/ch39_claude_sql/](../runs/ch39_claude_sql/q1/prompt.md)；本檔程式碼區塊裡的查詢輸出都是從凍結的 [runs/ch39_sql_check/](../runs/ch39_sql_check/check.txt) 原樣貼上；樣本表與手算表是作者依 `data/sql_samples/qN.csv` 手打的。

## 做法

1. **先寫定義**：每一題寫清楚分子、分母、期間、單位與輸出欄位（就是後來送給 Claude 的 `prompt.md`）。
2. **抽 10 列小樣本**：用寫死的主鍵清單抽（[scripts/sql_practice.py](../scripts/sql_practice.py) 的 `QUESTIONS`），存成 `data/sql_samples/qN.csv`。刻意把容易算錯的列放進去：最後一天、重複事件、取消、同名的房間、夏令時間切換前後。
3. **手算**：逐列讀樣本、把答案寫進 [data/sql_samples/expected.json](../data/sql_samples/expected.json)。挑列時跑過探索查詢，但手算答案寫在參考 SQL 與 Claude 的 SQL 第一次執行之前。
4. **參考 SQL**：作者寫 `sql/ch39_qN_*.sql`，先在小樣本上等於手算，再在全量上和既有數字互相核對（例如 MET-11 的 319／6293、MET-13 的 163.0、`pilot_did.sql` 的 7.9）。
5. **請 Claude 寫 SQL**：工作目錄裡只有 [schema.md](../runs/ch39_claude_sql/schema.md)（data/README.md 的「兩段期間」與「表與欄位」兩節，`sql_practice.py schema-slice` 切出來的）和 `prompt.md`；沒有資料庫，Claude 不能執行 SQL。
6. **兩邊各跑一次**：Claude 的 SQL 在小樣本與全量各跑一次，小樣本對手算、全量對參考 SQL（`sql_practice.py check`）。
7. **確認樣本抓得到錯**：作者另外寫了一組刻意寫錯的 SQL（[sql/ch39_counterexamples/](../sql/ch39_counterexamples/q1_between_and_rowcount.sql)，**示意**，不是 Claude 的輸出），確認每一題的 10 列真的能讓錯的 SQL 現形（`sql_practice.py counter`）。

重跑（在 `lab/` 底下；不會呼叫模型）：

```bash
uv run python scripts/sql_practice.py samples     # 重新抽樣，應該和 data/sql_samples/qN.csv 一字不差
uv run python scripts/sql_practice.py check       # 參考與 Claude 的 SQL：小樣本對手算、全量對參考
uv run python scripts/sql_practice.py counter     # 作者反例：小樣本是否抓得到
uv run python scripts/sql_practice.py tzcheck     # q6：用 Python zoneinfo 獨立核對夏令時間
uv run python scripts/sql_practice.py show q4 --sql runs/ch39_claude_sql/q4/claude.sql   # 看某一支 SQL 在樣本與全量的輸出
```

## 結果總表

`sql_practice.py check` 的凍結輸出（[runs/ch39_sql_check/check.txt](../runs/ch39_sql_check/check.txt)）：

```
q1 11 月預約漏斗（依裝置，以 session 計）
  參考 SQL 在小樣本 = 手算：是
  Claude 的 SQL：欄位照題目＝是；小樣本 = 手算：是；全量 = 參考 SQL：是
q2 幽靈預約率依提前天數
  參考 SQL 在小樣本 = 手算：是
  Claude 的 SQL：欄位照題目＝是；小樣本 = 手算：是；全量 = 參考 SQL：是
q3 10 月註冊者的第 2 週留存（第 7–13 天）
  參考 SQL 在小樣本 = 手算：是
  Claude 的 SQL：欄位照題目＝是；小樣本 = 手算：是；全量 = 參考 SQL：是
q4 每家租戶 11 月預約最多的前 2 間會議室（window function）
  參考 SQL 在小樣本 = 手算：是
  Claude 的 SQL：欄位照題目＝是；小樣本 = 手算：是；全量 = 參考 SQL：是
q5 試點對照：預約轉換率的差中差
  參考 SQL 在小樣本 = 手算：是
  Claude 的 SQL：欄位照題目＝是；小樣本 = 手算：是；全量 = 參考 SQL：是
q6 海外同事的會議落在當地非上班時間的比例（時區與夏令時間）
  參考 SQL 在小樣本 = 手算：是
  Claude 的 SQL：欄位照題目＝是；小樣本 = 手算：是；全量 = 參考 SQL：是
q7 進頁到預約成立的秒數中位數，依裝置（MET-13 的分群版）
  參考 SQL 在小樣本 = 手算：是
  Claude 的 SQL：欄位照題目＝是；小樣本 = 手算：是；全量 = 參考 SQL：是
q8 訂錯重訂率：房名和海外據點同名 vs 其他
  參考 SQL 在小樣本 = 手算：是
  Claude 的 SQL：欄位照題目＝是；小樣本 = 手算：是；全量 = 參考 SQL：是
q9 11 月第一週每天的過去 7 天活躍使用者數（滾動視窗）
  參考 SQL 在小樣本 = 手算：是
  Claude 的 SQL：欄位照題目＝是；小樣本 = 手算：是；全量 = 參考 SQL：是
q10 試點期幽靈預約率，依組別與建立方式（一句話 vs 表單）
  參考 SQL 在小樣本 = 手算：是
  Claude 的 SQL：欄位照題目＝是；小樣本 = 手算：是；全量 = 參考 SQL：是
```

| 題 | 主題 | 樣本裡放了什麼陷阱 | Claude 的 SQL |
|---|---|---|---|
| q1 | 漏斗（依裝置、11 月） | 10-31 晚上的進頁、只有取消事件的 session、11-30 的手機 session 與重複送出的篩選事件 | 對 |
| q2 | 幽靈預約率 × 提前天數 | 晚上訂隔天（日期差 1、時間差不到 1 天）、日期差 7 但不滿 168 小時、取消的預約 | 對 |
| q3 | 同期群留存 | 第 13 天下午的進頁、第 7 天只有報到事件、9-30 與 11-01 註冊的人 | 對 |
| q4 | 分群 + window function | 同數並列、取消的預約、10-30 與 11-30 建立的預約、兩家租戶的同名房間 | 對 |
| q5 | 試點對照（差中差） | 沒參加試點的租戶、treatment 一句話訂的預約 | 對 |
| q6 | 時區（追加） | 倫敦 10-25、紐約 11-01 夏令時間結束前後 | 對 |
| q7 | 中位數（追加） | 偶數筆、同一 session 訂兩筆、julianday 浮點誤差 | 對 |
| q8 | 重訂率 × 房名（追加） | offices 第一個元素不是海外據點、一筆取消後重訂兩次 | 對 |
| q9 | 滾動 7 天（追加） | 週末沒有事件、同一人進頁三次、只有報到事件的人 | 對 |
| q10 | 試點幽靈預約（追加） | 試點的預約只在 pilot_events | 對 |

## 這一輪沒有抓到 Claude 寫錯

規格要求至少一則「Claude 寫錯」的真實凍結例子。原定五題 Claude 全對，依規則追加題目到上限（再 5 題），十題還是全對：小樣本十題都等於手算，全量十題都等於參考 SQL。我們沒有重跑任何一次呼叫去「釣」錯誤，也不把對的 SQL 說成錯。

為什麼全對，我們只有一個可能的解釋，而且證據不完全支持它。可能的解釋是：題目把陷阱的答案寫進了定義。回頭讀十份 `prompt.md`，下面這些句子確實替 Claude 擋掉了樣本裡放的陷阱：

| 題 | prompt 裡的句子 | 擋掉的陷阱 |
|---|---|---|
| q1 | 「台北時間，整天都算」「不管順序、不管發生幾次」 | `BETWEEN` 漏掉最後一天、數事件列數 |
| q2 | 「只看日期，不看時刻」 | 用時間差算提前天數 |
| q3 | 「不管他有沒有任何事件都算在分母」「第 7、第 13 天整天都算」 | 分母只算有事件的人、ts 字串和日期比大小 |
| q8 | 「這樣的預約算「rebooked」，一筆只算一次」 | JOIN 之後 COUNT(*) |
| q9 | 「以日期算，共 7 個日曆日，頭尾都含」 | 用 ROWS 數列、不去重 |

反過來的證據：q6 的 prompt 只說「有夏令時間的地區，夏令時間期間要算進去」，沒給切換日期，Claude 自己寫對了倫敦與紐約的切換規則；q7 沒提 julianday 的浮點誤差，Claude 自己用了 `unixepoch()`；q10 刻意只寫定義、不提醒「試點的預約不在 bookings 表」，Claude 讀了 schema.md 一樣用對了表。所以「是 prompt 替它擋掉的」最多解釋一部分。

我們能說的結論只限於這一輪（一個模型 `claude-opus-5-5`、十題、作者自己寫的定義）：**定義寫清楚的時候，這十題的 SQL 都不是難點；難點在寫出那份定義，以及用手算確認結果。** 驗算的價值不會因為全對而消失：沒有手算與小樣本，我們沒有辦法知道這十支 SQL 是對的，只能相信它。

章節需要「錯的 SQL 長什麼樣子、小樣本怎麼抓到它」時，用下面的作者反例，並標「示意」；不能寫成 Claude 的輸出。若課程仍要一則真實的 Claude 寫錯例子，可行的作法（需要主 session 決定）：(a) 題目只給一句 PM 平常會講的話、不給定義，另開一個標明「未給定義」的 run；(b) 換較小的模型示範（教材要說明是刻意降級）。

## 作者寫的反例（示意，不是 Claude 的輸出）

每支反例都在檔頭寫了錯在哪裡。`sql_practice.py counter` 的凍結輸出（[runs/ch39_sql_check/counter.txt](../runs/ch39_sql_check/counter.txt)）：

```
sql/ch39_counterexamples/q10_bookings_table.sql：小樣本抓到＝是；全量和參考不同＝是
sql/ch39_counterexamples/q1_between_and_rowcount.sql：小樣本抓到＝是；全量和參考不同＝是
sql/ch39_counterexamples/q2_julianday_and_denominator.sql：小樣本抓到＝是；全量和參考不同＝是
sql/ch39_counterexamples/q3a_string_compare.sql：小樣本抓到＝是；全量和參考不同＝是
sql/ch39_counterexamples/q3b_any_event.sql：小樣本抓到＝是；全量和參考不同＝是
sql/ch39_counterexamples/q3c_both_errors_cancel_out.sql：小樣本抓到＝否（預期抓不到：兩個錯在樣本上互相抵消）；全量和參考不同＝是
sql/ch39_counterexamples/q4_room_only_join_rank.sql：小樣本抓到＝是；全量和參考不同＝是
sql/ch39_counterexamples/q5_baseline_all_tenants.sql：小樣本抓到＝是；全量和參考不同＝是
sql/ch39_counterexamples/q6_fixed_offsets_no_dst.sql：小樣本抓到＝是；全量和參考不同＝是
sql/ch39_counterexamples/q7_julianday_cast_last_booking.sql：小樣本抓到＝是；全量和參考不同＝是
sql/ch39_counterexamples/q8_offices_all_elements_join_count.sql：小樣本抓到＝是；全量和參考不同＝是
sql/ch39_counterexamples/q9_rows_window_any_event.sql：小樣本抓到＝是；全量和參考不同＝是
```

q3c 是刻意留下的反面教材：兩個錯（字串比較漏掉第 13 天下午、把報到事件也算成回來）在這 10 列上剛好一加一減，小樣本答案和手算一樣是 2／5，全量才露出來。小樣本對了不代表 SQL 對；把錯誤拆開各自驗（q3a、q3b）才抓得到。

幾支反例在小樣本上的輸出（完整的在 `runs/ch39_sql_check/counterexample_*.txt`）：

q1（`BETWEEN '2026-11-01' AND '2026-11-30'` 加上數事件列數）：11-30 的兩個手機 session 整個消失。

```
┌────────┬──────┬────────────────────────┬──────────┬──────────────┐
│ device │ step │       event_name       │ sessions │ pct_of_step1 │
├────────┼──────┼────────────────────────┼──────────┼──────────────┤
│ web    │ 1    │ booking_page_viewed    │ 1        │ 100.0        │
│ web    │ 2    │ room_filter_used       │ 1        │ 100.0        │
│ web    │ 3    │ booking_form_submitted │ 0        │ 0.0          │
│ web    │ 4    │ booking_created        │ 0        │ 0.0          │
└────────┴──────┴────────────────────────┴──────────┴──────────────┘
```

q4（只用 room 對 rooms、`RANK()`、`BETWEEN` 漏掉 11-30）：T01 的預約數被乘以 2（T21 也有 Tokyo、Seoul），占比卻沒變，光看百分比看不出來；T01 第 2 名並列兩列；T21 少了 11-30 的 Seoul。

```
┌───────────┬──────┬────────┬──────────┬──────────┬───────────────┐
│ tenant_id │ rank │  room  │ capacity │ bookings │ pct_of_tenant │
├───────────┼──────┼────────┼──────────┼──────────┼───────────────┤
│ T01       │ 1    │ Tokyo  │ 12       │ 6        │ 42.9          │
│ T01       │ 2    │ Seoul  │ 6        │ 4        │ 28.6          │
│ T01       │ 2    │ Taipei │ 6        │ 4        │ 28.6          │
│ T21       │ 1    │ Tokyo  │ 12       │ 2        │ 100.0         │
└───────────┴──────┴────────┴──────────┴──────────┴───────────────┘
```

q6（偏移量寫死成 12 月的值）：倫敦 B000672 在 9 月是 BST，台北 16:30 是倫敦 09:30（上班時間），寫死 UTC+0 會變成 08:30。

```
┌──────────────────┬──────────┬───────────┬───────────────┐
│    office_tz     │ bookings │ off_hours │ off_hours_pct │
├──────────────────┼──────────┼───────────┼───────────────┤
│ America/New_York │ 1        │ 1         │ 100.0         │
│ Asia/Seoul       │ 2        │ 2         │ 100.0         │
│ Asia/Tokyo       │ 2        │ 1         │ 50.0          │
│ Europe/London    │ 4        │ 3         │ 75.0          │
└──────────────────┴──────────┴───────────┴───────────────┘
```

## 逐題：樣本、手算、全量

每一題的定義全文在 `runs/ch39_claude_sql/qN/prompt.md`；Claude 的回覆原文在同目錄的 `result.md`，取出的 SQL 在 `claude.sql`（`sql_practice.py extract` 從回覆的第一個 sql 區塊原樣取出）。

### q1 漏斗（2026 年 11 月，依裝置，以 session 計）

樣本 [q1.csv](../data/sql_samples/q1.csv)（props 只列相關欄位）：

| event_id | ts | name | session_id | device |
|---|---|---|---|---|
| 24557 | 2026-10-31 20:01:20 | booking_page_viewed | s006695 | web |
| 24561 | 2026-11-01 07:04:35 | booking_cancelled | s006696 | web |
| 24563 | 2026-11-01 09:01:42 | booking_page_viewed | s006698 | web |
| 24564 | 2026-11-01 09:01:53 | room_filter_used | s006698 | web |
| 36819 | 2026-11-30 08:10:37 | booking_page_viewed | s009869 | mobile |
| 36820 | 2026-11-30 08:10:55 | room_filter_used | s009869 | mobile |
| 36821 | 2026-11-30 08:10:55 | room_filter_used | s009869 | mobile |
| 36822 | 2026-11-30 08:13:23 | booking_form_submitted | s009869 | mobile |
| 36823 | 2026-11-30 08:13:24 | booking_created | s009869 | mobile |
| 36901 | 2026-11-30 09:39:30 | booking_page_viewed | s009887 | mobile |

手算：s006695 在 10-31 進頁，不算；s006696 沒有進頁，不算；11 月的 session 是 web 的 s006698、mobile 的 s009869 與 s009887。mobile 第 1 步 2 個，第 2～4 步只有 s009869（兩筆 room_filter_used 是 App 5.4.0 重複送出，同一個 session 算一次），各 1 個，50.0%。web 第 1、2 步各 1 個，第 3、4 步 0。

全量：

```
┌────────┬──────┬────────────────────────┬──────────┬──────────────┐
│ device │ step │       event_name       │ sessions │ pct_of_step1 │
├────────┼──────┼────────────────────────┼──────────┼──────────────┤
│ mobile │ 1    │ booking_page_viewed    │ 941      │ 100.0        │
│ mobile │ 2    │ room_filter_used       │ 761      │ 80.9         │
│ mobile │ 3    │ booking_form_submitted │ 466      │ 49.5         │
│ mobile │ 4    │ booking_created        │ 459      │ 48.8         │
│ web    │ 1    │ booking_page_viewed    │ 2246     │ 100.0        │
│ web    │ 2    │ room_filter_used       │ 1902     │ 84.7         │
│ web    │ 3    │ booking_form_submitted │ 1544     │ 68.7         │
│ web    │ 4    │ booking_created        │ 1529     │ 68.1         │
└────────┴──────┴────────────────────────┴──────────┴──────────────┘
```

### q2 幽靈預約率 × 提前天數（基準期，bookings）

樣本 [q2.csv](../data/sql_samples/q2.csv)：

| booking_id | created_ts | start_ts | 日期差 | status |
|---|---|---|---|---|
| B000045 | 2026-09-01 12:57:05 | 2026-09-01 16:00:00 | 0 | confirmed |
| B000386 | 2026-09-07 11:18:00 | 2026-09-07 16:00:00 | 0 | cancelled |
| B001365 | 2026-09-22 09:52:09 | 2026-09-22 14:30:00 | 0 | released |
| B000256 | 2026-09-03 16:03:25 | 2026-09-04 11:30:00 | 1（時間差不到 24 小時） | released |
| B000314 | 2026-09-04 13:03:44 | 2026-09-07 16:00:00 | 3 | cancelled |
| B000049 | 2026-09-01 13:14:51 | 2026-09-07 18:30:00 | 6 | confirmed |
| B003811 | 2026-10-27 09:40:17 | 2026-11-03 08:30:00 | 7（時間差不到 7×24 小時） | confirmed |
| B004960 | 2026-11-11 13:41:02 | 2026-11-23 13:30:00 | 12 | released |
| B000739 | 2026-09-11 16:38:34 | 2026-09-24 10:30:00 | 13 | cancelled |
| B000740 | 2026-09-11 16:45:50 | 2026-09-24 10:30:00 | 13 | confirmed |

手算：當天組沒取消的 2 筆（B000045、B001365），釋放 1 筆，50.0%；1–6 天組沒取消的 2 筆（B000256、B000049），釋放 1 筆，50.0%；7 天以上組沒取消的 3 筆（B003811、B004960、B000740），釋放 1 筆，33.3%。

全量（提前越久，幽靈預約率越高；和 `sql/ghost_by_lead_time.sql` 同一個定義，只是分組較粗）：

```
┌─────────────┬───────────────┬──────────┬───────────┐
│ lead_bucket │ not_cancelled │ released │ ghost_pct │
├─────────────┼───────────────┼──────────┼───────────┤
│ 0 當天      │ 1772          │ 128      │ 7.2       │
│ 1-6 天      │ 3145          │ 600      │ 19.1      │
│ 7+ 天       │ 667           │ 215      │ 32.2      │
└─────────────┴───────────────┴──────────┴───────────┘
```

### q3 10 月註冊者的第 2 週留存（第 7～13 天）

樣本 [q3.csv](../data/sql_samples/q3.csv)（第幾天＝事件日期 − 註冊日）：

| event_id | user_id | 註冊日 | ts | name | 第幾天 |
|---|---|---|---|---|---|
| 13537 | U00089 | 2026-09-30 | 2026-10-05 17:23:54 | booking_page_viewed | 不在同期群 |
| 12055 | U00849 | 2026-10-01 | 2026-10-01 13:11:31 | booking_page_viewed | 0 |
| 15038 | U00849 | 2026-10-01 | 2026-10-08 13:41:51 | checkin_recorded | 7（不是進頁） |
| 16643 | U00856 | 2026-10-12 | 2026-10-13 11:29:13 | booking_page_viewed | 1 |
| 19252 | U00856 | 2026-10-12 | 2026-10-19 17:05:08 | booking_page_viewed | 7 |
| 19192 | U00836 | 2026-10-15 | 2026-10-19 16:06:39 | booking_page_viewed | 4 |
| 24177 | U00836 | 2026-10-15 | 2026-10-30 11:56:37 | booking_page_viewed | 15 |
| 26862 | U01044 | 2026-10-23 | 2026-11-05 17:20:58 | booking_page_viewed | 13（下午） |
| 25217 | U00409 | 2026-10-31 | 2026-11-02 17:22:45 | booking_page_viewed | 2 |
| 26071 | U00232 | 2026-11-01 | 2026-11-04 10:47:17 | booking_page_viewed | 不在同期群 |

手算：同期群 5 人（U00849、U00856、U00836、U01044、U00409）；第 7～13 天有進頁的是 U00856（第 7 天）與 U01044（第 13 天），2／5＝40.0%。

全量：

```
┌──────────────┬────────────────┬───────────────┐
│ cohort_users │ retained_users │ retention_pct │
├──────────────┼────────────────┼───────────────┤
│ 119          │ 39             │ 32.8          │
└──────────────┴────────────────┴───────────────┘
```

### q4 每家租戶 11 月最常被訂的兩間會議室（window function）

逐列推演放在下一節。全量共 72 列（36 家 × 2），完整輸出在 [q4_reference.txt](../runs/ch39_sql_check/q4_reference.txt)；這裡貼前 4 列：

```
┌───────────┬──────┬──────────┬──────────┬──────────┬───────────────┐
│ tenant_id │ rank │   room   │ capacity │ bookings │ pct_of_tenant │
├───────────┼──────┼──────────┼──────────┼──────────┼───────────────┤
│ T01       │ 1    │ Tokyo    │ 12       │ 21       │ 42.0          │
│ T01       │ 2    │ Taipei   │ 6        │ 16       │ 32.0          │
│ T02       │ 1    │ 5C       │ 8        │ 37       │ 20.8          │
│ T02       │ 2    │ 3A       │ 4        │ 29       │ 16.3          │
└───────────┴──────┴──────────┴──────────┴──────────┴───────────────┘
```

### q5 試點對照：預約轉換率的差中差

樣本 [q5.csv](../data/sql_samples/q5.csv)：T01（treatment）基準期 1 個 session 有進頁且訂成、試點期 2 個 session（一個用一句話訂成、一個只進頁）；T02（control）基準期 1 個只進頁、試點期 1 個訂成；T06 沒參加試點，基準期 1 個訂成。

手算：control 基準 0／1＝0.0%，試點 1／1＝100.0%，變化 +100.0；treatment 基準 1／1＝100.0%，試點 1／2＝50.0%，變化 −50.0；差中差 −50.0 − 100.0＝−150.0。T06 不在任何一組。樣本的數字沒有意義，只是用來驗算。

全量（和 `sql/pilot_did.sql` 的 MET-12 列一致；試點是模擬資料，不能當功能成效）：

```
┌───────────┬──────────────┬───────────────┬─────────┬────────────────┬─────────────────┬───────────┬───────────┐
│    arm    │ pre_sessions │ pre_converted │ pre_pct │ pilot_sessions │ pilot_converted │ pilot_pct │ change_pp │
├───────────┼──────────────┼───────────────┼─────────┼────────────────┼─────────────────┼───────────┼───────────┤
│ control   │ 3862         │ 2522          │ 65.3    │ 1554           │ 993             │ 63.9      │ -1.4      │
│ treatment │ 3118         │ 1962          │ 62.9    │ 1251           │ 868             │ 69.4      │ 6.5       │
│ did       │              │               │         │                │                 │           │ 7.9       │
└───────────┴──────────────┴───────────────┴─────────┴────────────────┴─────────────────┴───────────┴───────────┘
```

### q6 海外同事的會議落在當地非上班時間的比例（追加）

樣本 [q6.csv](../data/sql_samples/q6.csv)，以預約人的 office_tz 換算開始時間：

| booking_id | office_tz | start_ts（台北） | 當地 | 非上班時間 |
|---|---|---|---|---|
| B000066 | Asia/Taipei | 2026-09-01 19:00 | 不是海外使用者 | — |
| B000587 | America/New_York | 2026-09-10 12:00 | 00:00（EDT，UTC−4） | 是 |
| B000672 | Europe/London | 2026-09-11 16:30 | 09:30（BST，UTC+1） | 否 |
| B002413 | Europe/London | 2026-10-12 15:00 | 08:00（BST） | 是 |
| B004401 | Europe/London | 2026-11-06 16:30 | 08:30（GMT，UTC+0） | 是 |
| B005703 | Europe/London | 2026-11-23 17:00 | 09:00（GMT） | 否 |
| B000892 | Asia/Tokyo | 2026-09-21 09:00 | 10:00 | 否 |
| B001464 | Asia/Tokyo | 2026-09-23 17:00 | 18:00 | 是（18:00 不算上班時間） |
| B001407 | Asia/Seoul | 2026-09-22 17:30 | 18:30 | 是 |
| B003476 | Asia/Seoul | 2026-10-21 17:00 | 18:00 | 是 |

手算：紐約 1／1＝100.0%，首爾 2／2＝100.0%，東京 1／2＝50.0%，倫敦 2／4＝50.0%。

參考 SQL 把切換時刻寫死（SQLite 沒有時區資料庫），所以另外用 Python 的 zoneinfo 獨立算一次（[tzcheck.txt](../runs/ch39_sql_check/tzcheck.txt)）：

```
zoneinfo： [('America/New_York', 9.0, 9.0, 100.0), ('Asia/Seoul', 20.0, 3.0, 15.0), ('Asia/Tokyo', 43.0, 4.0, 9.3), ('Europe/London', 18.0, 12.0, 66.7)]
參考 SQL： [('America/New_York', 9.0, 9.0, 100.0), ('Asia/Seoul', 20.0, 3.0, 15.0), ('Asia/Tokyo', 43.0, 4.0, 9.3), ('Europe/London', 18.0, 12.0, 66.7)]
一致
```

Claude 的寫法比參考 SQL 更一般：它依年份算出「3 月最後一個週日」「10 月最後一個週日」等切換日，換一年也能用；參考 SQL 只對 2026 年有效。

### q7 進頁到預約成立的秒數中位數（追加）

樣本 [q7.csv](../data/sql_samples/q7.csv)：四個訂成的 session，s000033（web）181 秒、s000035（web）156 秒、s000049（mobile）253 秒、s000139（mobile）第一筆 230 秒（同一個 session 7 分多鐘後又訂了第二筆，不算）；s000002 只進頁，不在母體。

手算：全部 156、181、230、253，偶數筆取中間兩筆平均（181 + 230）÷ 2＝205.5；mobile（230 + 253）÷ 2＝241.5；web（156 + 181）÷ 2＝168.5。

julianday 那條路有多常出事：全量 6,019 個 session 裡，CAST 之後比精確秒數少 1 秒的有這麼多（[q7_julianday_drift.txt](../runs/ch39_sql_check/q7_julianday_drift.txt)）：

```
device  sessions  cast_one_second_short  cast_longer
------  --------  ---------------------  -----------
mobile  1480      766                    0          
web     4539      2174                   0          
```

這一題的 window function 是 `ROW_NUMBER() OVER (PARTITION BY device ORDER BY secs)` 加 `COUNT(*) OVER (PARTITION BY device)`：n＝4 時取第 (4+1)/2＝2 與 (4+2)/2＝3 筆（整數除法），n 是奇數時兩個位置相同。

全量（all 那一列等於 MET-13 的基準值）：

```
┌────────┬──────────┬────────────────┐
│ device │ sessions │ median_seconds │
├────────┼──────────┼────────────────┤
│ all    │ 6019     │ 163.0          │
│ mobile │ 1480     │ 212.0          │
│ web    │ 4539     │ 150.0          │
└────────┴──────────┴────────────────┘
```

### q8 訂錯重訂率：房名和海外據點同名 vs 其他（追加）

樣本 [q8.csv](../data/sql_samples/q8.csv)：T01（offices 是 Taipei、Tokyo、Seoul）的 Tokyo、Seoul 房算同名，Taipei 房不算（第一個元素是台灣辦公室）；T15（offices 只有 Taipei）的 3A、3B、3C 都不算。

手算：同名 5 筆（B000045、B000314、B000388、B001633、B001634），重訂 1 筆（B001633 取消後 92 秒訂了 B001634），20.00%；其他 5 筆（B000049、B000386、B000491、B000492、B000493），重訂 2 筆（B000386 取消後 141 秒訂了 B000388；B000491 取消後 63 秒、187 秒各訂一筆，只算一次），40.00%。B000314 取消後沒有重訂。

全量（合計 319／6293，等於 MET-11 的基準值）：

```
┌─────────┬──────────┬──────────┬────────────┐
│ segment │ bookings │ rebooked │ rebook_pct │
├─────────┼──────────┼──────────┼────────────┤
│ 同名    │ 644      │ 75       │ 11.65      │
│ 其他    │ 5649     │ 244      │ 4.32       │
└─────────┴──────────┴──────────┴────────────┘
```

### q9 11 月第一週每天的過去 7 天活躍使用者數（追加）

樣本 [q9.csv](../data/sql_samples/q9.csv)，T28 的 8 個人：U01662、U01666 在 10-26 進頁，U01670 在 10-27，U01665 在 10-28、10-30、11-05，U01657 在 10-29 只有報到（不算），U01654 在 11-02，U01661 在 11-04，U01667 在 11-06。

手算（視窗＝[d − 6, d]）：

| d | 視窗 | 活躍的人 | l7_users |
|---|---|---|---|
| 11-01 | 10-26～11-01 | U01662、U01666、U01670、U01665 | 4 |
| 11-02 | 10-27～11-02 | U01670、U01665、U01654 | 3 |
| 11-03 | 10-28～11-03 | U01665、U01654 | 2 |
| 11-04 | 10-29～11-04 | U01665、U01654、U01661 | 3 |
| 11-05 | 10-30～11-05 | U01665、U01654、U01661 | 3 |
| 11-06 | 10-31～11-06 | U01665、U01654、U01661、U01667 | 4 |
| 11-07 | 11-01～11-07 | U01665、U01654、U01661、U01667 | 4 |

參考 SQL 與 Claude 都沒有用 window function，而是先列日曆再用日期區間 JOIN：SQLite 的 `COUNT(DISTINCT …)` 不能當 window function 用，`ROWS 6 PRECEDING` 數的是列不是日曆日（反例 q9 示範了後果）。全量：

```
┌────────────┬──────────┐
│    day     │ l7_users │
├────────────┼──────────┤
│ 2026-11-01 │ 406      │
│ 2026-11-02 │ 412      │
│ 2026-11-03 │ 426      │
│ 2026-11-04 │ 429      │
│ 2026-11-05 │ 434      │
│ 2026-11-06 │ 437      │
│ 2026-11-07 │ 440      │
└────────────┴──────────┘
```

### q10 試點期幽靈預約率，依組別與建立方式（追加）

樣本 [q10.csv](../data/sql_samples/q10.csv)：五筆試點期的預約，每筆一個 booking_created 加一個結局事件。control：PB000077 被釋放、PB000174 取消；treatment：PB000003（一句話）被釋放、PB000179（一句話）有報到、PB000013（表單）有報到。

手算：control／form 1 筆沒取消、1 筆釋放，100.0%；treatment／form 1、0，0.0%；treatment／nl 2、1，50.0%。

全量（treatment 兩列合計 183／797、control 166／928，等於 KEY_NUMBERS 的 MET-10 試點值；模擬資料）：

```
┌───────────┬─────────────┬───────────────┬──────────┬───────────┐
│    arm    │ created_via │ not_cancelled │ released │ ghost_pct │
├───────────┼─────────────┼───────────────┼──────────┼───────────┤
│ control   │ form        │ 928           │ 166      │ 17.9      │
│ treatment │ form        │ 507           │ 103      │ 20.3      │
│ treatment │ nl          │ 290           │ 80       │ 27.6      │
└───────────┴─────────────┴───────────────┴──────────┴───────────┘
```

## q4 逐列推演（ROW_NUMBER 與 SUM OVER）

參考 SQL [ch39_q4_top_rooms_window.sql](../sql/ch39_q4_top_rooms_window.sql) 分三步：先篩 11 月、依（租戶, 房間）計數；再對每一列算 `ROW_NUMBER() OVER (PARTITION BY tenant_id ORDER BY bookings DESC, room)` 與 `SUM(bookings) OVER (PARTITION BY tenant_id)`；最後留 rank ≤ 2，用（tenant_id, room）去對 rooms 拿容量。[sql/ch39_q4_trace.sql](../sql/ch39_q4_trace.sql) 把中間結果全部印出來（只跑小樣本，[q4_trace.txt](../runs/ch39_sql_check/q4_trace.txt)）：

```
┌────────┬─────────┬────────┬────────┬─────────────────────┬───────────┬──────┬────┐
│ stage  │   k1    │   k2   │   k3   │         k4          │    k5     │  k6  │ k7 │
├────────┼─────────┼────────┼────────┼─────────────────────┼───────────┼──────┼────┤
│ row    │ B004188 │ T01    │ Tokyo  │ 2026-10-30 16:02:31 │ confirmed │ 0    │    │
│ row    │ B004286 │ T01    │ Taipei │ 2026-11-02 14:07:40 │ confirmed │ 1    │    │
│ row    │ B004289 │ T01    │ Tokyo  │ 2026-11-02 14:21:02 │ cancelled │ 1    │    │
│ row    │ B004291 │ T01    │ Tokyo  │ 2026-11-02 14:22:54 │ confirmed │ 1    │    │
│ row    │ B004294 │ T01    │ Seoul  │ 2026-11-02 14:26:35 │ confirmed │ 1    │    │
│ row    │ B004305 │ T01    │ Tokyo  │ 2026-11-02 15:20:20 │ confirmed │ 1    │    │
│ row    │ B004324 │ T01    │ Seoul  │ 2026-11-02 17:44:43 │ cancelled │ 1    │    │
│ row    │ B004325 │ T01    │ Taipei │ 2026-11-02 17:47:59 │ confirmed │ 1    │    │
│ row    │ B004580 │ T21    │ Tokyo  │ 2026-11-05 15:16:11 │ confirmed │ 1    │    │
│ row    │ B006215 │ T21    │ Seoul  │ 2026-11-30 10:11:19 │ released  │ 1    │    │
│ ranked │ T01     │ Tokyo  │ 3      │ 1                   │ 7         │ 42.9 │    │
│ ranked │ T01     │ Seoul  │ 2      │ 2                   │ 7         │ 28.6 │    │
│ ranked │ T01     │ Taipei │ 2      │ 3                   │ 7         │ 28.6 │    │
│ ranked │ T21     │ Seoul  │ 1      │ 1                   │ 2         │ 50.0 │    │
│ ranked │ T21     │ Tokyo  │ 1      │ 2                   │ 2         │ 50.0 │    │
└────────┴─────────┴────────┴────────┴─────────────────────┴───────────┴──────┴────┘
```

逐列讀：

1. **stage = row（k6 是「落在 11 月」）**：B004188 在 10-30 建立，k6＝0，丟掉；B006215 在 11-30 10:11 建立，落在 `[11-01 00:00, 12-01 00:00)` 裡，留下。取消的 B004289、B004324 照題目要算，留下。剩 9 列。
2. **計數**：T01 的 Tokyo 3（B004289、B004291、B004305）、Seoul 2、Taipei 2，合計 7；T21 的 Seoul 1、Tokyo 1，合計 2。
3. **ROW_NUMBER（k4）**：視窗依 tenant_id 切開，各自從 1 開始編。T01 依 bookings 由大到小：Tokyo 3 排第 1；Seoul 和 Taipei 都是 2，第二個排序鍵 room 字串比大小，'Seoul' < 'Taipei'，Seoul 第 2、Taipei 第 3。T21 兩間都是 1，'Seoul' < 'Tokyo'，Seoul 第 1、Tokyo 第 2。換成 `RANK()` 的話 Seoul、Taipei 會並列第 2，T01 就有 3 列（反例 q4 就是這樣）。
4. **SUM OVER（k5）**：同一個 partition 的每一列都拿到整個 partition 的合計：T01 每列都是 7，T21 每列都是 2。它沒有 ORDER BY，所以是整個分區的總和，不是累計。占比（k6 欄）＝ bookings ÷ k5：3／7＝42.9、2／7＝28.6、1／2＝50.0。分母是租戶全部，不是前兩名的合計（後者會得到 3／5＝60.0）。
5. **取前 2 名、補容量**：留 rank ≤ 2 的 4 列，用（tenant_id, room）對 rooms：T01 Tokyo 12 人、T01 Seoul 4 人、T21 Seoul 6 人、T21 Tokyo 6 人。只用 room 對的話，T01 的 Tokyo 會同時對到 T01 與 T21 兩列，計數變兩倍。

結果和手算一致：

```
┌───────────┬──────┬───────┬──────────┬──────────┬───────────────┐
│ tenant_id │ rank │ room  │ capacity │ bookings │ pct_of_tenant │
├───────────┼──────┼───────┼──────────┼──────────┼───────────────┤
│ T01       │ 1    │ Tokyo │ 12       │ 3        │ 42.9          │
│ T01       │ 2    │ Seoul │ 4        │ 2        │ 28.6          │
│ T21       │ 1    │ Seoul │ 6        │ 1        │ 50.0          │
│ T21       │ 2    │ Tokyo │ 6        │ 1        │ 50.0          │
└───────────┴──────┴───────┴──────────┴──────────┴───────────────┘
```

## 審查紀錄

人（扮演 PM 的作者）做了什麼、改了什麼：

1. **定義、樣本、手算、參考 SQL 都先於 Claude**：十題的定義、抽樣清單、手算答案與參考 SQL 都在呼叫 Claude 之前寫好；Claude 的 SQL 凍結後沒有修改（`claude.sql` 是從 `result.md` 原樣取出）。
2. **定稿的 SQL 是 `sql/ch39_qN_*.sql`**，不是 Claude 的版本。理由：參考 SQL 的註解寫了這一題的陷阱與核對來源，章節要引用的是註解；兩者的結果在小樣本與全量上都一樣。
3. **從 Claude 那裡學到並改掉的一處（q8）**：參考 SQL 原本寫 `(b.status = 'cancelled' AND EXISTS (…)) AS rebooked`（保留在 [sql/ch39_q8_before_review.sql](../sql/ch39_q8_before_review.sql)）；Claude 寫成 `CASE WHEN b.status = 'cancelled' AND … EXISTS (…) THEN 1 ELSE 0 END`。兩者結果相同（[q8_before_review.txt](../runs/ch39_sql_check/q8_before_review.txt)），但作者在自己機器上用 `time sqlite3 data/events.db < sql/…` 各量了一次，審查前的版本明顯較慢，所以定稿改成 CASE WHEN。這是單次量測，沒有凍結、也沒有用 `EXPLAIN` 查原因；時間會隨機器不同，讀者可以自己量。
4. **Claude 寫了、參考 SQL 沒寫的防禦**（審查後判斷不必加，記錄在這裡）：q3 對 signup_date 再套一次 `date()`；q5、q8 的分母用 `NULLIF` 防除以 0；q10 只留 `created_via IN ('form', 'nl')`、並要求建立時間落在 pilot_start～pilot_end。這些在目前的資料上不改變結果；資料品質有疑慮時值得保留。
5. **Claude 在假設裡主動講出的風險**，審查時逐條核對過：q1「第 2～4 步沒有限制日期，跨午夜到 12/1 的也算」（基準期資料到 11-30，不影響）；q6「出現四種以外的時區會輸出 NULL」（`users.office_tz` 實際只有五種，含 Asia/Taipei）；q7「耗時若為負會照算」（全量沒有負值，中位數等於 MET-13）。
6. **沒有做到的**：規格要求至少一則 Claude 寫錯的真實凍結例子，十題都沒有出現（見上面「這一輪沒有抓到 Claude 寫錯」）。作者反例一律標示意。
7. **q3 的樣本限制**：q3c 反例顯示這 10 列擋不住「兩個錯互相抵消」。沒有偷偷換樣本列；保留原樣本，另外把錯誤拆成 q3a、q3b 各自驗。

模型呼叫：10 次（q1–q10 各一次），全部凍結在 `runs/ch39_claude_sql/qN/`（`prompt.md`、`command.sh`、`output.json`、`result.md`、`claude.sql`、`MANIFEST.json`）。

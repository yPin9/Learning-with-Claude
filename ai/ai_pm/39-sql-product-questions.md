# Ch 39 — 選修 B：用 SQL 回答產品問題

> **目標**：對 `events.db` 問產品問題（漏斗、幽靈預約、同期群留存、分租戶排名、試點對照），每一題先寫定義、抽 10 列小樣本、**在跑任何 SQL 之前手算**，再拿手算核對 Claude 寫的 SQL，並用全量資料和參考 SQL 互相核對；逐列推演一支 window function。這一輪 Claude 十題全對，所以本章的主軸是兩個問題：**全對，你怎麼知道？**（因為你先手算了）以及**10 列抓不到哪些錯？**（兩個錯互相抵消、樣本裡根本不可能出現的列）。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15、sqlite3 3.51.0（`/usr/bin/sqlite3`，`scripts/sql_practice.py` 寫死這個路徑；本章用到的 window function 要 SQLite 3.25 以上、`unixepoch()` 要 3.38 以上，較舊的 sqlite3 會直接報錯）。本章**沒有新的模型呼叫**：Claude 寫的十支 SQL 凍結在 `runs/ch39_claude_sql/q1`～`q10`（2026-12-03，`claude-opus-5-5`，Claude Code 2.1.333，配方 P，`--tools "Read"`，每題一次）；對照、反例與時區核對的輸出凍結在 `runs/ch39_sql_check/`（確定性，沒有模型呼叫）。`data/events.db` 全部是**合成**資料（`scripts/gen_events.py`，固定 seed），2027-01 的試點期是**模擬的未來情境**。樣本、手算、參考 SQL 與反例都是作者（寫這門課的 Claude，扮演 PM）寫的，不是真人 PM。參考產物：[sql-practice.md](./lab/artifacts/sql-practice.md)。指令在 `ai/ai_pm/lab/` 底下執行；會產生新檔的放在 `W=/tmp/aipm/ch39`。

## 為什麼需要這個？

[Ch 27](./27-pilot-plan.md) 的試點計畫和 [Ch 33](./33-launch-gates-monitoring.md) 的觀測計畫，每一個門檻都落在一支 SQL 上。試點跑起來之後，問題會一直冒出來，而且不在指標字典裡：

- 產品負責人：「10 月進來的新人，第 2 週還有多少人回來訂房？」
- 客戶成功：「北辰設計最常訂哪兩間？其他客戶呢？」（[Ch 12](./12-insights-problem-statement.md) 回答 FB-18 時也卡在「要分租戶看」）
- 資料負責人：「一句話訂的預約，幽靈率是不是比較高？」

PM 不是每天寫 SQL。最快的路是把問題丟給 Claude：12 秒後就拿到一支語法乾淨、附了五點假設的查詢，跑出 32.8%，貼進週報。接著會有人問兩件事：**「分母是誰？第 7 天下午進頁的算不算？」**、**「你怎麼知道這支 SQL 是對的？」**第一個問題要靠事先寫好的定義回答，第二個要靠證據：一組你自己手算過的小樣本，加上一次全量對照。

這一章交出的是每一題的四樣東西：定義（分子、分母、期間、單位）、刻意挑過的 10 列樣本、寫在 SQL 之前的手算答案、對照紀錄。參考產物 [sql-practice.md](./lab/artifacts/sql-practice.md) 做了十題。

## 先建立直覺：年底對帳，先手算一小段帳

年底結帳時，會計手上有一張整年的試算表，幾百條公式自動加總。有經驗的會計不會直接相信年度合計。她先挑一小段帳，例如 12 月最後一週，而且刻意挑有退貨、有跨月發票、有外幣的那幾張單據，用計算機手算一次、寫在紙上；再看試算表對同一段帳算出什麼。一樣，才往下核整年；不一樣，先找出是哪一條公式錯。

```
  年底對帳                                   用 SQL 回答產品問題
  ────────                                   ──────────────────
  先定科目：跨月發票算哪個月                 先寫定義：分子、分母、期間、單位（prompt.md）
  挑一小段帳：退貨、跨月、外幣都放進去       抽 10 列：最後一天、重複事件、取消、同名的房
  紙上手算，寫下答案                         手算寫進 expected.json，在跑 SQL 之前
  試算表的公式（別人做的）                   Claude 寫的 SQL
  同一段帳：手算 vs 試算表                   小樣本：手算 vs Claude 的 SQL
  整年合計 vs 銀行對帳單                     全量：Claude 的 SQL vs 參考 SQL、MET 基準值
  合計平了，「抵銷錯誤」還藏著               q3c：兩個錯在 10 列上剛好互相抵消
```

最後一列是這個類比最準的地方：會計都知道，試算表平衡也抓不到兩筆方向相反、金額相同的錯，第五節會看到 SQL 版本的抵銷錯誤。這個類比在三個地方失準：

1. **帳有原始單據當真相，我們的真相是自己寫的定義。** 定義寫錯（例如把報到也算成「回來」），手算和 SQL 會一起錯，對帳對不出來。所以第一節先處理定義。
2. **會計核的是真實帳本裡連續的一段，我們的 10 列是從各處挑來的主鍵拼起來的。** 一週的帳裡，該有的單據都在；拼起來的樣本只有你挑進去的列，「10 列全對」只能說「我們想得到的陷阱都擋住了」，不能推論錯誤率低。拼法本身還會留下結構性的洞：有些人根本不可能出現在樣本裡（第五節的 q3d）。
3. **帳對完就結案，SQL 下週還要跑在新資料上。** 12 月會有新的時區、新的 App 版本、新的租戶；今天的 10 列擋不住明天的資料。

## 橋接：小資料集加預期結果，引擎課已經做過

> 這一節的機制在 [database_internals 練習 D](../../databases/database_internals/practice-d-sql-engine.md) 的「任務規格」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：**SQL 不是你寫的、問題是產品問題、預期結果要在看到輸出之前自己算出來**。

練習 D 用五個員工、三個部門的測試資料，加上題目事先給好的期望輸出，驗自己實作的 SQL 引擎：驗的是「引擎有沒有照 SQL 語意執行」。本章反過來：引擎（SQLite）是可信的，不可信的是查詢本身有沒有照**產品定義**寫。概念的部分，事件層級和使用者層級的分母、漏斗、同期群，是 [Ch 38](./38-product-data-basics.md) 的主題；指標定義來自 [Ch 18](./18-metrics-dictionary.md)；手機 App 重複送出事件的埋點錯誤是 [Ch 19](./19-event-spec.md) 找到的。本章接著問：定義有了，誰來寫 SQL、怎麼確認它照定義算。

## 一、先寫定義：一題 SQL 的規格就是送給 Claude 的那段話

十題的主題（q6～q10 是前五題 Claude 全對之後才追加的，目的是找更難的題目；結果見第四節）：

| 題 | 產品問題 | 用到的觀念 |
|---|---|---|
| q1 | 11 月手機和桌機的預約漏斗 | 以 session 計、去重、月份邊界 |
| q2 | 幽靈預約率依提前天數（MET-10 的分組版） | 日期差 vs 時間差、取消的不進分母 |
| q3 | 10 月註冊者第 2 週回來的比例 | 同期群、分母包含沒有事件的人 |
| q4 | 每家租戶 11 月最常被訂的兩間房 | window function、同數並列、同名房間 |
| q5 | 試點對照：預約轉換率的差中差 | 兩段期間、沒參加試點的租戶 |
| q6～q10 | 當地非上班時間、中位數、重訂率 × 房名、滾動 7 天、試點幽靈率 × 建立方式 | 夏令時間、偶數筆中位數、EXISTS、日曆視窗 |

本章拿 q3 走完整條路，q1、q4 示範另外兩件事；其他七題的樣本、手算與全量在參考產物裡。q3 的定義就是送給 Claude 的 `prompt.md`（節錄）：

```bash
sed -n '/^問題/,/^（一列）/p' runs/ch39_claude_sql/q3/prompt.md
```

```
問題：10 月註冊的新使用者，第 2 週還有多少人回來用預約頁？

定義：
- 同期群：users.signup_date 在 2026-10-01 到 2026-10-31（含頭尾）的使用者，不管他有沒有任何事件都算在分母。
- 第 2 週回來：註冊後第 7 到第 13 天（以日期算，註冊當天是第 0 天，第 7、第 13 天整天都算）至少有一筆 booking_page_viewed 事件（events 表）。
- retention_pct＝retained_users ÷ cohort_users × 100，四捨五入到小數一位。

輸出欄位（照這個順序與名稱）：cohort_users, retained_users, retention_pct
（一列）
```

產品負責人原本的那句話是「第 2 週還有多少人回來」。從這句話到上面的定義，PM 做了四個決定：「新使用者」是用註冊日不是第一次進頁、「第 2 週」是第 7～13 天、「回來」是進預約頁不是任何事件、沒有任何事件的人也算在分母。每一個決定換一種寫法，數字就不同；[Mixpanel 的留存文件](https://docs.mixpanel.com/docs/reports/retention)光是「怎樣算回來」就列了 On、On or After、On or Before、Streak 四種條件。**定義是 PM 的工作，不是 SQL 的工作**，所以它要寫在叫 Claude 之前。

## 二、抽 10 列、先手算：在跑任何 SQL 之前

樣本用寫死的主鍵清單抽（`sql_practice.py` 的 `QUESTIONS`），同一個 `events.db` 每次抽出一樣的 10 列：`uv run python scripts/sql_practice.py samples` 會覆寫 `data/sql_samples/qN.csv`，但內容相同（跑完 `git diff --stat data/sql_samples` 應該沒有輸出）。

`q3.csv` 是 `events` 表的 10 列，沒有註冊日。`build-db` 用這 10 列建一個和 `events.db` 同結構的小資料庫，`users` 只放這 10 列參照到的人。把樣本攤開，只做 JOIN、不做任何判斷：

```bash
W=/tmp/aipm/ch39; mkdir -p $W
uv run python scripts/sql_practice.py build-db q3 $W/q3.db
sqlite3 -header -column $W/q3.db "SELECT e.user_id, u.signup_date, e.ts, e.name FROM events AS e JOIN users AS u USING (user_id) ORDER BY u.signup_date, e.ts;"
```

```
$W/q3.db
user_id  signup_date  ts                   name               
-------  -----------  -------------------  -------------------
U00089   2026-09-30   2026-10-05 17:23:54  booking_page_viewed
U00849   2026-10-01   2026-10-01 13:11:31  booking_page_viewed
U00849   2026-10-01   2026-10-08 13:41:51  checkin_recorded   
U00856   2026-10-12   2026-10-13 11:29:13  booking_page_viewed
U00856   2026-10-12   2026-10-19 17:05:08  booking_page_viewed
U00836   2026-10-15   2026-10-19 16:06:39  booking_page_viewed
U00836   2026-10-15   2026-10-30 11:56:37  booking_page_viewed
U01044   2026-10-23   2026-11-05 17:20:58  booking_page_viewed
U00409   2026-10-31   2026-11-02 17:22:45  booking_page_viewed
U00232   2026-11-01   2026-11-04 10:47:17  booking_page_viewed
```

先停在這裡，自己算一次再往下讀。作者的手算（第幾天＝事件日期 − 註冊日）：

| 人 | 為什麼放進樣本 | 判定 |
|---|---|---|
| U00089、U00232 | 9-30、11-01 註冊，月份邊界外 | 不算 |
| U00849 | 第 7 天只有報到（`checkin_recorded`），不是進頁 | 在分母，沒回來 |
| U00856 | 第 7 天（10-19）進頁，剛好落在下界 | 回來 |
| U00836 | 第 4 天和第 15 天進頁，兩次都在視窗外 | 在分母，沒回來 |
| U01044 | 第 13 天（11-05）**下午** 17:20 進頁，剛好落在上界 | 回來 |
| U00409 | 10-31 註冊，月底最後一天也在同期群 | 在分母，沒回來 |

同期群 5 人，回來 2 人，2／5＝40.0%。和作者寫進 `expected.json` 的答案對一下：

```bash
uv run python -c "import json; print(json.load(open('data/sql_samples/expected.json'))['q3'])"
```

```
{'columns': ['cohort_users', 'retained_users', 'retention_pct'], 'rows': [[5, 2, 40.0]]}
```

每一列都是一個陷阱：U00849 擋「任何事件都算回來」，U01044 擋「拿帶時刻的 `ts` 和日期字串比大小」，U00089、U00232 擋月份邊界。這些列是作者跑探索查詢挑出來的；`expected.json` 的註記說手算寫在參考 SQL 與 Claude 的 SQL 第一次執行之前。這是作者的紀錄，**檔案本身證明不了先後**（修改時間只記最後一次寫入）。真實工作裡，手算答案要在叫 Claude 之前 commit，或像 [Ch 33](./33-launch-gates-monitoring.md) 的門檻檔一樣先記下雜湊，事後才說得清楚「答案不是看了輸出才寫的」。

## 三、請 Claude 寫 SQL：只給表結構，不給資料庫

十次呼叫都是配方 P（[Ch 0](./00-environment-setup.md)），工作目錄裡只有兩個檔案：`prompt.md` 和 `schema.md`（`sql_practice.py schema-slice` 從 `data/README.md` 切出「兩段期間」與「表與欄位」兩節）。

```bash
tail -n 2 runs/ch39_claude_sql/q3/command.sh
```

```
cp ai/ai_pm/lab/runs/ch39_claude_sql/schema.md schema.md
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 4 --output-format json --tools Read < /dev/null > output.json
```

`--tools Read` 代表 Claude 只能讀這兩個檔，**看不到資料、也不能執行 SQL**。這是刻意的：它不能看著輸出把 SQL 調到「看起來合理」，也不會碰到資料（[Ch 10](./10-data-classification.md) 的分級在真實資料上一樣適用）。結果寫在回覆裡，不需要 `acceptEdits`。

Claude 為 q3 寫的查詢，前兩段（全文在 `runs/ch39_claude_sql/q3/claude.sql`，由 `sql_practice.py extract` 從回覆的第一個 sql 區塊原樣取出）：

```sql
WITH cohort AS (
    SELECT user_id, date(signup_date) AS signup_day
    FROM users
    WHERE date(signup_date) BETWEEN '2026-10-01' AND '2026-10-31'
),
retained AS (
    SELECT c.user_id
    FROM cohort AS c
    WHERE EXISTS (
        SELECT 1
        FROM events AS e
        WHERE e.user_id = c.user_id
          AND e.name = 'booking_page_viewed'
          AND julianday(date(e.ts)) - julianday(c.signup_day) BETWEEN 7 AND 13
    )
)
-- （略：最後的 SELECT 算兩個 COUNT(*) 與 ROUND(100.0 * … / NULLIF(…, 0), 1)）
```

分母直接從 `users` 篩、先 `date(ts)` 再相減、用 `EXISTS` 讓一個人只算一次：定義裡的每一句都有對應的寫法。回覆裡的五點假設，節錄兩點（全文在 [result.md](./lab/runs/ch39_claude_sql/q3/result.md)）：

> - **天數用日期算，以台北時間為準**：`ts` 和 `signup_date` 都是台北時間，我先用 `date(ts)` 取日期，再和註冊日相減。所以第 7 天和第 13 天整天都算進去。……
> - **事件名稱**：假設 `events.name` 裡的值就是 `'booking_page_viewed'`。我沒有讀 events.md，所以這點沒核對過。……

第二點值得注意：它主動說出自己**沒核對過**的事。假設清單是審查的入口，每一條都要有人去對（參考產物的審查紀錄第 5 點逐條對了 q1、q6、q7 主動講出的風險）。q3 這一條由小樣本代為核對：事件名稱如果不對，小樣本上回來的人會是 0，第四節的「小樣本 = 手算」就過不了。q3 這次呼叫花了 12 秒，`total_cost_usd` 是 $0.0712（`runs/ch39_claude_sql/q3/MANIFEST.json`；依官方價目換算的等值金額，以 2026-11 官方價目為準，而且是 `claude -p` 路徑的上界，見 [Ch 9](./09-cost-per-successful-task.md)）。寫 SQL 的部分又快又便宜；花時間的是寫定義、挑樣本和手算。

## 四、兩邊各跑一次：十題全對

`check` 對每一題做三件事：參考 SQL 在小樣本上等不等於手算；Claude 的 SQL 在小樣本上等不等於手算；Claude 的 SQL 在全量上等不等於參考 SQL。

```bash
uv run python scripts/sql_practice.py check
```

```
q1 11 月預約漏斗（依裝置，以 session 計）
  參考 SQL 在小樣本 = 手算：是
  Claude 的 SQL：欄位照題目＝是；小樣本 = 手算：是；全量 = 參考 SQL：是
（略：q2～q9 都是同樣三個「是」，全文在 runs/ch39_sql_check/check.txt）
q10 試點期幽靈預約率，依組別與建立方式（一句話 vs 表單）
  參考 SQL 在小樣本 = 手算：是
  Claude 的 SQL：欄位照題目＝是；小樣本 = 手算：是；全量 = 參考 SQL：是
```

輸出和凍結的 [check.txt](./lab/runs/ch39_sql_check/check.txt) 一字不差。q3 實際的數字用 `show q3 --sql runs/ch39_claude_sql/q3/claude.sql` 看（凍結在 `runs/ch39_sql_check/q3_claude.txt`）：小樣本 5 人、2 人、40.0%，全量 119 人、39 人、**32.8%**。

這一輪**沒有抓到 Claude 寫錯**。q1～q5 全對之後，作者追加了 q6～q10 想找更難的題目，十題還是全對；沒有重跑任何一次呼叫去「釣」錯誤，也沒有把對的 SQL 說成錯。那麼「全對」這件事本身是怎麼知道的？兩條證據，性質不同：

1. **小樣本 = 手算**：拿一個獨立於任何 SQL 的答案來比。這是唯一不依賴「另一支 SQL 也是對的」的證據。
2. **全量 = 參考 SQL**：兩支 SQL 互相比。兩支一致不代表兩支都對，所以參考 SQL 另外和既有的數字核對過：q8 合計 319／6293 等於 MET-11 的基準值、q7 的 163.0 等於 MET-13（KEY_NUMBERS §B），q5 的差中差 7.9 等於 [Ch 27](./27-pilot-plan.md) `pilot_did.sql` 的 MET-12 那一列。沒有第 1 條，「十題全對」只能寫成「十支 SQL 跑得出數字」。**全對的價值，是你先手算了才看得出來。**

為什麼全對？回頭讀十份 `prompt.md`，有些句子確實替 Claude 擋掉了樣本裡放的陷阱：q3 的「不管他有沒有任何事件都算在分母」「第 7、第 13 天整天都算」、q1 的「不管順序、不管發生幾次」。但也有反證：q6 只說「夏令時間期間要算進去」，沒給切換日期，Claude 自己寫對了倫敦與紐約的規則；q10 沒提醒試點的預約不在 `bookings` 表，它讀了 `schema.md` 一樣用對了表。結論只能限在這一輪（一個模型、十題、作者自己寫的定義）：**定義寫清楚的時候，這十題的 SQL 不是難點，難點在寫出定義和手算驗證。** 要看 Claude 在只拿到一句話、沒有定義時會怎樣，得另開一個標明「未給定義」的 run；本課沒有做。

## 五、10 列抓得到錯嗎？作者的反例（示意）

Claude 沒寫錯，我們就沒有證據說這 10 列抓得到錯。作者因此另外寫了一組刻意寫錯的 SQL（`sql/ch39_counterexamples/`，**示意，不是 Claude 的輸出**），每支在檔頭寫明錯在哪裡：

```bash
uv run python scripts/sql_practice.py counter
```

```
sql/ch39_counterexamples/q10_bookings_table.sql：小樣本抓到＝是；全量和參考不同＝是
sql/ch39_counterexamples/q1_between_and_rowcount.sql：小樣本抓到＝是；全量和參考不同＝是
sql/ch39_counterexamples/q2_julianday_and_denominator.sql：小樣本抓到＝是；全量和參考不同＝是
sql/ch39_counterexamples/q3a_string_compare.sql：小樣本抓到＝是；全量和參考不同＝是
sql/ch39_counterexamples/q3b_any_event.sql：小樣本抓到＝是；全量和參考不同＝是
sql/ch39_counterexamples/q3c_both_errors_cancel_out.sql：小樣本抓到＝否（預期抓不到：兩個錯在樣本上互相抵消）；全量和參考不同＝是
（略：q4～q9 的六支，都是兩個「是」；全文在 runs/ch39_sql_check/counter.txt）
```

**抓得到的例子：q1（示意）。** 反例用 `ts BETWEEN '2026-11-01' AND '2026-11-30'`，又用 `COUNT(*)` 數事件列數。小樣本上：

```bash
uv run python scripts/sql_practice.py show q1 --sql sql/ch39_counterexamples/q1_between_and_rowcount.sql
```

```
-- sample：sql/ch39_counterexamples/q1_between_and_rowcount.sql on data/sql_samples/q1.csv（小樣本資料庫）
┌────────┬──────┬────────────────────────┬──────────┬──────────────┐
│ device │ step │       event_name       │ sessions │ pct_of_step1 │
├────────┼──────┼────────────────────────┼──────────┼──────────────┤
│ web    │ 1    │ booking_page_viewed    │ 1        │ 100.0        │
│ web    │ 2    │ room_filter_used       │ 1        │ 100.0        │
│ web    │ 3    │ booking_form_submitted │ 0        │ 0.0          │
│ web    │ 4    │ booking_created        │ 0        │ 0.0          │
└────────┴──────┴────────────────────────┴──────────┴──────────────┘
（略：全量的表，全文在 runs/ch39_sql_check/counterexample_q1_between_and_rowcount.txt）
```

手算說手機有 2 個 session（都在 11-30），小樣本上手機整個消失：`'2026-11-30 08:10:37'` 字串比 `'2026-11-30'` 大，最後一天被丟掉。全量那張表裡，手機第 2 步是 1,285 個、第 1 步只有 892 個，144.1%：漏斗某一步超過 100% 是不可能的值，主要是 App 5.4.0 重複送出的篩選事件（Ch 19）被數了兩次。這個錯在全量上也看得出來；下一個就看不出來了。

**抓不到的例子：q3c（示意）。** 它同時犯了 q3a（字串比較，漏掉第 13 天下午）和 q3b（任何事件都算回來）兩個錯。分開跑，小樣本各自是 1／5 和 3／5，都和手算的 2／5 不同，抓得到。合起來跑（`show q3 --sql sql/ch39_counterexamples/q3c_both_errors_cancel_out.sql`，凍結在 `runs/ch39_sql_check/`），小樣本是 5 人、2 人、40.0%，和手算一模一樣；全量是 119 人、41 人、34.5%，對 32.8%，差 1.7 個百分點。如果沒有參考 SQL，34.5% 看起來完全合理。對帳時合計平了就放行，就是這樣漏掉的。要抓它，**比的不能是合計，要比是哪幾個人**：

```bash
cat > $W/q3c_by_user.sql <<'EOF'
-- 逐人比對：參考 SQL 的條件（ref）vs 反例 q3c 的條件（q3c），每位同期群成員各判一次
WITH cohort AS (SELECT user_id, signup_date FROM users WHERE signup_date BETWEEN '2026-10-01' AND '2026-10-31'),
u AS (
  SELECT c.user_id,
    COALESCE(MAX(e.name = 'booking_page_viewed' AND julianday(date(e.ts)) - julianday(c.signup_date) BETWEEN 7 AND 13), 0) AS ref,
    COALESCE(MAX(e.ts BETWEEN date(c.signup_date, '+7 days') AND date(c.signup_date, '+13 days')), 0) AS q3c
  FROM cohort AS c LEFT JOIN events AS e ON e.user_id = c.user_id
  GROUP BY c.user_id
)
SELECT ref, q3c, COUNT(*) AS users,
       CASE WHEN ref <> q3c THEN group_concat(user_id, ' ') ELSE '' END AS who
FROM u GROUP BY ref, q3c ORDER BY ref, q3c;
EOF
sqlite3 -header -column $W/q3.db < $W/q3c_by_user.sql
sqlite3 -header -column data/events.db < $W/q3c_by_user.sql
```

```
ref  q3c  users  who   
---  ---  -----  ------
0    0    2            
0    1    1      U00849
1    0    1      U01044
1    1    1            
ref  q3c  users  who                                      
---  ---  -----  -----------------------------------------
0    0    74                                              
0    1    6      U00750 U00849 U01426 U01479 U01594 U02030
1    0    4      U00381 U01044 U01299 U02012              
1    1    35                                              
```

樣本上，q3c 算對了人數、算錯了人：它把只有報到的 U00849 算成回來，把第 13 天下午進頁的 U01044 漏掉。全量上錯了 10 個人（多 6、少 4），淨差只有 2；兩欄各自加總，ref 是 4＋35＝39、q3c 是 6＋35＝41，正好是上面兩支 SQL 的答案。**手算時寫下「是哪幾個人」，不要只寫「2 個」**，比對時才抓得到抵銷錯誤。

**樣本裡根本不可能出現的列：q3d（示意，本章作者寫的，不在 LAB 的反例集裡）。** `build-db` 的 `users` 只放樣本事件參照到的人，所以小樣本的同期群**每個人都至少有一筆事件**。全量裡呢？

```bash
sqlite3 -header -column data/events.db "SELECT COUNT(*) AS oct_signups, SUM(NOT EXISTS (SELECT 1 FROM events AS e WHERE e.user_id = u.user_id)) AS no_events_at_all FROM users AS u WHERE signup_date BETWEEN '2026-10-01' AND '2026-10-31';"
```

```
oct_signups  no_events_at_all
-----------  ----------------
119          18              
```

119 人裡有 18 人註冊後一筆事件都沒有。寫一支「同期群從 `events` 找人」的錯誤 SQL：

```bash
cat > $W/q3d_denominator_from_events.sql <<'EOF'
-- 示意（作者寫的錯誤 SQL，不是 Claude 的輸出）：同期群從 events 找人，沒有任何事件的新人掉出分母
WITH cohort AS (
  SELECT DISTINCT u.user_id, u.signup_date
  FROM users AS u JOIN events AS e ON e.user_id = u.user_id
  WHERE u.signup_date BETWEEN '2026-10-01' AND '2026-10-31'
),
retained AS (
  SELECT DISTINCT c.user_id FROM cohort AS c
  JOIN events AS e ON e.user_id = c.user_id AND e.name = 'booking_page_viewed'
  WHERE julianday(date(e.ts)) - julianday(c.signup_date) BETWEEN 7 AND 13
)
SELECT (SELECT COUNT(*) FROM cohort) AS cohort_users, (SELECT COUNT(*) FROM retained) AS retained_users,
       ROUND(100.0 * (SELECT COUNT(*) FROM retained) / (SELECT COUNT(*) FROM cohort), 1) AS retention_pct;
EOF
uv run python scripts/sql_practice.py show q3 --sql $W/q3d_denominator_from_events.sql
```

```
-- sample：$W/q3d_denominator_from_events.sql on data/sql_samples/q3.csv（小樣本資料庫）
┌──────────────┬────────────────┬───────────────┐
│ cohort_users │ retained_users │ retention_pct │
├──────────────┼────────────────┼───────────────┤
│ 5            │ 2              │ 40.0          │
└──────────────┴────────────────┴───────────────┘

-- full：$W/q3d_denominator_from_events.sql on data/events.db
┌──────────────┬────────────────┬───────────────┐
│ cohort_users │ retained_users │ retention_pct │
├──────────────┼────────────────┼───────────────┤
│ 101          │ 39             │ 38.6          │
└──────────────┴────────────────┴───────────────┘
```

小樣本 2／5，和手算一樣；全量分母少了那 18 人，留存率從 32.8% 變成 38.6%，好看了將近 6 個百分點。這不是運氣不好，是**結構性的盲點**：從事件抽出來的樣本，永遠不會包含「沒有事件的人」，不管你怎麼挑列都一樣。q3 能擋住這個錯，靠的是定義裡那句「不管他有沒有任何事件都算在分母」，以及全量和參考 SQL 對照；10 列在這裡沒有出力。動手練習 3 會把這種人補進小樣本。

## 六、window function 逐列推演：q4

q4 問「每家租戶 11 月最常被訂的兩間房、容量、占該租戶的多少」，題目要求用 window function。參考 SQL 和 Claude 的寫法結構相同：先依（租戶, 房間）計數，再對每一列算 `ROW_NUMBER() OVER (PARTITION BY tenant_id ORDER BY bookings DESC, room)` 與 `SUM(bookings) OVER (PARTITION BY tenant_id)`，留前 2 名，最後用（tenant_id, room）去對 `rooms` 拿容量。`sql/ch39_q4_trace.sql` 把中間結果全部印出來（只跑小樣本）：

```bash
uv run python scripts/sql_practice.py show q4 --sql sql/ch39_q4_trace.sql --sample-only
```

```
-- sample：sql/ch39_q4_trace.sql on data/sql_samples/q4.csv（小樣本資料庫）
┌────────┬─────────┬────────┬────────┬─────────────────────┬───────────┬──────┬────┐
│ stage  │   k1    │   k2   │   k3   │         k4          │    k5     │  k6  │ k7 │
├────────┼─────────┼────────┼────────┼─────────────────────┼───────────┼──────┼────┤
│ row    │ B004188 │ T01    │ Tokyo  │ 2026-10-30 16:02:31 │ confirmed │ 0    │    │
（略：B004286～B004580 八列，k6 都是 1，含取消的 B004289、B004324）
│ row    │ B006215 │ T21    │ Seoul  │ 2026-11-30 10:11:19 │ released  │ 1    │    │
│ ranked │ T01     │ Tokyo  │ 3      │ 1                   │ 7         │ 42.9 │    │
│ ranked │ T01     │ Seoul  │ 2      │ 2                   │ 7         │ 28.6 │    │
│ ranked │ T01     │ Taipei │ 2      │ 3                   │ 7         │ 28.6 │    │
│ ranked │ T21     │ Seoul  │ 1      │ 1                   │ 2         │ 50.0 │    │
│ ranked │ T21     │ Tokyo  │ 1      │ 2                   │ 2         │ 50.0 │    │
└────────┴─────────┴────────┴────────┴─────────────────────┴───────────┴──────┴────┘
```

`row` 段的 k6 是「建立時間落在 11 月」；`ranked` 段的 k3 是預約數、k4 是 ROW_NUMBER、k5 是 SUM OVER、k6 是占比。逐列讀：

1. **篩 11 月**：B004188 在 10-30 建立，k6＝0，丟掉；B006215 在 11-30 10:11 建立，落在 `[11-01 00:00, 12-01 00:00)` 裡，留下。取消的 B004289、B004324 照定義要算，留下。剩 9 列。
2. **計數**：T01 的 Tokyo 3、Seoul 2、Taipei 2，合計 7；T21 的 Seoul 1、Tokyo 1，合計 2。
3. **ROW_NUMBER**：`PARTITION BY tenant_id` 把列依租戶切開，每家各自從 1 開始編。T01 的 Seoul 和 Taipei 都是 2，靠第二個排序鍵 `room` 分先後：'Seoul' < 'Taipei'，Seoul 第 2、Taipei 第 3。
4. **SUM OVER**：同一家的每一列都拿到整家的合計（T01 每列都是 7）。占比的分母是租戶全部，不是前兩名的合計（那會是 3／5＝60.0）。
5. **前 2 名、補容量**：用（tenant_id, room）對 `rooms`，T01 的 Seoul 是 4 人、T21 的 Seoul 是 6 人。兩家都有 Seoul 和 Tokyo，這也是樣本挑 T21 的原因。

第 3、4 步各有一個容易寫錯的變體。把它們並排印出來：

```bash
uv run python scripts/sql_practice.py build-db q4 $W/q4.db
sqlite3 -header -column $W/q4.db <<'EOF'
WITH per_room AS (
  SELECT tenant_id, room, COUNT(*) AS bookings FROM bookings
  WHERE created_ts >= '2026-11-01 00:00:00' AND created_ts < '2026-12-01 00:00:00'
  GROUP BY tenant_id, room)
SELECT tenant_id, room, bookings,
       ROW_NUMBER() OVER (PARTITION BY tenant_id ORDER BY bookings DESC, room) AS row_num,
       RANK()       OVER (PARTITION BY tenant_id ORDER BY bookings DESC)       AS rank_tie,
       SUM(bookings) OVER (PARTITION BY tenant_id)                             AS sum_all,
       SUM(bookings) OVER (PARTITION BY tenant_id ORDER BY bookings DESC, room) AS sum_running
FROM per_room
ORDER BY tenant_id, row_num;
EOF
```

```
$W/q4.db
tenant_id  room    bookings  row_num  rank_tie  sum_all  sum_running
---------  ------  --------  -------  --------  -------  -----------
T01        Tokyo   3         1        1         7        3          
T01        Seoul   2         2        2         7        5          
T01        Taipei  2         3        2         7        7          
T21        Seoul   1         1        1         2        1          
T21        Tokyo   1         2        1         2        2          
```

- `RANK()` 遇到同數會並列：T01 的 Seoul、Taipei 都是 2，`rank <= 2` 會留下 3 列，T21 兩間都是 1。題目要「每家取 2 名、同數比房名」，所以用 ROW_NUMBER 加第二排序鍵。
- `SUM() OVER` **加了 ORDER BY 就變成累計**：T01 是 3、5、7，不是每列都 7。拿它當分母，Seoul 的占比會變成 2／5。這是 window function 最常見的誤會之一：有 ORDER BY 時，預設的 frame 是「從分區開頭到目前這列（含排序值相同的列）」（[SQLite 的 Window Functions 文件](https://sqlite.org/windowfunctions.html) 2.2 節）。

作者的 q4 反例（示意，`sql/ch39_counterexamples/q4_room_only_join_rank.sql`）把三個錯放在一起：`BETWEEN` 丟掉 11-30、只用 `room` 對 `rooms`、用 `RANK()`。它在小樣本上的輸出（凍結在 `runs/ch39_sql_check/`）：T01 的預約數全部乘以 2（Tokyo 6、Seoul 4、Taipei 4，每個房名對到兩家的 `rooms` 列），**占比卻沒變**（42.9、28.6、28.6），只看百分比看不出來；T01 Seoul 的容量印成 6（取了兩家裡較大的那個，T01 的 Seoul 是 4 人）；第 2 名並列兩列；T21 少了 11-30 的 Seoul，只剩 Tokyo 一列 100.0%。手算表寫了每一格，三個錯造成的這幾個症狀全部現形。另外兩題也用到視窗的想法：q7 的中位數用 `ROW_NUMBER()` 加 `COUNT(*) OVER (PARTITION BY device)` 取中間一或兩筆。q9「過去 7 天活躍使用者」反而**不能**用 window function：SQLite 的 `COUNT(DISTINCT …)` 不能當 window function 用，`ROWS 6 PRECEDING` 數的是列不是日曆日；參考 SQL 和 Claude 都改成先列日曆、再用日期區間 JOIN。

## 底層機制：小樣本是哪一種測試

```
  定義（prompt.md）  ──→  手算答案（expected.json）   ← 測試的預言（oracle），獨立於任何 SQL
         │
         └──→  Claude 的 SQL ──┬─ 跑小樣本 ──→ 比對手算     （單元測試：只測你放進去的陷阱）
                               └─ 跑全量   ──→ 比對參考 SQL （差異測試：兩個實作互相比）
                                                  └─ 參考 SQL 再對 MET 基準值（第三個來源）
```

把本章的做法換成測試的語言，就是上面這張圖。從圖上可以讀出小樣本的三個極限：

1. **只測得到想得到的陷阱。** 10 列是陷阱清單，不是隨機樣本。沒想到的陷阱（新的時區、新的 App 版本）不會在裡面。
2. **比合計會漏掉抵銷錯誤。** 留存率、轉換率都是把很多個「是／否」加成一個數字；加總會丟掉「是哪幾個」的資訊。q3c 在 10 列上錯了 2 個人、淨差 0。
3. **抽樣方式決定了什麼不可能出現。** 從事件抽樣，就不會有沒有事件的人（q3d）；從預約抽樣，就不會有從來沒訂過的租戶。這種盲點換列也補不起來，要從維度表（`users`、`tenants`）另外補。

時間字串是最常見的陷阱來源：`events.db` 的時間是字串，SQLite 逐字元比大小，`'2026-11-05 17:20:58'` 和 `'2026-11-05'` 前 10 個字元相同，較長的那個比較大，所以 `BETWEEN … AND '2026-11-05'` 不含 11-05 當天的任何時刻。q1、q3a、q4 的反例都栽在這裡。

另一個是 `julianday()` 的浮點誤差。q7 要算「進頁到預約成立幾秒」，用 `(julianday(b) − julianday(a)) × 86400` 再 `CAST` 成整數，約一半的 session 會比精確秒數少 1 秒：`sqlite3 -header -column data/events.db < sql/ch39_q7_julianday_drift.sql` 的輸出（凍結在 `runs/ch39_sql_check/q7_julianday_drift.txt`）是手機 1,480 個 session 裡 766 個、桌機 4,539 個裡 2,174 個少 1 秒。Claude 的 q7 沒被提醒，自己用了 `unixepoch()` 相減，避開了這個問題。

## 對比與取捨

| 做法 | 能確認什麼 | 代價與盲點 |
|---|---|---|
| 直接用 Claude 給的數字 | 什麼都沒有 | 32.8% 和 34.5% 看起來一樣合理 |
| 只看全量合不合理 | 抓得到不可能的值（漏斗 144.1%） | 抓不到看起來合理的錯（q3c、q3d） |
| **小樣本手算（本章）** | 想得到的陷阱都擋住了 | 要花時間挑列、手算；抵銷錯誤與結構盲點抓不到 |
| 全量對參考 SQL | 兩個實作一致 | 參考 SQL 也要有人寫、也可能錯；要再對 MET 基準值 |
| 獨立實作（q6 用 Python zoneinfo） | 不同工具算出同一個答案 | 只適合少數關鍵題，成本最高 |

**為什麼不讓 Claude 直接連資料庫、自己跑 SQL 驗證？** Claude Code 做得到。但那樣它會看著輸出調整 SQL，「跑得出合理數字」會變成它的目標；你最後拿到的是一支被調到合理的 SQL，不是一支照定義寫的 SQL。資料也會進到模型的情境裡，真實事件資料要先過 [Ch 10](./10-data-classification.md) 的分級。讓它寫、讓你驗，兩件事分開，驗的那一步才有意義。

**為什麼不隨機抽 10 列？** 隨機抽，10 列裡很可能一個陷阱都沒有：沒有 11-30 的 session、沒有第 13 天下午的進頁，錯的 SQL 和對的 SQL 在樣本上會給出同樣的答案。抽樣的目的不是估計，是**讓錯的 SQL 現形**，所以要挑邊界。

## 踩雷集錦

1. **`BETWEEN '2026-11-01' AND '2026-11-30'` 對帶時刻的字串**：11-30 整天被丟掉。期間一律寫成半開區間 `>= '2026-11-01 00:00:00' AND < '2026-12-01 00:00:00'`，和 R1 的 `[start, end)` 同一個習慣。
2. **數事件列數，不數 session**：App 5.4.0 重複送出的篩選事件讓手機漏斗第 2 步變成 144.1%。先決定分母是什麼，再決定怎麼去重。
3. **手算只寫合計**：q3c 的人數對、人錯。手算表要寫到「是哪幾個人、哪幾筆」，比對時才抓得到抵銷錯誤。
4. **同一個名字，不同的定義**：q8 的「同名」是逐筆判斷（這筆預約的房名等於該租戶的海外據點），共 644 筆（`runs/ch39_sql_check/q8_reference.txt`）；`sql/rebook_by_segment.sql` 的「房名和海外據點同名」是整家租戶一起算，共 1,849 筆（KEY_NUMBERS §B2）。兩個都對，回答的是不同問題；引用時要寫出是哪一支 SQL。
5. **看完 SQL 的輸出才寫手算**：那不叫手算，叫抄答案。手算要在叫 Claude 之前留下紀錄。

## 進階：時區、兩個來源互相核對、從 Claude 學到的寫法

**時區要用獨立的工具驗。** q6 問海外同事的會議有多少落在當地非上班時間。SQLite 沒有時區資料庫，參考 SQL 把 2026 年的夏令時間切換時刻寫死；Claude 則依年份算出「3 月最後一個週日」等切換日，換一年也能用。兩支 SQL 都是人（或模型）記得的規則，所以另外用 Python 的 `zoneinfo`（IANA 時區資料庫）獨立算一次：

```bash
uv run python scripts/sql_practice.py tzcheck
```

```
zoneinfo： [('America/New_York', 9.0, 9.0, 100.0), ('Asia/Seoul', 20.0, 3.0, 15.0), ('Asia/Tokyo', 43.0, 4.0, 9.3), ('Europe/London', 18.0, 12.0, 66.7)]
參考 SQL： [('America/New_York', 9.0, 9.0, 100.0), ('Asia/Seoul', 20.0, 3.0, 15.0), ('Asia/Tokyo', 43.0, 4.0, 9.3), ('Europe/London', 18.0, 12.0, 66.7)]
一致
```

Claude 在 q6 的假設裡寫了：只處理四種海外時區，出現別的會輸出 NULL，「建議先跑 `SELECT DISTINCT office_tz FROM users` 確認」。照它的建議跑，今天是四種海外時區加 `Asia/Taipei`，沒有第五種海外時區。這支 SQL 下個月碰到新的海外據點就會輸出 NULL，這是類比失準第 3 點的具體例子：驗證是對「今天的資料」做的。

**同一個數字從兩個來源算。** `bookings` 是預約的現況表，`events` 是事件流；`sql/dq_bookings_vs_events.sql` 把預約數、取消數、幽靈預約數、跨時區會議數兩邊各算一次，四列的 diff 都必須是 0：

```bash
sqlite3 -header -column data/events.db < sql/dq_bookings_vs_events.sql
```

```
metric         from_bookings_table  from_events  diff
-------------  -------------------  -----------  ----
bookings       6293                 6293         0   
（略：cancelled 709、ghosts 943、has_remote_tz 1431，diff 都是 0；KEY_NUMBERS §B2）
```

合成資料當然對得上。真實系統裡，diff 不是 0 的那天，就是事件漏送、重送或現況表沒同步的那天；它也是第五節「比較兩個實作」的資料版本。試點的預約只存在 `pilot_events`，所以試點指標一律從事件算（q10 的反例就是去 `bookings` 找試點預約）。

**審查時從 Claude 學到的。** 參考 SQL 不是一開始就最好。q8 的參考 SQL 原本寫 `(status = 'cancelled' AND EXISTS (…)) AS rebooked`（保留在 `sql/ch39_q8_before_review.sql`），Claude 寫成 `CASE WHEN … EXISTS (…) THEN 1 ELSE 0 END`。兩者結果相同，作者在自己機器上量到前者較慢，定稿改成 Claude 的寫法；這只是單次量測，沒有凍結，也沒有用 `EXPLAIN` 查原因。審查是雙向的：你驗 Claude，也可以從它的寫法裡撿到東西。

## 動手練習

1. **先手算 q2**：用 `build-db q2 $W/q2.db` 建小資料庫，列出 10 筆預約的 `created_ts`、`start_ts`、`status`。照 `runs/ch39_claude_sql/q2/prompt.md` 的定義手算三組的幽靈預約率，寫下每組是哪幾筆，**算完**再看 `expected.json` 的 q2。
2. **拆開 q3a、q3b**：把第五節的 `$W/q3c_by_user.sql` 複製兩份，分別換成 q3a、q3b 的條件，在小樣本和全量各跑一次。各自錯在哪些人？（提示：小樣本上 q3a 只漏掉 U01044、q3b 只多算 U00849。）如果兩個錯在全量上的人數剛好一樣多，哪一種核對還抓得到？
3. **補上結構盲點**：把一位「10 月註冊、沒有任何事件」的使用者加進 `$W/q3.db`，再跑參考 SQL 與 q3d。小樣本現在抓得到 q3d 嗎？手算答案要改成多少？
4. **寫第 11 題**：挑一個本章沒問過的產品問題（例如「每週手機的 2 分鐘完成率」），寫定義、挑 10 列（每列說明它擋哪一個錯）、手算並寫下是哪幾筆。選做（會呼叫模型）：照 `runs/ch39_claude_sql/q3/command.sh` 的旗標在 `$W/q11/` 裡叫 Claude 寫 SQL，工作目錄只放 `schema.md` 和你的 `prompt.md`。你的輸出一定和任何凍結檔不同，比的是它有沒有照你的定義寫。

<details>
<summary>練習 3 的做法與結果</summary>

```bash
sqlite3 $W/q3.db <<'EOF'
ATTACH 'data/events.db' AS full;
INSERT OR IGNORE INTO users SELECT * FROM full.users AS u
WHERE u.signup_date BETWEEN '2026-10-01' AND '2026-10-31'
  AND NOT EXISTS (SELECT 1 FROM full.events AS e WHERE e.user_id = u.user_id)
ORDER BY u.user_id LIMIT 1;
EOF
sqlite3 -header -column $W/q3.db < sql/ch39_q3_oct_cohort_week2.sql
sqlite3 -header -column $W/q3.db < $W/q3d_denominator_from_events.sql
```

```
cohort_users  retained_users  retention_pct
------------  --------------  -------------
6             2               33.3         
cohort_users  retained_users  retention_pct
------------  --------------  -------------
5             2               40.0         
```

手算答案變成 2／6＝33.3%，參考 SQL 跟上了，q3d 還是 5 人，現在被抓到了。LAB 的 `q3.csv` 沒有這一列：`build-db` 只從事件取人，這是樣本設計本身的限制，不是挑列挑錯。

</details>

## 本章重點整理

- 定義是 PM 的工作：分子、分母、期間、單位寫清楚，才有東西可以手算，也才有東西可以交給 Claude。
- 小樣本要刻意挑陷阱：最後一天、重複事件、取消、同名的房、跨時區；手算寫在 SQL 之前，最好先 commit 或記雜湊。
- Claude 只拿表結構、不碰資料、不能執行；它寫的 SQL 在小樣本對手算、在全量對參考 SQL，參考 SQL 再對 MET 基準值。
- 這一輪十題 Claude 全對。這個結論能成立，是因為事先手算了；沒有手算，只能說「跑得出數字」。
- 10 列抓不到兩種錯：在樣本上互相抵消的錯（q3c，比人不比合計才抓得到）、樣本結構上不可能出現的列（q3d，沒有事件的人）。
- window function：ROW_NUMBER 加第二排序鍵才保證每家剛好 N 列；`SUM() OVER` 加了 ORDER BY 就變累計。驗證是對今天的資料做的，新的時區、新的版本進來要重新挑列。

## 自我檢核

- [ ] q3 的樣本裡，U00849 和 U01044 各擋哪一種錯？
- [ ] 小樣本 = 手算、全量 = 參考 SQL，這兩條證據哪一條不依賴「另一支 SQL 是對的」？
- [ ] q3c 在小樣本上答案正確，錯在哪裡？要怎麼寫手算表才抓得到？
- [ ] 為什麼從 `events` 抽出來的樣本永遠抓不到 q3d？要從哪張表補？
- [ ] T01 的 Seoul、Taipei 都是 2 筆，`RANK()` 和 `ROW_NUMBER() … ORDER BY bookings DESC, room` 各給幾？同樣的 ORDER BY 加在 `SUM(bookings) OVER` 裡，T01 三列各是多少，為什麼不能當占比的分母？
- [ ] 你最近一次引用的 SQL 數字，有沒有一組自己手算過的小樣本？

## 延伸閱讀

- **[Window Functions](https://sqlite.org/windowfunctions.html)** — SQLite 官方文件（持續更新）
  - **讀哪裡**：1. Introduction to Window Functions、2.1 The PARTITION BY Clause、2.2 Frame Specifications、3. Built-in Window Functions
  - **學到什麼**：第六節的 ROW_NUMBER、RANK 與 SUM OVER；2.2 節解釋為什麼加了 ORDER BY 的 SUM 會變成累計
  - **前提知識**：SELECT、GROUP BY 基礎
- **[Date And Time Functions](https://sqlite.org/lang_datefunc.html)** — SQLite 官方文件（持續更新）
  - **讀哪裡**：2. Time Values、3. Modifiers、4. Examples、5. Caveats And Bugs
  - **學到什麼**：`date()`、`julianday()`、`unixepoch()` 與 `'+7 days'`、`'weekday 0'` 這類修飾詞；第五節的字串比較陷阱與 q6 的切換日寫法
  - **前提知識**：讀過上一條
- **[Retention](https://docs.mixpanel.com/docs/reports/retention)** — Mixpanel 官方文件（持續更新）
  - **讀哪裡**：「Quick Start」、「Retention Criteria」的 On or After、On、On or Before、Streak mode 四種定義
  - **學到什麼**：同一份資料、不同留存定義會得到不同數字；對照第一節 q3 的四個定義決定
  - **前提知識**：無
- **[Command Line Shell For SQLite](https://sqlite.org/cli.html)** — SQLite 官方文件（持續更新）
  - **讀哪裡**：2. Special commands (dot-commands)、4. Output Formats、5. Querying the database schema
  - **學到什麼**：本章 `-header -column`、`-box` 的輸出格式，以及用 `.schema` 看表結構
  - **前提知識**：無

所有 Part 和兩個選修都走完了。最後一個專案換回 AI 排會建議：新一批回饋進來，用你自己的 pm-* skills 從回饋一路做到 go/no-go，每一份產出都要能被檢查。

→ [Final Project — AI 排會建議：從回饋到 go/no-go](./final-project-meeting-scheduler.md)

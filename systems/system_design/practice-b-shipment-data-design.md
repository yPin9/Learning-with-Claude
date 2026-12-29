# 練習 B — 替包裹事件設計儲存、快取與佇列

> **目標**：把 Ch 9–17 的決定，加上 Ch 18 的變更清單，合成一份真的能一起運作的資料設計：表、索引、分割、快取、佇列、隔離與保留期限。完成後你能說出哪兩個各自正確的決定放在一起會互相打架，也能指出整份設計最依賴哪個沒量過的數字。

> **環境**：Python 3.12.15；實跑日期 2026-12-29。選配的一節用 PostgreSQL 18.7 容器。公司、人物、流量與價格都是虛構或合成的。

## 背景與動機

Part 2 走了九章，每一章都留下一個決定。索引換掉、原始訊息搬走、事件和通知拆開、照月份切、每家店隔開、到期就刪。每一個都算過，都說得出理由。

若薇把它們抄在白板上，抄完退後兩步，問了一句：「這些是同一個系統嗎？」

這個問題比聽起來難。每一章都只動一樣東西，假設其他的不變。真的上線時它們會同時存在：分割改了索引，隔離改了每一條查詢，多開的工作者改了變更清單。單獨看都對的零件，組起來可能裝不上。

這個練習要你當那個組裝的人。交出來的不是一篇說明，是一份檢查台讀得懂、跑得動的設計。**你的答案可以和參考解答不同**，檢查台只擋下真的會出事的地方。

## 任務規格

### 交付物

一個資料夾 `lab/practice-b/mine/`，裡面三個檔案：

| 檔案 | 內容 | 檢查台拿它做什麼 |
|---|---|---|
| `schema.sql` | 建表與索引。至少要有 `parcels`、`events` | 在 SQLite 真的建起來，放進五千多件包裹、四萬多筆事件 |
| `queries.sql` | 六個查詢，每段用 `-- Q1` 這樣的註解開頭 | 真的跑，和用 Python 獨立算出的答案比對，再看查詢計畫 |
| `design.json` | SQL 寫不出來的決定：工作者、快取、期限、隔離 | 換成占用、延遲、落後幾分鐘、月費 |

六個查詢的前五個來自 [Ch 9](./09-data-modeling-access-patterns.md)，第六個是 [Ch 18](./18-api-contract.md) 欠下的：

| 編號 | 誰問、問什麼 | 多常 | 可以用的參數 |
|---|---|---|---|
| Q1 | 查詢頁：一件包裹的歷程 | 檔期加大象每秒 271 次 | `:parcel` `:month` `:tenant` |
| Q2 | API：一件的最新狀態 | 每秒十幾次 | 同上 |
| Q3 | 匯入：這筆有沒有收過 | 每收一筆問一次 | 再加 `:at` `:status` |
| Q4 | 後台：某家店最近 50 件 | 沒有人知道 | `:tenant` |
| Q5 | 會計：某家店某一天簽收的包裹 | 早上一輪 | `:tenant` `:day` `:next` |
| Q6 | 變更清單：某個編號之後的 500 筆 | 每個客戶每分鐘一次 | `:tenant` `:after` |

`:month` 是包裹的建單月份。查詢頁第一步用單號找到包裹那一列，就已經知道它了（[Ch 15](./15-partitioning-hotspots.md)）。`tenant_id`、`occurred_at` 等欄名請沿用現況，檢查台照欄名放資料。

### design.json 的欄位

| 區塊 | 欄位 | 可以填什麼 |
|---|---|---|
| `events` | `split_by`、`keep_months` | `none`、`parcel_month`、`received_month`、`occurred_month`、`tenant_id`；幾個月 |
| `raw` | `where`、`keep_months`、`wait_for_replay` | `event_row`、`db_table`、`object_storage`；重播完成前是否一筆都不刪 |
| `queue` | `kind`、`same_transaction` | `none`（同步）、`db_table`、`managed`；待辦和事件是否同一筆交易 |
| `workers` | `import`、`send`、`wait_between_runs_min` | 各幾個工作者；班次間隔，持續執行填 0 |
| `stats` | `mode`、`update_last`、`buckets` | `per_event` 或 `nightly`；是否放在交易最後；拆幾桶 |
| `cache` | `page_ttl_s`、`purge_on_write`、`purge_before_notify`、`never` | 查詢頁共用快取的秒數，**不要快取就填 0**；哪些資料不准進快取 |
| `changes` | `delay_s` | 變更清單只給幾秒以前拿到編號的事件 |
| `isolation` | `second_line` 等五格 | 第二道防線：`none`、`rls`、`schema`、`own_db`；大象共用還是自己一套 |
| `personal`、`cod`、`backup`、`exit` | 期限與離開 | 天數；貨款的期限填依據，不填數字 |
| `db_slots`、`next_step` | 主庫大小、碰到觸發條件怎麼辦 | 16 或 32；一段話 |

### 門檻

門檻寫死在 `harness.py` 開頭，每一個都有來處：

| 項目 | 門檻 | 來自 |
|---|---|---|
| 查詢頁資料庫 p95 | 三種流量都不超過 300 ms，沒有人被拒絕 | QS5（[Ch 3](./03-quality-attribute-scenarios.md)） |
| 大象拿到狀態 | 最多晚 5 分鐘，含變更清單的等待 | E2、S01-A2 |
| 通知 | 最多晚 10 分鐘 | [Ch 13](./13-queues-async.md) 比較順序時用的線 |
| 每日統計那一列 | 不能把匯入封在每秒 549 筆以下 | [Ch 4](./04-estimation.md) 八成區間的上緣 |
| 點開通知卻看到舊狀態 | 每天不超過 200 人 | 本練習訂的，你可以不同意 |
| 事件的期限 | 至少 13 個月，而且要有期限 | 比去年同期、運送求償一年（[Ch 17](./17-data-lifecycle.md)） |
| 主庫占用超過 75% | **不算失敗**，但 `next_step` 要寫 | 觸發條件（[Ch 1](./01-decision-map.md)） |

三種流量是平日、檔期（現在的客戶）、檔期加上大象，都取最忙的一小時。

**月費會印出來，但沒有門檻。** 花多少才合理，是你要自己說明的事。

### 規則

- 「索引讓查詢剩四成」還沒有量過。檢查台預設用四成，你一定要另外用五成跑一次：`--index-factor 0.5`。
- 可以用 PostgreSQL 的 `INCLUDE`，檢查台會換成 SQLite 聽得懂的寫法。唯一鍵的意義照樣守住。
- 不可以為了過關改 `harness.py`。不同意某個門檻，就寫下理由。

### 開始

```bash
cd systems/system_design/lab
cp -r practice-b/v1 practice-b/mine
uv run python practice-b/harness.py practice-b/mine
```

`v1` 是現況。第一次跑會看到 25 項沒過，這是正常的起點。

## 期望輸出範例

現況長這樣（節錄）：

```
[v1] 三種流量，最忙的一小時
  流量              主庫占用  查詢頁 p95  被拒  狀態最多晚 分  通知最多晚 分
  平日                   27%      248 ms    0%             15             15
  檔期，現在的客戶      101%      840 ms    1%            186            186
  檔期，加上大象        162%    1,085 ms   38%            771            771
  索引：Q1 沒有涵蓋；events 上的索引寫入時算 2.00 個；Q6 每問一次翻 1 份
  每月 資料庫主機兩台 420,000、資料庫儲存 123,488、簽收照片 90,800；合計 634,288
```

101% 和 162% 就是 Ch 1 那張表的「什麼都不做」。186 分鐘是 INC-10 的 171 分鐘，加上最壞情況要等的 15 分鐘班次。

通過的樣子：

```
PASS practice-b/reference：79 項檢查，0 項沒過
```

邊界情況：資料夾不存在，結束碼是 2，不算通過。

```
  ✗ 找不到 practice-b/沒有這個資料夾/design.json
ERROR practice-b/沒有這個資料夾：沒有檢查到任何項目
```

## 先看一份漂亮的失敗

`practice-b/naive/` 是一份常見的第一版。快取、代管佇列、六個匯入工作者、照月份切，該有的元件都有：

```
[naive] 三種流量，最忙的一小時
  流量              主庫占用  查詢頁 p95  被拒  狀態最多晚 分  通知最多晚 分
  平日                   10%       90 ms    0%              0              0
  檔期，現在的客戶       41%       87 ms    0%              0              0
  檔期，加上大象         66%       87 ms    0%              2              3
```

這張表會讓整個會議室點頭。占用 66%，全部在 90 毫秒內，通知三分鐘就到。後面你會看到，它的占用比參考解答還低。

接著往下看：

```
  ✗ [資料庫] 同樣內容換檔名再送一次，300 筆裡又存進 282 筆：會再通知一次（INC-01、INC-09）
  ✗ [資料庫] Q1 沒有寫出 received_month，每次要翻 24 份
  ✗ [變更清單] 6 個匯入工作者，只等 0 秒，一小時會漏 9 筆，而且沒有錯誤
  ✗ [佇列] 事件和待辦不在同一筆交易：中間當機，通知就消失（Ch 14）
  ✗ [快取] 每天約 4,380 人點開通知卻看到舊狀態
  ✗ [隔離] 只靠每條 SQL 記得寫 tenant_id，INC-06 會再來一次
  ✗ [離開] 從備份還原後，刪掉的資料會全部回來
```

（實際有 19 項，這裡挑七項。）

**這七項沒有一項會出現在延遲圖表上。** 重複通知、漏掉的變更、別家店的包裹，發生的時候系統一切正常，直到有人打電話來。容量是最好算的那一半，所以大家先算它；資料設計真正的難處在另一半。

也要注意那張表的一個盲點：Q1 每次翻 24 份，占用卻沒有反映出來。檢查台把它列成錯誤，不去猜會慢幾倍。

## 如果你卡住了

1. **照月份切之後，Q6 不知道要不要帶月份**。先想一件八月建單、今天才退回的包裹。它算不算今天的變更？算的話，帶月份會發生什麼事？再算一算：不帶月份要多翻幾份，乘上一天問幾次。貴不貴，看的是乘完的那個數字。
2. **索引越加越多**。看輸出的「寫入時算幾個」。Q5 永遠只問簽收，八筆事件裡只有一筆是；[Ch 9](./09-data-modeling-access-patterns.md) 的進階節有一種只收那一筆的索引。
3. **選了 `rls`，占用突然跳到一百多**。看有沒有一行「提醒」。列級安全會替每個查詢加上一個條件，那個條件要的欄位，在你的索引裡嗎？
4. **唯一鍵怎麼訂**。拿三件事去試：同一個檔案換檔名再送一次、同一天第二次配送、跨月才又收到。第一和第三要擋，第二不能擋。
5. **占用卡在 80% 幾，降不下去**。不一定要降。75% 是「該開會」，不是「會垮」。先寫出 `next_step`，再決定要不要現在就花錢。
6. **變更清單還是漏**。漏掉的原因不在索引，在編號和提交的先後順序不同（Ch 18 進階節）。`delay_s` 要蓋得過最長的那筆交易。

## 實作步驟建議

### Step 1：把九章的決定抄成一張表（30 分鐘）

一列一個決定，三欄：改了什麼、它假設什麼不變、別章有沒有動到那個假設。

輸出是一張約十列的表。第三欄寫得出東西的那幾列，就是待會會出事的地方。先不要打開編輯器。

### Step 2：表和索引，讓資料庫的紅字消失（60 分鐘）

先改 `schema.sql` 和 `queries.sql`。順序建議是：唯一鍵 → Q1 → Q6 → Q5 → Q4。唯一鍵先做，因為它同時決定了 Q1 到 Q3 用的索引長什麼樣子。

輸出是所有 `[資料庫]` 開頭的紅字都不見。

### Step 3：工作者、統計、變更清單（30 分鐘）

這三樣要一起改。匯入加到幾個，會同時影響落後、統計那一列、變更清單漏不漏。每改一次就跑一次，記下哪個數字先動。

輸出是三種流量的「最多晚」都在門檻內。

### Step 4：快取、隔離、期限（40 分鐘）

快取可以是「不要」。填 0 的話，用一句話寫下什麼情況會改變主意。期限那幾格，每填一個數字就說出依據是誰給的。

### Step 5：整合，然後弄壞它（40 分鐘）

跑到全綠。接著做兩件事：

```bash
uv run python practice-b/harness.py practice-b/mine --index-factor 0.5
```

看你的設計在文彬猜錯的時候怎麼垮。再挑兩個你最有把握的決定，各改成相反的，確認檢查台會變紅。沒有變紅的話，要嘛那個決定其實不重要，要嘛檢查台看不到，兩種都值得知道。

## 完整參考解答

**寫完再看！不要偷看**，否則學不到東西。這裡有兩份都會過的答案，比較它們的理由，比比較欄位有用。

<details>
<summary>點開參考解答（也在 `lab/practice-b/reference/`）</summary>

### schema.sql

```sql
CREATE TABLE parcels(id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL, tracking_no TEXT NOT NULL, carrier INTEGER NOT NULL,
  recipient TEXT, phone TEXT,                     -- 結案 180 天後清空，所以可以是空的；只存在這張表
  cod_amount INTEGER NOT NULL, created_at TEXT NOT NULL,
  parcel_month TEXT NOT NULL);                    -- 建單時算一次，之後大家都抄這個值，不從 created_at 重算
CREATE UNIQUE INDEX parcels_tracking ON parcels(tracking_no);
CREATE INDEX parcels_recent ON parcels(tenant_id, created_at);                                 -- Q4

CREATE TABLE events(id INTEGER PRIMARY KEY, parcel_id INTEGER NOT NULL, tenant_id INTEGER NOT NULL, status TEXT NOT NULL,
  occurred_at TEXT NOT NULL, received_at TEXT NOT NULL, location TEXT NOT NULL,
  parcel_month TEXT NOT NULL,                     -- 分割用；每個唯一鍵和 Q1～Q3 都要帶
  raw_file TEXT, raw_line INTEGER);               -- 原始訊息在物件儲存，這裡只記檔名與行號
CREATE UNIQUE INDEX events_history ON events(parcel_id, occurred_at, status, parcel_month) INCLUDE (location, tenant_id);
CREATE UNIQUE INDEX events_changes ON events(tenant_id, id, parcel_month);                     -- Q6；PostgreSQL 上取代主鍵（Ch 24）
CREATE INDEX events_cod ON events(tenant_id, occurred_at, parcel_id) WHERE status = 'delivered';               -- Q5

CREATE TABLE jobs(id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL, kind TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'waiting',
  visible_at TEXT NOT NULL, tries INTEGER NOT NULL DEFAULT 0, useless_after TEXT, last_error TEXT);
CREATE INDEX jobs_next ON jobs(visible_at) WHERE state = 'waiting';

CREATE TABLE tenant_daily(tenant_id INTEGER NOT NULL, day TEXT NOT NULL, bucket INTEGER NOT NULL DEFAULT 0,
  events INTEGER NOT NULL, delivered INTEGER NOT NULL, PRIMARY KEY(tenant_id, day, bucket));
CREATE VIEW tenant_daily_total AS SELECT tenant_id, day, SUM(events) AS events, SUM(delivered) AS delivered
  FROM tenant_daily GROUP BY tenant_id, day;
```

### queries.sql（Q4 和現況相同，Q2、Q3 比照 Q1 加上月份）

```sql
-- Q1 查詢頁：一件的歷程。月份來自第一步用單號找到的那一列
SELECT status, occurred_at, location FROM events WHERE parcel_id = :parcel AND parcel_month = :month ORDER BY occurred_at;
-- Q5 會計。故意不帶月份：上個月建單、今天才簽收的也要算
SELECT parcel_id, occurred_at FROM events WHERE tenant_id = :tenant AND status = 'delivered' AND occurred_at >= :day AND occurred_at < :next;
-- Q6 變更清單。故意不帶月份：八月建單、今天才退回的，也是今天的變更
SELECT id, parcel_id, status FROM events WHERE tenant_id = :tenant AND id > :after ORDER BY id LIMIT 500;
```

### design.json

```json
{
  "events":    {"split_by": "parcel_month", "keep_months": 24},
  "raw":       {"where": "object_storage", "keep_months": 24, "wait_for_replay": true},
  "queue":     {"kind": "db_table", "same_transaction": true},
  "workers":   {"import": 3, "send": 3, "wait_between_runs_min": 0},
  "stats":     {"mode": "per_event", "update_last": true, "buckets": 16},
  "cache":     {"page_ttl_s": 0, "purge_on_write": false, "purge_before_notify": true, "never": ["returned", "cod"]},
  "changes":   {"delay_s": 10},
  "isolation": {"second_line": "rls", "app_owns_tables": false, "view_security_invoker": true, "app_reads_partitions": false, "elephant": "shared"},
  "personal":  {"name_phone_days": 180, "photo_days": 180},
  "cod":       {"delete_after": "待會計師確認，之前不刪"},
  "backup":    {"days": 35, "redo_deletions_after_restore": true},
  "exit":      {"online_days": 30, "backup_days": 65},
  "db_slots":  16,
  "next_step": "四月切換後每週看主庫最忙一小時的占用。到 75%，或 5/14 前推估六月會超過，就開查詢頁快取（TTL 5 分鐘＋主動作廢）；索引實測剩五成以上時改成升級到 32 個位置。兩種都在 6/18 前五週動工。"
}
```

### 跑出來的結果

```
[reference] 三種流量，最忙的一小時
  流量              主庫占用  查詢頁 p95  被拒  狀態最多晚 分  通知最多晚 分
  平日                   13%       98 ms    0%              0              0
  檔期，現在的客戶       51%       97 ms    0%              0              0
  檔期，加上大象         84%      106 ms    0%              0              0
  索引：Q1 有涵蓋；events 上的索引寫入時算 2.12 個；Q6 每問一次翻 24 份
  到期：每月丟掉一份分割
  每月 資料庫主機兩台 420,000、資料庫儲存 27,616、原始訊息 1,326、簽收照片 24,640、佇列 2,667；合計 476,248
PASS practice-b/reference：79 項檢查，0 項沒過
```

</details>

**解答說明**：以下是組裝時才看得到的五件事。有幾件在前面的章節出現過半邊，另外半邊在別章。

### 一、列級安全會讓涵蓋索引失效

Ch 9 把 `location` 放進索引，查詢頁就不必回主表。Ch 16 開了列級安全，每個查詢會自動多一個條件：`tenant_id = 現在這家店`。

索引裡沒有 `tenant_id`。資料庫找到八筆歷程之後，得回主表看每一筆屬於誰，Ch 9 省下來的八次跳躍全部回來了。拿掉那一欄再跑，檢查台會先印一行提醒，加上大象的占用從 84% 變成 179%。

修法是把 `tenant_id` 也放進 `INCLUDE`。它和 `location` 一樣搭便車，不參與排序，也不影響唯一鍵的意義。

179% 是檢查台的粗略模型：不涵蓋就當成回到現況的 90 毫秒。這件事是不是真的會發生，不能只靠 SQLite，後面用 PostgreSQL 驗證過。

### 二、變更清單的索引，要靠部分索引騰出位置

Ch 9 規劃事件表維持兩個索引，Ch 18 又需要 `(tenant_id, id)`。變成三個，每筆寫入多付一成五（照 Ch 9 的步數換算）。

參考解答把會計的索引改成只收簽收事件。八筆裡有七筆不必動它，寫入時只算 0.12 個，總共 2.12。**三個索引，付兩個多一點的錢。** 代價是會計哪天改問「已退回」，它就幫不上忙。[Ch 24](./24-schema-change-zero-downtime.md) 選了完整的索引，寫入多付一點，換到能問任何狀態；檢查台兩種都放行。

### 三、Q6 翻 24 份，是故意的

Ch 15 和 Ch 18 都提醒過，不帶月份就會翻每一份。直覺的修法是「只看最近兩個月建單的」。檢查台會讓它變紅：

```
  變紅  Q6 只看當月建單的
```

樣本裡有幾件八月建單、十二月才退回的包裹。限定月份，它們就永遠不會出現在變更清單上，而「已退回」正好是大象最在意的狀態（S05-A1）。

那 24 份貴嗎？大象每分鐘問一次，連同翻頁一天約 1,600 個請求，乘上 24 份是 38,400 次索引查找，平均每秒不到一次。Q1 尖峰每秒 271 次，翻 24 份就是每秒 6,500 次。**同一條規則，對 Q1 是事故，對 Q6 是零頭。** 判斷的依據是「多常」，不是「翻幾份」。

如果兩百家店都來每分鐘問一次，一天就是 28.8 萬個請求、691 萬次查找，平均每秒 80 次。那時再考慮一張只留七天的小表。

### 四、每一章都說夠，加起來是 84%

Ch 7 算出加上大象是 77%，那時沒有算佇列表。把六月的樣子合起來：

| 工作 | 要幾個位置 | 占 16 個的 |
|---|---|---|
| 查詢頁，每秒 271 次 × 36 ms | 9.75 | 61% |
| API | 0.43 | 3% |
| 寫事件，三個索引 | 2.21 | 14% |
| 佇列表，每則 6 ms（假設，還沒量） | 0.97 | 6% |
| 合計 | 13.4 | 84% |

佇列多出來的 6% 是 Ch 13 自己算過、也註明過的，但沒有人把它加到 Ch 7 的表上。

84% 還在懸崖前面，p95 只有 106 毫秒，換五個種子落在 100 到 105。所以檢查台讓它過。可是它站在「索引剩四成」上，改成五成：

```
  檔期，加上大象         99%      295 ms    1%              0              0
  ...
  ✗ [容量] 檔期，加上大象：1% 的請求被拒絕
```

Ch 1 的表說「剩五成還撐得住」，那時占用是 83%。現在不成立了，因為後來多加了工作。**這就是為什麼 `next_step` 要寫到日期**：參考解答選擇先不開快取，賭四月有真的數字可看，代價是五月中以前一定要做出下一個決定。兩條路各套進 `design.json` 跑過：開快取降到 67%，換 32 個位置降到 42%。

### 五、匯入改成三個之前，先改變更清單

`workers.import` 從 1 變 3，`changes.delay_s` 就不能是 0。這兩格在 JSON 裡隔了四行，在組織裡隔了兩個人：一個改匯入器，一個管 API。沒有錯誤訊息，模擬的一小時漏 9 筆。寫進同一張上線清單，是最便宜的防線。

### 另一種合理的答案

`practice-b/compact/` 走不同的路，一樣全過：

```
[compact] 三種流量，最忙的一小時
  流量              主庫占用  查詢頁 p95  被拒  狀態最多晚 分  通知最多晚 分
  平日                   11%       86 ms    0%              0              0
  檔期，現在的客戶       43%       89 ms    0%              0              0
  檔期，加上大象         69%       88 ms    0%              0              0
  索引：Q1 有涵蓋；events 上的索引寫入時算 3.00 個；Q6 每問一次翻 1 份
  到期：每晚刪 160 萬筆，照每秒 3,000 筆要 9 分鐘
  快取：命中 26%，每天約 0 人點通知看到舊狀態
```

| | 參考解答 | compact |
|---|---|---|
| 分割 | 照建單月份，24 個月 | 不切，每晚刪一點，13 個月 |
| 每日統計 | 每筆累加、放最後、拆 16 桶 | 每晚重算，後台標明「資料到昨天」 |
| 查詢頁快取 | 先不要 | 現在就開，5 分鐘加主動作廢 |
| 索引剩五成時 | 99%，開始拒絕人 | 81%，照樣過 |
| 每月 | 476,248 | 493,096 |
| 多出來要顧的 | 每月建新分割、檢視表權限 | 一台快取、刪快取失敗的計數 |

compact 每月多花一萬七，買到的是「文彬猜錯也不會垮」。它少了分割、少了桶、少了檢視表，也少了兩種忘記做會出事的例行工作。它的弱點在快取：命中率這裡用 26%，因為 Ch 12 的流量把「收到通知才回來看」的人算進去了，比 Ch 11 的 43% 保守；作廢要是漏了 1%，每天約有一百人看到舊狀態。還有，表不會變小，刪完的空位只能等新資料填。

如果文彬的量測不如預期，或團隊裡沒有人有把握管理分割，我會選 compact。目前寫參考解答那一份，是因為到期資料整份丟掉的好處每個月都拿得到，而快取隨時可以加。這個偏好不強。

### 都過，但貴三倍

`practice-b/pricey/` 把能買的都買了：主庫 32 個位置、大象自己一套資料庫、代管佇列、共用快取，事件留五年，原始訊息留在原處。

```
[pricey] 三種流量，最忙的一小時
  檔期，加上大象         20%       89 ms    0%              0              0
  每月 資料庫主機兩台 840,000、資料庫儲存 123,488、簽收照片 43,760、佇列 5,765、共用快取 26,000、大象自己的資料庫 444,000；合計 1,483,013
PASS practice-b/pricey：80 項檢查，0 項沒過
```

全綠，占用只有 20%，查詢頁比參考解答快 17 毫秒，每月多一百萬。收件人感覺不到那 17 毫秒。

有些人看到 PASS 就停了。**通過只代表不會出事，不代表值得。** 要說服別人選它，得指出哪一條需求只有它做得到。五年的事件、獨立的資料庫，附件和訪談裡都沒有人要求過（S05-A4 要的是證明，不是獨立一套）。

## 在真的 PostgreSQL 上驗證（選配）

SQLite 沒有分割表，也沒有列級安全，前面兩個結論不能只靠它。`practice-b/pg.sql` 是參考解答的 PostgreSQL 版本。這一節需要 Docker Desktop、Colima 或你慣用的容器工具，不在 `run.sh` 裡：

```bash
bash practice-b/pg.sh
```

```
[查詢] 用 app 帳號跑，翻幾份、碰幾頁、走什麼
  Q1 一件的歷程，帶月份   翻 1 份，碰 3 頁，Index Only Scan
  Q1 索引少了 tenant_id 翻 1 份，碰 10 頁，Index Scan
  Q1 忘了帶月份           翻 24 份，碰 49 頁，Index Only Scan
```

前兩行是同一條查詢、同一批資料，只差索引裡有沒有 `tenant_id`。`Index Only Scan` 變成 `Index Scan`，3 頁變 10 頁：八筆事件各回主表一次。解答說明的第一點成立。

另外幾道防線也在上面跑過：

```
[防線]
  同一筆事件換個收到時間再寫一次，多了幾筆：0
  app 設成 6 號店，看得到幾家店的事件：1
  統計檢視表，看得到幾家店：1
  app 直接讀子分割：ERROR:  permission denied for table events_2026_12
  忘了設租戶：ERROR:  unrecognized configuration parameter "app.tenant"
  丟掉最舊的一份之後，剩幾份：23
```

這裡只有 19 萬筆，能證明「走哪條路」，不能證明正式環境要幾毫秒。怎麼把九億筆的舊表換成這個樣子而不停機，是 [Ch 24](./24-schema-change-zero-downtime.md) 的事。

## 測試用例

`practice-b/teeth.py` 把參考解答一次改一處。33 種會出事的要變紅，11 種合理的不同選擇要照樣通過。

```bash
bash practice-b/run.sh      # 約 30 秒，如果有 mine/ 也會一起檢查
```

```
  變紅  唯一鍵只有單號和狀態
  變紅  唯一鍵沒有分割欄位
  變紅  涵蓋索引忘了 tenant_id，列級安全逼它回主表
  變紅  變更清單不等交易結束
  ...
[合理的不同選擇，要照樣通過]
  通過  不拆桶，只把 UPDATE 移到最後
  通過  統計改成每晚重算
  通過  主庫直接換 32 個位置
  通過  用代管佇列，待辦先寫進同一筆交易
  通過  照租戶切 16 份，到期每晚刪
```

第二組和第一組一樣重要。一個會誤殺合理答案的檢查器，很快就會被大家想辦法繞過。

拿你自己的 `mine/` 至少試這幾種：

| 改什麼 | 預期 | 說明 |
|---|---|---|
| 不改 | PASS，結束碼 0 | 正常情況 |
| `workers.import` 改成 1 | 六月晚超過兩小時 | Ch 13 的「拆開是必要的，但不夠」 |
| 唯一鍵拿掉 `occurred_at` | 吃掉 80 筆正常資料 | 鍵太粗，第二次配送被當成重複，而且寫入時不會報錯 |
| `exit.backup_days` 改成 30 | 實際要第 63 天 | 承諾做不到的事 |
| `cod.delete_after` 填 1825 | 變紅 | 五年可能剛好對，但那是會計師的答案，不是你的 |
| 刪掉 `design.json` 的最後一個大括號 | 不是合法的 JSON | 非法輸入 |

### 它看不到什麼

```
[它看不到的]
  看不到  next_step 寫「75% 時開會討論 30 分鐘，看大家的意見再說」
  看不到  發送開到 20 個工作者（供應商每秒收得下幾則，沒有人問過）
  看不到  姓名電話只留 1 天（客服第二天就找不到人）
```

第一項有數字、字數也夠，但沒有說做什麼。第二項在模型裡跑得更快，因為模型假設供應商吃得下。第三項最安全、也最沒用。三項都要靠人讀：阿倫、阿倫和供應商、宜蓁。

`isolation` 那幾格還有一個更根本的限制：它們是你說的，檢查台沒有去看正式環境有沒有真的建政策。Ch 16 的體檢 SQL 才看得到。

## PO 與 CTO 怎麼用這份設計

| 角色 | 用它做什麼決定 | 會議上可以問的一句話 |
|---|---|---|
| PO | 哪些畫面可以晚一天，換掉整套機制 | 「後台統計如果改成昨天的數字，哪一家店會打電話來？」 |
| CTO | 兩份都過的設計，選哪一份；哪些改動有先後順序，最晚要同一天上線 | 「這兩個決定是不是互相假設對方不會變？」 |

PO 那一句很值錢。如果沒有人在意即時統計，拆桶、檢視表、`security_invoker` 三樣東西可以一起消失。工程師會自己想辦法把它做好，不會自己提議不要做。

CTO 那一句問的是接縫。九章的決定由不同的人負責時，沒有人會主動發現索引和列級安全打架，兩邊的測試各自都是綠的。

## 延伸挑戰（加分）

- **拿掉第三個索引**：用觸發器維護一張只留七天的 `changes` 小表，讓 Q6 改查它。先算清楚：少了一個索引，多了一張表的寫入，哪個便宜？客戶停機八天再回來問，要回什麼？
- **第二個大象**：`flow.py` 用的是 `case.ELEPHANT`。在 `rates()` 裡把大象的量乘二，兩份設計哪一份先垮？先猜。
- **寫一條新規則**：讓檢查台擋下「姓名電話只留 1 天」。門檻可以用 `ch17/ticket_age.csv` 算。加進 `teeth.py`，並確認 90 天不會被誤殺。
- **自己的系統**：挑兩個最近三個月由不同人做的資料決定，各寫一句「它假設什麼不變」。有沒有一句正好被另一個改掉？

## 自我檢核

- [ ] 不看解答，說出列級安全為什麼會影響涵蓋索引，以及怎麼從查詢計畫看出來
- [ ] 解釋同樣是「翻 24 份」，為什麼 Q1 不行、Q6 可以，並各給一個數字
- [ ] 說得出自己的設計在索引剩五成時會怎樣，以及幾月幾日前要做下一個決定
- [ ] 指出三個最晚要同一天上線的改動，並說出順序反過來會看到什麼（或看不到什麼）
- [ ] 能說出自己的設計和參考解答、compact 的差異，並解釋各自取捨
- [ ] 有人拿一張很漂亮的延遲表給你看，你會接著問哪三個圖上沒有的問題？

資料這一側有了一份站得住的設計，它的邊緣還是模糊的。大象每分鐘會來問 Q6，但對方收到的欄位叫什麼、錯誤長什麼樣子、時間帶不帶時區，都還沒有答應過任何人。

→ [Ch 18 — API 契約：錯誤、分頁、冪等與限流都是產品決定](./18-api-contract.md)

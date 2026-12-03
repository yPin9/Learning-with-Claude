# Ch 38 — 選修 B：讀懂產品數據

> **目標**：在合成的事件資料庫上讀懂 PM 每週會收到的四種表：漏斗（funnel）、同期群留存（cohort retention）、DAU/MAU（日活躍／月活躍使用者，比值叫黏著度 stickiness）、每週轉換率（conversion rate）。你會用同一個問題算出事件、session、使用者三種分母的轉換率，看到一個超過 100% 的「篩選使用率」；把六個都可能被叫成「手機轉換率」的數字一一對到它們真正回答的問題；用 Wilson、Newcombe 信賴區間（confidence interval）與卡方檢定（chi-square test）判斷一週的變化是不是雜訊，並親手拆掉一個很像真的故事（「App 5.4.0 上線，轉換掉了」）。最後寫出一段提示詞：請 Claude 解讀任何一張表之前，先交出「分母與期間卡」。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15、sqlite3 3.51.0（`/usr/bin/sqlite3`）。作者寫這一章**沒有呼叫模型**，也不引用模型輸出；第六節給讀者的 `claude -p` 指令作者未實跑，LAB 裡沒有它的凍結輸出。所有數字來自 `data/events.db`（**合成資料**：`scripts/gen_events.py` 用固定 seed 20261202 產生，36 家虛構租戶，不來自任何真實系統）；查詢輸出凍結在 `runs/ch38_queries/`（2026-12-03，確定性的 SQL 與腳本），基準數字見 KEY_NUMBERS §B、§B2（來源是 `artifacts/baseline_numbers.json`，由 `scripts/trace.py metrics --write-baseline` 從 `sql/` 重算產生）。指令都在 `ai/ai_pm/lab/` 底下執行；會產生新檔的放在 `W=/tmp/aipm/ch38`。

## 為什麼需要這個？

試點（[Ch 27](./27-pilot-plan.md)）開始之前，主管要一份「現況一頁」：手機轉換率多少、新使用者留不留得住、上個月有沒有變差。你在週會上問了三個人，拿到三個手機轉換率：51.4%、54.0%、72.4%。三個人都說自己算的是「手機轉換率」，三個人的 SQL 都沒有錯。

同一場會上，工程師指著每週報表說：「11 月第一週轉換率掉了 5.5 個百分點，信賴區間不含 0。那週剛好是手機 App 5.4.0 上線，要不要先退版？」

這兩件事 PM 都得當場回答，而且要回答得出「為什麼」：

- 三個數字裡哪一個是指標字典的 MET-15？另外兩個回答的是什麼問題？
- 掉 5.5 個百分點是真的變了，還是一週的起伏？就算是真的，跟 5.4.0 有沒有關係？
- 拿這些表去問 Claude「幫我看看有什麼發現」，它會不會也把三個數字混在一起講？

這一章交出三樣東西：讀四種表時要先問的問題清單、判斷變化是不是雜訊的做法（附一支現成的腳本），以及一段讓 Claude 先講清楚分母與期間、再講結論的提示詞。

## 先建立直覺：便利商店店長看來客數

便利商店店長每天看兩個數字：自動門響了幾次，和收銀機刷了幾筆。他很早就學會兩件事。第一，「來客 300 人次」不是「300 個人」：住對面的熟客早上買咖啡、中午買便當、晚上買啤酒，一個人算三次。第二，颱風天來客掉一半，他不會因此改下週的進貨量，因為一天不代表趨勢。

```
  便利商店店長                                   預約系統的 PM
  ────────────                                   ─────────────
  自動門響一次算一次（人次）                     事件列數：booking_page_viewed 送一次算一列
  熟客一天來三次只算一人（人數）                 使用者層級：期間內進過預約頁的人
  一次進店是一次成交機會                         session：一次進預約頁到離開
  「成交率」先問分母是人次還是人數               轉換率先問分母是事件、session 還是使用者
  颱風天來客掉一半，不改進貨                     一天、一週掉了，先看區間，再決定要不要找原因
  平日跟平日比，不拿週日跟週一比                 DAU 要說含不含週末；比較的兩段要同樣天數
```

這個類比在三個地方失準：

1. **店長知道那天有颱風**。原因看得見，所以他知道那天不算數。產品數據的起伏大多沒有颱風可以指，人會自己找一個（例如「那週剛好上了新版」）。區間的用處是在找原因之前，先判斷有沒有東西要找。
2. **便利商店的客人大多是匿名的**，人數本來就數不到，店長沒得選。我們有 `user_id`，三種單位都算得出來，挑哪一種是我們的責任，而且選錯了也沒有人會攔下來。
3. **店門口的感應器不會一次響兩聲**，App 的埋點會。[Ch 19](./19-event-spec.md) 看過手機 5.4.0 把 `room_filter_used` 送兩次；事件列數連「人次」都當不了。

## 橋接：財報上的 DAU/MAU 與每週漏斗復盤

> 這一節的機制在 [產業分析 Ch 24](../../soft_skills/industry_analysis/24-industry-kpis.md) 的「網路平台 / 廣告」與 [Threads 分潤工作流](../../passive_income_with_ai/threads_shopee_affiliate/workflow.md) 的「4. 自我迭代（每週／每月）」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：**手上有事件資料時，分母與期間怎麼選、怎麼寫清楚**，以及一個數字的變化要多大才值得追。

兩個舊章節各給了一塊：產業分析 Ch 24 從財報讀者的角度定義 MAU、DAU 與 DAU/MAU 黏著度，用的是公司公布好的數字；Threads 工作流每週依觸及、點擊、轉換找出漏斗卡在哪一關，用的是平台後台給的觸及、點擊數。兩邊的分母都是別人定好的。本課自己有事件資料，分母由 PM 定，這正是數字開始互相打架的地方。本課內的前情：[Ch 18](./18-metrics-dictionary.md) 定義了 MET-12、MET-15 的分子分母，[Ch 9](./09-cost-per-successful-task.md) 用過 `scripts/ci.py` 的 Wilson 區間，[Ch 27](./27-pilot-plan.md) 講過設計效應。

## 一、同一個問題，三種單位

本章用到的 `sql/` 檔與 `ci.py` 的輸出都凍結在 `runs/ch38_queries/`；第五節的四段行內查詢沒有凍結檔，直接重跑核對。想一次核對全部凍結檔，跑那個目錄 `MANIFEST.json` 裡 `reproduce` 欄的指令（`scripts/freeze_sql.py --check`，只重跑比對、不寫檔；它寫死用 macOS 的 `/usr/bin/sqlite3`，其他系統改用各節的單支指令）。作者 2026-12-03 跑的結果是 11 支全部 OK。

問題是「進了預約頁的，有多少訂成了」。[sql/ch38_event_vs_user_level.sql](./lab/sql/ch38_event_vs_user_level.sql) 用三種單位各算一次：

```bash
sqlite3 -header -column data/events.db < sql/ch38_event_vs_user_level.sql
```

```
question              level    numerator  denominator  pct  
--------------------  -------  ---------  -----------  -----
conversion            event    6293       9599         65.6 
conversion            session  6019       9599         62.7 
conversion            user     1235       1443         85.6 
step2_mobile_2026-09  event    813        997          81.5 
step2_mobile_2026-09  session  800        997          80.2 
step2_mobile_2026-10  event    796        944          84.3 
step2_mobile_2026-10  session  774        944          82.0 
step2_mobile_2026-11  event    1363       941          144.8
step2_mobile_2026-11  session  761        941          80.9 
```

前三列是同一份資料、同一個問題的三個答案：

- **event 65.6%**：`booking_created` 的列數除以 `booking_page_viewed` 的列數。一個 session 訂錯房、取消、再訂一次，分子算兩次。所以它比 session 版高。
- **session 62.7%**：有訂成的 session 除以進頁的 session。這是 MET-12（KEY_NUMBERS §B：6019／9599），回答「一次進來，訂成的機會多大」。
- **user 85.6%**：三個月裡至少訂成一次的人，除以至少進過一次預約頁的人。這是便利商店的「人數」，回答「這三個月，用過的人裡有多少人曾經訂成」。期間拉長通常會變高：同一個人進來二十次，只要成功一次就算成功。

三個數字沒有一個是錯的，錯的是把其中一個貼上另一個的名字。PM 的規則：**轉換率一律附上單位與期間**，寫「62.7%（session，2026-09-01～11-30）」，不寫「62.7%」。

下半段是失敗示範。漏斗第 2 步「用了篩選」，如果用事件列數除以進頁 session 數，11 月的手機是 **144.8%**：篩選事件比進頁的 session 還多。這是 [Ch 19](./19-event-spec.md) 的埋點錯誤，11-02 起手機 App 5.4.0 每次篩選送兩筆（`sql/dq_duplicate_events.sql` 找到 594 筆多出來的列，KEY_NUMBERS §B2）。用 session 數算，11 月是 80.9%，和 9、10 月的 80.2%、82.0% 差不多。

144.8% 一眼看得出不對。危險的是沒超過 100% 的那些：11 月以前的事件版和 session 版只差兩個百分點左右，看起來都「合理」，所以沒有人會去追。如果那個埋點錯誤只讓一小部分事件重送，事件版的篩選率會溫和地往上走，報表上看起來就是一個漂亮的上升。

## 二、漏斗：嚴格、寬鬆、事件列數

[sql/funnel.sql](./lab/sql/funnel.sql) 把四步漏斗算成三種版本，放在同一張表上對照：

```bash
sqlite3 -header -column data/events.db < sql/funnel.sql
```

```
device  step  name                    strict_n  strict_pct_of_top  strict_pct_of_prev  loose_n  loose_pct_of_top  raw_event_rows
------  ----  ----------------------  --------  -----------------  ------------------  -------  ----------------  --------------
all     1     booking_page_viewed     9599      100.0                                  9599     100.0             9599          
all     2     room_filter_used        8028      83.6               83.6                8028     83.6              8775          
all     3     booking_form_submitted  5723      59.6               71.3                6080     63.3              6644          
all     4     booking_created         5667      59.0               99.0                6019     62.7              6293          
mobile  1     booking_page_viewed     2882      100.0                                  2882     100.0             2882          
mobile  2     room_filter_used        2335      81.0               81.0                2335     81.0              2972          
mobile  3     booking_form_submitted  1402      48.6               60.0                1501     52.1              1683          
mobile  4     booking_created         1383      48.0               98.6                1480     51.4              1556          
（略：web 四列，全文在 runs/ch38_queries/funnel.txt）
```

讀漏斗的四個問題：

1. **每一步的分母是什麼？** `strict_pct_of_prev` 是「上一步的人裡有多少走到這一步」，`strict_pct_of_top` 是「進頁的人裡有多少走到這一步」。前者找卡在哪一關，後者給整體轉換。
2. **要不要求順序？** 嚴格版要每一步都發生、而且不早於前一步；沒用篩選、直接送出的 session 在第 2 步就掉出去了，所以嚴格版第 4 步是 5667，寬鬆版是 6019。如果產品本來就允許跳過篩選，嚴格版會低估轉換；如果你想知道「照設計的路走」的人表現如何，嚴格版才是對的。兩個都對，要寫明用哪一個。
3. **最大的掉落在哪一關？** 手機從篩選到送出只剩 60.0%，桌機是 75.9%（web 那幾列在全文裡）。送出到建立兩邊都在 99% 左右。手機的問題在填表，不在送出之後。這正是 [Ch 12](./12-insights-problem-statement.md) 的 INS-01 引用的那一步，也是「一句話」功能想省掉的那一段。
4. **`raw_event_rows` 能不能當漏斗？** 不能。手機第 2 步的事件列數 2972 比第 1 步的 2882 還多，漏斗的寬度往下變寬了。`funnel.sql` 的檔頭列了事件列數比 session 多的三個原因：重送表單、重訂，以及 5.4.0 的重複事件；第 2 步多出來的主要是最後一個。

## 三、比例指標的分母：六個「手機轉換率」

回到週會上的三個數字。[sql/ch38_ratio_denominator.sql](./lab/sql/ch38_ratio_denominator.sql) 把六種都可能被叫成「手機轉換率」的算法並排：

```bash
sqlite3 -header -column data/events.db < sql/ch38_ratio_denominator.sql
```

```
variant                        numerator  denominator  pct 
-----------------------------  ---------  -----------  ----
A session（MET-15）            1480       2882         51.4
B event                        1556       2882         54.0
C user（手機訂成）             623        861          72.4
D user_any（任何裝置訂成）     767        861          89.1
E share（手機占訂成 session）  1480       6019         24.6
F wrong（分子手機、分母全部）  1480       9599         15.4
對照：桌機 session             4539       6717         67.6
```

逐列對到它回答的問題：

| 列 | 回答的問題 | 能不能叫「手機轉換率」 |
|---|---|---|
| A 51.4% | 一次用手機進頁，訂成的機會多大 | 能，這就是 MET-15（KEY_NUMBERS §B：1480／2882） |
| B 54.0% | 手機的建立事件和進頁事件的列數比 | 不能，重訂會讓分子算兩次 |
| C 72.4% | 三個月用手機進過頁的人，有多少曾用手機訂成 | 要改名「手機使用者的訂成率（三個月）」 |
| D 89.1% | 同上，但在電腦上訂成也算 | 不能，它量的是「人有沒有訂成」，和手機好不好用無關 |
| E 24.6% | 訂成的 session 裡，手機占多少 | 不能，這是占比，分母是全部訂成的 session |
| F 15.4% | （沒有意義） | 真的算錯：分子是手機，分母是所有裝置，兩邊不同母體 |

週會上的三個數字是 A、B、C。只有 A 能拿去跟指標字典的目標比，也只有 A 能和桌機的 67.6% 直接比較（兩邊都是 session）。

比例指標的分母有兩種錯法。F 是真的錯：分子和分母不是同一群東西，任何數字都算得出來，但沒有一個問題的答案是它。B～E 是另一種錯：算法沒錯，錯在貼上了別人的名字。第二種比第一種常見，也比第一種難抓，因為每一支 SQL 單獨審查都會通過。

檢查一個比例的三個問題：

1. 分子比分母多了哪些條件？轉換率只多一個「結果」（A：手機 session 裡**訂成的**）；占比只多一個「屬性」（E：訂成的 session 裡**用手機的**）；F 兩個都多了，既不是轉換率也不是占比。
2. 分子和分母數的是同一種東西嗎？（B 數事件、E 數 session，C 和 D 數人）
3. 期間一樣長嗎？（C、D 是三個月累積，A 每週也能算；拿 C 的三個月去和 A 的一週比，C 幾乎一定比較高）

## 四、活躍與留存：定義決定數字

### DAU/MAU：那個月有幾天？

```bash
sqlite3 -header -column data/events.db < sql/dau_mau.sql
```

```
month    mau  avg_dau_all_days  avg_dau_weekdays  dau_mau_all_days  dau_mau_weekdays  registered_users
-------  ---  ----------------  ----------------  ----------------  ----------------  ----------------
2026-09  927  85.7              114.9             0.092             0.124             1833            
2026-10  945  88.5              122.0             0.094             0.129             1952            
2026-11  995  89.9              125.2             0.09              0.126             2035            
```

同一個月的黏著度有兩個：每天都算進平均是 0.092，只平均平日是 0.124。B2B 的會議室預約週末幾乎沒人用，把週末的 0 算進去，平均 DAU 就被拉低。兩個都對，報表上要寫是哪一個；跨月比較時兩個月要用同一種。

這裡還有兩個定義藏在 SQL 檔頭裡：「活躍」是至少開過一次預約頁（不是登入、不是訂成），黏著度的分母是 MAU（當月有活躍的人），不是註冊人數。9 月 MAU 927、註冊 1,833，把註冊人數當分母會得到一個低很多的數字。

**為什麼不拿消費型產品的 DAU/MAU 來比？** 產業分析 Ch 24 列的是社群平台的黏著度。社群產品的使用者每天都有理由回來；會議室預約是工作需要才用的工具，不需要開會的日子不來是正常使用。拿社群的標準來看，這個產品永遠「不黏」，但那是問錯了問題。對這種產品，「需要訂房的時候有沒有用我們、用了有沒有訂成」比每天回不回來重要。

### 同期群留存：小同期群、NULL 不是 0

```bash
sqlite3 -header -column data/events.db < sql/cohort_retention.sql
```

```
cohort_week  cohort_size  w0    w1    w2    w4    w8  
-----------  -----------  ----  ----  ----  ----  ----
2026-08-31   14           92.9  64.3  14.3  28.6  21.4
2026-09-07   11           90.9  27.3  27.3  27.3  0.0 
2026-09-14   60           81.7  35.0  25.0  23.3  20.0
2026-09-21   23           87.0  17.4  8.7   13.0  13.0
2026-09-28   18           66.7  22.2  16.7  5.6       
（略：2026-10-05～11-30 的 9 列，全文在 runs/ch38_queries/cohort_retention.txt）
```

一列是一群同一週註冊的人，往右是註冊後第 0、1、2、4、8 週「當週有開過預約頁」的比例。讀這張表的四件事：

1. **先看 `cohort_size`**。同期群多半只有一二十人，最大的 60 人，最後一群只有 3 人。14 人的同期群，一個人回不回來就是 7 個百分點。2026-09-07 那一群的 w8 是 0.0，是 11 個人裡沒有一個在第 8 週回來，不是「新使用者兩個月後全部流失」。
2. **留存曲線可以往上走**。2026-08-31 那一群的 w2 是 14.3、w4 是 28.6。這張表用的定義是「第 k 週**當週**有沒有回來」，不是「第 k 週**或之後**有沒有回來」；後者一定不會往上走。換定義，同一份資料的曲線形狀就變了。分析工具會把這類定義做成選項（Mixpanel 的文件列了 ‘On’、‘On or After’ 等幾種，見延伸閱讀），讀別人的留存圖先問是哪一種。
3. **空白和 0 不一樣**。2026-09-28 那一群的 w8 是空的：資料只到 11-30，那群人的第 8 週還沒走完，觀察不到。把空白當 0，最近的同期群全部會像是流失了。
4. **第一列和最後一列是不完整的**。2026-08-31 那一週只有 9/1 之後註冊的人（9/1 是星期二），2026-11-30 那一群只有一天。

## 五、變化是不是雜訊

工程師說的「掉了 5.5 個百分點，區間不含 0」，來自 [scripts/ci.py](./lab/scripts/ci.py)。它跑 `sql/weekly_conversion_ci.sql` 取每週的分子分母，再算三件事：每週的 Wilson 區間、相鄰兩週差距的 Newcombe 區間、各週是否一樣的卡方檢定。

```bash
uv run python scripts/ci.py
```

```
# 每週預約轉換率（session 計）與 95% 區間；z = 1.96；來源 sql/weekly_conversion_ci.sql
week_start  days sessions  conv conv_pct         normal         wilson    寬度pp
2026-08-31     6      550   331     60.2   56.1–64.3     56.0–64.2       8.2
（略：09-07～10-19 的 7 週）
2026-10-26     7      767   509     66.4   63.0–69.7     62.9–69.6       6.7
2026-11-02     7      729   444     60.9   57.4–64.4     57.3–64.4       7.1
（略：11-09、11-16 兩週；全文在 runs/ch38_queries/ci.txt，--json 版在 ci_json.txt）
2026-11-23     7      800   526     65.8   62.5–69.0     62.4–69.0       6.6
2026-11-30     1      166    96     57.8   50.3–65.3     50.2–65.1      14.9

# 相鄰兩週的差距（後一週 − 前一週，百分點）與 Newcombe 95% 區間
from        to          diff_pp              區間  跨過 0？
2026-08-31  2026-09-07      0.1    -5.4–5.7      是（分不出）
2026-09-07  2026-09-14     -1.1    -6.2–4.0      是（分不出）
2026-09-14  2026-09-21      6.4     1.6–11.3     否（不像雜訊）
（略：09-21～10-26 的 5 列，都是「是」）
2026-10-26  2026-11-02     -5.5   -10.3–-0.6     否（不像雜訊）
2026-11-02  2026-11-09      1.9    -3.1–6.9      是（分不出）
2026-11-09  2026-11-16     -2.1    -7.0–2.9      是（分不出）
2026-11-16  2026-11-23      5.0     0.2–9.8      否（不像雜訊）
2026-11-23  2026-11-30     -7.9   -16.2–0.1      是（分不出）

相鄰比較 13 次，區間不含 0 的 3 次；就算轉換率完全沒變，95% 區間平均也會有 0.65 次不含 0。
滿 7 天的 12 週合併轉換率 63.0%；卡方同質性 χ² = 19.49（df = 11），p = 0.0529
```

### 先讀整張表，再讀那一列

工程師的那一列是真的：11-02 那週比前一週低 5.5 個百分點，區間 [−10.3, −0.6] 不含 0。但只看那一列會漏掉三件事：

1. **它是 13 次比較裡的一次**。每一次比較都有 5% 的機會在「什麼都沒變」時也不含 0，13 次平均會出現 0.65 次。實際出現 3 次，比 0.65 多，但三次方向不一（+6.4、−5.5、+5.0），而且相鄰比較共用同一週，不是 13 次獨立的機會。
2. **整體檢定在邊界上**。卡方檢定問的是「12 個完整週的轉換率是不是同一個數」，p = 0.0529。這不夠說「各週不一樣」，也不夠說「各週一樣」。能寫的結論是「分不出」，不是「都是雜訊」。
3. **區間把每個 session 當獨立樣本**。同一個人、同一家公司的 session 彼此相關（行政代訂、公司的會議文化），真正的不確定性比表上大。這就是 [Ch 27](./27-pilot-plan.md) 的設計效應：有效樣本比筆數少，區間該更寬。`ci.py` 的檔頭也寫了這個限制。

最後一週只有一天（11-30），區間寬 14.9 個百分點，是其他週的兩倍。那是本章的颱風天，下面會看到它還有一個合成資料特有的原因。

### 拆一個很像真的故事：5.4.0 讓轉換掉了？

故事是這樣的：11-02 手機 App 5.4.0 開始推送，同一週轉換率掉了 5.5 個百分點，區間不含 0。時間對得上，方向也對。按裝置與版本拆開那兩週：

```bash
sqlite3 -header -column data/events.db <<'SQL'
WITH s AS (
  SELECT json_extract(props, '$.session_id') AS sid,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN json_extract(props, '$.device') END) AS device,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN json_extract(props, '$.app_version') END) AS ver,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN ts END) AS vts,
         MAX(name = 'booking_created') AS created
  FROM events WHERE name IN ('booking_page_viewed', 'booking_created') GROUP BY sid
)
SELECT date(vts, '-6 days', 'weekday 1') AS week_start, device, ver AS app_version, COUNT(*) AS sessions,
       SUM(created) AS converted, ROUND(100.0 * SUM(created) / COUNT(*), 1) AS conv_pct
FROM s WHERE date(vts, '-6 days', 'weekday 1') IN ('2026-10-26', '2026-11-02')
GROUP BY week_start, device, ver ORDER BY device, week_start, ver;
SQL
```

```
week_start  device  app_version  sessions  converted  conv_pct
----------  ------  -----------  --------  ---------  --------
2026-10-26  mobile  5.3.2        213       123        57.7    
2026-11-02  mobile  5.3.2        112       51         45.5    
2026-11-02  mobile  5.4.0        104       46         44.2    
2026-10-26  web     2026.10      550       384        69.8    
2026-10-26  web     2026.11      4         2          50.0    
2026-11-02  web     2026.11      513       347        67.6    
```

手機確實掉了很多（57.7% 到四成五左右），桌機只小降。但 11-02 那週**還沒更新、仍在用 5.3.2 的手機**也掉到 45.5%，和 5.4.0 的 44.2% 差不多。如果是新版造成的，舊版不該跟著掉。資料本身就不支持這個故事。

合成資料還有一個真實產品沒有的好處：我們看得到產生器怎麼寫。版本在產生器裡只出現在這幾行：

```bash
grep -n "app_version\|app_update" scripts/gen_events.py
```

```
257:            app_update = dt.date(2026, 11, 2) + dt.timedelta(
（略：261、408 兩行，把欄位傳下去）
429:            ver = "5.4.0" if t0.date() >= u.app_update else "5.3.2"
（略：432 一行，同上）
742:                if ev[4] == "room_filter_used" and p.get("device") == "mobile" and p.get("app_version") == "5.4.0":
```

第 257 行是每個人哪天更新（從 11-02 起分批），第 429 行決定 session 標哪個版本，第 742 行是唯一的效果：多送一筆 `room_filter_used`。產生器裡沒有任何一行讓 5.4.0 改變使用者訂不訂得成。把這個訊號關掉重產一份資料庫，`ci.py` 的輸出一個字都不變：

```bash
W=/tmp/aipm/ch38; mkdir -p $W
uv run python scripts/gen_events.py --out $W/events_nodup.db --off mobile_dup | grep -E '"events"|content_sha256'
uv run python scripts/ci.py --db $W/events_nodup.db | diff - runs/ch38_queries/ci.txt && echo "ci.py 輸出逐字相同"
```

```
  "events": 37010,
 "content_sha256": "39a995c5b2f1101ff22fbe0d9aa244935c8dd40315ac5df7caaeb68a34db4a16",
ci.py 輸出逐字相同
```

事件少了 594 列（37,604 → 37,010，就是那些重複的篩選事件），每週轉換率完全一樣。這證明的是「重複事件碰不到 session 層級的轉換」；「5.4.0 沒有改變行為」的證據是上面那幾行原始碼。真實產品沒有原始碼可以讀，你能做的是上一段那種拆法：找一個「如果故事是真的，應該不一樣」的對照組（還沒更新的人），看它是不是也一樣。

那手機在 11 月到底有沒有變差？換成月看：

```bash
uv run python - <<'EOF'
import sqlite3, sys
sys.path.insert(0, "scripts")
from ci import newcombe_diff, wilson
SQL = """
WITH s AS (
  SELECT json_extract(props, '$.session_id') AS sid,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN json_extract(props, '$.device') END) AS device,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN ts END) AS vts,
         MAX(name = 'booking_created') AS created
  FROM events WHERE name IN ('booking_page_viewed', 'booking_created') GROUP BY sid
)
SELECT strftime('%Y-%m', vts), COUNT(*), SUM(created) FROM s
WHERE device = 'mobile' AND vts IS NOT NULL GROUP BY 1 ORDER BY 1
"""
con = sqlite3.connect("file:data/events.db?mode=ro", uri=True)
rows = con.execute(SQL).fetchall()
for m, n, k in rows:
    lo, hi = wilson(k, n, 1.96)
    print(f"{m} 手機 {k}/{n} = {100*k/n:.1f}%  Wilson [{100*lo:.1f}, {100*hi:.1f}]")
(_, n1, k1), (_, n2, k2) = rows[1], rows[2]
d, lo, hi = newcombe_diff(k1, n1, k2, n2, 1.96)
print(f"11 月 − 10 月：{100*d:+.1f} 個百分點，Newcombe 95% [{100*lo:.1f}, {100*hi:.1f}]")
EOF
```

```
2026-09 手機 512/997 = 51.4%  Wilson [48.3, 54.4]
2026-10 手機 509/944 = 53.9%  Wilson [50.7, 57.1]
2026-11 手機 459/941 = 48.8%  Wilson [45.6, 52.0]
11 月 − 10 月：-5.1 個百分點，Newcombe 95% [-9.6, -0.6]
```

區間又不含 0。但這是我們**看過資料之後**才挑出來的切法：先看到整體掉、再拆裝置、再挑月份。能切的方式很多（裝置 × 月份 × 角色 × 租戶……），切得夠多，總有幾格「不像雜訊」。這份資料的產生器沒有刻意放任何在 11 月改變手機轉換的訊號（[data/README.md](./lab/data/README.md) 的訊號表）；但月與月之間的使用者組成、會議室擁擠程度本來就會變，11 月底還有下一段會看到的邊界效應。這一格是事後挑出來的切片，不是發現。它能當假設寫進下一期要看的清單，事前寫好要比什麼，再用新的資料驗。

### 颱風天：一天的數字

平日的單日轉換率，最低和最高各兩天：

```bash
sqlite3 -header -column data/events.db <<'SQL'
WITH s AS (
  SELECT json_extract(props, '$.session_id') AS sid,
         MIN(CASE WHEN name = 'booking_page_viewed' THEN ts END) AS vts,
         MAX(name = 'booking_created') AS created
  FROM events WHERE name IN ('booking_page_viewed', 'booking_created') GROUP BY sid
),
d AS (
  SELECT date(vts) AS day, COUNT(*) AS sessions, SUM(created) AS converted
  FROM s WHERE vts IS NOT NULL AND strftime('%w', vts) NOT IN ('0', '6') GROUP BY day
),
r AS (SELECT *, RANK() OVER (ORDER BY 1.0 * converted / sessions) AS lo_rank,
                RANK() OVER (ORDER BY 1.0 * converted / sessions DESC) AS hi_rank FROM d)
SELECT CASE WHEN lo_rank <= 2 THEN '最低' ELSE '最高' END AS which, day, sessions, converted,
       ROUND(100.0 * converted / sessions, 1) AS conv_pct, (SELECT COUNT(*) FROM d) AS weekdays
FROM r WHERE lo_rank <= 2 OR hi_rank <= 2 ORDER BY conv_pct;
SQL
```

```
which  day         sessions  converted  conv_pct  weekdays
-----  ----------  --------  ---------  --------  --------
最低   2026-09-08  130       69         53.1      65      
最低   2026-09-28  138       77         55.8      65      
最高   2026-10-30  135       99         73.3      65      
最高   2026-10-16  111       83         74.8      65      
```

同一個產生器、同一組機率，65 個平日的單日轉換率最低 53.1%、最高 74.8%。一天只有一百多個 session，單日數字本來就跳得比週大；用單日數字設警報（例如掉 5 個百分點就響），會常常被這種起伏觸發。

最後那一天（11-30）還有一個原因，和樣本小無關。按建立的週，數預約是訂當天、1～6 天後還是 7 天以後：

```bash
sqlite3 -header -column data/events.db <<'SQL'
SELECT date(created_ts, '-6 days', 'weekday 1') AS created_week, COUNT(*) AS bookings,
       SUM(julianday(date(start_ts)) - julianday(date(created_ts)) = 0) AS same_day,
       SUM(julianday(date(start_ts)) - julianday(date(created_ts)) BETWEEN 1 AND 6) AS days_1_6,
       SUM(julianday(date(start_ts)) - julianday(date(created_ts)) >= 7) AS days_7_plus
FROM bookings WHERE created_ts >= '2026-11-02' GROUP BY created_week;
SQL
```

```
created_week  bookings  same_day  days_1_6  days_7_plus
------------  --------  --------  --------  -----------
2026-11-02    466       150       231       85         
2026-11-09    477       159       254       64         
2026-11-16    480       140       285       55         
2026-11-23    545       137       391       17         
2026-11-30    101       101       0         0          
```

產生器只模擬到 11-30，超過期末的日期不能訂（`scripts/gen_events.py` 的 `pick_day` 只接受 `day <= self.end`），想訂太遠的人會被改成訂比較近的日子。11-23 那週「7 天以後」只剩 17 筆，多出來的擠進了 1～6 天；11-30 那天每一筆都只能訂當天，晚上才進來的人能選的時段所剩無幾。這是合成資料的邊界效應，而且往回影響到最後一兩週。真實資料也有對應的東西：期末那幾天建立的預約還沒到開會時間，報到、取消、幽靈預約都還沒發生，把「還沒發生」算成「沒有幽靈」，幽靈預約率就會偏低。**最後一個不完整的期間，不拿來和完整的期間比。**

## 六、請 Claude 解讀表之前：先交「分母與期間卡」

把一張表貼給 Claude 問「有什麼發現」，它一定答得出來。問題是你不知道它把 65.6% 當成哪一種轉換率、把 0.092 當成含不含週末。前面五節的錯，每一個都可以發生在 Claude 身上：它沒看到 SQL，就只能猜分母。

做法是把「解讀」拆成兩步，第一步只准講定義：

```bash
W=/tmp/aipm/ch38; mkdir -p $W/read
cp sql/dau_mau.sql runs/ch38_queries/dau_mau.txt $W/read/
cd $W/read
claude -p "$(cat <<'EOF'
這個目錄有 dau_mau.txt（查詢輸出）與 dau_mau.sql（產生它的查詢）。先不要解讀。
第一步：替每一個數字欄位寫一列「分母與期間卡」：單位（事件／session／使用者／天）、分子、分母、
期間（起訖日、含不含週末）、篩選條件、你是從 SQL 的哪一行看出來的。SQL 裡看不出來的寫「看不出來」，不要猜。
第二步：卡片寫完，才用三句話說這張表能告訴 PM 什麼、不能告訴什麼。
EOF
)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence \
  --max-turns 4 --output-format json --tools "Read" < /dev/null > out.json
cd -   # 回到 lab
```

這是配方 P 只開 `Read` 的寫法，和 [Ch 20](./20-cold-read.md) 的冷讀一樣把結果寫在回覆裡，所以不需要 `acceptEdits`（Ch 20 的指令多帶了 `--permission-mode acceptEdits` 與 `--allowedTools`，只開 `Read` 時用不到）；只開 `Read` 時 Claude 不能列目錄，所以提示詞要寫出兩個檔名。**作者沒有跑這段指令（未實跑），LAB 裡也沒有它的凍結輸出**；你跑出來的內容每次都會不同，要檢查的是它的卡片對不對。下面是作者（寫這門課的 Claude）依 `sql/dau_mau.sql` 的檔頭註解與查詢本身填的參考答案，不是模型輸出：

| 欄位 | 單位 | 分子 | 分母 | 期間 | 看哪裡 |
|---|---|---|---|---|---|
| `mau` | 使用者 | 當月至少開過一次預約頁的人數 | （不是比例） | 曆月，2026-09～11 | `monthly` CTE |
| `avg_dau_all_days` | 使用者／天 | 每天開過預約頁的人數加總 | 當月**所有日曆天** | 同上，含週末 | 檔頭第 3 行、`cal` CTE |
| `avg_dau_weekdays` | 使用者／天 | 同上，只算平日 | 當月平日天數 | 同上，不含週末 | 檔頭第 4 行 |
| `dau_mau_*` | 比值 | 對應的平均 DAU | `mau` | 同上 | 最後的 SELECT |
| `registered_users` | 使用者 | 月底以前註冊的人數 | （不是比例；**不是**黏著度的分母） | 截至月底 | 子查詢 |

對答案時看三件事：它有沒有把 `registered_users` 當成分母；有沒有發現 `avg_dau_all_days` 的分母含週末；「活躍」的定義有沒有寫成「開過預約頁」而不是「登入」。有一條錯，就不要用它第二步的結論。

這張卡不是新發明。[artifacts/baseline_numbers.json](./lab/artifacts/baseline_numbers.json) 是把卡片寫成檔案的版本：檔頭有 `baseline_window`（期間），基準期有值的比例指標都帶 `sql`、`numerator`、`denominator`；缺的是「單位」那一格（它的 `units` 指百分比、秒、美元，不是事件／session／使用者），那一格要靠指標名稱與 SQL 補。要給 Claude 數字，給它這種帶定義的檔案，比給一張只有數字的表好對答案。

這個做法也適用於 Claude 自己寫的 SQL：Ch 39 會請 Claude 寫查詢，並要求它在 SQL 之後條列自己做的假設（`runs/ch39_claude_sql/` 是 Ch 39 的凍結紀錄），那些假設就是它的分母與期間卡。

表交出去之前，也想一下資料分級（[Ch 10](./10-data-classification.md)）：聚合後的表（每月人數、每週比例）不含 `user_id`；原始事件表每一列都帶 `user_id`（假名 ID）與租戶，要整張交給模型之前，先用 Ch 10 的方法分級。本章的資料是合成的，但習慣要從這裡養。

## 底層機制：比例的區間為什麼跟著 n 走

PM 需要知道的那一層有三件事。

**一個比例的不確定性，大約和 1/√n 成正比**。一週七百多個 session，95% 區間寬約 7 個百分點；11-30 那一「週」只有一天、166 個 session，寬度是 14.9，約兩倍。所以單日比較永遠比週比較吵。Wilson 區間（Ch 8、Ch 9 用過）在 n 小或比例靠近 0、1 時比教科書的 p ± 1.96√(p(1−p)/n) 可靠；n 有幾百時兩者幾乎一樣，表上 `normal` 和 `wilson` 兩欄最多差 0.2。

**兩週的差距有自己的區間**。兩週各自的區間有重疊，不代表差距的區間含 0。`ci.py` 用 Newcombe 的做法：差距 d = p2 − p1，下限是 d − √((p2 − L2)² + (U1 − p1)²)，上限是 d + √((U2 − p2)² + (p1 − L1)²)，L、U 是兩週各自的 Wilson 下限、上限（`ci.py` 的 `newcombe_diff`）。

10-26 與 11-02 兩週的 Wilson 區間（62.9–69.6、57.3–64.4）重疊了，差距的區間 [−10.3, −0.6] 卻不含 0。用「兩個區間有沒有重疊」判斷會太保守，真的變化也會被說成「分不出」。

**比較次數越多，誤報越多**。每次比較有 5% 的機會誤報，比 13 次就平均有 0.65 次，比 100 次就有 5 次。卡方同質性檢定換一個問法：一次問「這 12 週是不是同一個轉換率」，只做一次檢定。它回答不了「是哪一週不一樣」，但能防止「13 次裡挑最好看的那一次」。

這三件事都假設每個 session 是獨立的樣本。真實資料裡同一家公司的 session 會相關，[Ch 27](./27-pilot-plan.md) 的設計效應 DE = 1 + (m − 1) × ICC 就是在修這件事。

## 對比與取捨

| 做法 | 好處 | 壞處 | 什麼時候用 |
|---|---|---|---|
| 事件層級的比例 | 最好算，不用串 session | 重送、重訂、埋點錯誤全部算進去 | 資料品質檢查（看事件量有沒有異常） |
| **session 層級（MET-12、MET-15）** | 一次嘗試一個單位，週與週可比 | 要事件帶 `session_id`；session 的邊界要有定義 | 漏斗、轉換率、試點比較 |
| 使用者層級 | 回答「人有沒有被服務到」 | 期間拉長通常會變高；重度使用者和偶爾用的人權重一樣 | 觸及（RICE 的 Reach）、留存 |
| 每週比相鄰週 | 直覺，報表常見 | 比較次數多、誤報多 | 只當線索，不當結論 |
| 卡方同質性／事前寫好的比較 | 一次檢定，不挑結果 | 不告訴你是哪一週 | 判斷「到底有沒有變」 |
| 看單日數字 | 反應快 | 65 個平日最低到最高差了二十多個百分點 | 只用來抓壞掉（0 筆、暴增），不判斷趨勢 |

**為什麼不用使用者層級當主要轉換率？** 它對「人」最有意義，85.6% 也最好看。但期間拉長它通常會變高（三個月裡總有一次訂成），而且分不出「一次就訂成」和「試了十次才訂成」。功能的目的是讓每一次嘗試更容易成功，所以主要轉換率用 session；使用者層級放在觸及與留存。

## 踩雷集錦

1. **轉換率不附單位與期間**：65.6%、62.7%、85.6% 都叫「轉換率」。報表上的每一個比例都寫成「值（單位，期間）」。
2. **事件列數當漏斗**：手機第 2 步的事件列數比第 1 步多，11 月的篩選率 144.8%。漏斗一律以 session 去重；事件列數只拿來查資料品質。
3. **把占比當轉換率**：「手機占訂成 session 的 24.6%」和「手機轉換率 51.4%」是兩個問題。分母是「全部訂成的」就是占比。
4. **留存表的空白當 0**：觀察不到和沒回來是兩件事；最近的同期群會全部看起來像流失了。
5. **只讀一列的區間**：13 次相鄰比較裡挑出一次不含 0 的，再配上一個剛好同時發生的事件（新版上線），就是一個很像真的故事。先讀整張表，再找對照組。
6. **拿不完整的期間比**：只有一天的最後一週、還沒開會的期末預約，和完整的期間放在同一張圖上，一定會「掉」。

## 進階：以租戶為單位重抽樣

`ci.py` 的區間都把 session 當獨立樣本。比較誠實的做法是**以租戶為單位重抽樣**（cluster bootstrap）：從 36 家租戶裡有放回地抽 36 家，把抽到的租戶的 session 全部算進來，重算一次週轉換率；重複幾千次，取第 2.5 與第 97.5 百分位當區間。同一家公司的 session 一起進出，區間會自動反映租戶之間的差異，不必先假設 ICC 是多少。代價是：36 家租戶不多，重抽樣的區間本身也不穩；而且它回答的是「換一批類似的租戶會怎樣」，不是「同一批租戶下週會怎樣」。延伸閱讀的 IMS 第 12 章用重抽樣講區間的直覺，scipy 的 `stats.bootstrap` 可以算，但要自己把抽樣單位換成租戶（動手練習 4）。

另一個方向是**管制圖**（control chart）：用前幾個月算出「平常的起伏範圍」，之後只有超出範圍才看。它和本章的區間是同一個想法，只是把「平常」的定義事前寫死了；[Ch 33](./33-launch-gates-monitoring.md) 的監控計畫也是先寫好觸發條件、再看資料。

## 動手練習

1. **三種單位，換一個問題**：改寫 `sql/ch38_event_vs_user_level.sql` 的上半段，問「進了預約頁的，有多少送出了表單」（`booking_form_submitted`）。先預測三種單位的高低順序，再跑。
2. **補一列第七種「手機轉換率」**：在 `$W/ratio7.sql` 寫出「平日的手機 session 轉換率」。它和 A（51.4%）比，會高還是低？為什麼？（提示：產生器在週末提高手機的比例。）
3. **給 Claude 一張沒有 SQL 的表**：照第六節的提示詞，只放 `cohort_retention.txt`、不放 SQL。看它的卡片有沒有在「留存是算當週還是當週或之後」「空白是什麼」這兩格寫「看不出來」。有猜的，記下它猜了什麼。
4. **以租戶為單位的區間**：用 `uv run python - <<'EOF' … EOF` 寫一個以租戶為單位的 bootstrap，算 11-02 那週的轉換率區間，和 `ci.py` 的 Wilson 區間（57.3–64.4）比寬窄。

<details>
<summary>練習 1、2、4 的提示</summary>

練習 1：把查詢裡的 `booking_created` 全部換成 `booking_form_submitted`（下半段 step2 不受影響）。事件層級會被「第一次送出被擋、再送一次」灌高，所以順序和本章的轉換率一樣：使用者最高，事件高於 session。

練習 2：在 session 的 CTE 裡多取 `strftime('%w', MIN(ts))`，篩掉 `'0'`、`'6'`。週末的手機 session 比例較高；週末訂成率是否不同，跑出來才知道，答案寫進你的卡片時要附期間。

練習 4：先用 SQL 取出那一週每家租戶的 `sessions`、`converted` 兩欄（不到 36 家的話，沒有 session 的租戶不會出現，想想要不要補 0）。每輪用 `random.choices(tenants, k=len(tenants))` 抽，加總後算比例；固定 `random.seed` 才能重現。

</details>

## 本章重點整理

- 同一個問題有三種單位：事件、session、使用者，答案是 65.6%、62.7%、85.6%。轉換率一律寫成「值（單位，期間）」。
- 事件列數不能當漏斗：埋點重送會做出 144.8% 的「篩選率」；沒超過 100% 的那些更危險。
- 比例的分母有兩種錯：不同母體（真的算錯），和算法沒錯但貼錯名字（更常見）。六個「手機轉換率」只有一個是 MET-15。
- DAU/MAU 要說含不含週末；留存要說定義是「當週」還是「當週或之後」，空白不是 0，小同期群一個人就是好幾個百分點。
- 變化是不是雜訊：先讀整張表（13 次比較、卡方 p = 0.0529），再讀那一列；找一個「故事成立就該不一樣」的對照組；事後挑出來的切片只能當下一期的假設。
- 請 Claude 解讀表時，第一步只准交分母與期間卡，對過了才看結論。

## 自我檢核

- [ ] 不看本章，說出「session 層級轉換率」與「使用者層級轉換率」各自的分子與分母，以及為什麼期間拉長時後者通常會變高。
- [ ] 一份報表寫「手機轉換率 24.6%」。你會問哪一個問題，就能判斷它其實是占比？
- [ ] 為什麼兩週的 Wilson 區間重疊，差距的 Newcombe 區間仍可能不含 0？用本章的 10-26 與 11-02 兩週說明。
- [ ] 11-02 那週仍在用 5.3.2 的手機轉換率是多少？它為什麼是反駁「5.4.0 讓轉換掉了」的關鍵？
- [ ] 留存表的 0.0 和空白各代表什麼？舉本章表上的一格為例。
- [ ] 回想你最近看過的一張產品報表：它的每個比例，你說得出分母與期間嗎？

## 延伸閱讀

- **[Retention（Mixpanel）](https://docs.mixpanel.com/docs/reports/retention)** — Mixpanel 官方文件（持續更新，頁面標示 2026-11-16 修改）
  - **讀哪裡**：「Quick Start」的 Define your Retention Behavior、Choose your Measurement；「Retention Criteria」的 ‘On or After’、‘On’、‘On or Before’、‘Streak mode’ 四種定義
  - **學到什麼**：同一份資料用不同留存定義會得到不同數字；對照第四節「當週」與「當週或之後」兩種定義，看工具怎麼把它們做成選項
  - **前提知識**：無
- **[Build a retention analysis（Amplitude）](https://amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-build)** — Amplitude 官方文件（持續更新，頁面標示 2026-11-03 修改）
  - **讀哪裡**：「Before you begin」、「Set up a retention analysis」、「Usage interval analysis」
  - **學到什麼**：另一家工具怎麼定義起始事件與回訪事件；和上一條對照，就知道「留存率」這個名字底下至少有幾種算法
  - **前提知識**：讀過上一條
- **[16 Startup Metrics](https://a16z.com/16-startup-metrics/)** — Jeff Jordan、Anu Hariharan、Frank Chen、Preethi Kasireddy，Andreessen Horowitz（2015）
  - **讀哪裡**：9. Active users、15. Chart tricks（節名依課程查證時的頁面）
  - **學到什麼**：報表與提案裡的數字常見的誤導方式；讀的時候拿第三節的三個問題（分子比分母多了哪些條件、數的是同一種東西嗎、期間一樣長嗎）去檢查每一個例子
  - **前提知識**：無
- **[Interval Estimation for a Binomial Proportion](https://doi.org/10.1214/ss/1009213286)** — Lawrence D. Brown、T. Tony Cai、Anirban DasGupta，Statistical Science 16(2)（2001）
  - **讀哪裡**：摘要（只核對到書目與摘要；全文需從出版社頁取得）：教科書的常態近似區間覆蓋率表現混亂，n 小時建議 Wilson 或等尾 Jeffreys 區間
  - **學到什麼**：`ci.py` 為什麼用 Wilson；本章 11-30 那種一天一週的小樣本，常態近似最不可靠
  - **前提知識**：二項分布、信賴區間的定義
- **[Introduction to Modern Statistics（2e），Chapter 12: Confidence intervals with bootstrapping](https://openintro-ims.netlify.app/foundations-bootstrapping.html)** — Mine Çetinkaya-Rundel、Johanna Hardin，OpenIntro（2024）
  - **讀哪裡**：12.3 Confidence intervals（12.3.2 Bootstrap confidence interval）、12.4 Chapter review
  - **學到什麼**：用重抽樣估計區間的直覺，不用公式；進階一節以租戶為單位的重抽樣、動手練習 4
  - **前提知識**：平均數、比例

這一章讀的都是寫好的 SQL。下一章換你寫：對 events.db 提出產品問題、先用 10 列小樣本手算答案，再拿手算的結果核對 Claude 寫的查詢。

→ [Ch 39 — 選修 B：用 SQL 回答產品問題](./39-sql-product-questions.md)

# Ch 18 — 指標字典

> **目標**：替「一句話訂會議室」寫出上線後要看的指標字典 MET-01～MET-16：分成北極星、AI 品質訊號、護欄、診斷四種，每一列寫清楚定義、分子分母、來源事件、計算週期、基準值、目標值格式與「可能被灌水的方式」。你會在合成的事件資料庫上真的跑 `sql/met*.sql`，看到基準值是 SQL 算出來的、不是手填的；故意把模擬試點的數字抄成基準值，看 `trace.py metrics` 怎麼抓；用 SQL 的對照欄看 Goodhart 定律長什麼樣子；最後把一頁需求的成功指標與護欄逐條對到字典，找出寫了卻沒接住的那幾條，以及 MET-08 分子漏掉的錢。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15、sqlite3 3.51.0。本章**沒有任何模型呼叫**，也不引用模型輸出；所有數字來自 `data/events.db`（**合成資料**，`scripts/gen_events.py` 用固定 seed 20261202 產生）與 `artifacts/baseline_numbers.json`。指令都在 `ai/ai_pm/lab/` 底下執行，輸出是作者實跑貼上的。

## 為什麼需要這個？

[Ch 17](./17-acceptance-scenarios.md) 的驗收情境管的是**每一筆**輸出：這筆提案有沒有衝突、這次追問是不是只問一件事。功能一上線，PM 看不到每一筆了。每天幾百句話、幾百張提案卡，你看得到的只有使用者做了什麼：送出、確認、修改、取消、按倒讚、轉去用表單。

PRD 第 5 節（[prd.md](./lab/artifacts/prd.md)）把上線後要看的東西交給了指標字典，接著每個人都會來問你：

- 資料分析師：「北極星 13.9% 的分母是 session 還是使用者？閒置多久算新 session？」
- 財務主管：「每次成功任務成本是多少？失敗那幾次的錢算不算？」
- RD：「你要的這些數字，我要送哪些事件？」
- 主管：「試點那 66.1% 不錯啊，可以當基準嗎？」（不行，這章會說為什麼。）

指標的名字人人會取，難的是名字底下那一行：分子是什麼、分母是什麼、從哪個事件來、誰能把它灌水。這一章 PM 要交出 [metrics.md](./lab/artifacts/metrics.md)：16 個指標，每一個都有一支能在資料庫上跑的 SQL，基準值由 SQL 算出來，並且和事件規格（Ch 19）雙向對得上。這一步沒有凍結的 Claude 草稿（`runs/` 裡沒有指標字典的 PM 工作呼叫）；寫的人是作者（寫這門課的 Claude）扮演 PM，資料是合成的。

## 先建立直覺：汽車儀表板上的每一格各管什麼

開車時你不會只看一個數字。儀表板上每一格回答不同的問題，而且你看它們的頻率也不同：

```
  汽車儀表板                                  一句話訂會議室的指標字典
  ──────────                                  ──────────────────────────
  速度表：車有沒有在往目的地前進              北極星 MET-01／02：使用者有沒有把房訂成
    → 一直看，它是開車的理由                    → 每週看，它是功能存在的理由
  轉速表：引擎有沒有吃力                      AI 品質訊號 MET-03～07：模型輸出好不好
    → 速度一樣，轉速高代表引擎在硬撐            → 訂成一樣多，修改率高代表提案常常差一點
  油量表、水溫、機油警示燈                    護欄 MET-08～11：成本、延遲、幽靈預約、訂錯重訂
    → 平常不盯，越線就停車                      → 平常不盯，越線就不擴大試用
  行車電腦的故障碼（要接診斷器才讀得到）      診斷 MET-12～16：漏斗、時間、裝置、跨時區
    → 出事了才去讀，找是哪個零件                → 北極星或護欄變了，才來找是哪一步變了
```

速度表衝高、水溫也衝高，你不會說「這趟開得很好」。這就是北極星要配護欄的理由：一句話讓預約變快了，如果幽靈預約也變多，會議室在畫面上被佔走，別人一樣訂不到。

這個類比在三個地方失準：

1. **車的感測器是車廠裝好的，量的是物理量**。我們的指標是從事件「算」出來的，定義由人寫：同一個「倒讚率」換一個分母，數字會差十倍（第四節）。速度表不會有兩種算法，指標會。
2. **速度表不會因為你盯著它就變得不準**。指標一旦變成考核目標，人會改變行為讓數字好看，數字跟著失去意義。這是 Goodhart 定律，儀表板沒有這個問題。
3. **儀表板上的每一格都接了線**。一頁需求畫了六個護欄警示燈（G1～G6），指標字典只替其中兩個接了線（第五節）。車廠不會交出沒接線的警示燈，PM 的文件會。

## 橋接：可量測陳述與「主指標要和成本延遲一起看」

> 這一節的機制在 [SDD Ch 12](../spec_driven_development/12-use-cases-nfr.md) 的「把 NFR 寫成可量測陳述：SMART NFR」與 [harness Ch 34](../harness_engineering/34-eval.md) 的「五、不只看「對不對」：成本、延遲、步數也是指標」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：**上線後從使用者行為量的產品指標**，以及每個指標的分子分母、來源事件與被灌水的方式。

兩個舊章節各給了一塊：

- SDD Ch 12 的四問（量什麼、什麼條件、目標值、怎麼驗證）就是字典欄位的骨架：「量什麼」是定義與分子分母，「什麼條件」是計算週期與 n 的下限，「目標值」是目標值格式，「怎麼驗證」是那支 SQL。
- harness Ch 34 主張成功率是主指標、成本與延遲要一起記，而且要分群看。那是**離線評測**的報告：50 題、知道標準答案。上線後沒有標準答案，「成功」只能從行為推得（有沒有訂成、有沒有馬上取消），這就是本章要補的。

兩章都沒有談到的是：指標被當成目標時會怎麼壞掉，以及寫在需求裡的指標怎麼會在字典裡消失。

## 一、四種指標，各管一件事

[metrics.md](./lab/artifacts/metrics.md) 的總表把 16 個指標分成四種：

| 類型 | 回答的問題 | 編號 | 例子 |
|---|---|---|---|
| 北極星 | 這個功能有沒有替使用者把事情做成 | MET-01、MET-02 | 一句話 2 分鐘完成率 |
| AI 品質訊號 | 模型的輸出好不好（從使用者行為看出來） | MET-03～MET-07 | 首次提案接受率、提案修改率、倒讚率 |
| 護欄 | 為了北極星，有沒有把別的東西弄壞 | MET-08～MET-11 | 每次成功任務成本、p95 延遲、幽靈預約率、訂錯房重訂率 |
| 診斷 | 北極星或護欄變了，是哪裡變了 | MET-12～MET-16 | 漏斗轉換率、手機 session 占比 |

這套分法不是憑空來的。最直覺的做法是先挑一個量得到的數字盯著看；Google 的 HEART 論文（Rodden 等，2010）把順序倒過來，先寫目標、再找訊號、最後才定指標；Amplitude 的 North Star Playbook 把一個北極星和幾個「輸入指標」分層；Kohavi、Tang、Xu 的 A/B 測試教科書（2020）第 6–7 章再把指標分成目標、驅動與護欄。本章的四種是這條線在 AI 功能上的版本，多出來的一層是「AI 品質訊號」：模型的輸出每次不同、上線後沒有標準答案，只能從使用者有沒有照單全收來推。

**為什麼北極星有兩個？** MET-01 的起點是「送出一句話」，只有用了一句話的人才有。試點要拿有功能的組（treatment）和沒有的組（control）比，control 組根本沒有這個起點。所以字典多寫了 MET-02，起點改成「進預約頁」，不管走表單還是一句話都算得出來：

| | MET-01 一句話 2 分鐘完成率 | MET-02 預約 2 分鐘完成率 |
|---|---|---|
| 分母 | 送出的一句話（以 `request_id` 計） | 進預約頁的 session |
| 基準期算得出來嗎 | 不行，功能還沒上線 | 可以：13.9%（1,332／9,599） |
| 兩組能比嗎 | 不行，control 沒有分母 | 可以 |
| 回答什麼 | 用了一句話的人有沒有訂成 | 整個預約頁有沒有因此變好 |

跑 MET-02 的 SQL，三列都有；同樣的指令換成 `sql/met01_nl_2min_completion.sql`，只會有一列 `pilot treatment`（第四節會跑到）：

```bash
sqlite3 -header -column data/events.db < sql/met02_session_2min_completion.sql
```

```
period    arm        numerator  denominator  value
--------  ---------  ---------  -----------  -----
baseline  all        1332       9599         13.9
pilot     control    235        1554         15.1
pilot     treatment  410        1251         32.8
```

（後兩列是**模擬的** 2027-01 試點，下一節說明。）

MET-01 回答的是「這個功能做得好不好」，MET-02 回答的是「產品有沒有因為這個功能變好」。只看 MET-01 會忽略一件事：沒用一句話的人可能因為頁面變擠而更難訂。

開頭資料分析師問的 session 切法，答案在事件規格（[events.md](./lab/artifacts/events.md) 的「前端共同屬性」）：同一個分頁或 App 前景期間，閒置超過 30 分鐘換新的 `session_id`。MET-02 的灌水欄就寫了把 30 分鐘改成 5 分鐘會發生什麼。合成資料裡一次進頁就是一個 session（[data/README.md](./lab/data/README.md) 的「已知限制」），沒有模擬閒置切分，所以這份資料量不出切法的影響。

## 二、一列有十個欄位：拿 MET-10 走一遍

指標字典的每一列長得一樣。以 MET-10 幽靈預約率為例，每個欄位都要回答一個具體的問題：

| 欄位 | MET-10 的寫法 | 這欄在防什麼 |
|---|---|---|
| 類型 | 護欄（不得上升） | 防止有人拿它當成功指標去「衝」 |
| 定義 | 訂了沒來、也沒取消的預約，占沒取消的預約的比例 | 一句白話，非技術的人也看得懂 |
| 分子 | 分母中，沒有 `checkin_recorded` 的預約數 | 防止兩個人算出不同數字 |
| 分母 | 期間內建立、而且沒有 `booking_cancelled` 的預約數 | 同上；分母是最常被動手腳的地方 |
| 來源事件 | EVT-11、EVT-12、EVT-13、EVT-14 | 讓 RD 知道要送什麼事件 |
| 計算週期 | 每週（以預約建立的時間歸週） | 防止有人挑對自己有利的區間 |
| 基準值 | 16.9%（943／5,584；2026-09-01～11-30，全部租戶） | 沒有基準就不知道「變好」是相對什麼 |
| 目標值格式 | `差中差 ≤ +_._ 個百分點`（兩組各 n ≥ ___） | 先定形狀，數字留給 Ch 27 |
| 可能被灌水的方式 | 讓報到更容易、放寬取消時限、只看 treatment 前後比 | 見第四節 |
| SQL | `sql/met10_ghost_rate.sql` | 定義的最終仲裁者 |

（EVT 編號是 [Ch 19](./19-event-spec.md) 的事件規格，EVT-11 是「預約寫入成功」、EVT-12 是「取消成功」、EVT-13 是「報到」、EVT-14 是「沒報到被系統釋放」。這裡先當名字讀。）

跑一次它的 SQL：

```bash
sqlite3 -header -column data/events.db < sql/met10_ghost_rate.sql
```

```
period    arm        numerator  denominator  value  released
--------  ---------  ---------  -----------  -----  --------
baseline  all        943        5584         16.9   943
pilot     control    166        928          17.9   166
pilot     treatment  183        797          23.0   183
```

三件事要注意：

1. **第一列才是基準值**。`period = baseline` 是 2026-09-01～11-30，功能上線前，全部 36 家租戶。後兩列是**模擬的** 2027-01 試點（`gen_events.py` 依機率模型產生的未來情境，不是實際發生的資料），第三節會說為什麼它們不能當基準。
2. **附欄是自我檢查**。`released`（系統釋放的筆數）應該等於分子；兩者不等，代表報到或釋放的事件漏送了，這個數字就不能信。好的指標 SQL 會順手帶一欄能互相核對的數字。
3. **目標值格式寫的是形狀，不是數字**。`差中差 ≤ +_._ 個百分點` 規定了三件事：比的是 treatment 相對 control 的變化（不是 treatment 自己的前後比）、單位是百分點、要有樣本數下限。門檻數字要在 [Ch 27](./27-pilot-plan.md) 試點計畫裡、看到試點結果**之前**填（參考計畫沒有完全做到，Ch 27 會照實交代）。

看到第二、三列，你可能想說「treatment 比 control 高 5.1 個百分點，護欄破了」。先別下結論：這是模擬資料，而且兩組本來就是不同的租戶，該用的比法是 `sql/pilot_did.sql` 的差中差加信賴區間，那是 Ch 27 的工作。字典的責任到「規定怎麼比」為止。

## 三、基準值從 SQL 來，不是手填

metrics.md 的每個基準值都要和 SQL 現算的一致。檢查交給 `trace.py metrics`（實作在 `scripts/trace_metrics.py`），它的 M3 確認每支 SQL 跑得出數字，M4 確認字典寫的基準值、分子、分母和 SQL 的基準期那一列相同：

```bash
uv run python scripts/trace.py metrics | grep -E "MET-10|總計"
```

```
  [OK  ] M1 MET-10：引用 4 個 EVT
  [OK  ] M3 MET-10：sql/met10_ghost_rate.sql：baseline/all=16.9、pilot/control=17.9、pilot/treatment=23.0
  [OK  ] M4 MET-10：16.9% 與 SQL 一致
總計：OK 66、WARN 0、FAIL 0
```

所有基準數字另外寫進 [baseline_numbers.json](./lab/artifacts/baseline_numbers.json)，由 `uv run python scripts/trace.py metrics --write-baseline` 產生。這個指令會覆寫那個檔案，但內容相同（作者在副本上跑過，前後 `diff` 沒有差異），git 不會出現變更。

### 故意抄錯基準值

最常見的錯是從別的表格抄數字。下面在副本上犯兩個錯：把 MET-10 的基準值換成模擬試點 control 組的數字（看起來很合理，也是「現行表單」的幽靈率），再把 MET-03 的「上線後才有」換成模擬試點 treatment 組的 69.9%：

```bash
W=/tmp/aipm/ch18
mkdir -p $W && cp artifacts/metrics.md $W/metrics_bad.md
uv run python - "$W/metrics_bad.md" <<'EOF'
import sys
p = sys.argv[1]
t = open(p, encoding="utf-8").read()
t = t.replace("| 基準值 | 16.9%（943／5,584 筆沒取消的預約；2026-09-01～11-30，全部租戶） |",
              "| 基準值 | 17.9%（166／928 筆沒取消的預約；2026-09-01～11-30，全部租戶） |")
i = t.index("## MET-03")
j = t.index("| 基準值 | 上線後才有 |", i)
t = t[:j] + "| 基準值 | 69.9%（214／306 個提案） |" + t[j + len("| 基準值 | 上線後才有 |"):]
open(p, "w", encoding="utf-8").write(t)
EOF
uv run python scripts/trace.py metrics --metrics $W/metrics_bad.md | grep -E "FAIL|總計"
```

```
  [FAIL] M4 MET-03：基準期應該剛好一列，SQL 給了 0 列
  [FAIL] M4 MET-10：寫 17.9，SQL 的 value 是 16.9；numerator 寫 166，SQL 是 943；denominator 寫 928，SQL 是 5584
總計：OK 64、WARN 0、FAIL 2
```

（`trace.py metrics` 有 FAIL 時 exit code 是 1；接了 `grep` 之後看到的是 `grep` 的 exit code。）

兩個 FAIL 的意思不同：

- **MET-10**：數字對不上。寫的人以為「control 組就是現行表單，拿來當基準沒問題」，可是 control 是 10 家租戶、2027 年 1 月，基準期是 36 家、9 到 11 月。母體和季節都不同，就不是同一個基準；何況這兩列是模擬的。
- **MET-03**：基準期根本沒有這個數字。功能還沒上線，基準期沒有任何 `nl_` 事件，「首次提案接受率」沒有分母。寫「上線後才有」不是偷懶，是誠實；把試點的 69.9% 填進去，等於拿功能自己的表現當比較的起點，之後的數字再怎麼變，都回答不了「比上線前好還是壞」。

**模擬試點的數字一律不能當基準值。** 它們在資料庫裡，是為了讓 Ch 27 練試點分析、Ch 33 練上線後觀測；它們不是事實，也不能拿去宣稱功能成效。metrics.md 的最後一節寫了同樣的話。

## 四、可能被灌水的方式：Goodhart 定律長什麼樣子

字典最後一欄「可能被灌水的方式」，是整份字典最容易被跳過、也最有用的一欄。它的理論來源是 Goodhart 定律：Manheim 與 Garrabrant 的論文在第 1 頁腳註引了 Goodhart 的原始說法「any observed statistical regularity will tend to collapse once pressure is placed upon it for control purposes」；大家熟悉的「When a measure becomes a target, it ceases to be a good measure」則出自 Strathern（1997）對它的轉述（本課的書單只核對到 Strathern 那篇的摘要）。

寫這一欄的方法：假設有一個團隊的考核就是這個指標，他們不改善功能、只讓數字好看，會怎麼做？然後在 SQL 裡放一個對照欄，讓這種做法現形。三個例子，都在合成資料上跑得出來。

### 例一：換分母，數字差十倍（MET-06 倒讚率）

```bash
sqlite3 -header -column data/events.db < sql/met06_thumbs_down_rate.sql
```

```
period  arm        numerator  denominator  value  rated  down_among_rated
------  ---------  ---------  -----------  -----  -----  ----------------
pilot   treatment  14         568          2.5    56     25.0
```

（模擬試點；基準期沒有一句話，所以沒有 baseline 列。）

同一批倒讚，分母用「顯示的回應」是 2.5%，用「有評分的回應」是 25.0%。兩個都可以叫「倒讚率」。字典規定分母是顯示的回應，並寫明灌水方式：把讚／倒讚按鈕藏深一點，評分變少，倒讚率看起來變低，模型一點都沒變好。`rated` 這一欄就是警報：它掉了，倒讚率的下降就不能信。

### 例二：定義收進了不該收的（MET-11 訂錯房重訂率）

```bash
sqlite3 -header -column data/events.db < sql/met11_rebook_rate.sql
```

```
period    arm        numerator  denominator  value  value_strict
--------  ---------  ---------  -----------  -----  ------------
baseline  all        319        6293         5.07   4.35
pilot     control    59         1046         5.64   5.07
pilot     treatment  33         898          3.67   3.34
```

（後兩列是模擬試點。）

MET-11 的定義是「取消後 10 分鐘內又訂了同一天的另一筆」。它也會收到正常的改期：一週前訂好，今天決定換個時段。`value_strict` 只算「建立後 30 分鐘內就取消」的，把改期排除。兩者差 0.72 個百分點，這個差距是誰造成的？資料庫的合成方式裡有一個可以關掉的訊號 `reschedule`（約 1% 的預約被改期，見 [data/README.md](./lab/data/README.md) 的「刻意放的訊號」；那一節是作者筆記、等於其他章的答案，這裡只用和本章有關的這一個），關掉它重新產生一份資料庫再跑（`$W` 沿用第三節的 `/tmp/aipm/ch18`，新開終端機要重設）：

```bash
uv run python scripts/gen_events.py --out $W/events_noresched.db --off reschedule | grep -A2 -E '"signals_off"|"bookings"'
sqlite3 -header -column $W/events_noresched.db < sql/met11_rebook_rate.sql
```

```
 "signals_off": [
  "reschedule"
 ],
--
  "bookings": 6248,
  "events": 37393,
  "pilot_assignments": 20,
period    arm        numerator  denominator  value  value_strict
--------  ---------  ---------  -----------  -----  ------------
baseline  all        274        6248         4.39   4.39
pilot     control    53         1040         5.1    5.1
pilot     treatment  30         895          3.35   3.35
```

沒有改期，兩欄就重合了。（關掉一個訊號會改變後面的亂數抽樣，預約筆數從 6,293 變成 6,248，所以這裡的 4.39 和原本的 4.35 不是同一個數字；要看的是「差距消失」，不是「差距剛好等於改期的量」。）這說明 `value_strict` 確實在扣它想扣的東西。灌水的方向也跟著清楚了：如果有人把「直接修改預約」做得很好用，使用者不再取消重訂，MET-11 會下降，錯誤卻一筆都沒少。

### 例三：附欄差距變大就是警訊（MET-01 的 `value_kept`）

```bash
sqlite3 -header -column data/events.db < sql/met01_nl_2min_completion.sql
```

```
period  arm        numerator  denominator  value  value_kept
------  ---------  ---------  -----------  -----  ----------
pilot   treatment  306        463          66.1   65.0
```

（模擬試點。）`value_kept` 把建立後 10 分鐘內就被取消的預約從分子扣掉。北極星最直接的灌水法是讓提案卡預設自動確認：快了，但訂錯的也算成功。那時 `value` 會上升、`value_kept` 不動，兩欄的差距拉開。現在差 1.1 個百分點，這個數字本身不重要（模擬的），重要的是每週把差距一起報。

### Goodhart 的四種樣子

Manheim 與 Garrabrant 把 Goodhart 定律分成四種，對到字典的灌水欄：

| 類型 | 意思 | 字典裡的例子（本章的對應，不是論文的例子） |
|---|---|---|
| Regressional | 指標和目標本來就不完全相關，挑最高分的那批，挑到的多半是雜訊 | 每週挑倒讚率最低的 prompt 版本，可能只是那週評分的人少 |
| Extremal | 平常成立的關係，推到極端就斷了 | 修改率低代表提案準，平常成立；把修改率壓到接近 0，多半是使用者改不了，不是提案全對 |
| Causal | 去動指標，卻沒動到背後的原因 | 把修改入口藏起來，提案修改率下降，提案沒有變準 |
| Adversarial | 有人刻意針對指標下手 | 團隊被 MET-03 考核，把確認按鈕做大、修改入口藏起來 |

四個類型的名字來自論文，右欄的對應是本章作者的整理。這四類不必背；寫灌水欄時拿來當檢查清單，四個方向各想一次。

## 五、一頁需求寫了，指標字典沒接住

[Ch 6](./06-starter-card-one-pager.md) 的起點卡（[starter-card.md](./lab/artifacts/starter-card.md)）寫了三個成功指標 S1～S3、六個護欄 G1～G6，並說「算法在 Ch 18 指標字典定義」。現在字典寫好了，回頭逐條對。對照表在 [prd.md](./lab/artifacts/prd.md) 第 5 節（metrics.md 本身沒有收這張表）：

| 一頁需求 | 字典接住了嗎 | 差異或原因 |
|---|---|---|
| S1 一句話完成率 ≥ 70% | MET-01 | 多了「2 分鐘內」；而且 S1 以「工作階段」計，MET-01 以 `request_id` 計 |
| S2 操作次數中位數 ≤ 3 | **沒有** | 事件規格不記點擊與輸入次數 |
| S3 追問一次就能提案 ≥ 80% | MET-05（不同） | MET-05 量追問後有沒有訂成，不是追問了幾次 |
| G1 違規預約 = 0 | **沒有** | 由 PRD 第 4 節的後端重驗擋下，被擋的次數只在後端呼叫紀錄 |
| G2 未確認就成立 = 0 | **沒有** | 可以用確認事件與預約事件對 `request_id` 推得，沒有寫成指標 |
| G3 設備或容量不符 = 0 | **沒有** | MET-11 是間接訊號 |
| G4 時區換算錯誤 = 0 | **沒有** | 倒讚原因 `wrong_time` 是間接訊號 |
| G5 確認後 10 分鐘內取消或改房 | MET-01 的 `value_kept`、MET-11 | |
| G6 幽靈預約不增加 | MET-10 | |

九條裡有五條沒有對應的 MET，兩條對到的東西和原文意思不同。沒接住不一定是錯，但每一條都要能說出是**刻意不接**還是**漏接**。prd.md 的表只寫了差異，沒有寫結論；下面是作者（扮演 PM）的判斷：

- **G1 可以算刻意不接**：違規提案在到達使用者之前就被後端擋下，「= 0」是系統設計保證的，不是要觀測的行為。要看的是被擋了幾次（模型多常出錯），那在後端呼叫紀錄裡，不是使用者行為。
- **G2 是便宜的漏接**：兩個事件都有，對一下 `request_id` 就算得出來，應該補一個資料品質檢查。
- **G3、G4 是真正的洞**。回想 [Ch 17](./17-acceptance-scenarios.md) 第三節：設備檢查靠評測時的 gold，正式環境的 schema 沒有「使用者要求的設備」，後端驗不出來；PRD 第 4 節的後端檢查表把設備與時區重算兩列都標「做不到」。所以 G3、G4 在上線後既沒有後端保證，也沒有指標，只剩使用者自己取消重訂（MET-11）或按倒讚（原因 `wrong_time`）。這要回到 PRD 的待解問題，不是在字典裡補一行能解決的。
- **S2 是事件規格的問題**：沒有事件就沒有指標，要不要為了它多記點擊次數，是事件規格的決定；Ch 19 的 events.md 沒有記，所以 S2 目前沒有指標。
- **S1 的單位差異**最容易被忽略。一個工作階段裡可能送好幾句話（第一句失敗、換個說法再送），這時以 `request_id` 計的完成率可能比以工作階段計的低。模擬試點裡每個 session 剛好只送一句，所以這份資料看不出差別；真實產品不會這麼整齊。自己數一次（送超過一句的 session 數，應該是 0）：

```bash
sqlite3 data/events.db "
SELECT COUNT(*) FROM (
  SELECT json_extract(props, '\$.session_id') AS s
  FROM pilot_events WHERE name = 'nl_request_submitted'
  GROUP BY s HAVING COUNT(DISTINCT json_extract(props, '\$.request_id')) > 1);"
```

```
0
```

S1 和 MET-01 都叫「完成率」，拿 MET-01 去對 S1 的 70%，比的不是同一件事。

### 找不到直接的量：代理指標和它的偏差

還有一個數字一頁需求沒寫、字典也沒有，卻影響好幾個指標的解讀：「想要的房或時段根本不可行」有多常見。它決定了追問與婉拒會有多少，也就是 MET-05、MET-07 的分母有多大。基準期的七種事件裡，沒有一種直接記錄它；最接近的是 `room_filter_used` 的 `result_count = 0`（套用篩選後沒有可訂的房間），[Ch 14](./14-prioritization.md) 的動手練習也提過拿它當代理。把它的量算出來，再看它偏在哪裡：

```bash
sqlite3 -header -column data/events.db "
SELECT COUNT(*) AS filter_rows,
       SUM(json_extract(props, '\$.result_count') = 0) AS zero_rows,
       COUNT(DISTINCT json_extract(props, '\$.session_id')) AS filter_sessions,
       COUNT(DISTINCT CASE WHEN json_extract(props, '\$.result_count') = 0
                           THEN json_extract(props, '\$.session_id') END) AS zero_sessions
FROM events WHERE name = 'room_filter_used';"
sqlite3 -header -column data/events.db "
SELECT ts >= '2026-11-02' AS after_1102, json_extract(props, '\$.device') AS device,
       COUNT(*) AS zero_rows, COUNT(DISTINCT json_extract(props, '\$.session_id')) AS zero_sessions
FROM events WHERE name = 'room_filter_used' AND json_extract(props, '\$.result_count') = 0
GROUP BY 1, 2;"
```

```
filter_rows  zero_rows  filter_sessions  zero_sessions
-----------  ---------  ---------------  -------------
8775         623        8028             578
after_1102  device  zero_rows  zero_sessions
----------  ------  ---------  -------------
0           mobile  102        102
0           web     267        267
1           mobile  108        63
1           web     146        146
```

這個代理至少有三個偏差，方向都要寫出來：

1. **只看得到用了篩選的人**。9,599 個 session 裡有 8,028 個用了篩選（MET-12 的 `filtered` 欄也是這個數），另外 1,571 個沒用篩選的，就算想要的房不可行，這個代理也看不到，所以它**低估**。
2. **混進了只是來看空檔的人**。查不到空房的 session 不一定是想訂；data/README.md 寫明了有些人只是來看空檔。這讓它**高估**。
3. **單位是事件列，不是 session**。623 列和 578 個 session 差了 45，全部出在 2026-11-02 之後的手機（108 列、63 個 session）：手機 App 5.4.0 起每次篩選送兩筆一樣的事件（events.md 的 EVT-09「已知問題」）。用列數算會**高估**，而且只高估 11-02 之後的手機，前後兩段不能直接比。

三個偏差有正有負，加起來偏哪邊，沒有別的資料就說不出來。這就是代理指標的誠實寫法：寫出它、寫出偏差的方向，不要把它寫成字典裡的正式指標。要不要補一個直接的事件，是事件規格的問題；[Ch 19](./19-event-spec.md) 的 events.md 沒有補，目前只有這個代理。

## 六、MET-08 的分子漏掉了失敗呼叫的錢

MET-08 每次成功任務成本的定義寫著：「失敗、放棄與追問的每一輪都算在分子裡，因為那些錢一樣花掉了」。這句話的「失敗」要拆成兩種：

| 種類 | 例子 | 有 `nl_response_shown` 嗎 | 成本在 MET-08 分子裡嗎 |
|---|---|---|---|
| 回應顯示了，但沒訂成 | 提案不合意、追問後放棄、看到婉拒 | 有 | 有 |
| 呼叫本身失敗 | 逾時、拒答、輸出不合 schema、後端重驗沒過（AC-19～AC-22） | **沒有** | **沒有** |

分子是 `nl_response_shown` 的 `cost_usd` 加總，而這個事件在回應沒有出現在畫面上時不送（events.md 的 EVT-02「不算」）。第二種失敗的錢花掉了，卻不在分子裡，MET-08 會偏低。[Ch 17](./17-acceptance-scenarios.md) 寫降級情境時就記下了這件事（[acceptance.md](./lab/artifacts/acceptance.md) 的「和指標字典、事件規格對不上的地方」第 1 條）。

能不能從資料裡看到這個缺口？跑 MET-08，再數一下送出的請求有幾個沒有任何回應：

```bash
sqlite3 -header -column data/events.db < sql/met08_cost_per_success.sql
sqlite3 -header -column data/events.db "
WITH sub AS (SELECT DISTINCT json_extract(props, '\$.request_id') AS r FROM pilot_events WHERE name = 'nl_request_submitted'),
     shown AS (SELECT DISTINCT json_extract(props, '\$.request_id') AS r FROM pilot_events WHERE name = 'nl_response_shown')
SELECT (SELECT COUNT(*) FROM sub) AS submitted,
       (SELECT COUNT(*) FROM sub WHERE r NOT IN (SELECT r FROM shown)) AS no_response;"
```

```
period  arm        numerator  denominator  value     cost_per_request
------  ---------  ---------  -----------  --------  ----------------
pilot   treatment  0.152867   326          0.000469  0.00033
submitted  no_response
---------  -----------
463        0
```

（模擬試點；`cost_usd` 是把模擬的 token 數依 Haiku 官方價目換算的等值金額，以 2026-11 官方價目為準，不是真實呼叫的花費。）

463 個請求，0 個沒有回應。這**不是**功能從不失敗的證據，而是模擬器沒有產生失敗呼叫：事件規格裡沒有失敗事件，模擬資料是照事件規格產生的。字典、SQL、資料三者互相一致，`trace.py metrics` 全綠，缺口卻還在。這是本章最值得記住的邊界：**檢查腳本只能驗證「寫下來的東西彼此一致」，驗證不了「該寫的有沒有寫」。**

所以 MET-08 現在能說的只有：「顯示過回應的呼叫」的每次成功成本。修法不在字典這一頁：要先有一個請求失敗的事件，帶著那次呼叫的 `cost_usd`，再把它併進分子。[events.md](./lab/artifacts/events.md) 的「待加」節已經寫了這個事件（暫名 `nl_request_failed`，還沒有 EVT 編號），Ch 19 第五節會回到它。MET-09 p95 延遲有同一個盲點：逾時的請求沒有 EVT-02，最慢的那群不在分布裡（metrics.md 已註明）。

另外，MET-08 的目標值格式寫「上限取 Ch 9 算出的每次成功任務成本」。[Ch 9](./09-cost-per-successful-task.md) 的 Haiku 在一般題組是 $0.00085、難題組是 $0.00123（KEY_NUMBERS §C），那是 `claude -p` 路徑的上界，而且是離線題組。不要拿上面模擬試點的 $0.000469 去和它比較：一個是模擬的機率模型，一個是真實呼叫的上界，兩者都不是正式產品的實測值。

## 底層機制：一支 SQL 怎麼同時算基準期和試點

`data/events.db` 有兩張事件表：基準期的 `events`（只有表單與預約事件）和模擬試點的 `pilot_events`。`sql/met*.sql` 都不直接查這兩張表，而是查一個 view：

```
  events（基準期）           pilot_events（模擬試點）     pilot_assignments
  period = 'baseline'        period = 'pilot'             tenant → treatment／control
  arm = 'all'                       │                            │
        │                           └────────────┬───────────────┘
        └──────────────┬─────────────────────────┘
                       ▼
               metric_events（view）
                       │
                       ▼
     sql/met*.sql：GROUP BY period, arm
     輸出約定：period, arm, numerator, denominator, value, [對照欄…]
                       │
                       ▼
     trace.py metrics：M3 跑得出來？M4 基準期那一列＝字典寫的？
     --write-baseline → artifacts/baseline_numbers.json
```

PM 需要知道的有三點：

1. **同一支 SQL 管兩段期間**，所以基準值和試點值的定義保證相同。如果基準期用 `bookings` 表、試點用事件流各寫一支，兩支 SQL 只要有一個 JOIN 寫得不一樣，比較就失效。
2. **輸出欄位有約定**：比例類是 `numerator`、`denominator`、`value`（百分比），分布類（MET-09、MET-13）沒有分子分母，改成 `n`。`trace.py` 靠這個約定比對字典的文字，所以字典寫「16.9%（943／5,584）」時，三個數字都會被檢查。
3. **p95 有兩種算法**。MET-09 的 SQL 用最近秩（排序後取第 ceil(0.95 × n) 筆），Ch 9 的 `cost.py` 用線性內插；同一批資料兩者可能差一點。引用 p95 時寫明是哪一個。

## 對比與取捨

| 寫法 | 好處 | 壞處 | 什麼時候用 |
|---|---|---|---|
| 只盯一個北極星 | 目標清楚，團隊不分心 | 看不到代價；Goodhart 的四種壞法都擋不住 | 不要用 |
| 儀表板放四十個數字 | 什麼都看得到 | 沒有定義與分母，每個人讀出不同結論；數字一多，總有幾個在亂跳 | 探索期，還不知道要看什麼時 |
| 只寫指標名稱與目標值 | 寫起來快，PRD 看起來完整 | 分母、週期、來源事件沒寫，上線後才發現事件沒送 | 不要用 |
| **四種類型＋每列十個欄位＋一支 SQL（本章）** | 每個數字算得出、對得上事件、知道怎麼被灌水 | 要維護 SQL 與檢查腳本；而且腳本只驗一致，不驗完整 | 要拿數字做上線決策的功能 |

**為什麼不拿倒讚率當北極星？** 它最直接反映「使用者覺得 AI 好不好」，但會按的人很少（模擬試點裡 568 個回應只有 56 個被評分），而且按鈕的位置就能讓它變化。它適合當警報器，不適合當目標。

**為什麼不等試點跑完再寫字典？** 因為字典決定了要送哪些事件。試點跑完才發現沒有送 `request_id`，MET-01 就永遠算不出來；而且看過結果再定指標，會不自覺挑好看的那個。

## 踩雷集錦

1. **把試點或別的期間的數字填成基準值**：control 組的 17.9% 看起來就是「現行流程」，但母體與季節都不同。基準值只能來自基準期那一列；功能沒上線就沒有的，寫「上線後才有」。
2. **分母沒寫死**：倒讚率用「顯示的回應」是 2.5%，用「有評分的回應」是 25.0%。字典沒寫分母，兩個團隊會各報一個，然後爭論誰對。
3. **指標名稱一樣，單位不一樣**：S1 以工作階段計、MET-01 以 `request_id` 計，都叫完成率。對照需求與字典時，先比單位，再比數字。
4. **以為檢查全綠就是完整**：`trace.py metrics` OK 66，MET-08 的分子仍然漏掉失敗呼叫的錢。腳本驗的是寫下來的東西彼此一致，不是該寫的都寫了。
5. **代理指標當正式指標用**：`result_count = 0` 同時有低估與高估的偏差，還混了埋點重複送出。用代理可以，但要寫出偏差方向，不要放進字典的基準值。
6. **灌水欄寫成「無」**：每個指標都能被灌水。寫不出來，代表還沒想過有人會被它考核。

## 進階：再往深一層

- **OEC（Overall Evaluation Criterion）**：Kohavi 等人的教科書第 7 章談 OEC，也就是把實驗的成敗收成一個綜合判準。本課沒有這樣做：MET-02 是主要比較指標，護欄各自有「不得上升」的門檻（Ch 27 的三種判定）。合成一個分數比較好排序，但會把「北極星升 10、護欄壞 3」藏進同一個數字。
- **依 `prompt_version` 分開算**：MET-03、MET-04 的計算週期都寫「依 `prompt_version` 分開算」。prompt 一改，同一週裡會混著兩個版本的輸出，合起來算的數字什麼都說明不了。這也是事件必須帶版本欄位的原因（Ch 19）。
- **樣本數與信賴區間**：目標值格式裡的「n ≥ ___」不是裝飾。一週只有幾十個倒讚，比例跳一兩個百分點可能全是雜訊。要多大的樣本才判得出差異，是 Ch 27 用基準期資料算的事；Ch 38 會講信賴區間怎麼讀。
- **指標也會過期**：北極星在功能剛上線時衡量「有沒有人用、用了有沒有成功」；用的人多了以後，問題可能變成「有沒有讓會議室利用率變好」。North Star Playbook 把「什麼時候該換北極星」列為它的學習目標之一。
- **有些風險不會出現在行為裡**：MET-03～MET-07 都是從使用者行為推回模型品質的間接訊號。PRD 第 7 節列了一個 Ch 10 留下的未解風險：模型可能在回覆裡提到其他使用者的預約。就算發生了，看到的人也不一定會因此改變行為，這份字典沒有任何一列量得到它。上線後要直接評輸出，得像 Ch 33 那樣抽樣交給校準過的評審。

## 動手練習

1. **補一張「刻意不接／漏接」表**：拿第五節的對照表，替 S2、G1～G4 各寫一行結論：刻意不接（寫理由）或漏接（寫要補什麼、補在字典、事件規格還是 PRD）。和本章的判斷比一比，有不同意的地方寫下你的理由。
2. **替 G2 寫一列字典**：「未確認就成立 = 0」。照十個欄位寫，分子分母用 EVT-03（使用者按確認）與 EVT-11（預約寫入成功）對 `request_id`。寫完試著在 `metric_events` 上寫出 SQL，看模擬試點是不是 0。
3. **自己找一個灌水法**：挑 MET-05 追問後完成率，用第四節的四種 Goodhart 類型各想一個灌水法，再想一個能讓它現形的對照欄。
4. **再抄錯一次**：在 `$W/metrics_bad2.md` 把 MET-13 的「163 秒」改成 MET-13 模擬試點 treatment 組的數字，跑 `trace.py metrics --metrics`。先預測會 FAIL 在哪一項、訊息長什麼樣子，再跑。

<details>
<summary>練習 2、4 的提示</summary>

練習 2：分子是「有 `created_via = nl` 的 EVT-11，但同一個 `request_id` 在它之前沒有 EVT-03」的預約數；分母是 `created_via = nl` 的 EVT-11 筆數。目標值格式是 `= 0`，任何一筆都要逐筆追查，不是看比例。這條在事件規格的一致性檢查裡比在指標字典裡更合適，想想為什麼。

練習 4：先跑 `sqlite3 -header -column data/events.db < sql/met13_median_time_to_book.sql` 找到 treatment 組的中位數。MET-13 是分布類，字典寫的是「n = …」而不是分子分母，所以 M4 比對的是 `value` 與 `n`。

</details>

## 本章重點整理

- 指標字典分四種：北極星（事情有沒有做成）、AI 品質訊號（從使用者行為推模型好不好）、護欄（有沒有弄壞別的）、診斷（變了是哪裡變了）。北極星要配護欄，就像速度表要配水溫表。
- 每一列十個欄位，最常被動手腳的是分母，最常被跳過的是「可能被灌水的方式」。
- 基準值由 SQL 在基準期算出、由 `trace.py metrics` 核對；模擬試點的數字不能當基準值，功能沒上線就寫「上線後才有」。
- Goodhart 定律的對策是在 SQL 放對照欄（`down_among_rated`、`value_strict`、`value_kept`），讓灌水現形。
- 一頁需求寫了的指標，字典不一定接住：G1～G4、S2 沒有 MET，S1 與 MET-01 單位不同。每一條都要說得出是刻意不接還是漏接。
- MET-08 的分子只有顯示過回應的呼叫，逾時與錯誤的錢不在裡面；檢查腳本全綠也看不出這個缺口，因為它驗的是一致，不是完整。

## 自我檢核

- [ ] 不看本章，說出 MET-01 和 MET-02 的分母各是什麼，以及試點比較兩組時為什麼只能用 MET-02。
- [ ] 主管說「試點 treatment 的首次提案接受率 69.9%，就當基準吧」。你會用哪一行指令的輸出、怎麼說服他？
- [ ] MET-11 的 `value` 和 `value_strict` 差在哪裡？關掉 `reschedule` 訊號後兩欄重合，這說明了什麼、沒說明什麼？
- [ ] `result_count = 0` 當「想要的房不可行」的代理，有哪三個偏差？各自往哪個方向偏？
- [ ] 為什麼模擬資料裡 463 個請求 0 個沒有回應，不能證明 MET-08 的分子是完整的？
- [ ] 想一個你負責的產品指標，寫出它的分母，再寫一個不改善產品、只讓它變好看的方法。

## 延伸閱讀

- **[Measuring the User Experience on a Large Scale: User-Centered Metrics for Web Applications](https://research.google/pubs/measuring-the-user-experience-on-a-large-scale-user-centered-metrics-for-web-applications/)** — Kerry Rodden、Hilary Hutchinson、Xin Fu（Google），CHI 2010
  - **讀哪裡**：全文 4 頁；先讀摘要提到的 HEART 指標組與「把產品目標對應到指標」的流程
  - **學到什麼**：先寫目標、再找訊號、最後定指標的順序，就是本章每一列從「定義」寫到「SQL」的順序
  - **前提知識**：無
- **[North Star Playbook](https://amplitude.com/books/north-star)** — Amplitude（2024）
  - **讀哪裡**：「Why should you read this playbook?」列出的學習目標：北極星的要素、怎麼定義北極星與輸入指標、什麼時候該換北極星
  - **學到什麼**：北極星與輸入指標的分層，對應本章的北極星與 AI 品質訊號；進階一節「指標也會過期」
  - **前提知識**：無
- **[Categorizing Variants of Goodhart's Law](https://arxiv.org/abs/1803.04585)** — David Manheim、Scott Garrabrant，arXiv:1803.04585（2018）
  - **讀哪裡**：第 1 頁腳註 1（Goodhart 原始說法）與 Regressional、Extremal、Causal、Adversarial 四種類型
  - **學到什麼**：第四節「可能被灌水的方式」的四個檢查方向
  - **前提知識**：無
- **[‘Improving ratings’: audit in the British University system](https://www.cambridge.org/core/journals/european-review/article/abs/improving-ratings-audit-in-the-british-university-system/FC2EE640C0C44E3DB87C29FB666E9AAB)** — Marilyn Strathern，European Review 5(3)（1997）
  - **讀哪裡**：摘要（只核對到書目與摘要；全文需購買或訂閱）
  - **學到什麼**：「When a measure becomes a target, it ceases to be a good measure」這句通俗版的出處，引用時寫對來源
  - **前提知識**：無
- **[Trustworthy Online Controlled Experiments: A Practical Guide to A/B Testing](https://www.cambridge.org/core/books/trustworthy-online-controlled-experiments/D97B26382EB0EB2DC2019A7A7B518F59)** — Ron Kohavi、Diane Tang、Ya Xu，Cambridge University Press（2020）
  - **讀哪裡**：第 6 章 Organizational Metrics、第 7 章 Metrics for Experimentation and the Overall Evaluation Criterion
  - **學到什麼**：目標、驅動、護欄三種指標的分法與 OEC；本章四種類型與進階一節的對照
  - **前提知識**：機率與信賴區間的基本概念

字典定義了要算什麼，每一列的「來源事件」都指向一個還沒寫出來的東西：事件什麼時候送、必帶哪些屬性、MET-08 缺的那個失敗事件長什麼樣子。下一章把它們寫成事件規格，並用 `trace.py metrics` 檢查每個指標都算得出來。

→ [Ch 19 — 事件規格](./19-event-spec.md)

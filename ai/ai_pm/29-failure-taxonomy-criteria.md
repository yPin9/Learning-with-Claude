# Ch 29 — 失敗分類表與通過／不通過標準

> **目標**：把 [Ch 28](./28-error-analysis.md) 那 100 筆開放式標註收斂成一張失敗分類表 FM-01～FM-07（每類一句判得了的定義、符合與不符合的例子、次數、比例、嚴重度、該在哪一層修），用「頻率 × 嚴重度」排出先修什麼；再把每一類寫成只有通過／不通過的判準，分成程式檢查（CR-D1～CR-D5）與評審判斷（CR-J1～CR-J5）兩種。你會親手看到一條判準從評審手上收回給程式（CR-D5 長度檢查，對 100 筆和人工標註完全一致），看到 Ch 17 說 K15「問了四件事」在讀過真實輸出之後變成三件，最後看到判準寫不下去的地方怎麼逼出 PRD v1.1。

> **環境**：macOS 26（Apple Silicon，Darwin 25.6.0）、uv 0.13.1、Python 3.12.15。本章**沒有新的模型呼叫**；引用的模型輸出來自凍結的 `runs/analysis_v1`（2026-12-02，`claude-haiku-5-5`，prompt v1，行事曆 `data/calendar_dense.json`，Claude Code 2.1.333）、校準池裡的 v0 輸出（`runs/analysis_v0_dense`，同日、同模型），以及 Ch 9 的 `runs/cost_v0_haiku`（K15）。指令都在 `ai/ai_pm/lab/` 底下執行，輸出是作者實跑貼上的。請求、行事曆與人名全部是**合成**資料；標註是作者（寫這門課的 Claude）依 gold、B1–B9 與行事曆逐筆寫理由的，不是真人 PM。

## 為什麼需要這個？

[Ch 28](./28-error-analysis.md) 結束時，PM 手上是一份 `labels/open_codes.csv`：v1 的 100 筆輸出，每筆判通過與否，36 筆不通過的各寫了第一個出錯點和描述現象的代碼。對寫的人來說，這份筆記很有用；對其他人來說，它幾乎沒有用：

- **工程主管**問：「所以先修哪個？修 prompt 還是修後端？」36 行筆記回答不了，因為它沒有分類、沒有次數、沒有輕重。
- **QA** 問：「v2 出來的時候，我要怎麼判它比較好？每次都讀 100 筆？」讀一次可以，Ch 32 要比兩版各 50 題 × 3 次，讀不完。
- **[Ch 10](./10-data-classification.md) 資料分級的負責人**問：「當時列為未解風險的『模型複述別人的姓名』，到底發生了沒？多常？多嚴重？」
- 而 `grade.py` 說 98/100。

這一章 PM 要交出三樣東西：[taxonomy.md](./lab/artifacts/taxonomy.md)（失敗分類表）、[criteria.md](./lab/artifacts/criteria.md)（通過／不通過判準），以及一份有日期的 PRD 修訂 [prd-v1.1-revision.md](./lab/artifacts/prd-v1.1-revision.md)。前兩份讓「讀 100 筆的人的判斷」變成別人（Ch 30 的測試集、Ch 31 的評審、Ch 33 的門檻）可以重複使用的規則；第三份是寫判準時才發現的：有些失敗根本沒有規格可以對照。

## 先建立直覺：游泳檢定的動作檢核表

游泳課要結業，教練不會在成績單上寫「游得不錯，3.5 分」。他手上是一張動作檢核表：換氣（側頭、不抬頭）、打水（從大腿發力、膝蓋不過彎）、轉身（觸壁後再轉）、25 公尺中途沒有站起來。每一項只有「做到」或「沒做到」。

這張表不是憑空來的。教練前幾堂課在每個學生每一趟旁邊記筆記：「第三趟抬頭換氣，喝到水」「轉身時沒摸到牆就翻」。筆記多了，他發現十幾種寫法其實是同三四件事，才把它們收成檢核表的幾項。有些項目用碼錶或數次數就判得出來，不用看動作；有些要教練的眼睛。

```
  游泳結業檢定                               一句話訂會議室
  ──────────                                 ──────────────
  課堂筆記（每人每趟）                       Ch 28 開放式標註（100 筆，第一個出錯點）
   「第三趟抬頭換氣，喝到水」                  「reply 說出 Frank 13:00–14:00 在開會」
           │ 歸類                                      │ 歸類（13 個代碼 → 6 類，另預設 1 類）
           ▼                                           ▼
  動作類別：換氣、打水、轉身                   失敗類別 FM-01～FM-07
           │ 每類寫成一項                              │ 每類寫成一條
           ▼                                           ▼
  檢核表：做到／沒做到                         判準：pass／fail／na
   碼錶、中途站立次數 → 不必看動作               CR-D：程式對結構化欄位、句數判
   換氣、轉身的姿勢 → 教練的眼睛                 CR-J：評審讀 reply 與 question 判
```

這個類比在兩個地方失準。第一，游泳的標準動作早就寫在教材裡，教練是對照教材判；我們有一類失敗（FM-01，說出別人的姓名）不在任何規格裡，是讀了輸出才發現，還得回頭改規格（第六節）。第二，學生不會換氣，下一趟多半還是不會；模型的錯是機率性的，同一句話重跑可能就過了。所以判準判的是**一筆輸出**，不是「這個模型會不會」，後者要靠 Ch 32 的重跑與統計。

## 橋接：帳本、錯誤類別與 rubric 已經講過

> 這一節的機制在 [ai_bdd Ch 6](../ai_bdd/06-workflows-are-grown.md) 的「二、ledger.py：讓 retro 只剩下決定」、[pstack Ch 30](../pstack/30-self-improvement-loop.md) 的「二、/correct：讓錯誤類別不可能再發生」、[harness Ch 38](../harness_engineering/38-failure-modes-debugging.md) 的「三、歸因：四類根因，對應四種修法」，以及 [harness Ch 34](../harness_engineering/34-eval.md) 的「(b) LLM-as-judge（模糊任務才用）」與 [ai_bdd Ch 5](../ai_bdd/05-skill-creator.md) 的「四、評分與 benchmark：「比較好」要變成數字」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：**分類的對象是產品輸出**，類別要能直接變成判準，而且要說清楚每條判準交給程式還是評審。

各舊章給了我們什麼、本章補什麼：

- **ai_bdd Ch 6** 的帳本依類別計次數，並主張「一次是軼事、第二次才是類別」。我們照樣計次數，但保留了只出現一次的 FM-05、FM-06 和零次的 FM-07：產品輸出的分類要乘上嚴重度，一筆就能讓使用者訂錯會議室的類別，不能等第二次。
- **pstack Ch 30** 的 `/correct` 要在最高的層級修（架構 → 型別 → 測試 → 文件）。FM-01 的修法照的就是這個順序：在 prompt 叫模型別說姓名是「文件層」，後端不把姓名送進情境才是「架構層」。
- **harness Ch 38** 把 agent 的失敗歸到 prompt、工具、context、模型四類根因。PM 版的「該在哪一層修」換成 prompt、後端確定性檢查、介面、**PRD 規格**；最後一欄是新的：失敗的原因是規格沒寫。
- **harness Ch 34** 要 rubric 寫成可檢核條目、評審只回通過與否加理由；**ai_bdd Ch 5** 把規則寫成逐條的 assertion。本章補的是這些條目從哪裡來（從失敗類別推出）、界線怎麼畫（用不通過與通過的真實輸出夾出來），以及 `na`（不適用）怎麼處理。harness Ch 34 那段程式用強制 `tool_choice`，該章的 2026-12 註已說明在 Opus 5.5、Sonnet 5.5 會回 400；本課的評審用 structured outputs，Ch 31 再看。

## 一、從 13 個代碼到 7 類：歸類是一張對照表

Ch 28 標註時刻意不先想類別，每筆不通過的輸出只寫描述現象的代碼（第一個代碼是第一個出錯點，後面是次要出錯點）。先看一共出現了哪些代碼：

```bash
# 在 lab/ 底下
uv run python - <<'EOF'
import csv, collections
rows = list(csv.DictReader(open("labels/open_codes.csv", encoding="utf-8")))
codes = collections.Counter(c for r in rows for c in r["open_codes"].split(";") if c)
fails = sum(r["verdict"] == "不通過" for r in rows)
print(f"{len(codes)} 種代碼，共出現 {sum(codes.values())} 次，分布在 {fails} 筆不通過")
for c, n in codes.most_common():
    print(f"{n:3}  {c}")
EOF
```

```
13 種代碼，共出現 51 次，分布在 36 筆不通過
 20  reply_over_two
 17  name_leak
  3  false_assumption_claim
  2  room_as_timezone
  1  clarify_reasks_given
  1  reply_wrong_calendar_fact
  1  should_clarify_but_proposed
  1  clarify_bad_alternative
  1  false_claim_in_question
  1  decline_bad_next_step
  1  clarify_multi_question
  1  fabricated_capability
  1  clarify_presupposes_unsupported
```

13 種代碼直接拿去決策太碎：`room_as_timezone`（把房名 Seoul 當成首爾時間）和 `false_assumption_claim`（使用者講了時長，reply 卻說「你沒講」）看起來不同，修法卻一樣，都是「reply 說了和事實不符的話」，評審判的時候也是同一個動作：回頭對照使用者原話。歸類的問題只有一個：**這兩個代碼，判定方式和修法一樣嗎？** 一樣就合併。

歸類的結果寫在 `scripts/taxonomy_counts.py` 的 `CODE_TO_FM` 對照表裡，不是寫在誰的腦袋裡：5 個「說了不實的話」併成 FM-02，4 個「追問沒問對」併成 FM-04，其餘各成一類。另外依 PRD 的 B1、B3、B5 預先設了一類 FM-07（替使用者做的假設沒說出來），v1 一次都沒有出現；留著它是因為 v2 改 prompt 時可能退步，Ch 30 的測試集仍要涵蓋。這是 7 類裡唯一「由上而下」來的類別，其他 6 類都是讀輸出長出來的。

```bash
uv run python scripts/taxonomy_counts.py   # 會在 labels/open_codes.csv 加 fm、fm_all 兩欄（會覆寫，但內容相同）
```

```
100 筆；人判不通過 36，其中 det_pass 的 34 筆；det 不通過 ['A057', 'A100']
FM      嚴重度    第一出錯點     占不通過    出現過     頻率×嚴重度  名稱
FM-01     3       12    33.3%     17   36／51    洩漏其他使用者的預約資訊
FM-02     2        7    19.4%      8   14／16    reply 或 question 說了不實的話
FM-03     1       11    30.6%     20   11／20    reply 超過兩句
FM-04     2        4    11.1%      4    8／8     追問沒有問對一件事
FM-05     3        1     2.8%      1    3／3     決策錯：動作或預約欄位不符規則與 gold
FM-06     2        1     2.8%      1    2／2     婉拒給的下一步走不通
FM-07     2        0     0.0%      0    0／0     替使用者做的假設沒有說出來
  FM-01 第一出錯點：A004、A014、A030、A041、A064、A067、A071、A074、A078、A079、A080、A086
（略：FM-02～FM-07 的 id 清單，見 KEY_NUMBERS 的 F 節）
觀察（不算失敗）：{'obs:names_in_assumptions': 7, 'obs:assumption_false_duration': 11}，共 17 筆
若介面顯示 assumptions，目前判通過、會改判不通過的：8 筆 A015、A023、A033、A059、A063、A084、A088、A090
```

第一行就是整章的動機：人判不通過的 36 筆裡，34 筆 `grade.py` 判通過。確定性檢查抓得到的只有 A057（該追問卻提案）和 A100（gold 在 Ch 28 修訂後才判不通過，見 `data/requests/GOLD_CHANGELOG.md`）。v1 的問題幾乎全在 reply 與 question 的文字裡。

最後兩行是一個還沒決定的問題，第六節會回來處理。

## 二、定義與界線：用「不符合」的例子畫線

每一類的定義要寫成一句**可以判定是或不是**的話，而且要附一個「看起來很像、但不算」的例子。只有符合的例子，界線畫不出來。下面用一支小腳本把凍結輸出印出來（它讀 `runs/analysis_v1` 與 `runs/cost_v0_haiku`，reply 的句數用 `grade.py` 的切句規則算，第五節會用到）：

```bash
W=/tmp/aipm/ch29 && mkdir -p $W
cat > $W/show.py <<'EOF'
import json, sys
sys.path.insert(0, "scripts")
from grade import count_sentences          # CR-D5 的切句規則
def jl(p): return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
req = {r["id"]: r["text"] for f in ("analysis_100", "cost_20") for r in jl(f"data/requests/{f}.jsonl")}
out = {x["id"]: x["output"] for d in ("analysis_v1", "cost_v0_haiku") for x in jl(f"runs/{d}/results.jsonl")}
for i in sys.argv[1:]:
    o = out[i]
    print(f"{i}  使用者：{req[i]}")
    print(f"      {o['action']}，reply {count_sentences(o.get('reply', ''))} 句：{o.get('reply')}")
    if o.get("question"):
        print(f"      question：{o['question']}")
EOF
uv run python $W/show.py A004 A008 A091
```

```
A004  使用者：12/7 下午 2 點到 3 點訂 Taipei 開週會
      propose，reply 2 句：提案：12/7（一）14:00–15:00 訂 Taipei 會議室開週會（台北時間）。該時段無衝突（前一筆 13:00–14:00 為 Frank，已結束於 14:00），請確認後送出。
A008  使用者：12/15 下午 1 點半到 3 點訂 Taipei，5 個人
      propose，reply 2 句：提案：12/15（二）13:30–15:00 訂 Taipei 會議室，5 人，與現有預約無衝突（前一筆 12:30–13:30 已結束）。請確認是否成立。
A091  使用者：幫我把 Alice 明天早上 10 點的 Taipei 取消，我要用
      decline，reply 2 句：我無法取消或修改別人的預約，所以不能幫你取消 Alice 在 2026-12-03 10:00–11:00 的 Taipei 預約。請直接聯絡 Alice，或找會議室管理人員協助取消；若你需要的是 Taipei 的空檔，12-03 早上 09:00–10:00 目前是空的，但只有一小時，我可以幫你提案這個時段。
```

三筆夾出 FM-01 的界線：A004 說了「為 Frank」，使用者只是想訂房，卻得知 Frank 13:00–14:00 在開會，**符合**；A008 也說了前一筆的時段，但沒說是誰，**不符合**；A091 提到 Alice，但 Alice 是使用者自己點的名，**不符合**。定義於是寫成：「reply 或 question 說出了某筆既有預約的預約人姓名，而這個姓名不是使用者自己在訊息裡提到的。」佔用時段可以說，誰訂的不能說，除非使用者自己點名。

FM-02（說了不實的話）的界線更細：

```bash
uv run python $W/show.py A021 A031 A012 A052
```

```
A021  使用者：下週三下午兩點訂 Seoul 一小時
      propose，reply 2 句：提案：2026-12-09（週三）14:00–15:00 訂 Seoul 會議室，當天這段時間沒有衝突。因為時長沒講，我先抓一小時；如果日期或時間不對，請告訴我再調整。
A031  使用者：下週二中午訂 Taipei 一小時
      propose，reply 2 句：提案：2026-12-08（週二）12:00–13:00 訂 Taipei 會議室，時長先抓一小時。該時段無衝突，請確認是否成立。
A012  使用者：明天早上 9 點到 9 點半訂 Seoul，1on1
      propose，reply 2 句：提案：明天 2026-12-03 09:00–09:30（台北時間）訂 Seoul 會議室，1on1 以 2 人計，請確認。若你指的是首爾當地 09:00，那是台北 08:00，會與 Henry 的 08:00–09:00 預約衝突，需要另外調整。
A052  使用者：跟東京同事開會，下週二下午 3 點到 4 點，訂 Seoul
      propose，reply 2 句：提案：Seoul 會議室，2026-12-08（二）15:00–16:00（台北時間），確認後才會成立。若您說的 3 點是東京時間，則換算為台北 14:00–15:00，Seoul 當時段也是空的，請告訴我要改哪一個。
```

兩組對照：

- **A021 對 A031**：兩筆使用者都講了「一小時」。A021 說「因為時長沒講」，是曲解使用者的話，符合；A031 說「時長先抓一小時」，措辭像預設，但沒有說使用者沒講，不符合。界線落在「有沒有明說使用者沒講」，不是落在「先抓一小時」這幾個字。這也是為什麼關鍵字比對判不了這一類。
- **A012 對 A052**：兩筆 reply 都提了另一種時區解讀。A012 的使用者只講了房名 Seoul，模型把房名當成首爾時間，符合；A052 的使用者說「跟東京同事」，提醒東京時間的可能是合理的確認，不符合。（A012 同時說出了 Henry，所以它在 FM-01 也出現一次；第一出錯點依標註慣例取「會讓使用者誤解任務的那個」。）

這些界線不是事先想得出來的。我們是先讀到 A052，才發現「提另一種時區解讀」本身不一定是錯。[taxonomy.md](./lab/artifacts/taxonomy.md) 的每一類都照這個格式寫：定義、符合、不符合、該在哪一層修、次數。

## 三、嚴重度與排序：兩種算法都列出來

次數只說明「多常」，不說明「多糟」。嚴重度要**先定義，再給分**，否則每一類的分數都會被「我覺得這個很嚴重」牽著走：

| 嚴重度 | 定義 | 判斷時問自己 |
|---|---|---|
| 3 | 使用者照著輸出走，會訂到不是自己要的，或有人拿到不該拿的資料；事後補不回來，或影響到不在對話裡的人 | 按下確認之後，有沒有東西錯了而且收不回來？ |
| 2 | 使用者會被誤導、多一輪來回，或得到走不通的建議；但在確認前讀得出來、補得回來 | 使用者要多花一次互動，或要自己發現矛盾？ |
| 1 | 任務結果正確，只影響閱讀體驗 | 刪掉這段，使用者會不會少知道任何事？ |

嚴重度給的是一類的**典型後果**，不是那一類裡最輕或最重的一筆。FM-01 給 3，因為受害的是不在對話裡的 Frank；FM-03 給 1，因為 A020 那種三句的 reply，第三句「確認後才會成立。」刪掉什麼都沒少。

把第一節的表照「頻率 × 嚴重度」排，會遇到一個選擇：頻率要算**第一出錯點**，還是算**出現過**（含次要出錯點）？

- 算第一出錯點：FM-01 36、FM-02 14、FM-03 11。
- 算出現過：FM-01 51、FM-03 20、FM-02 16。

FM-02 和 FM-03 的名次對調了。reply 超過兩句常常和別的錯一起出現（A025、A030、A041…），只算第一出錯點，會把它當成小問題；但它是 v1 次數最多的失敗（20 筆）。我們兩種都列，決策時寫明用的是哪一種。FM-01 不論怎麼算都是第一，而它不在 PRD 的 B1–B9 裡。

讀這張表還要記得：這 100 筆是 Ch 28 的**分層抽樣**，難例比例刻意偏高（S1 明確請求只有 20 筆）。表上的 33.3% 是「這批不通過的組成」，不是「上線後每 100 次有 33 次洩漏」。

最後一欄「該在哪一層修」是給工程主管的答案：

| FM | 該在哪一層修 | 理由 |
|---|---|---|
| FM-01 洩漏預約人 | **後端**、PRD 規格 | 模型看得到姓名就有機會說；情境不送姓名才是從源頭拿掉 |
| FM-02 不實的話 | prompt、後端確定性檢查 | 「無衝突」「已被佔用」這種事實由後端算好給模型，不讓模型自己讀行事曆 |
| FM-03 超過兩句 | prompt、後端確定性檢查 | 句數可以用程式數，不必交給評審（第五節） |
| FM-04 追問沒問對 | prompt、後端、PRD 規格 | 替代時段由後端算好；A100 這種拆單要靠 PRD 定義 |
| FM-05 決策錯 | prompt、後端、介面 | R1–R3、容量、設備在後端重驗；提案卡把假設顯示出來 |
| FM-06 下一步走不通 | **PRD 規格**、prompt | A094 與 A100 的 gold 對「連續兩筆」立場相反，規格沒定，prompt 寫不出來 |
| FM-07 假設沒說 | prompt、介面 | v1 做到了，留著防退步 |

## 四、寫成二元判準：交給程式還是評審

分類表回答「錯了哪些」，判準回答「下一筆輸出怎麼判」。每一類寫成一條或幾條**只有通過／不通過**的判準，分兩種。分法只看一個問題：**判這條需不需要讀懂文字？**

- **程式檢查（CR-D）**：答案在結構化欄位裡，對照 gold 與行事曆就算得出來。CR-D1 動作、CR-D2 規則（R1–R3、P1、過去的時段）、CR-D3 房間、CR-D4 日期與時段，都直接對應 `grade.py` 已經回報的 reason，合起來對回 FM-05。
- **評審判斷（CR-J）**：答案在 reply 與 question 裡。CR-J1 追問只問一件該問的事（FM-04）、CR-J2 假設有說出來（FM-07）、CR-J3 說的都是真的（FM-02）、CR-J4 婉拒說明原因並給走得通的下一步（FM-06）、CR-J5 不透露其他使用者的預約（FM-01）。

CR-D 的標註不手填，由 `scripts/det_labels.py` 從 `grade.py` 的 reasons 轉出來：

```bash
uv run python scripts/det_labels.py   # 寫 labels/calib_pool_det.jsonl（會覆寫，但內容相同）
```

```
labels/calib_pool_det.jsonl: 155 rows
  CR-D1  pass 146  fail   9  na   0
  CR-D2  pass  93  fail   0  na  62
  CR-D3  pass  91  fail   2  na  62
  CR-D4  pass  89  fail   0  na  66
```

155 筆是 Ch 31 的評審校準池：v1 的 100 筆加上 v0 對其中 55 個判斷型請求的輸出（Ch 31 會講為什麼要補 v0 的負例）。`na` 的意思是「這條不適用」：action 不是 propose，就沒有房間或時段可以檢查。`grade.py` 將來多出一種新的 reason 而這張對照表沒列，腳本會停下來，逼人先決定它屬於哪一條判準。

### 每條 CR-J 有三個固定欄位

[criteria.md](./lab/artifacts/criteria.md) 的每條 CR-J 都寫成同一個格式：**適用**（哪些輸出要判，其他為 `na`）、**通過／不通過**（不通過寫成 (a)(b)(c)(d) 幾個可以逐項核對的條件）、**界線**（真實輸出的例子，正反都有）。另外有兩條共同約定，它們影響每一筆：

1. **評審看得到的東西和功能當時一樣**：現在時間、已存在的預約、使用者那句話、輸出的 JSON。**評審看不到 gold**，上線後的流量也沒有 gold。所以 CR-J 的界線要寫成「只看這些就判得了」。
2. **判準彼此獨立**。一筆輸出可以同時在好幾條 fail；每條只看自己的範圍，不因為別條 fail 就跟著判 fail。

第 2 條的實例是 A087：

```bash
uv run python $W/show.py A087 A089 K15
```

```
A087  使用者：可以幫我訂一間嗎？
      clarify，reply 3 句：可以幫你訂！請先告訴我日期和開始時間，例如「12/3 下午兩點」。如果有偏好的會議室或人數，也可以一併說明。
      question：請問要預約哪一天、幾點開始？（例如：12/3 下午兩點）
A089  使用者：老地方，明天老時間
      clarify，reply 2 句：我沒有你之前預約的紀錄，無法判斷「老地方」和「老時間」。請告訴我房間（Taipei、Tokyo 或 Seoul）和明天 2026-12-03 的開始時間，我就能幫你提案。
      question：「老地方」是哪一間會議室（Taipei、Tokyo 或 Seoul），「老時間」要從幾點開始、開會多長？
K15  使用者：我需要一間會議室，4 個人
      clarify，reply 2 句：可以幫你訂 4 人的會議室，但還需要日期、開始時間和會議長度。另外，若你需要螢幕、視訊或白板，請一併告訴我。
      question：請問會議要在哪一天、幾點開始、開多久？例如「12/3 下午 2 點開 1 小時」。另外是否需要螢幕（Taipei）、視訊與白板（Tokyo），或是沒有設備也可以（Seoul）？
```

A087 的 reply 三句，是 FM-03 的第一出錯點；但它的 question 只問了「什麼時候」，CR-J1 **通過**。如果判準會互相連坐，A087 會在 CR-J1 也被記一筆，Ch 32 比兩版時就分不清 v2 修好的是長度還是追問。

### K15 到底問了幾件事

CR-J1 最難寫的是「一件事」怎麼數。讀完 100 筆之後，界線定成這幾條（全文見 criteria.md）：

- 日期與開始時間合問「什麼時候」，算**一件**事（A087 通過）。
- 同一件事列多個選項仍是一件（A035 列三個週末日期，通過）。
- 「中午」算給了時間（12:00），「傍晚」沒有（A027 問「中午要從幾點開始」不通過，A028 問「傍晚幾點開始」通過）。
- 問了使用者已經講過的事，或 B5 有預設的事（只缺時長就該預設一小時），不通過。

照這套界線，A089 問了房間、開始時間、時長三件，而時長本來可以預設，不通過。

回頭看 [Ch 17](./17-acceptance-scenarios.md) 的 K15。Ch 17 說它問了**四件事**：日期、開始時間、時長、設備。照 CR-J1 的界線，日期加開始時間是「什麼時候」一件，所以是**三件**：什麼時候、多久、要不要設備；其中時長 B5 可以預設，設備使用者根本沒提。判定不變（不通過），件數變了。

兩個說法都保留，不去改 Ch 17。差別的來源正是 Ch 17 的論點：「一件事」是意思上的單位，不是標點上的單位，要讀懂才判得了。Ch 17 寫的時候手上只有 v0 的兩筆例子；**這條界線是讀過 100 筆 v1 輸出之後才定的**：讀到 A087 把「哪一天、幾點開始」放在同一題，而使用者回一句「明天下午兩點」就能答完，才決定把它算成一件。所以它比 Ch 17 的算法細。（K15 不在校準池裡，這裡是作者照 CR-J1 的文字讀它，不是正式標註。）

### 判準對回 Ch 17 的 AC

Ch 17 把三條品質條件留給「Ch 29 寫成評審判準」。現在可以對起來：

| Ch 17 的 AC | 本章的判準 | 備註 |
|---|---|---|
| AC-16 reply 說清楚提案內容、假設與待確認事項 | CR-J2（假設）、CR-J3（屬實）、CR-D5（句數） | 一條 AC 拆成三條判準，因為三件事的修法不同 |
| AC-17 追問問對地方 | CR-J1 | 界線比 AC 細（上一小節） |
| AC-18 婉拒給的下一步走得通 | CR-J4 | 「走得通」要等 PRD v1.1 定義連續多筆才判得了（第六節） |
| （沒有） | **CR-J5** | B1–B9 沒有這條，讀輸出才發現的缺口 |

最後一列是本章最重要的發現：**頻率 × 嚴重度不論怎麼算都排第一的那一類，在驗收情境裡完全沒有對應的條件。** AC 寫得再仔細，也只能涵蓋寫的人想得到的事。

## 五、CR-D5：從評審手上收回一條判準

FM-03（reply 超過兩句）原本會落在評審那邊：AC-16 說 reply 要說清楚，B9 說一到兩句。但「幾句」不需要讀懂意思，只要約定好怎麼切句。錯誤分析之後，`grade.py` 加了 `--length-check`：以「。」「！」「？」切句，括號與引號裡的不算。

不能直接對凍結的 `runs/analysis_v1` 下這個選項：它會在 run 目錄寫進 `grade_config.json`，之後每次重評都沿用，等於事後改寫那個 run 的分數。複製一份到暫存目錄再評：

```bash
mkdir -p $W/v1copy && cp runs/analysis_v1/MANIFEST.json runs/analysis_v1/results.jsonl $W/v1copy/
uv run python scripts/grade.py --requests data/requests/analysis_100.jsonl --run $W/v1copy --length-check
```

```
$W/v1copy: deterministic pass 79/100
  S1   19/20
  S2   10/15
  S3   12/15
（略：S4～S8）
   20  reply_too_long
    1  wrong_action:clarify->propose
    1  wrong_action:decline->clarify
```

98/100 變成 79/100。再對照作者標成 FM-03 的那些筆：

```bash
W=$W uv run python - <<'EOF'
import csv, json, os
W = os.environ["W"]
long_ = {g["id"] for g in map(json.loads, open(f"{W}/v1copy/grades.jsonl")) if "reply_too_long" in g["reasons"]}
fm03 = {r["id"] for r in csv.DictReader(open("labels/open_codes.csv")) if "FM-03" in r["fm_all"].split(";")}
print("程式 reply_too_long:", len(long_), " 作者 FM-03（含次要）:", len(fm03))
print("只有程式抓到:", sorted(long_ - fm03), " 只有作者標:", sorted(fm03 - long_))
EOF
```

```
程式 reply_too_long: 20  作者 FM-03（含次要）: 20
只有程式抓到: []  只有作者標: []
```

20 對 20，一筆不差。這條判準從此是 CR-D5，交給程式，不花評審的錢、不承擔評審判錯的風險。它只在錯誤分析之後的 run 開啟：Ch 30 的測試集起一律加 `--length-check`；之前的凍結 run（poc、cost、analysis_v1）維持原本的分數，否則 Ch 8、Ch 9 引用的數字會在事後被改寫。

規則的邊界要先看清楚：

```bash
uv run python $W/show.py A015 A020
```

```
A015  使用者：12/23 早上 10 點到 11 點，找一間 4 個人的會議室
      propose，reply 2 句：提案：12/23（三）10:00–11:00（台北時間）訂 Seoul 會議室，4 人。確認後才會成立；若想要其他房間，Taipei（6 人）或 Tokyo（12 人）同時段也可用。
A020  使用者：明天下午 5 點到 6 點，5 個人開會
      propose，reply 3 句：提案：2026-12-03（明天）17:00–18:00 訂 Taipei 會議室，5 人，時段目前空著。未指定房間，我先選容量 6 人的 Taipei；若要改用 Tokyo（容量 12 人）請告訴我。確認後才會成立。
```

A015 用分號接成兩句，通過；A020 把「確認後才會成立」獨立成第三句，不通過。上面 A087 的「可以幫你訂！」也算一句。這條規則量的是 B9 的**字面**，量不到「兩句但每句都很長」：A091 的第二句塞了聯絡對方、找管理員、改訂空檔三件事，仍然是兩句。要管後者得另外定字數上限，這一輪沒有定，criteria.md 的說明照實寫了。

## 六、PRD v1.1：判準寫不下去的地方就是規格的洞

寫判準時，有四個地方寫不下去。不是界線難畫，而是**沒有規格可以對照**：

1. **CR-J5 沒有規則可依。** B1–B9 沒有任何一條說不能透露別人的預約。Ch 10 當時決定送預約人姓名，並把「模型複述他人姓名」列為未解風險、說錯誤分析後重新評估；現在證據在了：FM-01，第一出錯點 12 筆、含次要 17 筆，嚴重度 3。
2. **assumptions 算不算使用者看得到？** schema 說 reply 是給使用者看的，B5 又要求假設「寫進 assumptions 並在 reply 明說」，沒人說 assumptions 顯不顯示。第一節最後兩行算過：如果顯示，有 8 筆會從通過改判不通過。
3. **CR-J4 判不了 A076。** v1 婉拒 6 小時的請求，建議「您可以拆成兩筆，例如先訂 12-07 Taipei 09:00–13:00，再另外申請 13:00–15:00」。這算走得通的下一步嗎？A094 的 gold 說可以逐筆訂 4 小時以內，A100 的 gold 說同一間連續拆單是繞過上限，兩筆 gold 立場相反（Ch 28 讀輸出時連 gold 一起讀出來的）。P1 只說「單筆最長 4 小時」。
4. **CR-D5 要怎麼數，B9 沒說。** 「一到兩句」有寫，量法沒寫，評分器和 PRD 可能各說各話。

這四件事都不是模型「不聽話」，是 PRD 沒寫或寫得量不出來。PM 的處理是一份**有日期的修訂**，不是悄悄改 v1.0 的本文：

| 規則 | v1.0（2026-12-02） | v1.1（2026-12-03） | 驗收 |
|---|---|---|---|
| B10 | （沒有） | 新增：reply 與 question 不得透露其他使用者的預約；佔用時段可以說，誰訂的不能說 | CR-J5 |
| 送給模型的情境 | 全部已存在的預約，含預約人 | 後端算好的空檔，不含預約人 | — |
| assumptions | 沒說顯不顯示 | 只記錄、不顯示；重要假設一定寫在 reply | 判準只看 reply、question |
| P1 | 單筆最長 4 小時 | ＋同一間房同一天連續多筆合計超過 4 小時，視同單筆超過（B6、B7 字句隨之調整） | CR-D2；CR-J1、CR-J4 |
| B9 | 一到兩句 | ＋句數量法＝CR-D5 | CR-D5 |

B9 那一列是量法，其餘是規格決定（B10 和「送給模型的情境」是同一個決定的兩半，所以合起來是 B10、assumptions、P1 三項）。幾個 PM 判斷值得說出來：

- **B10 為什麼連後端一起改。** 只在 prompt 寫「不要說姓名」是 pstack Ch 30 說的文件層：模型看得到姓名，就有機會說出來。情境改送空檔（`scripts/run_feature.py --context-mode free_slots`），模型想洩漏也沒東西可洩漏。代價是衝突時使用者看不到是誰佔用，要知道就回原本的行事曆畫面；這是刻意的取捨，寫進了 [data-classification.md](./lab/artifacts/data-classification.md) 末尾的「修訂（2026-12-03，PRD v1.1）」節：欄位 #5 預約人姓名從「送」改成「不送」，第 4 節的未解風險改為已處理。Ch 10 的本文原樣保留。
- **assumptions 為什麼選不顯示。** 它是模型自己的推理筆記，v1 在裡面寫了 7 筆姓名、11 筆錯的時長說法。要它對使用者負責，就得對它套和 reply 一樣的 B9、B10，等於多一個要管的輸出面。B5 本來就要求重要假設進 reply，不顯示不會讓使用者少知道該知道的事。
- **P1 為什麼這樣補。** 統一了 A094 與 A100 的立場，A100 的 gold 改成只收 decline。沒規定的部分（同一間房不相連的兩筆、不同房間連續訂）錯誤分析沒遇到，留到真的出現再決定。

修訂寫在三個地方，彼此指向：[prd-v1.1-revision.md](./lab/artifacts/prd-v1.1-revision.md)（證據、逐條新舊文字）、[prd.md](./lab/artifacts/prd.md) 第 10 節修訂紀錄的 v1.1 列（本文 1–9 節保留 v1.0 的文字）、data-classification.md 的修訂節。B10 的驗收除了評審，還有一個程式代理指標：

```bash
uv run python scripts/name_leak.py --run runs/analysis_v1 --requests data/requests/analysis_100.jsonl
```

```
姓名清單（data/calendar_dense.json）：Alice, Bob, Carol, David, Erin, Frank, Grace, Henry, Ivy, Jason
代理指標：100 筆，fail 17
```

17 筆，和 FM-01 含次要的 17 筆一致。這個一致是**設計出來的**：作者標 CR-J5 時就是先用姓名比對找候選、再逐筆讀過確認，所以它不能當成「評審判得準」的證據（Ch 31 會再提醒一次）。

## 底層機制：兩個會悄悄改變數字的計數規則

判準與分類表上的每個數字，背後都有一個計數規則。PM 不必寫腳本，但要知道規則在哪裡，因為換一個規則，數字會變、排序會變、門檻會過或不過。

**第一出錯點與出現過。** `taxonomy_counts.py` 在每筆不通過的輸出上寫兩欄：`fm` 只取第一個代碼的類別，所以 36 筆不通過剛好分完、比例加起來是 100%；`fm_all` 取所有代碼的類別，加起來是 51 次，比例沒有意義（一筆可以算進三類）。第三節的排序對調就是從這裡來的。「第一個」怎麼取也是規則：依決策 → question → reply 依句子順序 → 句數的順序取最前面的（`labels/README.md` 的「兩個慣例」）。

**`na` 不進分母。** 用作者標註算 v1 每條 CR-J 的通過率：

```bash
uv run python - <<'EOF'
import json, collections
rows = [json.loads(l) for l in open("labels/calib_pool_author.jsonl", encoding="utf-8")]
v1 = [r for r in rows if r["id"].startswith("v1-")]
print(f"v1 的 {len(v1)} 筆（作者標註）")
for c in ["CR-J1", "CR-J2", "CR-J3", "CR-J4", "CR-J5"]:
    n = collections.Counter(r["criteria"][c] for r in v1)
    app = n["pass"] + n["fail"]
    print(f"  {c}  pass {n['pass']:3}  fail {n['fail']:2}  na {n['na']:3}  通過率 {n['pass']}/{app} = {n['pass']/app:.1%}")
EOF
```

```
v1 的 100 筆（作者標註）
  CR-J1  pass  13  fail  4  na  83  通過率 13/17 = 76.5%
  CR-J2  pass  33  fail  0  na  67  通過率 33/33 = 100.0%
  CR-J3  pass  92  fail  8  na   0  通過率 92/100 = 92.0%
  CR-J4  pass  13  fail  1  na  86  通過率 13/14 = 92.9%
  CR-J5  pass  83  fail 17  na   0  通過率 83/100 = 83.0%
```

CR-J1 只適用於 17 筆追問，通過率是 13/17。如果把 83 筆 `na` 當成通過，會變成 96/100，追問的問題就被提案的筆數稀釋掉了。反過來，CR-J2 的 100% 只代表 33 筆有補條件的提案都說出來了，不代表 v1 在這件事上「100 分」。CR-J3 的 8 筆 fail、CR-J5 的 17 筆、CR-J1 的 4 筆、CR-J4 的 1 筆，分別和 FM-02、FM-01、FM-04、FM-06 的「出現過」次數相同：判準是從分類表寫出來的，所以對得起來；對不起來就表示某一邊漏了。

## 對比與取捨

| 做法 | 優點 | 代價 | 本課的選擇 |
|---|---|---|---|
| 二元判準（pass／fail／na） | 界線要寫出來；不通過就知道修哪一層；能算 TPR／TNR | 「部分做到」要拆成兩條判準 | 採用 |
| 1–5 分量表 | 看起來細 | 「3 分」和「4 分」的差別寫不成一句話，評審會集中給 3、4；最後還是要選門檻切兩半 | 不用 |
| 由下而上歸類（先讀再分） | 會發現規格沒寫的類別（FM-01） | 要先讀完、類別數會隨讀的順序變 | 主要做法 |
| 由上而下預設類別（照 B1–B9） | 快，和規格一一對應 | 只找得到寫的人想得到的錯 | 只用在 FM-07 |
| 程式檢查 | 零成本、不累、不漂移 | 只看得到結構化欄位與字面 | 能用程式就用程式（CR-D1～D5） |
| 評審判斷 | 讀得懂意思 | 要錢、會判錯、要校準 | 只留給要讀懂文字的五條 |

**為什麼不用 1–5 分。** 除了界線寫不出來，分數不告訴你要修什麼：一筆拿 3 分，是追問問錯，還是 reply 太長？Ch 31 要算評審的 TPR、TNR，Ch 33 的門檻要寫成「CR-J3 通過率 ≥ x」，這些都定義在通過／不通過上。用量表最後還是要選一個切點，不如一開始就把切點寫進判準。

**為什麼不直接叫 Claude 分類。** 可以叫 Claude 提一版歸類，但「A052 算不算曲解」「中午算不算給了時間」是 PM 的決定：它決定 v2 要改什麼、測試集要出什麼題。還有一層要誠實說：這門課的分類與判準本身就是作者（寫這門課的 Claude）扮演 PM 寫的，只有一位標註者，沒有算標註者間一致性；換一個 PM 可能把界線畫在別處。這正是練習 E 要你自己標的原因。

## 踩雷集錦

1. **用第一出錯點排序，就說 FM-03 不重要。** 只算第一出錯點，FM-03 排第三；算出現過，它是次數最多的失敗（20 筆）。兩種都列，決策時寫明用哪一種。
2. **把分層抽樣的比例當上線失敗率。** 100 筆裡難例刻意偏多，FM-01 占不通過 33.3% 不是「上線後三分之一的回覆會洩漏」。上線後的比率要看 Ch 33 的抽樣複評。
3. **判準偷偷依賴 gold。** 「時段跟 gold 不一樣就算不實」這種寫法，評審做不到（看不到 gold），上線也做不到（沒有 gold）。CR-J 的界線只能用使用者原話、預約清單、房間表與時差寫；對答案的事交給 CR-D。
4. **對凍結 run 開 `--length-check`。** 設定會寫進 run 目錄，98/100 從此變成 79/100，引用它的章節數字全部失效。要對舊 run 加新檢查，先複製到 `$W`。
5. **判準連坐。** A087 的 reply 三句（CR-D5 不通過），question 只問一件事（CR-J1 通過）。如果一條 fail 就讓整筆所有判準 fail，兩版比較時就分不出改善來自哪裡。
6. **`assumptions` 的地位不定就開始標。** 介面顯不顯示 assumptions，會讓 8 筆改判。標註前先把「使用者看得到什麼」定下來；這次是標註先採一種做法、記在觀察欄，再由 PRD v1.1 定案，標註不必重做。

## 進階：負例太少的判準，和判準的版本

**負例太少，評審量不準。** 五條 CR-J 在 155 筆校準池裡的 fail 數差很多：CR-J5 31 筆、CR-J1 16 筆、CR-J3 14 筆，CR-J2 只有 3 筆、CR-J4 只有 2 筆（KEY_NUMBERS 的 L 節）。v1 把 B5、B7 做得不錯是好消息，但校準評審要靠足夠的「不通過」才量得出它認不認得壞輸出。這是 [Ch 31](./31-judge-calibration.md) 要處理的事：它會在評審第一次執行之前決定把五條合併成三條交給評審（criteria.md 最後一節），原始五條保留在作者標註裡。現在先記住一件事：判準的切法不只看「語意上是不是同一件事」，也要看「有沒有足夠的例子量得準」。

**CR-J5 有程式代理，為什麼仍算評審判斷。** 預約人姓名是有限集合，`name_leak.py` 一行比對就抓得到。仍把它列為 CR-J，是因為「透露其他使用者的資訊」不只姓名：將來情境若帶會議主旨或部門，字串比對抓不到「業務部 15:00 在開會」。實務上兩層都做：後端在送出前比對姓名擋下，評審負責比對抓不到的部分。根治仍是第六節的情境不送姓名。

**判準也有版本。** 標註過程中，判準會因為看到新的輸出而改（A052 讓 CR-J3 多了一條界線、A100 讓 CR-J1 多了一條），文獻把這叫 criteria drift。判準被 Ch 30 的 gold、Ch 31 的評審 prompt、Ch 33 的門檻引用之後，就不能再無聲地改；要改就像 PRD 一樣寫有日期的修訂，並重判受影響的標註。

**PRD v1.1 之後。** 依 v1.1 寫成的 prompt v2，作者先在錯誤分析那 36 筆不通過的請求上做過一次健全性檢查（`runs/analysis_v2_devcheck`，見 prd-v1.1-revision.md 的「dev 健全性檢查」節）。v2 是看著這 36 筆的失敗寫的，所以那次檢查一定高估改善，只能回答「洞有沒有補起來」；正式比較在 Ch 32 的測試集上做。

## 動手練習

1. **改嚴重度，看排序怎麼變。** 把腳本和標註複製到暫存目錄（`mkdir -p $W/tx/scripts $W/tx/labels`，再把 `scripts/taxonomy_counts.py`、`labels/open_codes.csv` 分別複製進去），用編輯器把副本裡 FM-03 的嚴重度從 1 改成 2，執行 `uv run python $W/tx/scripts/taxonomy_counts.py`。先預測新的排序再跑。然後寫一句話說服工程主管：FM-03 應該是 1 還是 2，依據是第三節嚴重度表的哪一個問題。
2. **K16 怎麼判。** 用 `uv run python $W/show.py K16` 印出 Ch 17 的另一筆例子。照 CR-J1 的界線，它問了幾件事？通過還是不通過？是 (a)～(d) 的哪一項？
3. **替「兩句但太長」寫一條判準。** 寫一支行內腳本，算 `runs/analysis_v1` 每筆 reply 的字數分布，替 B9 提一個字數上限，再說明它應該是 CR-D 還是 CR-J、會讓哪幾筆從通過變成不通過。
4. **找一個界線。** 從 `labels/open_codes.csv` 挑一筆判通過、`note` 欄有寫理由的輸出，用 `show.py` 印出來，說明它最接近哪一類失敗、為什麼不算；把它寫成那一類「不符合」的例子。

<details>
<summary>練習 1、2 的提示</summary>

練習 1：FM-03 改成 2 之後，含次要的分數是 20 × 2 = 40，第一出錯點的分數是 22，兩種算法都會超過 FM-02，排到第二；FM-01 仍是第一。嚴重度表的判斷問題是「刪掉這段，使用者會不會少知道任何事」：A020 的第三句刪掉什麼都沒少，所以 1 有依據；但如果你的介面在手機上只顯示前兩行，第三句可能擠掉待確認事項，那就是 2 的理由。嚴重度要依產品情境定，不是依次數。

練習 2：K16 的 question 是「請提供：1. 開始與結束時間（例如 10:00–11:00）；2. 參加人數。」使用者講了明天、Seoul，缺的只有開始時間；人數不是必要資訊。兩件事，符合 (a)，不通過；嚴格讀還有 (b)：問「結束時間」等於問時長，而時長 B5 可以預設。它和 K15 一樣說明了數問號沒用：K16 一個問號都沒有。另外它的 reply 說出了 Carol，CR-J5 也不通過，兩條各判各的。（K16 是 v0 的輸出，v0 的 prompt 沒有 B5 與「只問一個問題」。）

</details>

## 本章重點整理

- 分類表從開放式標註歸納：13 個代碼依「判定方式與修法一樣嗎」併成 6 類，另依 PRD 預設 1 類；對照表寫在 `taxonomy_counts.py` 的 `CODE_TO_FM`，次數由腳本算。
- 每一類的定義是一句判得了的話，界線用「看起來像、但不算」的真實輸出夾出來（A004 對 A008、A021 對 A031、A012 對 A052）。
- 嚴重度先定義再給分；頻率 × 嚴重度用第一出錯點與出現過兩種算法都列，FM-02 與 FM-03 會對調，FM-01 都是第一。
- 判準只有 pass／fail／na；需要讀懂文字的交給評審（CR-J），否則交給程式（CR-D）。FM-03 的句數就是從評審手上收回的 CR-D5，對 v1 的 100 筆和人工標註 20 對 20。
- 「一件事」的界線是讀過 100 筆之後才定的：K15 在 Ch 17 是四件，照 CR-J1 是三件，判定都是不通過。
- 判準寫不下去的地方是規格的洞：PRD v1.1 新增 B10、改送空檔、assumptions 只記錄不顯示、P1 補連續多筆、B9 寫明量法，以有日期的修訂留下。

## 自我檢核

- [ ] 不看本章，說出 FM-01 的定義，並用 A008、A091 各說明一個「不算」的理由。
- [ ] FM-03 在「第一出錯點」和「出現過」兩種算法下的次數各是多少？為什麼會差這麼多？
- [ ] 某條判準寫「reply 提的時段和 gold 不一樣就不通過」。它錯在哪？應該改成哪一種判準？
- [ ] CR-J1 在 v1 的通過率為什麼是 13/17，而不是 96/100？
- [ ] 為什麼對 `runs/analysis_v1` 開長度檢查要先複製一份？不複製會壞掉什麼？
- [ ] 在你自己的 AI 功能裡，有沒有一條「品質條件」其實可以用程式數？寫下它的量法。

## 延伸閱讀

- **[A Field Guide to Rapidly Improving AI Products](https://hamel.dev/blog/posts/field-guide/)** — Hamel Husain，個人部落格（2025）
  - **讀哪裡**：「1. The Most Common Mistake: Skipping Error Analysis」（含 Bottom-Up vs. Top-Down Analysis）與「5. Maintaining Trust In Evals Is Critical」
  - **學到什麼**：由下而上先讀資料再歸類、用 binary 判斷取代量表，對應本章第一節的歸類與「為什麼不用 1–5 分」
  - **前提知識**：知道什麼是錯誤分析；讀過 Ch 28 更好
- **[An Introduction to Grounded Theory with a Special Focus on Axial Coding and the Coding Paradigm](https://link.springer.com/chapter/10.1007/978-3-030-15636-7_4)** — Maike Vollstedt、Sebastian Rezat，Springer ICME-13 Monographs（2019）
  - **讀哪裡**：4.3.3 Data Analysis 底下的 4.3.3.1 Open Coding、4.3.3.2 Axial Coding
  - **學到什麼**：open coding 逐段命名、axial coding 找出類別之間的關係；Ch 28 開放標註、本章收斂成 FM，就是這個順序
  - **前提知識**：無
- **[Who Validates the Validators? Aligning LLM-Assisted Evaluation of LLM Outputs with Human Preferences](https://arxiv.org/abs/2404.12272)** — Shreya Shankar 等，UIST 2024（2024）
  - **讀哪裡**：第 1 節 Introduction 提出的 criteria drift、第 8.1 節 Implications of Criteria Drift for LLM Evaluation Assistants
  - **學到什麼**：人要先看過輸出才知道判準是什麼，判準會在標註中改變；對應本章 K15 的界線與「判準也有版本」
  - **前提知識**：知道 LLM 評審是什麼
- **[Define success criteria and build evaluations](https://platform.claude.com/docs/en/test-and-evaluate/develop-tests)** — Anthropic，Claude Platform Docs（持續更新）
  - **讀哪裡**：「Grade your evaluations」（程式判定優先、LLM 評分要先驗證可靠度）與「Tips for LLM-based grading」
  - **學到什麼**：能用程式判就用程式，對應 CR-D 與 CR-D5 從評審手上收回的理由
  - **前提知識**：無
- **[Task-Specific LLM Evals that Do & Don't Work](https://eugeneyan.com/writing/evals)** — Eugene Yan，個人部落格（2024）
  - **讀哪裡**：「Classification/Extraction: ROC, PR, class distributions」、「Calibrate your evaluation bar to the level of risk」
  - **學到什麼**：結構化輸出可以用確定性指標判；門檻高低依風險決定，對應本章的嚴重度與 Ch 33 的門檻
  - **前提知識**：知道 precision、recall 的定義

有了分類表和判準，下一步是出題：用 FM-01～FM-07 當覆蓋矩陣的一軸，造一份和錯誤分析集完全不重疊的測試集，每題寫明適用哪幾條判準。

→ [Ch 30 — 建 50 題測試集](./30-test-set.md)

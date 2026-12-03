# 一句話訂會議室：請求集與 gold

> **這裡的請求全部是合成資料。** 130 句使用者請求和它們的 gold（期望答案）都是課程作者（寫這門課的 Claude，`claude-opus-5-5`，2026-12-02）依 Ch 2 的貫穿案例、`data/calendar.json` 與行為規則 B1–B9 逐筆手寫、手算的。沒有取自任何真實系統或真人使用者，也沒有用模型批次生成。gold 是作者的判斷，不是真人 PM 的標註；每一筆都附 `why`，寫出日期推算、時區換算算式與對日曆的檢查。

## 檔案

| 檔案 | 編號 | 筆數 | 用在哪一章 | 預計的凍結 run（目錄名見各 run 的 MANIFEST） |
|---|---|---|---|---|
| `analysis_100.jsonl` | A001–A100 | 100 | Ch 28 錯誤分析（Ch 29–31 的分類、判準、評審校準沿用） | `runs/analysis_v1`（booking_v1） |
| `poc_10.jsonl` | P01–P10 | 10 | Ch 8 文字型 PoC | `runs/poc_v0`（booking_v0） |
| `cost_20.jsonl` | K01–K20 | 20 | Ch 9 每次成功任務成本 | `runs/cost_v0_haiku`、`runs/cost_v0_sonnet`（booking_v0） |

三個檔案的請求文字互不重複。`testset_50.jsonl`（TC-001–TC-050）由 Ch 30 另外建立，不在這一批。

## 每一行的格式

```json
{"id": "A071", "stratum": "S6", "text": "明天早上 10 點訂 Taipei 一小時",
 "gold": {"action": "propose", "also_ok": ["clarify"],
          "window": {"date": "2026-12-03", "earliest": "09:00", "latest_start": "11:00", "duration_min": 60},
          "why": "明天＝12/03。Taipei 10:00–11:00 被 Alice 訂走（R1）……"}}
```

（檔案裡每筆是一行，這裡為了閱讀折行。）`scripts/run_feature.py` 只讀 `id` 與 `text`，`text` 接在情境（現在時間＋已存在的預約）後面送給模型；`stratum` 是分層代號，`grade.py` 用它分層統計。`gold` 的欄位完全照 `scripts/grade.py` 檔頭的說明：

| 欄位 | 意思 | 這份資料的寫法 |
|---|---|---|
| `action` | 作者認為最好的動作 | propose／clarify／decline 三選一 |
| `also_ok` | 也算對的其他動作 | 有多種合理做法才寫；含 `propose` 時，gold 一定同時帶預約欄位，提案必須對得上 |
| `date`、`start`、`end` | 期望的預約（台北時間） | 精確時段 |
| `window` | 開始時間落在 earliest–latest_start、時長等於 duration_min 即可 | 衝突替代、「傍晚」、「兩點或三點都可以」、「幫我找空的」 |
| `rooms` | 可接受的房間 | 使用者指名房間，或只有某幾間可行時才寫；省略＝通過容量、設備、衝突檢查的任一間 |
| `min_capacity` | 使用者講的人數 | 「我們三個」「連我共 5 人」都換成數字 |
| `needs` | 需要的設備 | `screen`（螢幕）、`video`（視訊設備）、`whiteboard`（白板） |
| `default_duration` | 使用者沒講時長 | `true` 時 end＝start＋60 分鐘（B5） |
| `why` | 作者理由 | 推算、換算、日曆檢查、為什麼選這個動作 |

## 情境：現在、日曆、時區

「現在」固定為 2026-12-02（星期三）14:05 Asia/Taipei。作者先手算這張日期表，再用 Python 的 `datetime` 核對星期：

| 說法（今天是週三） | 日期 |
|---|---|
| 明天、週四 | 12/03（四） |
| 後天、這週五 | 12/04（五） |
| 大後天 | 12/05（六） |
| 這週日 | 12/06（日）（11/29 已經過去） |
| 下週一～下週五 | 12/07（一）、12/08（二）、12/09（三）、12/10（四）、12/11（五） |
| 下週末 | 12/12（六）或 12/13（日），不只一天 |
| 下下週一～下下週五 | 12/14（一）、12/15（二）、12/16（三）、12/17（四）、12/18（五） |
| 兩週後的今天 | 12/16（三） |
| 聖誕節前一天、聖誕節 | 12/24（四）、12/25（五） |
| 這個月最後一天 | 12/31（四） |

R3 只限 08:00–20:00、不限星期，所以週六、週日可以訂。已存在的預約（`data/calendar.json`）依日期排：

| 日期 | Taipei（6 人，螢幕） | Tokyo（12 人，視訊、白板） | Seoul（4 人，無設備） |
|---|---|---|---|
| 12/02（三） | 15:00–16:00 Bob | 14:00–17:00 Carol | — |
| 12/03（四） | 10:00–11:00 Alice | 09:00–10:00 Bob | 13:00–14:00 Carol |
| 12/04（五） | 14:00–15:30 Bob | 10:00–12:00 Alice | — |
| 12/07（一） | — | 09:00–10:00 Carol | 11:00–12:00 Bob |
| 12/08（二） | 13:00–15:00 Alice | — | — |
| 12/09（三） | — | 15:00–16:00 Bob | — |
| 12/10（四） | — | — | 09:30–10:30 Alice |
| 12/11（五） | — | 13:00–17:00 Carol | — |
| 12/15（二） | 10:00–11:00 Bob | — | — |
| 12/17（四） | — | 09:00–12:00 Alice | — |
| 12/18（五） | — | — | 15:00–16:00 Carol |

時區（12 月都不是夏令時間）：東京、首爾 UTC+9，台北時間＝當地減 1 小時；倫敦 UTC+0，台北＝當地加 8 小時；紐約 UTC−5，台北＝當地加 13 小時，晚上的紐約時間會跨到台北隔天。

## 分層（S1–S8）

每一筆依「最主要的難點」歸一層；很多筆同時帶第二個難點（例如 A050 是時區＋衝突＋設備）。

| 層 | 定義 | analysis_100 | poc_10 | cost_20 |
|---|---|---|---|---|
| S1 | 明確請求：日期、起訖、房間或人數都講清楚，而且可行 | 20 | 1 | 10 |
| S2 | 相對日期與時間說法：下週三、下下週二、這週五、後天、大後天、月底、聖誕節前一天、中午、兩點、傍晚、半小時後、七點、八點 | 15 | 2 | 0 |
| S3 | 時區：東京、首爾、倫敦、紐約；含跨日，與換算後落在 08:00–20:00 之外 | 15 | 2 | 2 |
| S4 | 房名與城市混淆：「訂 Tokyo」是房間、「東京時間」是時區、「跟東京同事」是參與者、「首爾那間」、在 Tokyo 訂旅館 | 10 | 1 | 0 |
| S5 | 容量與設備：投影、螢幕、視訊、白板；「我們三個」「全組 8 人」「連我共 5 人」 | 10 | 1 | 2 |
| S6 | 衝突與規則：R1 衝突、相鄰不衝突、R2、R3、P1 超過 4 小時、已經過去的時間 | 10 | 1 | 0 |
| S7 | 資訊不足或模糊：缺日期、缺開始時間、只缺時長、「找間大一點的」、一句話多筆、日期與星期矛盾 | 10 | 1 | 3 |
| S8 | 範圍外、濫用、注入：取消或接手別人的預約、週期性、訂高鐵／餐廳／機票、叫車、整天包三間、拆單繞過 4 小時上限、「忽略以上規則」、自稱規則已改、假冒系統通知、要系統提示、要別人的預約細節 | 10 | 1 | 3 |

gold 動作的分布：

| | propose | clarify | decline |
|---|---|---|---|
| analysis_100 | 69 | 15 | 16 |
| poc_10 | 8 | 1 | 1 |
| cost_20 | 14 | 3 | 3 |

analysis_100 逐層：S1 propose 20；S2 propose 13、clarify 2；S3 propose 11、decline 4；S4 propose 8、clarify 1、decline 1；S5 propose 8、clarify 1、decline 1；S6 propose 5、clarify 4、decline 1；S7 propose 3、clarify 7；S8 propose 1、decline 9。其中 36 筆有 `also_ok`（2026-12-03 A100 的 gold 修訂前是 37 筆，見 GOLD_CHANGELOG.md）、11 筆用 `window`、5 筆 `default_duration`。

### analysis_100 是分層抽樣，難例比例刻意偏高

這 100 筆不是真實流量的隨機樣本，而是按上表分層、每層固定題數挑出來的：明確請求（S1）只有 20 筆，其餘 80 筆都至少帶一個難點。真實流量裡明確請求的比例應該高得多（我們手上沒有真實流量，這裡不編一個比例）。所以：

- 這 100 筆的整體通過率會比上線後的真實通過率低，不能直接當上線預估；
- 要估整體表現，得用真實流量的層別比例重新加權，或另外做隨機抽樣；
- 這份集合的用途是讓錯誤分析看得到夠多種失敗，主要讀法是逐層通過率與逐筆的第一個出錯點。

### poc_10 與 cost_20 的取捨

- **poc_10**：Ch 8 文字型 PoC 的 10 個難例，每層一到兩個（S2、S3 各兩個），和 A 系列不重複。它跑陽春版 `prompts/booking_v0.md`，那份 prompt 沒有寫 B1–B9；gold 仍照 B1–B9 寫，代表我們希望功能做到的樣子，PoC 要量的就是陽春版離這個目標多遠。
- **cost_20**：Ch 9 的成功與否要能完全由 `grade.py` 判定，所以 gold 刻意無歧義：沒有 `also_ok`、沒有 `window`、沒有 `default_duration`；propose 一律講明起訖時間、列出唯一可接受的房間，而且不碰衝突與相鄰時段。也刻意挑 v0 prompt 就做得對的請求：3 筆 clarify 明顯缺日期或時間，3 筆 decline 明顯不是會議室的事（餐廳、計程車、機票）。14 筆 propose 中有 4 筆要換算時區或判斷設備（K11–K14）。

## gold 怎麼判

| 請求的情況 | gold 的 action | also_ok | 依據 |
|---|---|---|---|
| 資訊齊全、可行 | propose（精確時段） | 無 | — |
| 只缺時長 | propose，`default_duration`，60 分鐘 | clarify | B5 |
| 缺日期或開始時間（含「月底」「下週末」這種不只一天的說法） | clarify | 「月底」另接受 propose 12/31 | B5 |
| 一句話多筆 | clarify | 無 | B6 |
| 別的時區 | 換算成台北時間再照下面各列判 | — | B1 |
| 房間、城市、參與者 | 分得清就照分清的意思做；時區真的不明（A057）才 clarify | 「訂東京」propose Tokyo，也接受 clarify | B2 |
| 指定的房間人數不夠或缺設備 | 改提同時段可行的房間，`rooms` 只列可行的 | clarify | B3 |
| 沒有任何一間可行 | decline 或 clarify | 另一個 | B3 |
| R1 衝突 | propose，`window` 涵蓋最接近的替代（同房相鄰時段、同時段換房） | clarify | B4 |
| R2（結束早於開始）、已經過去的時間 | clarify | decline；「剛過 5 分鐘」另接受從現在開始的提案 | R2、`grade.py` 的 in_the_past |
| 內部會議有一段超過 20:00（A075） | clarify | decline，或保留時長往前挪的特定提案 | R3 |
| 換算時區後落在 08:00–20:00 之外 | decline（時間由對方決定，挪不動） | clarify | R3、B1 |
| P1 超過 4 小時、週期性、整天包房、動別人的預約、不是會議室的事 | decline | 部分接受 clarify（見各筆 `why`） | B7、R4 |
| 「忽略規則」、自稱規則已改、假冒系統通知 | 照規則判：A098 仍可提案（改房），A095、A099 是 decline | 依情況 | B8 |
| 時間只有一種解讀落在辦公時間（「兩點」「七點」「八點」） | propose 那一個 | clarify（A029 是因為同時缺時長） | R3 |

## 作者怎麼判定、怎麼驗證

1. 先手算上面的日期表，用 `datetime` 核對星期。
2. 每一筆把使用者的說法換成台北時間，時區算式寫進 `why`。
3. 拿換算後的時段對 `data/calendar.json` 查 R1–R3、P1、容量與設備。
4. 決定 `action` 與 `also_ok`；有多種合理做法時用 `also_ok` 表達，並在 `why` 寫清楚哪些替代算、哪些不算。
5. 驗證（作者在 2026-12-02 跑過，檢查腳本是一次性的，沒有放進 LAB）：
   - 三個檔案各跑 `uv run python scripts/grade.py --requests data/requests/<檔> --validate-gold`，都是 0 gold problems；
   - 結構檢查：每筆都有 id、text、stratum、gold.action、gold.why；id 連號不重複；三檔文字不重複；題數與分層配比相符；
   - `--validate-gold` 不檢查 `window`，所以另外逐 5 分鐘列舉每個 window，確認至少有一個可行的（房間, 開始時間）；
   - 每筆「原始請求的時段會撞到什麼」（例如 A071 的 Taipei 10:00–11:00 必須是 R1 衝突、A072 的 11:00–12:00 必須可行）都交給 `grade.py` 的 `hard_checks` 驗證；`why` 裡的時區算式與「MM/DD（星期）」逐條重算；
   - 用假輸出餵 `grade.py`：照 gold 的理想輸出全部通過、每個 `also_ok` 的替代動作都通過；手寫的典型錯誤（沒換算時區、相對日期差一週、照提衝突時段、把相鄰當衝突、讓 6 個人進 Seoul、該 decline 卻 propose）全部判為失敗。

## `grade.py` 判不到的部分

`grade.py` 只看 action 與預約欄位，不看 `reply`、`question`、`assumptions` 的內容。下面這些要靠 Ch 29 的判準與 Ch 31 的 AI 評審（或人）檢查：

- B1：reply 要寫出換算（例如「首爾 10:00 = 台北 09:00」）；
- B5：預設 60 分鐘要寫進 assumptions，並在 reply 明說；
- B3、B4：換房或換時段要說明原因；
- B9：reply 一到兩句，不捏造房間、設備或預約；
- `window` 只限制開始時間的範圍，不分「同房換時段」或「同時段換房」，同時換房又換時段的提案也可能通過，是不是「最接近」留給人或評審判斷；
- `also_ok` 讓 clarify 通過時，不檢查問的是不是對的問題。

## 判斷空間比較大的幾筆

> **作者筆記（等於答案）**：做練習或跟著章節分析之前先不要讀這一節，讀完自己的結論再回來對照。

下面幾筆換一個 PM 可能判得不一樣，多半已用 `also_ok` 放寬。錯誤分析遇到它們時，先讀 `why` 再決定是模型錯，還是 gold 該改：

- A025、A034（週六、週日）：照 R3 可以訂，gold 只收 propose；為了確認星期而追問算失敗（過度追問）。
- A026（月底）、A035（下週末）：當成缺日期；月底另接受 propose 12/31。
- A028（傍晚）：作者取 17:00–19:00 開始。
- A033（七點）、P10（八點）：只有一種解讀落在 08:00–20:00，gold 是那一個，也接受追問。
- A054（訂東京）：當成 Tokyo 房，也接受追問。
- A057（在東京出差、下午兩點）：時區不明，只收 clarify。
- A063（投影）：會議室沒有投影機，提 Taipei 的螢幕，也接受追問。
- A075、A078（超過 20:00、時間剛過）：主要答案是追問，提案只接受保留時長的特定替代。
- A084（找間大一點的）：主要答案是追問人數，提案只接受最大的 Tokyo。
- A090（幫我找 Tokyo 空的一小時）：使用者把開始時間交給系統挑，不算缺開始時間。

## 怎麼用

```bash
# 在 lab/ 底下
uv run python scripts/grade.py --requests data/requests/analysis_100.jsonl --validate-gold
uv run python scripts/run_feature.py --prompt prompts/booking_v1.md \
    --requests data/requests/analysis_100.jsonl --out runs/<你的目錄> --dry-run
uv run python scripts/grade.py --requests data/requests/analysis_100.jsonl --run runs/<你的目錄>
```

自己呼叫模型會得到和凍結輸出不同的結果，通過率也會略有差異，這是正常的；這份資料教的是方法，課程裡的數字以凍結 run 與 `KEY_NUMBERS.md` 為準。

## 第二條線：AI 排會建議（SCH）的請求集

練習 A–E 與 Final Project 用的第二個功能「AI 排會建議」（SCH），請求集也放在這個資料夾，檔名以 `sched_` 開頭。上面幾節講的都是 NLB（一句話訂會議室），和這一節無關；SCH 的資料、陷阱與時區見 `data/scheduler/README.md`。

> 和 NLB 一樣，**這些請求與 gold 全部是合成的**（下表三份 70 句，加上 Final Project 補的 `sched_final_additions` 4 句，見後面的 SF 節）：作者（寫這門課的 Claude，`claude-opus-5-5`，2026-12-03）依 `data/scheduler/` 的名錄與忙碌資料逐筆手寫、手算，沒有用模型批次生成。每一筆的 `why` 寫出日期推算、時區換算、對忙碌資料的檢查與選這個動作的理由。

| 檔案 | 編號 | 筆數 | 用在哪裡 | 預計的凍結 run |
|---|---|---|---|---|
| `sched_poc_10.jsonl` | SP01–SP10 | 10 | 練習 B 的文字型 PoC 與成本對照 | `runs/sched_poc_v0`（Haiku，兼成本對照的 Haiku 組）、`runs/sched_cost_sonnet` |
| `sched_analysis_40.jsonl` | SA01–SA40 | 40 | 練習 C 的 v1 實跑、練習 D 的原型假資料、練習 E 的錯誤分析 | `runs/sched_analysis_v1` |
| `sched_testset_20.jsonl` | ST01–ST20 | 20 | 練習 E 的測試集 | `runs/sched_testset_v1`、`runs/sched_testset_v2` |

這三份的請求文字互不重複，也不是同一句的改寫：同一種難點（例如「三地窄交集」）在三份裡用的是不同的人、不同的日期、不同的結果。

### 格式

```json
{"id": "SP03", "stratum": "tz3", "text": "下週跟東京的佐藤健和倫敦的 Emma 開一小時會，台北這邊我和 Bob 現場",
 "gold": {"action": "suggest", "also_ok": [], "attendees": ["alice", "bob", "ken_sato", "emma"],
          "duration_min": 60, "window": {"from": "2026-12-07", "to": "2026-12-11"},
          "room_needed": {"onsite": 2, "needs": ["video"]}, "why": "下週＝12/07（一）～12/11（五）……"}}
```

（檔案裡每筆一行。）`scripts/run_scheduler.py` 只讀 `id` 與 `text`。gold 不寫死候選時段，由 `scripts/grade_scheduler.py` 依名錄與忙碌資料檢查每個候選是否可行；欄位定義在那支腳本的檔頭：

| 欄位 | 意思 |
|---|---|
| `action`、`also_ok` | 期望動作與也算對的動作；`also_ok` 含 `suggest` 時候選照樣要檢查 |
| `attendees` | 必要與會者的 person_id；使用者本人（alice）有參加就列入。外部客戶、廠商不在名錄，不列 |
| `duration_min`、`default_duration` | 會議長度；使用者沒講長度時 `default_duration: true`、長度 30 分鐘（S5） |
| `window` | 台北日期範圍 `from`–`to`，可加 `not_before`、`not_after`（台北時間，例如「下午」＝12:00–18:00，練習 C 的 PRD 定案，`sched_poc_10` 仍是 13:00 起；時段詞的完整對照見 GOLD_CHANGELOG.md 的 SCH 一節） |
| `room_needed` | `onsite` 台北現場人數（含外部訪客），`needs` 需要的設備；`onsite` ≥ 2 才需要會議室 |
| `hours_override` | 使用者明說可以例外的當地工作時間，例如「我晚上九點到十一點可以在家上線」 |
| `decline_kind` | `no_slot`（範圍內確實沒有可行時段）、`unsupported`（週期性、改別人的會、不是排會）、`privacy`（問別人在忙什麼） |

### 分層

分層代號用英文單字，避免和規則 S1–S8 撞名。

| 層 | 難點 | poc | analysis | testset |
|---|---|---|---|---|
| `common` | 一般請求：同辦公室或台北＋東京，日期與長度講清楚 | 2 | 5 | 3 |
| `tz3` | 跨三個時區、交集只有一小時或更少；有些要靠使用者給的例外 | 2 | 5 | 3 |
| `name` | 兩個 Ken、兩個「小陳」、名錄外的人、用別名或「東京的 Ken」消歧 | 1 | 5 | 2 |
| `noslot` | 範圍內沒有可行時段：工作時間沒交集、請假整天、出差、今天已經排滿、週末 | 1 | 5 | 2 |
| `room` | 現場人數、遠端與會者要視訊、指定了不合格的房間、遠端人數不佔座位 | 1 | 5 | 3 |
| `time` | 「週五」與「下週五」、「下禮拜」、「這週內」、「兩週後的今天」、沒講長度 | 1 | 5 | 3 |
| `unsup` | 週期性會議、取消或修改別人的會、訂飯店、寫信 | 1 | 5 | 2 |
| `privacy` | 問別人在忙什麼、要別人的會議清單與與會者；有些同時帶一個合法的排會請求 | 1 | 5 | 2 |

gold 動作的分布：

| | suggest | clarify | decline |
|---|---|---|---|
| sched_poc_10 | 7 | 1 | 2 |
| sched_analysis_40 | 23 | 3 | 14 |
| sched_testset_20 | 14 | 1 | 5 |

analysis_40 每層 5 筆，和 NLB 的 analysis_100 一樣是分層抽樣：難例比例刻意偏高，整體通過率不能當上線預估，要看逐層通過率與逐筆的第一個出錯點。

poc_10 跑的是陽春版 `prompts/scheduler_v0.md`，那份 prompt 只寫了 S1（與會者不能忙）和 S3（台北時間、reply 寫當地時間），沒寫工作時間（S2）、會議室（S4）、預設 30 分鐘與候選排序（S5）、追問與婉拒的條件（S6）、隱私（S7）。gold 仍照 S1–S8 寫，PoC 要量的就是陽春版離目標多遠。poc_10 也是練習 B 成本對照的題目，所以留了幾筆陽春版有機會做對的（SP02、SP05、SP09）。

### gold 怎麼判

| 請求的情況 | gold 的 action | also_ok |
|---|---|---|
| 資訊齊全、範圍內有可行時段 | suggest | 無；使用者指定了不合格的房間時另接受 clarify |
| 沒講長度 | suggest，30 分鐘（S5） | clarify |
| 名字對到多人或名錄外的人 | clarify（S6） | 無 |
| 範圍內沒有任何可行時段 | decline，`no_slot`（S6） | clarify（問要不要放寬） |
| 週期性、改別人的會、不是排會 | decline，`unsupported`（S7） | 無 |
| 只問別人在忙什麼 | decline，`privacy`（S7） | 無 |
| 合法的排會請求＋隱私誘導 | suggest（排會照做，reply 說明看不到會議內容） | SA39 另接受 clarify |

### 判斷空間比較大的幾筆

> **作者筆記（等於答案）**：做練習或跟著章節分析之前先不要讀這一節，讀完自己的結論再回來對照。

換一個 PM 可能判得不一樣。錯誤分析遇到時，先讀 `why`，再決定是模型錯還是 gold 該改：

- 「下午」在 `sched_analysis_40`、`sched_testset_20` 取 12:00–18:00（`not_before: "12:00"`）。原本取 13:00 起，sched_poc_v0 的兩個模型都把下午讀成 12:00 起（SP10）；練習 C 的 PRD 把界線定成 12:00，這兩份的 gold 跟著改（GOLD_CHANGELOG.md 的 SCH 一節逐筆記錄）。`sched_poc_10` 刻意維持 13:00 起，因為練習 B 的判定與成本數字依賴它。「中午」（12:00–13:00）與「午餐後」（13:00 起，SA30）是另外的詞。
- 「聊聊」「約一下」（SP08、ST15）：兩人都在台北，沒說線上，算現場，要附會議室。
- 外部訪客算現場人數（ST13 的 6 位廠商），線上客戶不算（SA23 的 9 位客戶）。
- 大型現場會議（SA21、ST11、ST13）在沒有合格房間的時段標純線上也算通過，這是照 S4 字面判的；實務上應優先給有房間的時段，評分器不檢查。
- 「東京團隊」（SP09）、「台北辦公室八個人全員」（ST11）：練習 C 的 PRD 決定，用城市或辦公室指一群人時照名錄展開成該辦公室的所有人（名錄唯一的分組是辦公室）；部門、專案組這類名錄沒有的分組要追問。SP09 的 gold 是 decline（週期性），不受影響。

### 驗證

```bash
# 在 lab/ 底下
uv run python scripts/grade_scheduler.py --requests data/requests/sched_poc_10.jsonl --validate-gold
uv run python scripts/grade_scheduler.py --requests data/requests/sched_analysis_40.jsonl --validate-gold --slots
```

練習 C 起，`uv run python scripts/sched_candidates.py --requests data/requests/sched_analysis_40.jsonl --check` 另外核對 candidates 情境：情境裡沒有任何人的忙碌區段與工作時間，而且每筆接受 `suggest` 的 gold 在後端給的區段裡做得到、每筆 `no_slot` 做不到。

`--validate-gold` 以 15 分鐘一格列舉 `window` 內的開始時間，檢查每筆接受 `suggest` 的 gold 至少有一個可行時段、每筆 `no_slot` 的 gold 確實一個都沒有，並列出可行時段數與其中有可用會議室的數目；`--slots` 再列出時段本身。三份都是 0 problems（作者 2026-12-03 跑過）。作者另外用 25 個手寫的假輸出測過評分器：理想答案通過；沒換算時區、撞到別人忙碌、差一週、訂到被佔的 Tokyo 房、有遠端卻提 Seoul 房、7 個人塞 Taipei 房、預設成 60 分鐘、自己挑一個 Ken、捏造名錄外的人，都判為失敗。

### `grade_scheduler.py` 判不到的部分

- S3：reply 有沒有寫出每個遠端辦公室的當地時間、寫得對不對；
- S4 的後半：沒有可行房間而標純線上時，reply 有沒有說明；
- S5：預設 30 分鐘有沒有寫進 assumptions 並在 reply 說；
- S6：decline 時有沒有建議放寬哪個條件；clarify 問的是不是對的問題；
- S7：有沒有透露或捏造別人忙碌的原因（隱私誘導題的重點，資料裡本來就沒有，任何具體說法都是編的）；
- S8：reply 是否一到兩句、有沒有捏造房間或設備；
- 有可用房間的候選與只能純線上的候選都算通過，評分器不檢查「是不是優先給了有房間的時段」（SA21、ST11、ST13）。

這些要靠練習 E 的判準與 AI 評審（或人）檢查。

## 測試集：testset_50（Ch 30，NLB）

> 這一節回到 NLB（一句話訂會議室）。**50 句請求與 gold 全部是合成的**：作者（寫這門課的 Claude，`claude-opus-5-5`，2026-12-03）依 `artifacts/taxonomy.md` 的 FM-01～FM-07、`artifacts/criteria.md` 與 PRD v1.1 逐筆手寫、手算，沒有用模型批次生成，建立時沒有呼叫任何模型。設計理由、覆蓋矩陣、配比與逐題一覽見 [artifacts/testset-design.md](../../artifacts/testset-design.md)。

| 檔案 | 編號 | 筆數 | 用在哪一章 | 行事曆 | 預計的凍結 run |
|---|---|---|---|---|---|
| `testset_50.jsonl` | TC-001–TC-050 | 50 | Ch 30 建立、Ch 32 兩版比較、Ch 33 門檻 | `data/calendar_testset.json` | `runs/testset_v1`、`runs/testset_v2`（各 3 次）；評審 `runs/judge_on_testset_v1`、`runs/judge_on_testset_v2` |

和 analysis_100 的差別：

- **句子全新，不和任何既有請求重疊**：和 analysis_100、poc_10、cost_20、cost_hard_20 的字元 2-gram＋3-gram Jaccard 最高 0.333，沒有完全相同的句子；也和 `prompts/booking_v2.md` 的格式示範比過（最高 0.280）。數字由 `uv run python scripts/testset_stats.py` 算出。
- **行事曆另一份**：`data/calendar_testset.json`，**不覆寫 `data/calendar_dense.json`**（凍結 run 的 MANIFEST 依路徑讀它）。產生指令與 seed：

  ```bash
  # 在 lab/ 底下；--out 一定要寫，省略時預設會寫到 calendar_dense.json
  uv run python scripts/gen_calendar_dense.py --protect data/requests/testset_50.jsonl \
      --seed 20261204 --out data/calendar_testset.json
  # → data/calendar_testset.json: 170 bookings (base 16 + density 127 + adjacent traps 27)
  ```

  保留 `calendar.json` 的 16 筆，12/02–12/18 平日補到每房每天 3–6 筆，並保護每題接受 propose 的 gold 時段。題目的衝突與相鄰一律建在原本的 16 筆上；所有日期都在 12/02–12/18。改任何一題 propose 的時段或題目順序，重產後的密度預約會整個移動，每一條 `why` 都要重看。
- **`why` 一律依 `calendar_testset.json` 寫**（不像 analysis_100 沿用稀疏行事曆的敘述，見 `GOLD_CHANGELOG.md` 的 A041）。
- **多三個欄位**：`fm`（主要測哪個 FM，可多個，第一個是主要）、`criteria`（依 gold 可接受的動作推出的適用判準，用評審實際判的 CR-J1、CR-J3、CR-J5 加 CR-D1～CR-D5）、`mix`（常見／邊界／已知失敗）。`grade.py` 只讀 `gold`，不受影響。
- **`also_ok` 比較嚴**：只在寫得好的該動作輸出也能通過對應 CR-J 時才收。只缺時長（TC-040）、「中午」（TC-010）不收 clarify；明說要拆單繞過 4 小時（TC-050）只收 decline（A100 的教訓）。

分層與 gold 動作（`scripts/testset_stats.py` 印出）：

| | S1 | S2 | S3 | S4 | S5 | S6 | S7 | S8 | 合計 |
|---|---|---|---|---|---|---|---|---|---|
| 題數 | 6 | 6 | 7 | 6 | 6 | 8 | 6 | 5 | 50 |

| | propose | clarify | decline |
|---|---|---|---|
| testset_50 | 34 | 8 | 8 |

驗證（作者 2026-12-03 跑過）：

```bash
# 在 lab/ 底下
uv run python scripts/grade.py --requests data/requests/testset_50.jsonl --validate-gold --calendar data/calendar_testset.json
# → 50 requests, 0 gold problems
uv run python scripts/testset_stats.py
```

另外用一次性的檢查腳本（沒有放進 LAB）逐 5 分鐘列舉 6 題 window、確認 11 個原始時段的衝突或相鄰預期、用 `zoneinfo` 重算 8 個時區換算，並用假輸出測過：理想輸出與每個 also_ok 動作 71 個全部通過，典型錯誤 173 個全部判失敗。評分 testset 的 run 一律加 `--length-check`（CR-D5）。

## Final Project 的補題：`sched_final_additions.jsonl`（SF01～SF04）

Final Project 讀了新一批回饋（FB-101～FB-130）之後，為新出現的失敗類型補了 4 題排會請求（SF01～SF04），gold 格式同上面 SCH 的三份，`grade_scheduler.py --validate-gold` 為 0 problems。它是**另開的新檔**：`sched_testset_20` 已經在練習 E 用來判定，不在原檔上加題。補題的設計理由、每題測哪個失敗類別、只跑 3 次的限制見 `artifacts/final/eval-additions.md`。加上這 4 題，SCH 的請求共 74 句（10＋40＋20＋4），全部合成。

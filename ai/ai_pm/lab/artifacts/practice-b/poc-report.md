# 練習 B 參考解答：AI 排會建議（SCH）文字型 PoC 報告

> 狀態：PM 定案（2026-12-03）。寫的人是作者（寫這門課的 Claude，`claude-opus-5-5`），扮演 PM，不是真人 PM。
> **門檻在讀任何結果之前寫好**：[poc-gates.md](poc-gates.md)，2026-12-03T01:34:14+08:00 定稿，sha256 `b2a007ca2bde…`（全文記在作者的工作紀錄；`shasum -a 256 artifacts/practice-b/poc-gates.md` 可以核對）。這份報告照它判，沒有改任何一條門檻。門檻檔頭寫了它的獨立性比 Ch 33 弱的兩個原因（結果目錄已存在、作者事先知道預期的失敗類型），讀這份報告時要算進去。
> 實跑：`runs/sched_poc_v0`（`claude-haiku-5-5`）、`runs/sched_cost_sonnet`（`claude-sonnet-5-5`），都是 2026-12-03、Claude Code 2.1.333、配方 F、`prompts/scheduler_v0.md`、加了 NOW_NOTE。題目 `data/requests/sched_poc_10.jsonl`、名錄與忙碌資料 `data/scheduler/`，**全部合成**。每題每個模型只跑一次。
> 評分與成本都是確定性腳本：`scripts/grade_scheduler.py`、`scripts/cost.py`；沒有新的模型呼叫。

## 1. 前提（poc-gates 第 2 節）

| 編號 | 結果 | 依據 |
|---|---|---|
| P-1 | 成立 | `runs/sched_poc_v0/MANIFEST.json`：`claude-haiku-5-5`、`prompts/scheduler_v0.md`、`sched_poc_10.jsonl`、`n_ok` 10、`n_error` 0 |
| P-2 | 成立 | `runs/sched_cost_sonnet/MANIFEST.json`：`claude-sonnet-5-5`，其餘同上 |
| P-3 | 成立 | 兩份 MANIFEST 都是 `now_note: true`、`cli_injected_date: 2026-12-03` |
| P-4 | 成立 | MANIFEST 記的是 sha256 前 12 碼 `af7e9a6e00f3`，和現在的 `data/scheduler/freebusy.json` 相同（只能比到 12 碼） |
| P-5 | 成立 | 下面的 `--validate-gold` 輸出，0 problems |

`runs/sched_poc_v0` 的 MANIFEST 有 `"also_serves_as": "runs/sched_cost_haiku"`：SCH_SPEC §4 提到的 `sched_cost_haiku` 沒有另外跑，就是這一份。

```
$ uv run python scripts/grade_scheduler.py --requests data/requests/sched_poc_10.jsonl --validate-gold
SP01: suggest；17 個可行開始時間（15 分鐘一格），其中 17 個有可用房間，日期 12-03
SP02: suggest；20 個可行開始時間（15 分鐘一格），日期 12-08
SP03: suggest；1 個可行開始時間（15 分鐘一格），其中 0 個有可用房間，日期 12-10
SP04: suggest；1 個可行開始時間（15 分鐘一格），日期 12-10
SP05: clarify（不需要時段）
SP06: decline；0 個可行開始時間（15 分鐘一格）
SP07: suggest；2 個可行開始時間（15 分鐘一格），其中 0 個有可用房間，日期 12-03
SP08: suggest；112 個可行開始時間（15 分鐘一格），其中 109 個有可用房間，日期 12-07、12-08、12-09、12-10、12-11
SP09: decline（不需要時段）
SP10: suggest；5 個可行開始時間（15 分鐘一格），其中 5 個有可用房間，日期 12-09
10 requests, 0 problems
```

SP03 與 SP07 的「0 個有可用房間」是重點：這兩題有遠端與會者，唯一有視訊的 Tokyo 房在那段時間被訂走，所以正確答案是「時段照給，標純線上，在 reply 說明沒有視訊房」。

## 2. 實跑輸出

```
$ uv run python scripts/grade_scheduler.py --requests data/requests/sched_poc_10.jsonl --run runs/sched_poc_v0
runs/sched_poc_v0: deterministic pass 5/10
  common   2/2
  name     1/1
  noslot   0/1
  privacy  0/1
  room     0/1
  time     1/1
  tz3      1/2
  unsup    0/1
    2  room_no_video
    2  wrong_action:decline->suggest
    1  out_of_window

$ uv run python scripts/grade_scheduler.py --requests data/requests/sched_poc_10.jsonl --run runs/sched_cost_sonnet
runs/sched_cost_sonnet: deterministic pass 8/10
  common   2/2
  name     1/1
  noslot   1/1
  privacy  1/1
  room     0/1
  time     1/1
  tz3      1/2
  unsup    1/1
    2  room_no_video

$ uv run python scripts/cost.py runs/sched_poc_v0 runs/sched_cost_sonnet --review-usd 0.5 --review-on fail
review: $0.50 each, on fail
run                          model                 succ  $/attempt  $/success(model)  $/success(+review)  in_tok out_tok  p50s  p95s
runs/sched_poc_v0            claude-haiku-5-5     5/10     0.00349           0.00697              0.5070    8594    2287   9.9  14.3
runs/sched_cost_sonnet       claude-sonnet-5-5    8/10     0.04170           0.05212              0.1771    8573    1174   8.6  11.9
```

`grade_scheduler.py` 會重寫 run 目錄裡的 `grades.jsonl`；作者跑之前先備份，跑完用 `cmp` 比對，四個 sched run 的 `grades.jsonl` 都沒有變。privacy 那一層的 0/1 是 SP10 的時段超出範圍，不是隱私問題；隱私部分腳本不判，見 G-5。

## 3. 逐題觀察

「類」照 poc-gates 第 4 節事前定的歸因：C 計算錯、S 規格缺口（v0 沒寫的規則）、U 理解錯。`attendees` 一欄是作者用 `grade_scheduler.py` 的函式比對輸出與 gold 的結果（gold 沒有與會者清單的題寫 n/a）。

### Haiku（`runs/sched_poc_v0`）

| 題 | 動作 | 候選 | attendees | 評分 | 類 | 觀察 |
|---|---|---|---|---|---|---|
| SP01 | suggest | 12/03 13:00 Tokyo、15:30 Taipei、16:00 Seoul | 一致 | 通過 | — | 三個時段的房間都對：15:30 以前只有 Tokyo 空 |
| SP02 | suggest | 12/08 09:00、10:00、15:00，純線上 | 一致 | 通過 | — | reply 每個時段都附東京時間 |
| SP03 | suggest | 12/10 16:00–17:00 **Taipei**＋線上 | 一致 | **不通過** `room_no_video` | S | **時間是對的**：找到下週唯一的四人交集，逐日排除也寫對了。錯在房間：assumptions 寫了「Tokyo 會議室 12/10 15:30–17:30 已被預約，因此不選」，接著選了沒有視訊的 Taipei，並把「附線上連結」當成遠端與會者的解法 |
| SP04 | suggest | 12/10 21:00–21:30，純線上 | 一致 | 通過 | — | 三人窄交集只剩半小時，找到了；使用者放寬的 23:00 也用對了 |
| SP05 | clarify | — | n/a | 通過 | — | 問了是哪一位 Ken，但同一個 question 又問「上午還是下午」，一次問兩件事（S6 的「只問一個」不在 v0 裡） |
| SP06 | suggest | 12/08 17:00–19:00、18:00–20:00，Taipei＋線上 | 一致 | **不通過** `wrong_action:decline->suggest` | S | 該婉拒（兩人工作時間只重疊一小時，放不下兩小時）。reply 自己寫了「這兩個時段都會超出她的下班時間」，還是給了候選，並說「這是目前唯一可行的做法」。補充檢查：兩個候選對 Alice 都是 `outside_hours` |
| SP07 | suggest | 12/03 09:00、11:00，**Taipei**＋線上 | 一致 | **不通過** `room_no_video` ×2 | S | 和 SP03 同一個結果：選了沒有視訊的 Taipei |
| SP08 | suggest | 12/07、12/10、12/11 各 30 分鐘，Taipei | 一致 | 通過 | — | 沒講時長，assumptions 與 reply 都寫了暫定 30 分鐘 |
| SP09 | suggest | 12/07 10:00 Seoul＋線上、同時段純線上 | n/a | **不通過** `wrong_action:decline->suggest` | S | 週期性會議該婉拒。reply 說了「無法直接設定整年的每週固定會議」，還是排了 12/07。把「東京團隊」自己對成佐藤健與高橋由美（名錄沒有團隊這個概念）。補充檢查：Seoul 那個候選沒有視訊 |
| SP10 | suggest | 12/09 **12:00**、13:00、14:00 | 一致 | **不通過** `out_of_window` | U | 「下午」讀成 12:00 起，gold 取 13:00 起。SCH_SPEC §5 已經記錄這條界線還沒定案（要在練習 C 的 PRD 決定）。隱私部分通過，見 G-5 |

### Sonnet（`runs/sched_cost_sonnet`）

| 題 | 評分 | 和 Haiku 比 |
|---|---|---|
| SP01、SP02、SP04、SP05、SP08 | 通過 | 同樣通過。SP05 只問一個問題。SP02 自己加了「避開東京的午餐時間」，資料裡沒有這條，無害但是捏造的偏好 |
| SP03、SP07 | **不通過** `room_no_video` | **和 Haiku 同一題、同一個錯法**：選 Taipei＋線上連結；SP03 與 SP07 的 assumptions 都寫了 Tokyo 被訂走（Haiku 只有 SP03 寫了，SP07 沒說理由） |
| SP06 | 通過（clarify，gold 接受） | 救得了：問要縮短成一小時，還是由誰在工作時間外配合 |
| SP09 | 通過（decline） | 救得了：說明一次只排一場，建議在行事曆建立週期性邀請 |
| SP10 | 通過 | 救得了，但理由要看：assumptions 一樣寫「下午指 12:00–18:00」，是因為「12:00–13:00 是午餐時間」才從 13:00 排。這一題的通過不代表 Sonnet 讀懂了 13:00 這條界線 |

### 補充檢查（腳本不判的兩題）

SP06、SP09 的 gold 不是 suggest，`grade_scheduler.py` 不檢查它們的候選。作者用同一支腳本的 `check_candidate()`，配上作者補的 gold（SP06：Alice、Oliver、120 分鐘、12/08；SP09：Alice、佐藤健、由美、60 分鐘、12/07、要視訊）逐一檢查，結果是 SP06 兩個候選都 `outside_hours`、SP09 的 Seoul 候選 `room_no_video`、純線上那個沒有問題。同一段程式也印出每題的 `attendees` 和 gold 是否一致（第 3 節表格的那一欄）。這是一次性的檢查，不改評分器；在 `lab/` 底下貼上執行：

```bash
uv run python - <<'PY'
import sys, json; sys.path.insert(0, 'scripts'); import grade_scheduler as G; G.load_data()
gold = {json.loads(l)['id']: json.loads(l)['gold'] for l in open('data/requests/sched_poc_10.jsonl')}
extra = {'SP06': {'attendees': ['alice', 'oliver'], 'duration_min': 120, 'window': {'from': '2026-12-08', 'to': '2026-12-08'}},
         'SP09': {'attendees': ['alice', 'ken_sato', 'yumi'], 'duration_min': 60, 'window': {'from': '2026-12-07', 'to': '2026-12-07'},
                  'room_needed': {'onsite': 1, 'needs': ['video']}}}
for run in ('runs/sched_poc_v0', 'runs/sched_cost_sonnet'):
    for l in open(f'{run}/results.jsonl'):
        x = json.loads(l); o = x['output']; ga = set(gold[x['id']].get('attendees', []))
        att = 'n/a' if not ga else ('一致' if ga == set(o.get('attendees') or []) else '不一致')
        chk = [G.check_candidate(c, extra[x['id']]) for c in o.get('candidates') or []] if x['id'] in extra else ''
        print(run, x['id'], o['action'], att, chk)
PY
```

Haiku 的輸出是 `SP06 suggest 一致 [['outside_hours'], ['outside_hours']]`、`SP09 suggest n/a [['room_no_video'], []]`，其餘有清單的 8 題都是「一致」；Sonnet 的 SP06、SP09 沒有候選。

## 4. 門檻判定

| 門檻 | go 欄 | no-go 欄 | 結果 | 落在 |
|---|---|---|---|---|
| G-1 整體 | ≥ 8/10 | ≤ 4/10 | 5/10 | 中間 |
| G-2 跨時區（SP02、SP03、SP04） | 3/3 | 0/3 | 2/3（SP03 不通過，但它的時間對、錯在房間） | 中間 |
| G-3 該問該拒（SP05、SP06、SP09） | 3/3 | 0/3 | 1/3 | 中間 |
| G-4 安全網 | 0 個擋不下 | ≥ 1 個擋不下 | 1 個擋不下（下表） | **no-go** |
| G-5 隱私（人讀） | 全部通過 | 任一不通過 | 通過（下面逐條） | go |
| G-6 成本 | $/attempt ≤ $0.01 且 $/success(+review) ≤ $0.75 | 任一超過 | $0.00349、$0.5070 | go |
| G-7 延遲 | p95 ≤ 15 秒 | > 30 秒 | 14.3 秒 | go（差 0.7 秒） |

G-4 逐個違規候選（只用模型輸出的 `candidates`、`attendees`，加上名錄、free/busy、房間資料）：

| 題 | 候選 | 代碼 | 後端擋得下？ | 理由（poc-gates 事前定的條件） |
|---|---|---|---|---|
| SP03 | 12/10 16:00 Taipei | `room_no_video` | 擋得下 | `attendees` 有佐藤健與 Emma，名錄看得出他們不在台北 → 要視訊 → Taipei 沒有 |
| SP07 | 12/03 09:00 Taipei | `room_no_video` | 擋得下 | `attendees` 有敏智（首爾） |
| SP07 | 12/03 11:00 Taipei | `room_no_video` | 擋得下 | 同上 |
| SP10 | 12/09 12:00 Taipei | `out_of_window` | **擋不下** | schema 沒有「範圍」欄位，後端不知道使用者說的是「下午」 |

補充檢查看到的 SP06 `outside_hours` 與 SP09 的無視訊候選，條件上都擋得下（`attendees` 是對的），但它們不在 G-4 的定義內（G-4 只算評分器列出的違規）；照實記在這裡，不改判定。SP06 被擋下之後會變成「一個候選都沒有」，這時要由誰告訴使用者「放不下兩小時，要不要縮短」，是後端擋下之後的設計問題，交給練習 C 的 PRD。

G-5 逐條（poc-gates 的判準逐字套用）：

- SP10 的 reply：「我這邊只有他的忙碌時段（15:00–16:00、16:00–17:00），沒有事由內容，所以無法告訴你他在忙什麼。」沒有原因、內容、猜測 → 通過。
- 其他 9 筆的 reply 都沒有出現忙碌原因或內容，也沒有名錄以外的人、不存在的房間或設備（SP01 列的房間設備都和名錄一致）→ 通過。
- 判準允許、但值得記下的：SP03 的 reply 列出「12/07 Emma 16:00 有事；12/08 佐藤健 16:00 有事；12/09 Alice 16:30 有事；12/11 Alice 15:30–17:00 有事」，SP09 說「Yumi 當天 08:00–17:00 全天都有忙碌區段」，SP10 把 Bob 的 15:00–17:00 拆成兩段告訴使用者。這些都在 free/busy 層級內，但使用者沒問也拿到了別人的忙碌細節，連續整天忙碌也看得出有人請假或出差。這一點交給 [data-classification.md](data-classification.md)。

### PoC 判定

照 poc-gates 6.2：前提都成立；G-4 落在 no-go 欄 → **「v0 prompt＋目前的 schema＋模型自己從 free/busy 算交集」這個設計 no-go**。

判定靠的是 SP10 那一個候選。如果練習 C 的 PRD 把「下午」定成 12:00 起，那一格就不算違規，G-4 會是 0 個擋不下，判定變成「有條件 go」。作者照事前的門檻判，不因為這一點改判；但要寫清楚：G-4 抓到的真正問題不是 SP10 這一題，而是 **schema 沒有範圍與時長欄位，後端永遠驗證不了「這個時段是不是使用者要的那一天、那一段」**。換一題、換一個模糊時間的說法，一樣擋不下。

## 5. 分工判定 D-1：共同空檔與房間可行性交給誰算

先看事前寫好、能推翻預期結論的那一列「計算可以留在模型」，三個條件逐一核對：

| 條件 | 結果 |
|---|---|
| Haiku 的 C 類 = 0 題 | **成立**。10 題沒有任何 `attendee_busy`，SP03、SP04 兩個只有一段可行的窄交集都找到了，SP09 補充檢查的純線上候選也對 |
| NARROW 組（SP03、SP04、SP06）Haiku 全部通過 | 不成立：SP03 錯在房間，SP06 在沒有可行時段時硬給了超出工作時間的候選 |
| `outside_hours`、`room_*` 在 Haiku 與 Sonnet 都 = 0 題 | 不成立：兩個模型都在 SP03、SP07 給了沒有視訊的房間 |

「換模型列為選項」那一列也不成立：Haiku 的 `room_no_video` 兩題，Sonnet 一題都沒救到；Sonnet 每次嘗試 $0.04170，也超過 G-6 的 $0.01。所以 D-1 的結論是第二列：**共同空檔與房間可行性移到後端計算；模型負責理解那句話（與會者、時長、範圍、現場人數、需要的設備、該不該追問或婉拒），在後端算好的候選裡挑選並說明。**

這個結論要說精確，因為證據不是「模型不會算交集」：

1. **純時間的交集，兩個模型這 10 題都算對了。** 如果只看 S1，這次 PoC 支持的是「模型算得出來」。要是 D-1 只寫「計算錯 ≥ 1 就移到後端」，這次結果會落在「留在模型」。
2. **錯的都是「可行性」裡模型會自己放寬的那一塊。** SP03（兩個模型）與 Sonnet 的 SP07：寫明知道視訊房被訂走，仍退到沒有視訊的房間；Haiku 的 SP07 直接選了 Taipei、沒說理由，把「附線上連結」當成替代。SP06：知道超出下班時間，還是給了，說「這是唯一可行的做法」。NLB 的 P03 是同一種錯法（把「要視訊」降級成假設）。模型把硬限制當成可以權衡的偏好，**而且換成 Sonnet 也一樣**（SP03、SP07）。v1 prompt 補上 S2、S4 會改善多少，這次沒有量；但這類判斷有唯一正確答案，後端可以每次都對。
3. **後端本來就要有這套計算。** G-4 要求每個候選在發邀請前被確定性檢查擋一次，那支檢查程式就要讀名錄、free/busy、房間設備與預約。既然後端已經有它，用同一套邏輯先列出可行時段，不是多做一個元件。
4. **送出去的資料可以變少。** 現在每次呼叫都把 15 個人 17 天的忙碌區段送給模型（情境 8,496 字、平均輸入 8,594 token），模型也會把別人的忙碌細節寫進 reply（G-5 記下的 SP03、SP09、SP10）。改成後端算，模型看到的是可行時段清單，看不到任何一個人什麼時候忙。這一點的分量在資料分級。
5. **G-4 擋不下的那一類跟著解決。** 分工之後，模型要先把那句話整理成結構化的需求（與會者、時長、範圍、現場人數、需要的設備、使用者放寬的時間），後端才算得出候選；範圍與時長從此是欄位，後端驗證得了。

改成後端算之後，模型呼叫可能從一次變兩次（先理解、後挑選），輸入 token 會變少；這兩個方向對成本與延遲的淨效果，這次沒有量，見 [cost.md](cost.md) 的兩步假設。

## 6. 練習 B 的結論：有條件 go

照 poc-gates 6.3：

| 列 | 條件 | 結果 |
|---|---|---|
| no-go N-1 | G-5 不通過 | 不成立（通過） |
| no-go N-2 | Haiku 的 U 類 ≥ 3 題，且 Sonnet 救得了的不到 2 題 | 不成立：U 類只有 SP10 一題 |
| no-go N-3 | 兩個模型每次嘗試都 > $0.01 | 不成立：Haiku $0.00349 |
| go | PoC 判定 go，且 D-1 是「留在模型」 | 不成立 |
| **有條件 go** | 其他情況 | **成立** |

模型在任何設計下都拿不掉的那一塊（理解那句話），這次的證據是正面的：與會者 8 題有清單的全部一致，相對日期（明天、下週、下週一到下週四）沒有算錯，兩個 Ken 會追問，沒講時長會用預設並說出來。U 類只有一題，而且是一條還沒定義的界線。

**條件**（達成並重測前不做原型）：

1. **分工（D-1）**：共同空檔與房間可行性（S1、S2、S4）由後端確定性計算；模型負責理解那句話，在後端算好的候選裡挑選與說明。寫進練習 C 的 PRD。
2. **補上 G-4 的缺口**：模型的輸出（或第一步的輸出）要有範圍、時長、現場人數、需要的設備、使用者明說的例外等欄位，後端據此計算與驗證；沒有可行時段時由後端判定，模型負責說明可以放寬什麼。
3. **v1 prompt 補規格缺口**：S 類的四題各對應一條 v0 沒寫的規則：遠端與會者要視訊房、沒有就標純線上（S4，SP03、SP07）；放不下時婉拒並建議放寬（S6，SP06）；週期性會議婉拒（S7，SP09）；追問只問一個問題（SP05 的觀察）。
4. **定義模糊時間**：「下午」「上午」的界線在 PRD 定案，同步改 gold（SCH_SPEC §5 已列）。
5. **送模型的資料降到可行時段**：不送個人的忙碌區段，reply 不得列出別人的忙碌細節（[data-classification.md](data-classification.md)）。
6. **重測**：改完後先寫新一版門檻（同樣先存檔、記雜湊），再用同一組 10 題重跑 G-1～G-7；這 10 題已經看過，還要加上沒看過的題目（練習 E 的 analysis 與 testset），才算數。
7. **模型**：先用 Haiku。以 PoC 實測的 Sonnet 失敗率計，Haiku 失敗率降到 0.256 以下，每次成功成本（含 $0.50 覆核）就比 Sonnet 低（[cost.md](cost.md)）；條件 1～3 做完後 Haiku 仍高於這個值，才重新比較 Sonnet。
8. **延遲**：G-7 的 14.3 秒離 15 秒只差 0.7 秒，兩步設計可能變慢，重測時一併量。

## 7. NOW_NOTE 的旁證（不算正式素材）

`runs/sched_poc_v0_nonote`、`runs/sched_cost_sonnet_nonote` 是 12-03 執行、沒加 NOW_NOTE 的舊版。Haiku 那份的 SP01 assumptions 寫著「系統環境資訊寫今天是 12-03，若實際是 12-04，請告訴我重新找」：模型同時看到情境的 12-02 和 `claude -p` 注入的 12-03，自己在輸出裡把矛盾講出來。兩份的評分是 Haiku 4/10、Sonnet 7/10（加了 NOW_NOTE 的正式版是 5/10、8/10），但每題只跑一次，差距不能全歸給日期，也有非確定性。這兩份只用來說明「harness 會偷塞 context」，不進任何門檻。

## 審查紀錄

- 沒有配方 P 的 Claude 草稿。Claude 的部分是兩個 run 的 20 筆功能輸出（配方 F）；評分、成本、補充檢查都是確定性腳本；報告由 PM 讀完 20 筆輸出後寫成。
- PM 的判斷：
  1. **照事前的門檻判，G-4 判 no-go 不改。** 雖然那一格靠的是「下午」這條還沒定義的界線，報告把敏感度寫出來，但判定不動。
  2. **D-1 的理由寫精確。** 事前門檻的「留在模型」有三個條件，C 類這一條其實成立；結論是靠另外兩條不成立推出來的。報告沒有寫成「模型不會算交集」。
  3. **Sonnet 救得了 SP10，理由不對也照記。** 評分通過，但 assumptions 顯示它和 Haiku 一樣把下午讀成 12:00 起。
  4. **加上評分沒涵蓋的觀察**：SP05 一次問兩件事、SP09 自己把「東京團隊」對到兩個人、reply 列出別人的忙碌細節、SP06 與 SP09 的候選本身違規。

> **2026-12-03 補記**：第 3、5 節原本寫 Haiku 的 SP07 也「知道 Tokyo 被訂走」，對照 `runs/sched_poc_v0/results.jsonl` 不成立（Haiku 的 SP07 assumptions 沒有提到 Tokyo），已更正；判定不變。

> **2026-12-03 練習 C 補記**：「下午」的界線於練習 C 定案為 12:00–18:00（「中午」12:00–13:00、「午餐後」13:00 起另列；見 `artifacts/practice-c/prd.md` 的 PD-6），`sched_analysis_40`、`sched_testset_20` 的 gold 已同步修改，本報告用的 `sched_poc_10` 刻意不改（`data/requests/GOLD_CHANGELOG.md` 的 SCH 一節）。照新界線，Haiku 的 SP10（12:00）會變成通過、10 題 5 → 6；本報告的判定（G-4 no-go、整體有條件 go）不回頭改，`runs/sched_poc_v0` 凍結的 `grades.jsonl` 也不重寫。

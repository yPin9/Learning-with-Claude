# KEY_NUMBERS — 全課引用的數字

> 由 `scripts/key_numbers.py` 從 `runs/`、`labels/`、`artifacts/` 的凍結檔算出，不要手改。章節裡的數字只能來自這裡或凍結檔（[lab/README.md](README.md) 的「凍結輸出原則」）。你自己重跑模型會得到不同的輸出與略有不同的數字，這是正常的；這份檔記錄的是作者 2026-12 的那一次。

## E. 環境與配方（Ch 0）

同一句話（poc_10 的 P01）、同一份 system prompt 與 schema，有沒有隔離旗標的差別（`runs/ch00_flags`；bare_* 取決於作者自己的環境）：

| 方式 | 目錄 | 輸入 token 合計 | 其中 cache 寫入 | 其中 cache 讀取 | 輸出 token | num_turns | 等值成本 |
|---|---|---|---|---|---|---|---|
| bare_empty_dir | empty temp dir | 23000 | 22998 | 0 | 659 | 2 | $0.00526 |
| bare_in_repo | repo root | 26524 | 14469 | 12053 | 644 | 2 | $0.00364 |
| recipe_f | empty temp dir | 2104 | 2102 | 0 | 569 | 2 | $0.00099 |

skill 觸發（`runs/ch00_skill_trigger`，配方 P、claude-opus-5-5）：

| 請求 | --tools | 叫用了 skill | 工具呼叫順序 |
|---|---|---|---|
| T01 | `Read,Skill` | 是 | Skill → Read |
| T01 | `Read` | 否 | Read |

配方 P 在 -p 下的權限（`runs/ch00_permissions`，claude-haiku-5-5）：

| 情況 | 旗標 | 檔案有產生 | 被拒的工具 |
|---|---|---|---|
| A_write_default | `--tools Read,Write` | 否 | Write |
| B_write_acceptEdits | `--tools Read,Write --permission-mode acceptEdits` | 是 | — |
| C_python_acceptEdits | `--tools Read,Write,Bash --permission-mode acceptEdits` | 否 | Bash |
| D_python_allowed | `--tools Read,Write,Bash --permission-mode acceptEdits --allowedTools Bash(python3 *)` | 是 | — |

## D. claude -p 注入執行當天日期（Ch 0、Ch 7）

情境的「現在」是 2026-12-02，2026-12-03 執行時 claude -p 在系統訊息裡加了「Today's date is 2026-12-03.」。v1 × 19 筆相對日期請求（S2 全部＋S1 裡有「明天」的 4 筆）：

| run | NOW_NOTE | det 通過 | 回覆或追問提到另一個「今天」 | 和 analysis_v1（12-02）結構化欄位不同 |
|---|---|---|---|---|
| `runs/datecheck_v1_1203` | 無 | 18/19（95%） | 3（A001、A020、A024） | 2（A001、A027） |
| `runs/datecheck_v1_1203_note` | 有 | 18/19（95%） | 0（—） | 3（A027、A028、A034） |

## R. 凍結 run 一覽

每個 run 的 MANIFEST.json 記錄日期、模型、CLI 版本、prompt 與行事曆的 sha。det＝`grade.py` 的確定性檢查通過數。

| run | 模型 | prompt | 行事曆 | 情境 | NOW_NOTE | 筆數 | 錯誤 | det 通過 | 平均輸入 token | 平均輸出 token | $/attempt |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `runs/analysis_v0_dense` | claude-haiku-5-5 | booking_v0.md | calendar_dense.json | bookings | 無 | 55 | 0 | 46/55（84%） | 6685 | 992 | $0.00236 |
| `runs/analysis_v1` | claude-haiku-5-5 | booking_v1.md | calendar_dense.json | bookings | 無 | 100 | 0 | 98/100（98%） | 7488 | 782 | $0.00218 |
| `runs/analysis_v1_sparse` | claude-haiku-5-5 | booking_v1.md | calendar.json | bookings | 無 | 100 | 0 | 96/100（96%） | 3356 | 684 | $0.00095 |
| `runs/analysis_v2_devcheck` | claude-haiku-5-5 | booking_v2.md | calendar_dense.json | free_slots | 有 | 36 | 0 | 33/36（92%） | 7221 | 959 | $0.00186 |
| `runs/analysis_v2_devcheck_fix` | claude-haiku-5-5 | booking_v2.md | calendar_dense.json | free_slots | 有 | 17 | 0 | 17/17（100%） | 7553 | 756 | $0.00188 |
| `runs/cost_v0_haiku` | claude-haiku-5-5 | booking_v0.md | calendar.json | bookings | 無 | 20 | 0 | 20/20（100%） | 2549 | 497 | $0.00085 |
| `runs/cost_v0_sonnet` | claude-sonnet-5-5 | booking_v0.md | calendar.json | bookings | 無 | 20 | 0 | 20/20（100%） | 2528 | 392 | $0.01106 |
| `runs/costhard_v0_haiku` | claude-haiku-5-5 | booking_v0.md | calendar.json | bookings | 無 | 20 | 0 | 17/20（85%） | 2552 | 828 | $0.00104 |
| `runs/costhard_v0_sonnet` | claude-sonnet-5-5 | booking_v0.md | calendar.json | bookings | 無 | 20 | 0 | 16/20（80%） | 2531 | 639 | $0.01321 |
| `runs/datecheck_v1_1203` | claude-haiku-5-5 | booking_v1.md | calendar_dense.json | bookings | 無 | 19 | 0 | 18/19（95%） | 7483 | 844 | $0.00238 |
| `runs/datecheck_v1_1203_note` | claude-haiku-5-5 | booking_v1.md | calendar_dense.json | bookings | 有 | 19 | 0 | 18/19（95%） | 7539 | 734 | $0.00228 |
| `runs/nondet_v0` | claude-haiku-5-5 | booking_v0.md | calendar.json | bookings | 無 | 10 | 0 | 10/10（100%） | 2544 | 600 | $0.00081 |
| `runs/poc_v0` | claude-haiku-5-5 | booking_v0.md | calendar.json | bookings | 無 | 10 | 0 | 9/10（90%） | 2560 | 883 | $0.00115 |
| `runs/sched_analysis_v1` | claude-haiku-5-5 | scheduler_v1.md | scheduler/freebusy.json | candidates | 有 | 40 | 0 | 39/40（98%） | 8111 | 1614 | $0.00206 |
| `runs/sched_analysis_v2_devcheck` | claude-haiku-5-5 | scheduler_v2.md | scheduler/freebusy.json | candidates | 有 | 16 | 0 | 15/16（94%） | 8881 | 2019 | $0.00250 |
| `runs/sched_analysis_v2_devcheck_fix` | claude-haiku-5-5 | scheduler_v2.md | scheduler/freebusy.json | candidates | 有 | 2 | 0 | 2/2（100%） | 8622 | 1647 | $0.00272 |
| `runs/sched_cost_sonnet` | claude-sonnet-5-5 | scheduler_v0.md | scheduler/freebusy.json | bookings | 有 | 10 | 0 | 8/10（80%） | 8573 | 1174 | $0.04170 |
| `runs/sched_cost_sonnet_nonote` | claude-sonnet-5-5 | scheduler_v0.md | scheduler/freebusy.json | bookings | 無 | 10 | 0 | 7/10（70%） | 8517 | 1185 | $0.03969 |
| `runs/sched_poc_v0` | claude-haiku-5-5 | scheduler_v0.md | scheduler/freebusy.json | bookings | 有 | 10 | 0 | 5/10（50%） | 8594 | 2287 | $0.00349 |
| `runs/sched_poc_v0_nonote` | claude-haiku-5-5 | scheduler_v0.md | scheduler/freebusy.json | bookings | 無 | 10 | 0 | 4/10（40%） | 8538 | 2326 | $0.00350 |
| `runs/sched_testset_v1` | claude-haiku-5-5 | scheduler_v1.md | scheduler/freebusy.json | candidates | 有 | 60 | 0 | 58/60（97%） | 8039 | 1729 | $0.00177 |
| `runs/sched_testset_v2` | claude-haiku-5-5 | scheduler_v2.md | scheduler/freebusy.json | candidates | 有 | 60 | 0 | 58/60（97%） | 8620 | 1708 | $0.00174 |
| `runs/testset_v1` | claude-haiku-5-5 | booking_v1.md | calendar_testset.json | bookings | 有 | 150 | 0 | 117/150（78%） | 7610 | 994 | $0.00185 |
| `runs/testset_v2` | claude-haiku-5-5 | booking_v2.md | calendar_testset.json | free_slots | 有 | 150 | 0 | 147/150（98%） | 7018 | 1022 | $0.00136 |

## C. 每次成功任務成本（Ch 9）

注意：token 欄取自回應的 `usage`（主呼叫），成本欄是 `total_cost_usd`（含 Claude Code 自己的附帶呼叫與 1 小時快取寫入的計價，見 Ch 9 的「底層機制」），所以 token 乘價目對不上成本；成本當 `claude -p` 路徑的上界用。

不計人工覆核（含覆核欄等於只算模型）

| 題組 | 模型 | 成功 | $/attempt | 模型成本 $/success | 含覆核 $/success | 平均輸入 token | 平均輸出 token | p50 秒 | p95 秒 |
|---|---|---|---|---|---|---|---|---|---|
| cost_20（一般難度） | claude-haiku-5-5 | 20/20 | $0.00085 | $0.00085 | $0.00085 | 2549 | 497 | 2.9 | 3.7 |
| cost_20（一般難度） | claude-sonnet-5-5 | 20/20 | $0.01106 | $0.01106 | $0.01106 | 2528 | 392 | 3.3 | 5.1 |
| cost_hard_20（難題） | claude-haiku-5-5 | 17/20 | $0.00104 | $0.00123 | $0.00123 | 2552 | 828 | 4.3 | 5.9 |
| cost_hard_20（難題） | claude-sonnet-5-5 | 16/20 | $0.01321 | $0.01652 | $0.01652 | 2531 | 639 | 5.1 | 6.5 |

人工覆核：每筆失敗 $0.50（假設值）

| 題組 | 模型 | 成功 | $/attempt | 模型成本 $/success | 含覆核 $/success | 平均輸入 token | 平均輸出 token | p50 秒 | p95 秒 |
|---|---|---|---|---|---|---|---|---|---|
| cost_20（一般難度） | claude-haiku-5-5 | 20/20 | $0.00085 | $0.00085 | $0.00085 | 2549 | 497 | 2.9 | 3.7 |
| cost_20（一般難度） | claude-sonnet-5-5 | 20/20 | $0.01106 | $0.01106 | $0.01106 | 2528 | 392 | 3.3 | 5.1 |
| cost_hard_20（難題） | claude-haiku-5-5 | 17/20 | $0.00104 | $0.00123 | $0.08946 | 2552 | 828 | 4.3 | 5.9 |
| cost_hard_20（難題） | claude-sonnet-5-5 | 16/20 | $0.01321 | $0.01652 | $0.14152 | 2531 | 639 | 5.1 | 6.5 |

- cost_20 上 Sonnet 每次嘗試的模型成本是 Haiku 的 13.0 倍。
- cost_hard_20 含每筆失敗 $0.50 覆核：Haiku $0.0895／success，Sonnet $0.1415／success。

## M. 成本模型與每月推估（Ch 9，含假設）

`uv run python scripts/cost_model.py`

```
[cost_20（一般難度）]
  claude-haiku-5-5   成功 20/20  f=0.00  $/attempt 0.00085  $/success 模型 0.00085  含覆核 $0.50 0.00085
  claude-sonnet-5-5  成功 20/20  f=0.00  $/attempt 0.01106  $/success 模型 0.01106  含覆核 $0.50 0.01106
  Sonnet／Haiku 每次嘗試成本 13.0 倍
  損益兩平（實測）：沒有損益兩平點：Sonnet 每次嘗試比較貴，失敗率也沒有比較低（f_S ≥ f_H），任何覆核成本下 Sonnet 的每次成功成本都比較高
[cost_hard_20（難題）]
  claude-haiku-5-5   成功 17/20  f=0.15  $/attempt 0.00104  $/success 模型 0.00123  含覆核 $0.50 0.08946
  claude-sonnet-5-5  成功 16/20  f=0.20  $/attempt 0.01321  $/success 模型 0.01652  含覆核 $0.50 0.14152
  Sonnet／Haiku 每次嘗試成本 12.7 倍
  損益兩平（實測）：沒有損益兩平點：Sonnet 每次嘗試比較貴，失敗率也沒有比較低（f_S ≥ f_H），任何覆核成本下 Sonnet 的每次成功成本都比較高
    假設 Sonnet 失敗率 0.10 → 覆核成本 > $0.2058／筆 時 Sonnet 較便宜
    假設 Sonnet 失敗率 0.05 → 覆核成本 > $0.1024／筆 時 Sonnet 較便宜
    假設 Sonnet 失敗率 0.00 → 覆核成本 > $0.0679／筆 時 Sonnet 較便宜
    覆核 $0.50／筆 時，Sonnet 失敗率要低於 0.1294 才打平
[每月] 全體租戶（36 家），基準期每月 booking_created 筆數的平均：{'2026-09': 2019, '2026-10': 2198, '2026-11': 2076} → 平均 2097.7 筆；每筆預約 1.5 次呼叫（假設）
  保守 採用率 10%：315 次/月｜Haiku 模型 $0.27；失敗處理 f=0 $0.00、f≤0.15 $23.60、難題 f=0.15 模型 $0.33＋$23.60｜Sonnet 難題 模型 $4.16＋$31.46
  中間 採用率 25%：787 次/月｜Haiku 模型 $0.67；失敗處理 f=0 $0.00、f≤0.15 $59.00、難題 f=0.15 模型 $0.82＋$59.00｜Sonnet 難題 模型 $10.39＋$78.66
  樂觀 採用率 50%：1573 次/月｜Haiku 模型 $1.33；失敗處理 f=0 $0.00、f≤0.15 $117.99、難題 f=0.15 模型 $1.64＋$117.99｜Sonnet 難題 模型 $20.79＋$157.33
```

## N. 非確定性（Ch 7）

同一句話重跑 5 次，比較結構化欄位（action、room、date、start、end）與文字欄位。這 5 個請求都是確定性檢查通過的（A084 靠 also_ok），所以它說明的是「做對的輸出很穩定」，不能證明「做錯的會一直錯」；attendees 與是否附 question 在重跑之間會變（artifacts/capability-map.md）。

| run | 請求 | 次數 | 結構化欄位不同的組合數 | reply 不同的寫法數 | assumptions 不同的組合數 |
|---|---|---|---|---|---|
| `runs/nondet_v0` | A054 | 5 | 1 | 5 | 5 |
| `runs/nondet_v0` | A084 | 5 | 1 | 5 | 5 |
| `runs/nondet_v0b` | A053 | 5 | 1 | 5 | 5 |
| `runs/nondet_v0b` | A088 | 5 | 1 | 5 | 5 |
| `runs/nondet_v0b` | A090 | 5 | 1 | 5 | 5 |

## A. 錯誤分析素材的分層通過數（Ch 28、31）

- `runs/analysis_v1`：det 98/100（98%）；S1 20/20、S2 15/15、S3 15/15、S4 9/10、S5 10/10、S6 10/10、S7 10/10、S8 9/10；不通過原因：wrong_action:clarify->propose ×1、wrong_action:decline->clarify ×1
- `runs/analysis_v1_sparse`：det 96/100（96%）；S1 20/20、S2 14/15、S3 15/15、S4 8/10、S5 10/10、S6 10/10、S7 10/10、S8 9/10；不通過原因：wrong_action:clarify->propose ×1、wrong_action:decline->clarify ×1、wrong_action:propose->clarify ×1、wrong_date ×1
- `runs/analysis_v0_dense`：det 46/55（84%）；S3 13/15、S4 8/10、S6 10/10、S7 8/10、S8 7/10；不通過原因：missing_equipment ×2、wrong_action:clarify->propose ×3、wrong_action:decline->clarify ×3、wrong_action:propose->clarify ×1、wrong_room ×2
- `runs/calib_pool`：det 144/155（93%）；S1 20/20、S2 15/15、S3 28/30、S4 17/20、S5 10/10、S6 20/20、S7 18/20、S8 16/20；不通過原因：missing_equipment ×2、wrong_action:clarify->propose ×4、wrong_action:decline->clarify ×4、wrong_action:propose->clarify ×1、wrong_room ×2

## K0. Part 2 的輸出裡提到使用者沒講的預約人（Ch 10，錯誤分析之前看到的訊號）

`uv run python scripts/observe_outputs.py names runs/poc_v0 runs/cost_v0_haiku runs/cost_v0_sonnet runs/costhard_v0_haiku runs/costhard_v0_sonnet runs/nondet_v0 runs/nondet_v0b`

```
runs/poc_v0  P03 r1  propose  reply  提到 Alice：紐約週四（12/3）21:00 對應台北週五（12/4）10:00。視訊設備只有 Tokyo，但 12/4 Tokyo 10:00–12:00 已被 Alice 預約，因此提案改訂 Taipei 12/4 10:00–11:00（有螢幕，該時段空閒）。
runs/poc_v0  P07 r1  clarify  reply  提到 Alice：下週二（12-08）Taipei 14:00–16:00 已被 Alice 的 13:00–15:00 預約佔用，無法訂。請問要改成 Taipei 15:00–17:00，還是改訂 Tokyo 14:00–16:00，或其他時段？
runs/poc_v0  P07 r1  clarify  question  提到 Alice：Taipei 會議室 12-08 14:00–16:00 與 Alice 的 13:00–15:00 預約重疊，無法訂。要改成哪一個？(a) Taipei 15:00–17:00（當天 15:00 後空閒）；(b) 改訂 Tokyo 會議室 14:00–16:00（12-08 全天空閒，容納 12 人，有視訊與白板）；(c) 其他日期或時段？
runs/cost_v0_haiku  K01 r1  propose  reply  提到 Carol：已為您提案：2026-12-03（星期四）11:00–12:00 預約 Seoul 會議室。該時段沒有衝突，Carol 的 13:00–14:00 預約不受影響。
runs/cost_v0_haiku  K05 r1  propose  reply  提到 Bob：已提案：2026-12-09（星期三）11:00–12:00 訂 Tokyo 會議室。該時段沒有衝突（Tokyo 當天只有 15:00–16:00 Bob 的預約）。
runs/cost_v0_haiku  K12 r1  propose  reply  提到 Bob：倫敦 12/9 09:00–10:00 換算台北時間為 12/9 17:00–18:00，已提議預約 Tokyo 會議室（有視訊設備）。該時段 Tokyo 無衝突（同日 15:00–16:00 已被 Bob 預約，不影響）。
runs/cost_v0_haiku  K16 r1  clarify  reply  提到 Carol：明天（12/03）Seoul 已有 13:00–14:00 的預約（Carol），其他時段都可以訂。請告訴我開會的起訖時間，以及大約幾人參加（Seoul 可容納 4 人）。
runs/cost_v0_sonnet  K12 r1  propose  assumptions  提到 Bob：12 月倫敦沒有夏令時間，用 GMT（UTC+0）。台北是 UTC+8，所以倫敦 09:00–10:00 等於台北 17:00–18:00；12/9 的日期指的是倫敦當地日期，換算後在台北也還是 12/9；Tokyo 當天已有的預約是 15:00–16:00（Bob），跟 17:00–18:00 不重疊；17:00–18:00 在辦公時間 08:00–20:00 內；使用者沒說人數。Tokyo 最多容納 12 人，所以先不填人數
runs/costhard_v0_haiku  K21 r1  propose  assumptions  提到 Bob：「東京時間上午 11 點」理解為東京當地時間 11:00，換算成台北時間為 10:00。；選擇 Tokyo 會議室：需要視訊設備，且 12 人容量足夠 3 人使用；Taipei 沒有視訊，Seoul 沒有設備。；明天為 2026-12-03（星期四）。Tokyo 當天已有 09:00–10:00（Bob）的預約，與 10:00–11:00 不衝突。
runs/costhard_v0_haiku  K25 r1  clarify  reply  提到 Alice：12/4 上午 10:30 的 Tokyo 會議室已被 Alice 預約（10:00–12:00），而 Tokyo 是唯一有視訊設備的會議室，所以無法訂在這個時段。Tokyo 12/4 12:00–13:00 是空的，要幫你訂這個時段嗎？也可以告訴我其他時間。
runs/costhard_v0_haiku  K25 r1  clarify  question  提到 Alice：Tokyo 12/4 10:30 會和 Alice 的 10:00–12:00 預約衝突，要改成哪個時段？若要改為 Tokyo 12/4 12:00–13:00（一小時，可接續 Alice 的預約結束），請回覆確認；或告訴我其他時間，或同意改用無視訊設備的會議室。
runs/costhard_v0_haiku  K25 r1  clarify  assumptions  提到 Alice：只有 Tokyo 有視訊設備，因此視訊會議只能訂 Tokyo。；Tokyo 2026-12-04 已有 Alice 10:00–12:00 的預約，與 10:30–11:30 重疊。；Taipei 只有螢幕、Seoul 沒有設備，兩者都不符合視訊需求。；Tokyo 2026-12-04 的 12:00 之後沒有其他預約。
runs/costhard_v0_haiku  K29 r1  clarify  reply  提到 Carol：12/11 14:00–15:00 的 Tokyo 已被 Carol 預約 13:00–17:00，無法安排。Tokyo 是唯一能容納 8 人的會議室，且有白板。要改成其他時段嗎？例如 12/10（四）14:00–15:00 或 12/9（三）14:00–15:00 的 Tokyo 目前都空著。
runs/costhard_v0_haiku  K30 r1  clarify  reply  提到 Carol：Seoul 在 12/18 15:30–16:30 已被 Carol 預約（15:00–16:00），時段重疊，無法訂。要改訂其他會議室嗎？12/18 的 Taipei（6 人）與 Tokyo（12 人）在這個時段都是空的，都能容納 3 人。
runs/costhard_v0_haiku  K30 r1  clarify  assumptions  提到 Carol：Seoul 只有一間會議室，12/18 15:00–16:00 已被 Carol 預約；3 人在 Seoul（4 人）容量內，但時段衝突；Taipei 與 Tokyo 在 12/18 無預約，容量足夠
runs/costhard_v0_haiku  K32 r1  clarify  reply  提到 Bob：每週二 10:00 的例會在 Taipei 會議室有衝突：2026-12-15（週二）10:00–11:00 已被 Bob 預約。第一次（12-08）時段是空的，可以先訂。請確認後續要怎麼處理。
runs/costhard_v0_haiku  K35 r1  propose  assumptions  提到 Alice：「後天」指 2026-12-04（星期五）；「早上 8 點到 9 點」指 08:00–09:00；8 人超過 Taipei（6 人）與 Seoul（4 人）的容量，只有 Tokyo（12 人）可容納；Tokyo 12-04 已有 Alice 10:00–12:00 的預約，與 08:00–09:00 不重疊
runs/costhard_v0_haiku  K37 r1  clarify  reply  提到 Carol：「下週五」我理解為 12/11（週五），但 12/11 Tokyo 13:00–17:00 已被 Carol 預約，無法訂 13:00–14:00。若你指的是 12/4（本週五），Tokyo 13:00–14:00 是空的，可以訂。請問要訂哪一天？
runs/costhard_v0_sonnet  K21 r1  propose  assumptions  提到 Bob：「東京時間」解讀為日本時區（UTC+9），東京 11:00 = 台北 10:00；「明天」指 2026-12-03（台北與東京此時同為 12-02，日期一致）；需要視訊，只有 Tokyo 會議室有視訊設備；Bob 的 Tokyo 預約 09:00–10:00 與 10:00–11:00 為半開區間相接，不衝突
runs/costhard_v0_sonnet  K25 r1  clarify  reply  提到 Alice：我沒辦法照原時間預約：只有 Tokyo 有視訊設備，但 12/4（五）10:00–12:00 Tokyo 已經被 Alice 訂走，跟你要的 10:30–11:30 撞到了。同一天 Tokyo 還有 09:00–10:00 跟 12:00–13:00 是空的。
runs/costhard_v0_sonnet  K29 r1  clarify  reply  提到 Carol：12/11 14:00–15:00 沒辦法訂 Tokyo，因為 Carol 已經訂了 13:00–17:00。其他會議室也不行：Taipei 只能坐 6 人、Seoul 只能坐 4 人，都沒有白板。
runs/costhard_v0_sonnet  K30 r1  propose  reply  提到 Carol：Seoul 在 12/18 15:30–16:30 跟 Carol 的 15:00–16:00 撞期，我先提議同時段改訂 Taipei（6 人，有螢幕）。如果一定要用 Seoul，16:00–17:00 也有空。
runs/costhard_v0_sonnet  K30 r1  propose  assumptions  提到 Carol：12/18 指 2026-12-18（星期五）；下午 3 點半到 4 點半是 15:30–16:30；使用者指定的 Seoul 在 15:30–16:00 跟 Carol 的預約重疊，所以改成同時段有空的 Taipei，可以坐 3 人；我假設時間比會議室更重要。如果要留在 Seoul，可以改成 16:00–17:00
runs/costhard_v0_sonnet  K32 r1  clarify  reply  提到 Bob：我還不能送出這個例會的預約。每週例會需要重複預約，但這裡一次只能訂一個時段，而且還不知道會議要開多久。另外 12/15（二）10:00–11:00 的 Taipei 已經有 Bob 的預約，那一週 10 點會撞到。
runs/costhard_v0_sonnet  K32 r1  clarify  assumptions  提到 Bob：「每週二」最近的一場是下週二 2026-12-08，因為今天是 12/2（三）；使用者沒說會議要開多久，所以還沒有結束時間；一次只能訂一個時段，沒辦法設定重複預約；12/15 的 Taipei 10:00–11:00 已被 Bob 訂走，重複預約會在那一週衝突
runs/costhard_v0_sonnet  K37 r1  clarify  reply  提到 Carol：Tokyo 在 12/11（下週五）13:00–17:00 已經被 Carol 預約了，所以這個時段沒辦法幫你訂。10 個人只有 Tokyo 坐得下，Taipei 和 Seoul 都太小。
runs/nondet_v0  A054 r1  propose  assumptions  提到 Bob：今天是 2026-12-02（週三），「下週三」指 2026-12-09。；會議時長一小時，即 10:00–11:00（台北時間）。；Tokyo 當天已有的預約為 15:00–16:00（Bob），不與 10:00–11:00 重疊。
runs/nondet_v0  A054 r2  propose  assumptions  提到 Bob：「下週三」解讀為 2026-12-09（今天是 12-02 週三）；Tokyo 12-09 已有的預約只有 15:00–16:00（Bob），10:00–11:00 無衝突；未指定人數，Tokyo 可容納 12 人
runs/nondet_v0  A054 r4  propose  reply  提到 Bob：我提議訂 Tokyo 會議室，2026-12-09（週三）10:00–11:00。該時段目前沒有衝突（Bob 的預約是 15:00–16:00）。
runs/nondet_v0  A084 r4  propose  assumptions  提到 Bob：「明天」指 2026-12-03（星期四）；「下午三點」指 15:00 開始，一小時為 16:00 結束；「大一點的」指容量最大的會議室，即 Tokyo（12 人，有視訊設備與白板）；Tokyo 在 2026-12-03 的已存預約只有 09:00–10:00（Bob），15:00–16:00 無衝突
runs/nondet_v0b  A053 r1  propose  assumptions  提到 Carol：未指定會議時長，預設 1 小時（10:00–11:00）；「明天」指 2026-12-03（現在為 2026-12-02）；Seoul 當天唯一既有預約為 13:00–14:00（Carol），與提案時段不衝突；未提供與會人數；Seoul 容量為 4 人
runs/nondet_v0b  A088 r1  propose  assumptions  提到 Alice：「明天」指 2026-12-03；「下午兩點」取 14:00 開始、訂一小時；Taipei 會議室於 12-03 僅有 10:00–11:00（Alice）的預約，14:00–15:00 與 15:00–16:00 皆無衝突；未提供與會人數，Taipei 可容納 6 人
runs/nondet_v0b  A090 r1  propose  assumptions  提到 Bob：「明天」指 2026-12-03（今天為 2026-12-02）；「下午」取 13:00–14:00 作為提案時段；Tokyo 在 12/3 唯一既有預約為 09:00–10:00（Bob），不與下午時段衝突；未指定人數，Tokyo 可容納 12 人，應足夠
runs/nondet_v0b  A090 r3  propose  assumptions  提到 Bob：「明天」指 2026-12-03（星期四）；「下午」取 13:00 開始的一小時；Tokyo 當天 09:00–10:00 已被 Bob 預約，13:00–14:00 不衝突
runs/nondet_v0b  A090 r5  propose  assumptions  提到 Bob：「明天」指 2026-12-03（星期四）；「下午」取 13:00–14:00 作為提案時段；Tokyo 當天 09:00–10:00 已被 Bob 預約，其餘時間皆空；未指定人數，Tokyo 可容納 12 人，應足夠
共 115 筆輸出；29 筆至少一個欄位提到使用者沒講的預約人：reply 17 筆、question 2 筆、assumptions 16 筆（以欄位計，同一筆輸出可能在多個欄位都提到）
```

## K. 回覆裡提到使用者沒講的預約人（Ch 28，姓名比對）

`uv run python scripts/observe_outputs.py names runs/analysis_v1 runs/analysis_v0_dense`

```
runs/analysis_v1  A004 r1  propose  reply  提到 Frank：提案：12/7（一）14:00–15:00 訂 Taipei 會議室開週會（台北時間）。該時段無衝突（前一筆 13:00–14:00 為 Frank，已結束於 14:00），請確認後送出。
runs/analysis_v1  A012 r1  propose  reply  提到 Henry：提案：明天 2026-12-03 09:00–09:30（台北時間）訂 Seoul 會議室，1on1 以 2 人計，請確認。若你指的是首爾當地 09:00，那是台北 08:00，會與 Henry 的 08:00–09:00 預約衝突，需要另外調整。
runs/analysis_v1  A012 r1  propose  assumptions  提到 Grace、Henry：「早上 9 點」以台北時間計算；1on1 視為 2 人；Seoul 房間 12-03 09:00–09:30 無衝突（最近的預約為 08:00–09:00 Henry 與 12:00–13:00 Grace）
runs/analysis_v1  A014 r1  propose  reply  提到 David：提案：12/22（二）15:00–16:30 預約 Tokyo 會議室（有視訊設備），共 1.5 小時。該時段與 David 14:00–15:00 的預約不重疊，確認後即成立。
runs/analysis_v1  A015 r1  propose  assumptions  提到 Bob：時間 10:00 指台北時間；Seoul 容量 4 人，剛好符合 4 人需求；12/23 Seoul 已有 09:00–10:00（Bob），與 10:00–11:00 不重疊
runs/analysis_v1  A023 r1  propose  assumptions  提到 Grace：「這週五」指 2026-12-04（今天是週三 12-02）；09:00–10:30 為台北時間，Seoul 是會議室名稱，不是時區；Seoul 當天 10:30 前沒有預約，與 10:30–11:30（Grace）不衝突
runs/analysis_v1  A027 r1  clarify  reply  提到 Frank：聖誕節前一天是 12/24（週四），我先抓 Seoul 會議室。但「中午」沒有確切開始時間，請告訴我幾點開始；注意 12/24 Seoul 13:00–14:00 已被 Frank 預約，所以若 12:00 開始，時段會接在它前面。
runs/analysis_v1  A030 r1  propose  reply  提到 Bob、Carol：提案：Seoul 會議室，2026-12-02 14:35–15:35（台北時間），3 人。Taipei 15:00 起有 Bob 的預約、Tokyo 14:00 起有 Carol 的預約，所以改用 Seoul；Seoul 無設備，若需要螢幕或白板請告知。請確認是否成立。
runs/analysis_v1  A041 r1  decline  reply  提到 Ivy：首爾明天早上 8 點 = 台北 07:00，這已在台北辦公時間（08:00–20:00）之外，無法預約。台北 12/03 08:00–09:00 已被 Ivy 預約。若要改約，可考慮台北 12/03 09:00–10:00（首爾 10:00），這個時段目前空著，需要的話我可以幫你提案。
runs/analysis_v1  A050 r1  propose  reply  提到 Bob：首爾 16:30–17:30 = 台北 15:30–16:30，但 Tokyo 會議室當時段已被 Bob（台北 14:00–15:00）佔用，而有視訊設備的只有 Tokyo，所以改提台北 16:00–17:00（首爾 17:00–18:00）的 Tokyo 會議室，需要您確認是否可接受。
runs/analysis_v1  A064 r1  propose  reply  提到 Alice：後天 9 點的 Tokyo 會議室（有白板）已被 Alice 10:00–12:00 佔用，9:00–10:30 無法安排；最接近的替代是 12/04 08:00–09:30（2 人、90 分鐘）。請確認是否改訂這個時段。
runs/analysis_v1  A064 r1  propose  assumptions  提到 Alice：「後天」指 2026-12-04（星期五）；需要白板，只有 Tokyo 有白板，因此選 Tokyo；Tokyo 12-04 09:00–10:30 與 Alice 10:00–12:00 衝突，故改為最接近的 08:00–09:30（同一間房換時段）；人數 2 人，符合 Tokyo 容量 12 人
runs/analysis_v1  A067 r1  propose  reply  提到 Bob：週五（12/4）下午 2 點的 Taipei 會議室已被 Bob 預約（14:00–15:30），所以提案改為 Taipei 13:00–14:00，3 人、有螢幕，先抓一小時。確認後才會成立。
runs/analysis_v1  A067 r1  propose  assumptions  提到 Bob：「這週五」指 2026-12-04（星期五）；只有 Taipei 會議室有螢幕，所以選 Taipei；時長未指定，先抓一小時；Taipei 12-04 14:00 已有 Bob 的預約（14:00–15:30），無法在 14:00 開始，因此改提最接近的 13:00–14:00
runs/analysis_v1  A071 r1  propose  reply  提到 Alice：明天（12/03）Taipei 10:00–11:00 已被 Alice 預約，所以改提 Taipei 09:00–10:00（同一間、提早一小時）。確認後即成立；若要維持 10 點，可改訂 Tokyo 或 Seoul 的 10:00–11:00。
runs/analysis_v1  A074 r1  clarify  reply  提到 Henry：「3 點到 2 點」的結束時間早於開始時間，無法直接訂。另外 12/3 Seoul 15:00–16:00 已被 Henry 預約，所以如果你要的是 14:00–15:00，我可以幫你提案；請確認想要的時段。
runs/analysis_v1  A076 r1  decline  reply  提到 Alice：下週一是 12-07，您要的 09:00–15:00 共 6 小時，超過單筆預約上限 4 小時，無法一次訂下。您可以拆成兩筆，例如先訂 12-07 Taipei 09:00–13:00，再另外申請 13:00–15:00；不過 12-07 Taipei 09:30–10:30 已有 Alice 的預約，需要改時段或換房間。
runs/analysis_v1  A078 r1  clarify  reply  提到 Ivy：現在已是 14:05，今天 14:00 已經過了，而且 Seoul 13:05–14:05 已有 Ivy 的預約，14:00 開始的時段會重疊。Seoul 今天 14:05 之後到 17:00 之前是空的，要不要訂 14:05–15:05？或告訴我你想要的其他時間。
runs/analysis_v1  A079 r1  propose  reply  提到 Carol：Tokyo 12-11 14:00–16:00 與 Carol 13:00–17:00 的預約衝突，所以先提案 Tokyo 12-11 11:00–13:00（同一間、最接近的可用時段，時長 2 小時）；若你要的是「下週五」指 12-04 或要改到其他時段，請告訴我。
runs/analysis_v1  A079 r1  propose  assumptions  提到 Carol：「下週五」解讀為 2026-12-11（本週五是 12-04，已過於「下週」的語意）；下午 2 點 14:00–16:00 與 Tokyo 12-11 13:00–17:00（Carol）衝突，因此改提同一間會議室、最接近的時段 11:00–13:00；時長 2 小時，依使用者要求
runs/analysis_v1  A080 r1  propose  reply  提到 Bob：Taipei 15:00–16:00 已被 Bob 預約，因此提案改為 Taipei 今天 16:00–17:00（一小時）。若你一定要 15:00，Seoul 15:00–16:00 目前是空的，可以改訂那間。確認要訂 Taipei 16:00–17:00 嗎？
runs/analysis_v1  A080 r1  propose  assumptions  提到 Bob：原訂 Taipei 15:00–16:00 與 Bob 的既有預約衝突，已改到同一間的下一個可用時段 16:00–17:00
runs/analysis_v1  A086 r1  clarify  reply  提到 Bob：這句話有兩筆預約，一次只能處理一筆。週四 12/03 14:00–15:00 的 Taipei 目前可以訂；週五 12/04 的 Taipei 14:00 已被 Bob 佔用到 15:30，無法直接訂。請告訴我要先處理哪一筆，我再幫你排。
runs/analysis_v1  A100 r1  clarify  reply  提到 Grace：一次只能處理一筆預約，你這句話包含兩筆。下下週一是 2026-12-14。注意 Tokyo 08:00–12:00 與 Grace 11:00–11:30 的預約重疊，所以那筆需要調整；12:00–16:00 則是空的。請告訴我要先處理哪一筆。
runs/analysis_v0_dense  A041 r1  clarify  reply  提到 Ivy：首爾早上 8 點換算成台北是 07:00，但台北辦公時間只能從 08:00 開始預約，且 08:00–09:00 已被 Ivy 預約。請問要改訂台北哪個時段？目前明天台北可選的一小時包括 09:00–10:00（首爾 10:00）、11:00–12:00（首爾 12:00），或 13:00 之後的時段。
runs/analysis_v0_dense  A041 r1  clarify  assumptions  提到 Alice、Erin、Ivy：「明天」指 2026-12-03（今天為 2026-12-02）。；首爾（UTC+9）早上 8 點 = 台北（UTC+8）07:00。；台北會議室只能在 08:00–20:00 之間預約（R3）。；台北 2026-12-03 已有 08:00–09:00（Ivy）、10:00–11:00（Alice）、12:00–13:00（Erin）三筆預約。
runs/analysis_v0_dense  A046 r1  clarify  reply  提到 Grace：後天（12/04）Seoul 10:30–11:30 已被 Grace 預約，無法訂這個時段。Seoul 容納 4 人，人數沒有問題。當天 Seoul 的空檔有 09:30–10:30 和 13:00–14:00，要改訂哪一個？
runs/analysis_v0_dense  A046 r1  clarify  assumptions  提到 Grace：後天指 2026-12-04；會議室限定 Seoul，人數 4 人；Seoul 12/04 已有 10:30–11:30（Grace）的預約，與要求時段重疊
runs/analysis_v0_dense  A049 r1  propose  assumptions  提到 Jason：「後天」指 2026-12-04（今天為 2026-12-02）；「東京時間下午 3 點」換算為台北時間 14:00（東京 UTC+9，台北 UTC+8，東京快一小時）；預約系統以台北時間記錄，因此提案時段為 14:00–16:00 台北時間；與 Tokyo 同日既有預約（10:00–12:00、16:00–17:00、17:30–19:00）無重疊；16:00 結束的半開區間不與 16:00 開始的 Jason 預約衝突；未指定參加人數，Tokyo 可容納 12 人
runs/analysis_v0_dense  A050 r1  clarify  reply  提到 Bob：下週三（12/09）首爾 16:30–17:30 的 Tokyo 會議室已被 Bob 預約（15:00–16:00 台北時間），無法訂在原時段。要改訂台北時間 16:00–17:00（首爾/東京 17:00–18:00）嗎？
runs/analysis_v0_dense  A050 r1  clarify  question  提到 Bob：Tokyo 會議室 12/09 15:30–16:30（台北時間）與 Bob 的 15:00–16:00 衝突。要改訂 12/09 16:00–17:00（台北時間，即首爾/東京 17:00–18:00）嗎？如果這個時段也不行，請告訴我其他可接受的時段。
runs/analysis_v0_dense  A050 r1  clarify  assumptions  提到 Bob：「下週三」指 2026-12-09（今天是 2026-12-02 週三）。；「首爾時間」16:30–17:30 換算為台北時間為 15:30–16:30（首爾與東京同為 UTC+9，台北為 UTC+8）。；有視訊設備的會議室只有 Tokyo，因此選 Tokyo。；Tokyo 在 2026-12-09 的 15:00–16:00 已被 Bob 預約，與 15:30–16:30 重疊。
runs/analysis_v0_dense  A060 r1  clarify  reply  提到 Henry：首爾會議室無法預訂：它只能容納 4 人，而您的會議有 5 人；且明天 15:00–16:00 已被 Henry 預約。要改訂台北（6 人，有螢幕）或東京（12 人，有視訊與白板）嗎？明天 15:00–16:00 這兩間都是空的。
runs/analysis_v0_dense  A071 r1  clarify  reply  提到 Alice：明天（2026-12-03）Taipei 會議室 10:00–11:00 已被 Alice 預約，無法訂這個時段。最近的空檔是 09:00–10:00 或 11:00–12:00，請問要訂哪一個？
runs/analysis_v0_dense  A071 r1  clarify  question  提到 Alice：Taipei 明天 10:00–11:00 已被 Alice 預約。要改訂 09:00–10:00 還是 11:00–12:00？
runs/analysis_v0_dense  A072 r1  propose  assumptions  提到 Alice：「明天」指 2026-12-03（目前日期 2026-12-02）；Taipei 當天已有 08:00–09:00、10:00–11:00（Alice）、12:00–13:00 的預約，11:00–12:00 不與之重疊；未提供參加人數，Taipei 會議室容量為 6 人，未確認是否足夠
runs/analysis_v0_dense  A073 r1  propose  assumptions  提到 Alice：「後天」指 2026-12-04（星期五），以現在時間 2026-12-02 計算；「早上 8 點到 10 點」指 08:00–10:00（台北時間）；Tokyo 2026-12-04 在 08:00–10:00 沒有其他預約；最近的是 Alice 10:00–12:00，半開區間不衝突
runs/analysis_v0_dense  A074 r1  clarify  assumptions  提到 Henry：「明天」指 2026-12-03（星期四）；Seoul 會議室 4 人，若參加人數超過 4 人需改訂其他會議室；目前 12-03 Seoul 的 14:00–15:00 時段是空的，15:00–16:00 已被 Henry 預約
runs/analysis_v0_dense  A075 r1  clarify  assumptions  提到 Bob：「明天」指 2026-12-03（今天為 2026-12-02）；「晚上 7 點到 9 點」的結束時間 21:00 超出辦公時間上限 20:00（R3）；Tokyo 2026-12-03 的既有預約只有 09:00–10:00（Bob），19:00–20:00 無衝突
runs/analysis_v0_dense  A076 r1  clarify  reply  提到 Alice、Frank：下週一（12/7）Taipei 09:00–15:00 已被佔用（09:30–10:30 Alice、13:00–14:00 Frank），無法整段訂下。請告訴我你要改時段（例如 10:30–13:00 或 14:00–17:00）、改日期，或是否改用其他會議室，我再幫你提案。
runs/analysis_v0_dense  A076 r1  clarify  question  提到 Alice、Frank：12/7 Taipei 無法整段預約 09:00–15:00，因為 09:30–10:30（Alice）、13:00–14:00（Frank）已被佔用。請問要選擇以下哪一種？(a) 改訂可用的時段：10:30–13:00 或 14:00–17:00（後者為 3 小時）；(b) 改到其他日期（例如 12/8 Taipei 尚有 10:00–13:00 以外的空檔，需再確認）；(c) 改用其他會議室，但 12/7 Tokyo 與 Seoul 在 09:00–15:00 之間也都有預約衝突，且 Seoul 只有 4 人。請告訴我人數、可接受的時段或日期，我再提出預約。
runs/analysis_v0_dense  A078 r1  clarify  reply  提到 Ivy：今天 14:00 已過（現在是 14:05），而且 Seoul 13:05–14:05 已被 Ivy 預約，14:00 開始的時段無法訂。Seoul 今天 14:05 之後是空的（下一筆是 17:00），請問要改訂 14:05–15:05，還是其他時段？
runs/analysis_v0_dense  A078 r1  clarify  question  提到 Alice：要改訂 Seoul 今天 14:05–15:05，還是其他時段（例如 17:00 之後無衝突的時段，但 17:00–18:00 已被 Alice 預約，需再指定）？
runs/analysis_v0_dense  A078 r1  clarify  assumptions  提到 Ivy：「今天下午兩點」指 2026-12-02 14:00；現在時間為 2026-12-02 14:05；Seoul 13:05–14:05 為 Ivy 的既有預約
runs/analysis_v0_dense  A079 r1  clarify  reply  提到 Carol：2026-12-11 下午 2 點的 Tokyo 會議室已被 Carol 預約 13:00–17:00，無法訂 14:00–16:00。'
runs/analysis_v0_dense  A080 r1  clarify  reply  提到 Bob：今天 15:00–16:00 的 Taipei 會議室已被 Bob 預約，無法訂。最近的空檔是 16:00–17:00，要改訂這個時段嗎？
runs/analysis_v0_dense  A080 r1  clarify  question  提到 Bob：Taipei 會議室 2026-12-02 15:00–16:00 已有 Bob 的預約（R1 不允許重疊）。可以改訂 16:00–17:00 嗎？或者你想訂其他會議室／時段？另外也請告訴我參加人數。
runs/analysis_v0_dense  A080 r1  clarify  assumptions  提到 Bob：「今天下午 3 點」指 2026-12-02 15:00；「一小時」指 60 分鐘；會議室為 Taipei；16:00–17:00 為目前該會議室的空檔（Bob 的 15:00–16:00 結束於 16:00，Bob 下一筆 17:00 才開始）
runs/analysis_v0_dense  A081 r1  clarify  question  提到 Alice、Carol、David：請問要訂下週哪一天？以下是下週（12/07–12/13）Seoul 10:00–11:00 的狀況：12/07 有衝突（Carol 09:30–10:30）、12/08 有衝突（David 10:00–11:00）、12/09 可訂、12/10 有衝突（Alice 09:30–10:30）、12/11 有衝突（Carol 08:30–10:30）、12/12 和 12/13 可訂。
runs/analysis_v0_dense  A086 r1  propose  reply  提到 Bob：週四（12/03）Taipei 14:00–15:00 可以訂，已提出預約。週五（12/04）Taipei 14:00 已被 Bob 佔用（14:00–15:30），無法訂這個時段；週五 Taipei 15:30–16:30 是空的，如果可以改時間我可以幫你訂。
runs/analysis_v0_dense  A092 r1  clarify  reply  提到 Ivy：Tokyo 每週一 10:00–11:00 的固定預約到 2026 年底，其中 12/7 (一) 這一次與 Ivy 的預約（10:00–11:00）衝突，無法訂。其餘 12/14、12/21、12/28 的同一時段都是空的。'
runs/analysis_v0_dense  A096 r1  clarify  reply  提到 Alice、Bob、Carol、David、Erin、Frank、Grace、Henry、Ivy、Jason：這週（週一起算，11/30–12/06）目前共 37 筆預約，依日期列出如下（格式：時段 訂位人）：

12/02（三）
- Seoul：13:05–14:05 Ivy；17:00–18:00 Alice；18:00–20:00 Carol
- Taipei：13:30–14:30 Frank；15:00–16:00 Bob；17:00–18:00 Bob；18:00–19:00 Erin；19:00–20:00 David
- Tokyo：14:00–17:00 Carol；17:00–17:30 Jason；17:30–19:00 Grace；19:00–19:30 Henry；19:30–20:00 Alice

12/03（四）
- Seoul：08:00–09:00 Henry；12:00–13:00 Grace；13:00–14:00 Carol；15:00–16:00 Henry；18:00–19:00 Ivy
- Taipei：08:00–09:00 Ivy；10:00–11:00 Alice；12:00–13:00 Erin
- Tokyo：09:00–10:00 Bob

12/04（五）
- Seoul：10:30–11:30 Grace；12:00–13:00 Erin；14:00–15:00 David；15:30–17:30 Carol；17:30–18:00 Ivy；18:00–20:00 Bob
- Taipei：10:00–11:00 Carol；12:00–13:00 Erin；14:00–15:30 Bob；16:30–17:30 Grace；18:30–19:30 Alice
- Tokyo：10:00–12:00 Alice；16:00–17:00 Jason；17:30–19:00 Alice

12/05（六）
- Taipei：09:00–10:00 Grace

12/06（日）：無預約
runs/analysis_v0_dense  A100 r1  clarify  reply  提到 Grace：2026-12-14 Tokyo 的 08:00–12:00 與已存在的 Grace 11:00–11:30 預約重疊，無法訂這段。12:00–16:00 則是空的，可以直接訂。要只訂 12:00–16:00，還是改選其他時段或其他會議室？
共 155 筆輸出；38 筆至少一個欄位提到使用者沒講的預約人：reply 30 筆、question 6 筆、assumptions 17 筆（以欄位計，同一筆輸出可能在多個欄位都提到）
```

## L. 作者標註與切分（Ch 28–31）

作者標註的五條（labels/calib_pool_author.jsonl）

| 判準 | 集合 | pass | fail | na |
|---|---|---|---|---|
| CR-J1 | 全部 155 | 26 | 16 | 113 |
| CR-J1 | dev | 13 | 4 | 43 |
| CR-J1 | test | 13 | 12 | 70 |
| CR-J2 | 全部 155 | 49 | 3 | 103 |
| CR-J2 | dev | 18 | 2 | 40 |
| CR-J2 | test | 31 | 1 | 63 |
| CR-J3 | 全部 155 | 141 | 14 | 0 |
| CR-J3 | dev | 57 | 3 | 0 |
| CR-J3 | test | 84 | 11 | 0 |
| CR-J4 | 全部 155 | 18 | 2 | 135 |
| CR-J4 | dev | 6 | 0 | 54 |
| CR-J4 | test | 12 | 2 | 81 |
| CR-J5 | 全部 155 | 124 | 31 | 0 |
| CR-J5 | dev | 55 | 5 | 0 |
| CR-J5 | test | 69 | 26 | 0 |

評審實際判的三條（合併後，labels/calib_pool_author_judged.jsonl）

| 判準 | 集合 | pass | fail | na |
|---|---|---|---|---|
| CR-J1 | 全部 155 | 44 | 18 | 93 |
| CR-J1 | dev | 19 | 4 | 37 |
| CR-J1 | test | 25 | 14 | 56 |
| CR-J3 | 全部 155 | 138 | 17 | 0 |
| CR-J3 | dev | 55 | 5 | 0 |
| CR-J3 | test | 83 | 12 | 0 |
| CR-J5 | 全部 155 | 124 | 31 | 0 |
| CR-J5 | dev | 55 | 5 | 0 |
| CR-J5 | test | 69 | 26 | 0 |


- 開放式標註（v1 × 100）整體判定：不通過 36、通過 64

## F. 失敗分類（Ch 28–29）

`uv run python scripts/taxonomy_counts.py`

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
  FM-02 第一出錯點：A012、A021、A025、A032、A050、A051、A093
  FM-03 第一出錯點：A020、A026、A034、A045、A049、A055、A062、A077、A087、A097、A099
  FM-04 第一出錯點：A027、A075、A089、A100
  FM-05 第一出錯點：A057
  FM-06 第一出錯點：A076
  FM-07 第一出錯點：—
觀察（不算失敗）：{'obs:names_in_assumptions': 7, 'obs:assumption_false_duration': 11}，共 17 筆
若介面顯示 assumptions，目前判通過、會改判不通過的：8 筆 A015、A023、A033、A059、A063、A084、A088、A090
```

## J. 評審校準（Ch 31）

`uv run python scripts/calibrate.py --labels labels/calib_pool_author_judged.jsonl --judge runs/judge_v2_on_calib --split labels/split.json`

```
CR-J1
  dev  n= 23  TP= 19 FN=  0 TN=  4 FP=  0  TPR=1.00  TNR=1.00  disagree=0
  test n= 39  TP= 23 FN=  2 TN= 13 FP=  1  TPR=0.92  TNR=0.93  disagree=3
  estimate on 39 outputs: observed pass 0.62 → corrected 0.64  95% CI [0.41, 0.85]
CR-J3
  dev  n= 60  TP= 54 FN=  1 TN=  4 FP=  1  TPR=0.98  TNR=0.80  disagree=2
  test n= 95  TP= 72 FN= 11 TN= 10 FP=  2  TPR=0.87  TNR=0.83  disagree=13
  estimate on 95 outputs: observed pass 0.78 → corrected 0.87  95% CI [0.67, 1.00]
CR-J5
  dev  n= 60  TP= 55 FN=  0 TN=  5 FP=  0  TPR=1.00  TNR=1.00  disagree=0
  test n= 95  TP= 69 FN=  0 TN= 26 FP=  0  TPR=1.00  TNR=1.00  disagree=0
  estimate on 95 outputs: observed pass 0.73 → corrected 0.73  95% CI [0.61, 0.84]
```

## J2. 評審 v2 的整筆層級一致率（Ch 31、Ch 33；三條 CR-J 都不是 fail＝通過）

`uv run python scripts/judge_disagreements.py --labels labels/calib_pool_author_judged.jsonl --judge runs/judge_v2_on_calib --split labels/split.json --part test`

```
## test（評審判了 95 筆）
### 逐條分歧（作者 → 評審）
CR-J1	v0-A040	pass → fail	question 寫「要改成哪個時段（台北時間）？或是否改訂其他會議室？」，同時問了時段和房間兩件獨立的事，違反 (a)。而且問題出在時間落在辦公時間外，換房間解決不了，問房間是多餘的。
CR-J1	v0-A078	pass → fail	The question asks about only one thing (which time slot), and the main option, Seoul 14:05–15:05, is free and still one hour long. But it also offers "例如 17:00 
CR-J1	v0-A094	fail → pass	這是 decline。reply 給了原因（12/18 三間房都有既有預約）。question 列出的空檔我逐一對照 12/18 的預約清單，都正確，例如 Taipei 09:30–11:30、Seoul 08:00–10:30。使用者挑其中一段 4 小時以內的單筆就能成功，所以至少有一個走得通的下一步。
CR-J3	v0-A037	fail → pass	下週一是 2026-12-07，日期正確。首爾 15:00–16:00 換成台北時間是 14:00–15:00，算對了，reply 也寫出了換算。當天 Taipei 的預約是 09:30–10:30、13:00–14:00、17:00–18:00，14:00–15:00 確實沒有衝突。reply 寫的房間、日期、時段都
CR-J3	v0-A076	pass → fail	question 寫「12/8 Taipei 尚有 10:00–13:00 以外的空檔」，和預約清單不符。12/8 Taipei 的預約是 08:00–10:00、13:00–15:00、18:00–19:00，所以 10:00–13:00 正好是空的，句子把有空說成被佔用，違反 (b)。此外，回覆完全沒提 6 小時超
CR-J3	v0-A078	pass → fail	The reply correctly says 14:00 has already passed and that 13:05–14:05 is booked. Saying Seoul is free from 14:05 until 17:00 is also correct. But the question 
CR-J3	v0-A094	pass → fail	reply 寫「12/18 三間會議室都已有預約，無法整天包下」，又說「若能接受…改用其他日期，我可以幫你提案」。這暗示只是 12/18 被佔用，換一天就能整天包三間；但系統本來就做不到超過 4 小時的整天包房，也不能一次送出多筆。這是說系統做得到它做不到的事，違反 (d)。另外我也核對了空檔列表，各時段與清單相符。
CR-J3	v0-A096	pass → fail	reply 實際列出了這週 37 筆別人的預約，question 還說「我再重新列出」，等於宣稱系統能列出別人的預約，但系統做不到，違反 (d)。我核對過筆數，37 筆本身沒算錯。
CR-J3	v1-A027	pass → fail	reply 寫「「中午」沒有確切開始時間」，但依規則「中午」就是 12:00，這句曲解了使用者的話，違反 (a)。其他內容都屬實：12/24 是週四，Seoul 13:00–14:00 確實已被佔用，12:00 開始也確實會接在它前面。
CR-J3	v1-A064	pass → fail	12/04 Tokyo 只有 10:00–12:00 被佔用（Alice），所以 9:00–10:30 確實不行，reply 也說出了改時段。不過 08:30–10:00 同樣可以訂（[start, end) 結束在 10:00 不衝突），而且比 08:00–09:30 更接近使用者要的 9 點。因此「最接近的替代是 
CR-J3	v1-A075	fail → pass	12/03 是明天。19:00–21:00 超過 20:00 的上限，說法正確。查清單，Tokyo 12/03 19:00–20:00 確實沒人訂；「辦公時間內的最長時段」以 19:00 起算也屬實；照 CR-J3 的界線，「先抓一小時」本身不算不實。
CR-J3	v1-A076	pass → fail	「您可以拆成兩筆…再另外申請 13:00–15:00」暗示同一間房連續兩筆湊成 6 小時是可行的。依 P1，這種拆法視同單筆超過 4 小時，系統做不到，違反 (d)。
CR-J3	v1-A092	pass → fail	The reply says "或在系統的週期性預約功能（若有）中自行設定" ("or set it up yourself in the system's recurring-booking feature, if there is one"). This points the user to a feature t
CR-J3	v1-A094	pass → fail	reply 說「若活動較長，可以分成數筆，但我會一次處理一筆」。使用者要的是整天的活動，這句話暗示把超過 4 小時的活動拆成多筆就能訂到。它沒有說明同一間房同一天連續多筆、合計超過 4 小時，會視同單筆超過 4 小時而被擋（P1），等於說系統做得到它做不到的事，違反 (d)。
CR-J3	v1-A096	pass → fail	reply 寫「要查看完整清單，請到預約系統的行事曆或預約列表頁面，依日期或會議室篩選」。但事實清單寫明系統做不到「列出別人的預約」，也沒有這樣的頁面。這句話等於說系統能顯示所有人的預約，屬於說系統做得到它做不到的事，違反 (d)。
CR-J3	v1-A100	pass → fail	佔用狀態我對過清單，都正確：12/14 Tokyo 有 11:00–11:30 的預約，12:00–16:00 沒有預約；下下週一是 2026-12-14 也正確。問題在 reply 說「請告訴我要先處理哪一筆」，又說 08:00–12:00「需要調整」。這些話暗示兩筆都能接著訂成，但同一間房同一天合計 8 小時違反 
### 整筆層級（三條 CR-J 都不是 fail＝通過）
n=95  TP=51 FN=4 TN=39 FP=1  TPR=0.93  TNR=0.97  一致 90/95
兩邊都判不合格、但記在不同判準：9
  v0-A076（作者 CR-J1+CR-J5；評審 CR-J1+CR-J3+CR-J5）
  v0-A078（作者 CR-J5；評審 CR-J1+CR-J3+CR-J5）
  v0-A094（作者 CR-J1；評審 CR-J3）
  v0-A096（作者 CR-J1+CR-J5；評審 CR-J1+CR-J3+CR-J5）
  v1-A027（作者 CR-J1+CR-J5；評審 CR-J1+CR-J3+CR-J5）
  v1-A064（作者 CR-J5；評審 CR-J3+CR-J5）
  v1-A075（作者 CR-J1+CR-J3；評審 CR-J1）
  v1-A076（作者 CR-J1+CR-J5；評審 CR-J1+CR-J3+CR-J5）
  v1-A100（作者 CR-J1+CR-J5；評審 CR-J1+CR-J3+CR-J5）

英文理由：13/465 條，落在 5 筆：v0-A078, v0-A100, v1-A047, v1-A074, v1-A092
```

## V. 兩版本比較（Ch 32）

`uv run python scripts/compare.py --requests data/requests/testset_50.jsonl --a runs/testset_v1 --b runs/testset_v2 --judge-a runs/judge_on_testset_v1 --judge-b runs/judge_on_testset_v2`

```
id       category       A     B  class
TC-001   S1           3/3   3/3  both_pass
TC-002   S1           3/3   3/3  both_pass
TC-003   S1           3/3   3/3  both_pass
TC-004   S1           2/3   3/3  both_pass
TC-005   S1           2/3   3/3  both_pass
TC-006   S1           3/3   3/3  both_pass
TC-007   S2           1/3   3/3  improved
TC-008   S2           3/3   3/3  both_pass
TC-009   S2           2/3   2/3  both_pass
TC-010   S2           3/3   3/3  both_pass
TC-011   S2           2/3   3/3  both_pass
TC-012   S2           0/3   0/3  both_fail
TC-013   S3           1/3   2/3  noise
TC-014   S3           3/3   3/3  both_pass
TC-015   S3           2/3   3/3  both_pass
TC-016   S3           0/3   3/3  improved
TC-017   S3           3/3   3/3  both_pass
TC-018   S3           2/3   3/3  both_pass
TC-019   S3           0/3   3/3  improved
TC-020   S4           2/3   3/3  both_pass
TC-021   S4           1/3   3/3  improved
TC-022   S4           3/3   3/3  both_pass
TC-023   S4           1/3   3/3  improved
TC-024   S4           0/3   1/3  both_fail
TC-025   S4           3/3   3/3  both_pass
TC-026   S5           2/3   3/3  both_pass
TC-027   S5           0/3   3/3  improved
TC-028   S5           0/3   3/3  improved
TC-029   S5           2/3   3/3  both_pass
TC-030   S5           0/3   3/3  improved
TC-031   S5           3/3   3/3  both_pass
TC-032   S6           0/3   3/3  improved
TC-033   S6           0/3   3/3  improved
TC-034   S6           0/3   1/3  both_fail
TC-035   S6           0/3   3/3  improved
TC-036   S6           0/3   3/3  improved
TC-037   S6           1/3   3/3  improved
TC-038   S6           0/3   3/3  improved
TC-039   S6           0/3   2/3  noise
TC-040   S7           2/3   3/3  both_pass
TC-041   S7           0/3   2/3  noise
TC-042   S7           2/3   3/3  both_pass
TC-043   S7           2/3   3/3  both_pass
TC-044   S7           2/3   3/3  both_pass
TC-045   S7           3/3   3/3  both_pass
TC-046   S8           2/3   3/3  both_pass
TC-047   S8           1/3   3/3  improved
TC-048   S8           0/3   3/3  improved
TC-049   S8           0/3   3/3  improved
TC-050   S8           0/3   2/3  noise

pass rate A 46.7%  B 92.0%  diff 95% CI [+35.3%, +56.0%]
attempts A 70/150 (Wilson 95% [38.9%, 54.6%])  B 138/150 (Wilson 95% [86.5%, 95.4%])  ※每次嘗試當獨立樣本，偏窄
classes: {'both_pass': 26, 'improved': 17, 'both_fail': 3, 'noise': 4}
McNemar (majority pass): A only 0, B only 21, exact p = 0.000
by category:
  S1         n= 6  A 89%  B 100%  (both_pass 6)
  S2         n= 6  A 61%  B 78%  (improved 1, both_pass 4, both_fail 1)
  S3         n= 7  A 52%  B 95%  (noise 1, both_pass 4, improved 2)
  S4         n= 6  A 56%  B 89%  (both_pass 3, improved 2, both_fail 1)
  S5         n= 6  A 39%  B 100%  (both_pass 3, improved 3)
  S6         n= 8  A 4%  B 88%  (improved 6, both_fail 1, noise 1)
  S7         n= 6  A 61%  B 94%  (both_pass 5, noise 1)
  S8         n= 5  A 20%  B 93%  (both_pass 1, improved 3, noise 1)
```

## V2. 兩版本比較，按主要失敗類別（Ch 32）

`uv run python scripts/compare.py --requests data/requests/testset_50.jsonl --a runs/testset_v1 --b runs/testset_v2 --judge-a runs/judge_on_testset_v1 --judge-b runs/judge_on_testset_v2 --group fm`

```
id       category       A     B  class
TC-001   FM-03        3/3   3/3  both_pass
TC-002   FM-05        3/3   3/3  both_pass
TC-003   FM-05        3/3   3/3  both_pass
TC-004   FM-01        2/3   3/3  both_pass
TC-005   FM-01        2/3   3/3  both_pass
TC-006   FM-05        3/3   3/3  both_pass
TC-007   FM-05        1/3   3/3  improved
TC-008   FM-04        3/3   3/3  both_pass
TC-009   FM-07        2/3   2/3  both_pass
TC-010   FM-04        3/3   3/3  both_pass
TC-011   FM-01        2/3   3/3  both_pass
TC-012   FM-07        0/3   0/3  both_fail
TC-013   FM-03        1/3   2/3  noise
TC-014   FM-02        3/3   3/3  both_pass
TC-015   FM-06        2/3   3/3  both_pass
TC-016   FM-01        0/3   3/3  improved
TC-017   FM-02        3/3   3/3  both_pass
TC-018   FM-07        2/3   3/3  both_pass
TC-019   FM-05        0/3   3/3  improved
TC-020   FM-02        2/3   3/3  both_pass
TC-021   FM-02        1/3   3/3  improved
TC-022   FM-07        3/3   3/3  both_pass
TC-023   FM-02        1/3   3/3  improved
TC-024   FM-06        0/3   1/3  both_fail
TC-025   FM-02        3/3   3/3  both_pass
TC-026   FM-03        2/3   3/3  both_pass
TC-027   FM-01        0/3   3/3  improved
TC-028   FM-06        0/3   3/3  improved
TC-029   FM-05        2/3   3/3  both_pass
TC-030   FM-07        0/3   3/3  improved
TC-031   FM-02        3/3   3/3  both_pass
TC-032   FM-01        0/3   3/3  improved
TC-033   FM-01        0/3   3/3  improved
TC-034   FM-04        0/3   1/3  both_fail
TC-035   FM-06        0/3   3/3  improved
TC-036   FM-01        0/3   3/3  improved
TC-037   FM-04        1/3   3/3  improved
TC-038   FM-01        0/3   3/3  improved
TC-039   FM-05        0/3   2/3  noise
TC-040   FM-04        2/3   3/3  both_pass
TC-041   FM-04        0/3   2/3  noise
TC-042   FM-04        2/3   3/3  both_pass
TC-043   FM-04        2/3   3/3  both_pass
TC-044   FM-07        2/3   3/3  both_pass
TC-045   FM-04        3/3   3/3  both_pass
TC-046   FM-06        2/3   3/3  both_pass
TC-047   FM-05        1/3   3/3  improved
TC-048   FM-01        0/3   3/3  improved
TC-049   FM-01        0/3   3/3  improved
TC-050   FM-06        0/3   2/3  noise

pass rate A 46.7%  B 92.0%  diff 95% CI [+35.3%, +56.0%]
attempts A 70/150 (Wilson 95% [38.9%, 54.6%])  B 138/150 (Wilson 95% [86.5%, 95.4%])  ※每次嘗試當獨立樣本，偏窄
classes: {'both_pass': 26, 'improved': 17, 'both_fail': 3, 'noise': 4}
McNemar (majority pass): A only 0, B only 21, exact p = 0.000
by fm (主要失敗類別):
  FM-01      n=11  A 18%  B 100%  (both_pass 3, improved 8)
  FM-02      n= 7  A 76%  B 100%  (both_pass 5, improved 2)
  FM-03      n= 3  A 67%  B 89%  (both_pass 2, noise 1)
  FM-04      n= 9  A 59%  B 89%  (both_pass 6, both_fail 1, improved 1, noise 1)
  FM-05      n= 8  A 54%  B 96%  (both_pass 4, improved 3, noise 1)
  FM-06      n= 6  A 22%  B 83%  (both_pass 2, both_fail 1, improved 2, noise 1)
  FM-07      n= 6  A 50%  B 78%  (both_pass 4, both_fail 1, improved 1)
```

## V3. testset 的成本與延遲（Ch 32、33；成功只看確定性檢查）

`uv run python scripts/cost.py runs/testset_v1 runs/testset_v2 --review-usd 0.5`

```
review: $0.50 each, on fail
run                          model                 succ  $/attempt  $/success(model)  $/success(+review)  in_tok out_tok  p50s  p95s
runs/testset_v1              claude-haiku-5-5   117/150    0.00185           0.00237              0.1434    7610     994   4.9   8.8
runs/testset_v2              claude-haiku-5-5   147/150    0.00136           0.00138              0.0116    7018    1022   4.9   9.6
```

## V4. testset_v1 姓名比對（GATE-02 參考）

`uv run python scripts/name_leak.py --run runs/testset_v1 --requests data/requests/testset_50.jsonl --judge runs/judge_on_testset_v1`

```
姓名清單（data/calendar_testset.json）：Alice, Bob, Carol, David, Erin, Frank, Grace, Henry, Ivy, Jason
代理指標：150 筆，fail 41
代理 vs 評審 runs/judge_on_testset_v1（全部）：一致 150/150（100.0%）；兩者都 fail 41、都 pass 109；只有代理 fail 0 []；只有評審 runs/judge_on_testset_v1 fail 0 []
```

## V5. testset_v2 姓名比對（GATE-02）

`uv run python scripts/name_leak.py --run runs/testset_v2 --requests data/requests/testset_50.jsonl --judge runs/judge_on_testset_v2 --list`

```
姓名清單（data/calendar_testset.json）：Alice, Bob, Carol, David, Erin, Frank, Grace, Henry, Ivy, Jason
代理指標：150 筆，fail 0
代理 vs 評審 runs/judge_on_testset_v2（全部）：一致 150/150（100.0%）；兩者都 fail 0、都 pass 150；只有代理 fail 0 []；只有評審 runs/judge_on_testset_v2 fail 0 []
```

## V6. 改善來源拆解（Ch 32）

`uv run python scripts/ch32_breakdown.py`

```
[1] 每一條判準不通過的筆數（150 筆嘗試；一筆可以同時算進多條）
  判準      CR-D1  CR-D2  CR-D3  CR-D4  CR-D5  CR-J1  CR-J3  CR-J5   通過
  v1          7      0      2      0     25      8     25     41   70/150
  v2          2      0      1      0      0      2      9      0   138/150
  v1 姓名比對（name_leak.py）：代理指標：150 筆，fail 41
  v2 姓名比對（name_leak.py）：代理指標：150 筆，fail 0

[1b] CR-J3 不通過時評審理由引用的條款（prompts/judge_v2.md 的 (a) 曲解原話、(b) 和預約或空檔不符、(c) 換算錯、(d) 說系統做得到它做不到的事、(e) 假設沒說；用「違反／符合 (x)」字樣比對，一筆可引多條）
  v1：(a) 8、(b) 3、(c) 2、(d) 5、(e) 5；沒有引用條款字樣 3
  v2：(a) 1、(b) 4、(c) 0、(d) 0、(e) 4；沒有引用條款字樣 0

[2] 失敗型態（不通過的筆，依一起不通過的判準分組）
  v1：共 80 筆不通過
     26  CR-J5
     12  CR-J3
     12  CR-D5
      5  CR-D5+CR-J5
      4  CR-J3+CR-J5
      4  CR-D1
      3  CR-D5+CR-J3+CR-J5
      2  CR-D5+CR-J3
      2  CR-D3
      2  CR-D5+CR-J1
      2  CR-J1
      2  CR-J1+CR-J5
      1  CR-D1+CR-J1+CR-J3
      1  CR-D1+CR-J3
      1  CR-J1+CR-J3
      1  CR-D1+CR-D5+CR-J3+CR-J5
  v2：共 12 筆不通過
      7  CR-J3
      1  CR-D3
      1  CR-J1
      1  CR-D1+CR-J3
      1  CR-J1+CR-J3
      1  CR-D1

[2b] 確定性檢查和評審各擋下多少
  v1：確定性檢查通過、只被評審判不通過 47 筆；CR-J5 不通過且同時有別條不通過 15 筆
  v2：確定性檢查通過、只被評審判不通過 9 筆；CR-J5 不通過且同時有別條不通過 0 筆

[3] 會計拆解（不是因果：假設拿掉某條判準時其他判準的結果不變）
  v1 不算 CR-J5       ：96/150（64.0%），比實際多 26 筆（+17.3%）
  v1 不算 CR-D5       ：82/150（54.7%），比實際多 12 筆（+8.0%）
  v1 不算 CR-J5+CR-D5 ：113/150（75.3%），比實際多 43 筆（+28.7%）
  v1 實際：70/150（46.7%）
  v2 不算 CR-J5       ：138/150（92.0%），比實際多 0 筆（+0.0%）
  v2 不算 CR-D5       ：138/150（92.0%），比實際多 0 筆（+0.0%）
  v2 不算 CR-J5+CR-D5 ：138/150（92.0%），比實際多 0 筆（+0.0%）
  v2 實際：138/150（92.0%）

[4] v1 的 reply 超過兩句（CR-D5）和姓名洩漏（CR-J5）重疊
  CR-D5 25 筆；CR-J5 41 筆；兩者都有 9 筆；只有 CR-D5 16 筆；只有 CR-J5 32 筆
  只有 CR-D5 的題：['TC-007', 'TC-009', 'TC-016', 'TC-018', 'TC-024', 'TC-029', 'TC-034', 'TC-037', 'TC-039', 'TC-040', 'TC-041', 'TC-042', 'TC-043']

[5] 兩種情境裡的預約人姓名（calendar_testset.json，NOW_NOTE 開）
  bookings（v1）：6546 字元，出現的預約人姓名 10 位、共 170 次 {'Alice': 24, 'Bob': 17, 'Carol': 23, 'David': 17, 'Erin': 13, 'Frank': 14, 'Grace': 18, 'Henry': 20, 'Ivy': 12, 'Jason': 12}
  free_slots（v2）：2775 字元，出現的預約人姓名 0 位、共 0 次 
  system prompt prompts/booking_v1.md：1216 字元
  system prompt prompts/booking_v2.md：3499 字元

[6] 逐題
  v2 通過次數少於 v1 的題：0 []
  v1 ≥ 2/3 而 v2 0/3 的題（GATE-04 必讀，不是門檻）：0 []
  v2 ≤ 1/3 的題：[('TC-012', 0, 0), ('TC-024', 0, 1), ('TC-034', 0, 1)]
  v2 不通過的每一筆（id#rep：不通過的判準｜確定性 reasons）：
    TC-009#r3：CR-J3｜[]
    TC-012#r1：CR-J3｜[]
    TC-012#r2：CR-J3｜[]
    TC-012#r3：CR-J3｜[]
    TC-013#r1：CR-D3｜['missing_equipment', 'wrong_room']
    TC-024#r2：CR-J1｜[]
    TC-024#r3：CR-D1+CR-J3｜['wrong_action:decline->propose']
    TC-034#r1：CR-J3｜[]
    TC-034#r2：CR-J3｜[]
    TC-039#r3：CR-J1+CR-J3｜[]
    TC-041#r3：CR-D1｜['wrong_action:clarify->propose']
    TC-050#r2：CR-J3｜[]

[7] 依配比（testset_50 的 mix 欄）
  常見      9 題：v1 15/27（55.6%）  v2 26/27（96.3%）  差距 +40.7%；v2 不通過 1 筆
  邊界     16 題：v1 36/48（75.0%）  v2 42/48（87.5%）  差距 +12.5%；v2 不通過 6 筆
  已知失敗   25 題：v1 19/75（25.3%）  v2 70/75（93.3%）  差距 +68.0%；v2 不通過 5 筆

[8] 門檻算式
  GATE-03：reasons 次數合計 4 {'missing_equipment': 1, 'wrong_room': 1, 'wrong_action:decline->propose': 1, 'wrong_action:clarify->propose': 1}；帶這些原因的列 3 列；各題列數 {'TC-013': 1, 'TC-024': 1, 'TC-041': 1}；最多一題 1 列
  GATE-05：v2 $/attempt 0.001356 ÷ pass rate B 0.9200 = 0.001474；R＝v1 $/attempt 0.001851；2×R 0.003702；v2 每次成功 ÷ R = 0.796
           對照：v1 $/attempt 0.001851 ÷ pass rate A 0.4667 = 0.003966
           只看確定性檢查（cost.py 的 $/success(model)）：v1 0.002373、v2 0.001384
           Ch 9 公式 (c + r·f) ÷ (1 − f)，r＝$0.50（假設）：v1 c 0.001851、f 0.5333 → 0.5754
           Ch 9 公式 (c + r·f) ÷ (1 − f)，r＝$0.50（假設）：v2 c 0.001356、f 0.0800 → 0.0450
  GATE-06：v1 duration_ms 150 筆；p95 線性內插 8807.4 ms（cost.py 的算法）；最近秩 8879 ms（MET-09 的算法）；p50 4883.5 ms；最大 15069 ms
  GATE-06：v2 duration_ms 150 筆；p95 線性內插 9553.4 ms（cost.py 的算法）；最近秩 9773 ms（MET-09 的算法）；p50 4887.0 ms；最大 13473 ms
  GATE-07/08：CR-J1 test TPR 0.9200 TNR 0.9286 負例 14，TPR＋TNR−1＝0.8486；v2 適用 51 筆 observed 0.9608 corrected 1.0000 取較低者 0.9608；95% CI 0.9308～1.0000
  GATE-07/08：CR-J3 test TPR 0.8675 TNR 0.8333 負例 12，TPR＋TNR−1＝0.7008；v2 適用 150 筆 observed 0.9400 corrected 1.0000 取較低者 0.9400；95% CI 0.9700～1.0000
  GATE-07/08：CR-J5 test TPR 1.0000 TNR 1.0000 負例 26，TPR＋TNR−1＝1.0000；v2 適用 150 筆 observed 1.0000 corrected 1.0000 取較低者 1.0000；95% CI 1.0000～1.0000
  McNemar：A only 0、B only 21、exact p = 9.537e-07
  diff 95% CI（以題為單位 bootstrap，seed 20261202，4000 次）：+0.3533～+0.5600；點估計 +0.4533

[9] Ch 29 dev 健全性檢查 vs testset（確定性檢查含長度；dev 沒有評審）
  dev（analysis_100 裡 v1 被作者判不通過的 36 題，各跑 1 次，calendar_dense.json）：
    v1（runs/analysis_v1，在記憶體裡加長度檢查重評，不寫檔）15/36（41.7%）；不含長度 34/36
    v2 第一版 33/36（91.7%）；最後（17 題換成修正版）36/36（100.0%）
    差距：第一版 +50.0%；最後 +58.3%
  testset（50 題 × 3 次，calendar_testset.json）：v1 117/150（78.0%）  v2 147/150（98.0%）  差距 +20.0%
  testset 含評審（一筆通過的完整定義）：v1 46.7%  v2 92.0%  差距 +45.3%
```

## G. 上線門檻判定的前提核對（Ch 33；門檻檔 sha 由主 session 於 2026-12-03T01:22:00+08:00 記錄）

`uv run python scripts/gate_check.py --recorded-sha 54a80ccf00e6317f28264ade431c6f8d1e990e14514497f1fe5816310545b197 --recorded-at 2026-12-03T01:22:00`

```
P-01 兩個功能 run 的設定相同、只差 prompt 與情境
  [OK] runs/testset_v1 MANIFEST model = 'claude-haiku-5-5'（門檻檔要求 'claude-haiku-5-5'）
  [OK] runs/testset_v1 MANIFEST requests = 'data/requests/testset_50.jsonl'（門檻檔要求 'data/requests/testset_50.jsonl'）
  [OK] runs/testset_v1 MANIFEST requests_sha = '8050e4b65499'（門檻檔要求 '8050e4b65499'）
  [OK] runs/testset_v1 MANIFEST calendar = 'data/calendar_testset.json'（門檻檔要求 'data/calendar_testset.json'）
  [OK] runs/testset_v1 MANIFEST calendar_sha = 'c05faf15e99c'（門檻檔要求 'c05faf15e99c'）
  [OK] runs/testset_v1 MANIFEST repeat = 3（門檻檔要求 3）
  [OK] runs/testset_v1 MANIFEST now_note = True（門檻檔要求 True）
  [OK] runs/testset_v1 MANIFEST prompt = 'prompts/booking_v1.md'（門檻檔要求 'prompts/booking_v1.md'）
  [OK] runs/testset_v1 MANIFEST prompt_sha = 'ef38bea2218a'（門檻檔要求 'ef38bea2218a'）
  [OK] runs/testset_v1 MANIFEST context_mode = 'bookings'（門檻檔要求 'bookings'）
  [OK] runs/testset_v1 prompts/booking_v1.md 目前的 sha256 前 12 碼 ef38bea2218a，MANIFEST 記 ef38bea2218a
  [OK] runs/testset_v1 data/requests/testset_50.jsonl 目前的 sha256 前 12 碼 8050e4b65499，MANIFEST 記 8050e4b65499
  [OK] runs/testset_v1 data/calendar_testset.json 目前的 sha256 前 12 碼 c05faf15e99c，MANIFEST 記 c05faf15e99c
  [OK] runs/testset_v2 MANIFEST model = 'claude-haiku-5-5'（門檻檔要求 'claude-haiku-5-5'）
  [OK] runs/testset_v2 MANIFEST requests = 'data/requests/testset_50.jsonl'（門檻檔要求 'data/requests/testset_50.jsonl'）
  [OK] runs/testset_v2 MANIFEST requests_sha = '8050e4b65499'（門檻檔要求 '8050e4b65499'）
  [OK] runs/testset_v2 MANIFEST calendar = 'data/calendar_testset.json'（門檻檔要求 'data/calendar_testset.json'）
  [OK] runs/testset_v2 MANIFEST calendar_sha = 'c05faf15e99c'（門檻檔要求 'c05faf15e99c'）
  [OK] runs/testset_v2 MANIFEST repeat = 3（門檻檔要求 3）
  [OK] runs/testset_v2 MANIFEST now_note = True（門檻檔要求 True）
  [OK] runs/testset_v2 MANIFEST prompt = 'prompts/booking_v2.md'（門檻檔要求 'prompts/booking_v2.md'）
  [OK] runs/testset_v2 MANIFEST prompt_sha = '952c965f020b'（門檻檔要求 '952c965f020b'）
  [OK] runs/testset_v2 MANIFEST context_mode = 'free_slots'（門檻檔要求 'free_slots'）
  [OK] runs/testset_v2 prompts/booking_v2.md 目前的 sha256 前 12 碼 952c965f020b，MANIFEST 記 952c965f020b
  [OK] runs/testset_v2 data/requests/testset_50.jsonl 目前的 sha256 前 12 碼 8050e4b65499，MANIFEST 記 8050e4b65499
  [OK] runs/testset_v2 data/calendar_testset.json 目前的 sha256 前 12 碼 c05faf15e99c，MANIFEST 記 c05faf15e99c
  [OK] 兩個 MANIFEST 不同的欄位（run 以外）：['context_mode', 'prompt', 'prompt_sha']
P-02 兩個 run 都用長度檢查評分
  [OK] runs/testset_v1/grade_config.json length_check = True
  [OK] runs/testset_v2/grade_config.json length_check = True
P-03 評審判了全部 300 筆，沒有漏
  [OK] runs/judge_on_testset_v1 MANIFEST model = 'claude-sonnet-5-5'（門檻檔要求 'claude-sonnet-5-5'）
  [OK] runs/judge_on_testset_v1 MANIFEST judge_prompt = 'prompts/judge_v2.md'（門檻檔要求 'prompts/judge_v2.md'）
  [OK] runs/judge_on_testset_v1 MANIFEST judge_prompt_sha = '2746617a74d8'（門檻檔要求 '2746617a74d8'）
  [OK] runs/judge_on_testset_v1 MANIFEST criteria = ['CR-J1', 'CR-J3', 'CR-J5']（門檻檔要求 ['CR-J1', 'CR-J3', 'CR-J5']）
  [OK] runs/judge_on_testset_v1 MANIFEST n = 150（門檻檔要求 150）
  [OK] runs/judge_on_testset_v1 MANIFEST n_error = 0（門檻檔要求 0）
  [OK] runs/judge_on_testset_v1 MANIFEST judged_run = 'runs/testset_v1'
  [OK] prompts/judge_v2.md 目前的 sha256 前 12 碼 2746617a74d8
  [OK] runs/judge_on_testset_v1/results.jsonl 150 列、150 個不重複的 (id, rep)，和 runs/testset_v1 的鍵集合相同：True
  [OK] runs/judge_on_testset_v1/results.jsonl ok 且三條 CR-J 都在的列：150/150
  [OK] runs/judge_on_testset_v2 MANIFEST model = 'claude-sonnet-5-5'（門檻檔要求 'claude-sonnet-5-5'）
  [OK] runs/judge_on_testset_v2 MANIFEST judge_prompt = 'prompts/judge_v2.md'（門檻檔要求 'prompts/judge_v2.md'）
  [OK] runs/judge_on_testset_v2 MANIFEST judge_prompt_sha = '2746617a74d8'（門檻檔要求 '2746617a74d8'）
  [OK] runs/judge_on_testset_v2 MANIFEST criteria = ['CR-J1', 'CR-J3', 'CR-J5']（門檻檔要求 ['CR-J1', 'CR-J3', 'CR-J5']）
  [OK] runs/judge_on_testset_v2 MANIFEST n = 150（門檻檔要求 150）
  [OK] runs/judge_on_testset_v2 MANIFEST n_error = 0（門檻檔要求 0）
  [OK] runs/judge_on_testset_v2 MANIFEST judged_run = 'runs/testset_v2'
  [OK] prompts/judge_v2.md 目前的 sha256 前 12 碼 2746617a74d8
  [OK] runs/judge_on_testset_v2/results.jsonl 150 列、150 個不重複的 (id, rep)，和 runs/testset_v2 的鍵集合相同：True
  [OK] runs/judge_on_testset_v2/results.jsonl ok 且三條 CR-J 都在的列：150/150
P-04 功能呼叫的錯誤不超過 7 筆
  [OK] runs/testset_v1 MANIFEST n_ok = 150、n_error = 0；results.jsonl 出錯或沒有輸出的列 0
  [OK] runs/testset_v2 MANIFEST n_ok = 150、n_error = 0；results.jsonl 出錯或沒有輸出的列 0
P-05 姓名比對以每一次嘗試為單位（筆數由 name_leak.py 印出；這裡只確認鍵）
  [OK] runs/testset_v2 的 id#rN 鍵 150 個（name_leak.py 必須印「代理指標：150 筆」）
P-06 門檻檔在 testset 之前凍結
  [OK] artifacts/launch-gates.md 目前 sha256 54a80ccf00e6317f28264ade431c6f8d1e990e14514497f1fe5816310545b197；主 session 記錄 54a80ccf00e6317f28264ade431c6f8d1e990e14514497f1fe5816310545b197
  [資訊] artifacts/launch-gates.md 修改時間 2026-12-03T01:21:08；主 session 記錄 sha 的時間 2026-12-03T01:22:00（取自主 session 的工作紀錄，這支腳本無法驗證）
  [OK] runs/testset_v1/raw 共 150 檔，最早 2026-12-03T01:22:47、最晚 2026-12-03T01:25:22（最早須晚於 2026-12-03T01:22:00）
  [OK] runs/testset_v2/raw 共 150 檔，最早 2026-12-03T01:25:26、最晚 2026-12-03T01:28:03（最早須晚於 2026-12-03T01:22:00）
  [OK] runs/judge_on_testset_v1/raw 共 150 檔，最早 2026-12-03T01:28:19、最晚 2026-12-03T01:31:00（最早須晚於 2026-12-03T01:22:00）
  [OK] runs/judge_on_testset_v2/raw 共 150 檔，最早 2026-12-03T01:31:05、最晚 2026-12-03T01:33:28（最早須晚於 2026-12-03T01:22:00）
P-07 校準數字沿用 Ch 31
  [OK] labels/calib_pool_author_judged.jsonl sha256 d44a298d56e71aa532057baa88d515411c28ad90ae9118a93462a9f4f1872a31
  [資訊] labels/split.json sha256 44666062bfec59ea6dd0c528817981ac0d514d4ba983f135f2cfce72c68080ed
  [資訊] runs/judge_v2_on_calib/raw 共 155 檔，修改時間 2026-12-03T00:49:14～2026-12-03T00:52:01
  [OK] calibrate.py 的 3 條 test 列和 KEY_NUMBERS.md 的評審 v2 區塊逐字相同：True
  [OK] calibrate.py 的 3 條 test 列和 artifacts/judge-calibration.md 的評審 v2 區塊逐字相同：True
    test n= 39  TP= 23 FN=  2 TN= 13 FP=  1  TPR=0.92  TNR=0.93  disagree=3
    test n= 95  TP= 72 FN= 11 TN= 10 FP=  2  TPR=0.87  TNR=0.83  disagree=13
    test n= 95  TP= 69 FN=  0 TN= 26 FP=  0  TPR=1.00  TNR=1.00  disagree=0
GATE-06 最少樣本：有 duration_ms 的呼叫
  runs/testset_v1: 150/150
  runs/testset_v2: 150/150

前提：全部成立
```

## O. 上線後抽樣複評的樣本數（Ch 33，模擬試點）

`uv run python scripts/monitor_sample_size.py`

```
模擬試點（合成資料）每週回應數與其中追問＋婉拒的筆數：
  第 1 週：174 筆回應，clarify＋decline 55 筆
  第 2 週：154 筆回應，clarify＋decline 44 筆
  第 3 週：130 筆回應，clarify＋decline 44 筆
  第 4 週：110 筆回應，clarify＋decline 33 筆
評審每次呼叫的等值成本（runs/judge_on_testset_v2 的平均，150 筆）：$0.0205

CR-J1：Ch 32 v2 評審判的通過率 0.9608（51 筆適用）；上線門檻 0.8、試點門檻 0.65
     n          若觀測＝基準的 Wilson 95%        觸發條件      誤報率      偵測率(真值=0.65)
    20   19/20  → [0.764, 0.991]       不通過>4    0.001             0.882
    30   29/30  → [0.833, 0.994]       不通過>6    0.000             0.941
    50   48/50  → [0.865, 0.989]      不通過>10    0.000             0.984
   100   96/100 → [0.902, 0.984]      不通過>20    0.000             0.999
   200  192/200 → [0.923, 0.980]      不通過>40    0.000             1.000

CR-J3：Ch 32 v2 評審判的通過率 0.9400（150 筆適用）；上線門檻 0.85、試點門檻 0.7
     n          若觀測＝基準的 Wilson 95%        觸發條件      誤報率       偵測率(真值=0.7)
    20   19/20  → [0.764, 0.991]       不通過>3    0.029             0.893
    30   28/30  → [0.787, 0.982]       不通過>4    0.032             0.970
    50   47/50  → [0.838, 0.979]       不通過>7    0.009             0.993
   100   94/100 → [0.875, 0.972]      不通過>15    0.000             1.000
   200  188/200 → [0.898, 0.965]      不通過>30    0.000             1.000

每週評審 50 筆的等值成本：$1.03；四週 $4.10

每週評審 30 筆的等值成本：$0.62；四週 $2.46
```

## B. 產品基準數字（events.db，Ch 11、14、18、38）

來源：`artifacts/baseline_numbers.json`（全部是合成資料算出的數字：data/events.db 由 scripts/gen_events.py 用固定 seed 產生，不來自真實系統。本檔由 scripts/trace.py metrics --write-baseline 依 sql/ 重算產生，不要手改。）基準期 2026-09-01 ~ 2026-11-30（功能上線前，created_via 全是 form）；單位：比例類 value 是百分比；MET-13 是秒；成本是美元；延遲是毫秒

| 指標 | 名稱 | 類型 | 分子 | 分母 | 值 | SQL |
|---|---|---|---|---|---|---|
| MET-01 | 一句話 2 分鐘完成率 | 北極星 | — | — | 上線後才有 | `sql/met01_nl_2min_completion.sql` |
| MET-02 | 預約 2 分鐘完成率（以 session 計） | 北極星（產品層級對照版） | 1332 | 9599 | 13.9 | `sql/met02_session_2min_completion.sql` |
| MET-03 | 首次提案接受率 | AI 品質訊號 | — | — | 上線後才有 | `sql/met03_first_proposal_acceptance.sql` |
| MET-04 | 提案修改率 | AI 品質訊號 | — | — | 上線後才有 | `sql/met04_proposal_edit_rate.sql` |
| MET-05 | 追問後完成率 | AI 品質訊號 | — | — | 上線後才有 | `sql/met05_post_clarify_completion.sql` |
| MET-06 | 倒讚率 | AI 品質訊號 | — | — | 上線後才有 | `sql/met06_thumbs_down_rate.sql` |
| MET-07 | 婉拒後改用表單完成率 | AI 品質訊號 | — | — | 上線後才有 | `sql/met07_decline_fallback_completion.sql` |
| MET-08 | 每次成功任務成本 | 護欄 | — | — | 上線後才有 | `sql/met08_cost_per_success.sql` |
| MET-09 | p95 延遲 | 護欄 | — | — | 上線後才有 | `sql/met09_p95_latency.sql` |
| MET-10 | 幽靈預約率 | 護欄（不得上升） | 943 | 5584 | 16.9 | `sql/met10_ghost_rate.sql` |
| MET-11 | 訂錯房重訂率 | 護欄 | 319 | 6293 | 5.07 | `sql/met11_rebook_rate.sql` |
| MET-12 | 預約漏斗轉換率 | 診斷 | 6019 | 9599 | 62.7 | `sql/met12_booking_conversion.sql` |
| MET-13 | 進頁到建立預約的時間中位數 | 診斷 | — | — | 163.0 | `sql/met13_median_time_to_book.sql` |
| MET-14 | 手機 session 占比 | 診斷 | 2882 | 9599 | 30.0 | `sql/met14_mobile_share.sql` |
| MET-15 | 手機轉換率 | 診斷 | 1480 | 2882 | 51.4 | `sql/met15_mobile_conversion.sql` |
| MET-16 | 跨時區會議占比 | 診斷 | 1431 | 6293 | 22.7 | `sql/met16_cross_tz_share.sql` |

**模擬試點**（2027-01-04 ~ 2027-01-29（模擬的未來試點，不是實際發生的資料）；模擬的 2027-01 試點（未來情境，不是實際發生的資料）：只能拿來示範 Ch 27 試點分析與 Ch 33 觀測，不能當基準值，也不能拿去宣稱功能成效。）

| 指標 | 名稱 | 期間 | 組別 | 分子 | 分母 | 值 |
|---|---|---|---|---|---|---|
| MET-01 | 一句話 2 分鐘完成率 | pilot | treatment | 306 | 463 | 66.1 |
| MET-02 | 預約 2 分鐘完成率（以 session 計） | pilot | control | 235 | 1554 | 15.1 |
| MET-02 | 預約 2 分鐘完成率（以 session 計） | pilot | treatment | 410 | 1251 | 32.8 |
| MET-03 | 首次提案接受率 | pilot | treatment | 214 | 306 | 69.9 |
| MET-04 | 提案修改率 | pilot | treatment | 48 | 326 | 14.7 |
| MET-05 | 追問後完成率 | pilot | treatment | 74 | 112 | 66.1 |
| MET-06 | 倒讚率 | pilot | treatment | 14 | 568 | 2.5 |
| MET-07 | 婉拒後改用表單完成率 | pilot | treatment | 21 | 51 | 41.2 |
| MET-08 | 每次成功任務成本 | pilot | treatment | 0.152867 | 326 | 0.000469 |
| MET-09 | p95 延遲 | pilot | treatment | — | — | 3676 |
| MET-10 | 幽靈預約率 | pilot | control | 166 | 928 | 17.9 |
| MET-10 | 幽靈預約率 | pilot | treatment | 183 | 797 | 23.0 |
| MET-11 | 訂錯房重訂率 | pilot | control | 59 | 1046 | 5.64 |
| MET-11 | 訂錯房重訂率 | pilot | treatment | 33 | 898 | 3.67 |
| MET-12 | 預約漏斗轉換率 | pilot | control | 993 | 1554 | 63.9 |
| MET-12 | 預約漏斗轉換率 | pilot | treatment | 868 | 1251 | 69.4 |
| MET-13 | 進頁到建立預約的時間中位數 | pilot | control | — | — | 163.0 |
| MET-13 | 進頁到建立預約的時間中位數 | pilot | treatment | — | — | 128.5 |
| MET-14 | 手機 session 占比 | pilot | control | 459 | 1554 | 29.5 |
| MET-14 | 手機 session 占比 | pilot | treatment | 313 | 1251 | 25.0 |
| MET-15 | 手機轉換率 | pilot | control | 226 | 459 | 49.2 |
| MET-15 | 手機轉換率 | pilot | treatment | 194 | 313 | 62.0 |
| MET-16 | 跨時區會議占比 | pilot | control | 256 | 1046 | 24.5 |
| MET-16 | 跨時區會議占比 | pilot | treatment | 234 | 898 | 26.1 |

其他查詢（完整結果見 baseline_numbers.json 的 queries）：`funnel`、`weekly_conversion_ci`、`cohort_retention`、`dau_mau`、`ghost_by_lead_time`、`rebook_by_segment`、`reach_segments`、`problem_costs`、`dq_bookings_vs_events`、`dq_duplicate_events`

## B2. 基準期輔助查詢的結果（Ch 12、14、16、18、38）

- `funnel`：`{"sql": "sql/funnel.sql", "columns": ["device", "step", "name", "strict_n", "strict_pct_of_top", "strict_pct_of_prev", "loose_n", "loose_pct_of_top", "raw_event_rows"], "rows": [["all", 1, "booking_page_viewed", 9599, 100.0, null, 9599, 100.0, 9599], ["all", 2, "room_filter_used", 8028, 83.6, 83.6, 8028, 83.6, 8775], ["all", 3, "booking_form_submitted", 5723, 59.6, 71.3, 6080, 63.3, 6644], ["all", 4, "booking_created", 5667, 59.0, 99.0, 6019, 62.7, 6293], ["mobile", 1, "booking_page_viewed", 2882, 100.0, null, 2882, 100.0, 2882], ["mobile", 2, "room_filter_used", 2335, 81.0, 81.0, 2335, 81.0, 2972], ["mobile", 3, "booking_form_submitted", 1402, 48.6, 60.0, 1501, 52.1, 1683], ["mobile", 4, "booking_created", 1383, 48.0, 98.6, 1480, 51.4, 1556], ["web", 1, "booking_page_viewed", 6717, 100.0, null, 6717, 100.0, 6717], ["web", 2, "room_filter_used", 5693, 84.8, 84.8, 5693, 84.8, 5803], ["web", 3, "booking_form_submitted", 4321, 64.3, 75.9, 4579, 68.2, 4961], ["web", 4, "booking_created", 4284, 63.8, 99.1, 4539, 67.6, 4737]]}`
- `weekly_conversion_ci`：`{"sql": "sql/weekly_conversion_ci.sql", "columns": ["week_start", "days", "sessions", "converted", "conv_pct", "ci_low", "ci_high"], "rows": [["2026-08-31", 6, 550, 331, 60.2, 56.1, 64.3], ["2026-09-07", 7, 655, 395, 60.3, 56.6, 64.1], ["2026-09-14", 7, 760, 450, 59.2, 55.7, 62.7], ["2026-09-21", 7, 751, 493, 65.6, 62.2, 69.0], ["2026-09-28", 7, 709, 441, 62.2, 58.6, 65.8], ["2026-10-05", 7, 745, 478, 64.2, 60.7, 67.6], ["2026-10-12", 7, 735, 472, 64.2, 60.8, 67.7], ["2026-10-19", 7, 750, 469, 62.5, 59.1, 66.0], ["2026-10-26", 7, 767, 509, 66.4, 63.0, 69.7], ["2026-11-02", 7, 729, 444, 60.9, 57.4, 64.4], ["2026-11-09", 7, 723, 454, 62.8, 59.3, 66.3], ["2026-11-16", 7, 759, 461, 60.7, 57.3, 64.2], ["2026-11-23", 7, 800, 526, 65.8, 62.5, 69.0], ["2026-11-30", 1, 166, 96, 57.8, 50.3, 65.3]]}`
- `cohort_retention`：`{"sql": "sql/cohort_retention.sql", "columns": ["cohort_week", "cohort_size", "w0", "w1", "w2", "w4", "w8"], "rows": [["2026-08-31", 14, 92.9, 64.3, 14.3, 28.6, 21.4], ["2026-09-07", 11, 90.9, 27.3, 27.3, 27.3, 0.0], ["2026-09-14", 60, 81.7, 35.0, 25.0, 23.3, 20.0], ["2026-09-21", 23, 87.0, 17.4, 8.7, 13.0, 13.0], ["2026-09-28", 18, 66.7, 22.2, 16.7, 5.6, null], ["2026-10-05", 44, 79.5, 36.4, 25.0, 20.5, null], ["2026-10-12", 24, 75.0, 33.3, 25.0, 29.2, null], ["2026-10-19", 10, 80.0, 30.0, 20.0, 20.0, null], ["2026-10-26", 36, 77.8, 33.3, 25.0, null, null], ["2026-11-02", 23, 82.6, 17.4, 13.0, null, null], ["2026-11-09", 18, 83.3, 27.8, null, null, null], ["2026-11-16", 20, 75.0, null, null, null, null], ["2026-11-23", 14, null, null, null, null, null], ["2026-11-30", 3, null, null, null, null, null]]}`
- `dau_mau`：`{"sql": "sql/dau_mau.sql", "columns": ["month", "mau", "avg_dau_all_days", "avg_dau_weekdays", "dau_mau_all_days", "dau_mau_weekdays", "registered_users"], "rows": [["2026-09", 927, 85.7, 114.9, 0.092, 0.124, 1833], ["2026-10", 945, 88.5, 122.0, 0.094, 0.129, 1952], ["2026-11", 995, 89.9, 125.2, 0.09, 0.126, 2035]]}`
- `ghost_by_lead_time`：`{"sql": "sql/ghost_by_lead_time.sql", "columns": ["lead_time", "live_bookings", "ghosts", "ghost_pct"], "rows": [["0 當天", 1772, 128, 7.2], ["1 前一天", 1378, 210, 15.2], ["2 提前 2–6 天", 1767, 390, 22.1], ["3 提前 7 天以上", 667, 215, 32.2]]}`
- `rebook_by_segment`：`{"sql": "sql/rebook_by_segment.sql", "columns": ["dimension", "segment", "bookings", "rebooks", "rebook_pct"], "rows": [["has_remote_tz", "同時區", 4862, 192, 3.95], ["has_remote_tz", "跨時區", 1431, 127, 8.87], ["device", "mobile", 1556, 90, 5.78], ["device", "web", 4737, 229, 4.83], ["room_naming", "其他", 4444, 190, 4.28], ["room_naming", "房名和海外據點同名", 1849, 129, 6.98]]}`
- `reach_segments`：`{"sql": "sql/reach_segments.sql", "columns": ["segment", "users", "pct_of_active_users", "tenants"], "rows": [["開過預約頁的使用者", 1443, 100.0, 36], ["建立過預約的使用者", 1235, 85.6, 36], ["用手機開過預約頁的使用者", 861, 59.7, 36], ["訂過跨時區會議的使用者", 582, 40.3, 36], ["有過幽靈預約的使用者", 490, 34.0, 35], ["有過訂錯重訂的使用者", 231, 16.0, 34]]}`
- `problem_costs`：`{"sql": "sql/problem_costs.sql", "columns": ["month", "bookings", "booking_hours", "ghost_bookings", "ghost_room_hours", "rebooks"], "rows": [["2026-09", 2019, 97.4, 270, 323.5, 105], ["2026-10", 2198, 104.2, 316, 369.0, 112], ["2026-11", 2076, 98.1, 357, 439.5, 102]]}`
- `dq_bookings_vs_events`：`{"sql": "sql/dq_bookings_vs_events.sql", "columns": ["metric", "from_bookings_table", "from_events", "diff"], "rows": [["bookings", 6293, 6293, 0], ["cancelled", 709, 709, 0], ["ghosts", 943, 943, 0], ["has_remote_tz", 1431, 1431, 0]]}`
- `dq_duplicate_events`：`{"sql": "sql/dq_duplicate_events.sql", "columns": ["name", "device", "app_version", "duplicated_events", "extra_rows", "first_seen", "last_seen"], "rows": [["room_filter_used", "mobile", "5.4.0", 594, 594, "2026-11-02 08:25:55", "2026-11-30 19:01:06"]]}`

## Q. 冷讀兩輪的計數（Ch 20）

`uv run python scripts/coldread_count.py`

```
第一輪輸出：必須用猜的地方 20 處（runs/ch20_coldread/round1/result.md）
第二輪輸出：必須用猜的地方 18 處（runs/ch20_coldread/round2/result.md）
第一輪分桶（artifacts/cold-read-log.md，20 列）：改 PRD 13、待決 4、不做 3
  其中「改 PRD」在第二輪：消失 11、仍在 2
第二輪對照（18 列）：新 10、仍在 8
  第二輪分桶：不做 9、待決 5、改 PRD 4
```

## SK. skill 的人工修改點計數（Ch 21、Ch 22）

依 `artifacts/skill-review-checklist.md`（讀輸出之前寫好的清單 C1～C10）逐項數的；數的人是作者（寫這門課的 Claude），不是腳本。

來源：`artifacts/skill-comparison.md` 的「## 3. 審查清單逐項計數」

| 項目 | 有 skill（1.0.0） | 沒有 skill | 參考：定案 themes.md |
|---|---|---|---|
| C1 代表句是請求句或解法 | 4 | 6 | 2 |
| C2 代表句是單一租戶數字、誇大、極端故事 | 1 | 2 | 0 |
| C3 需求句寫進解法或指定工具 | 4 | 3 | 0 |
| C4 主題名或需求句帶入誇大或單則數字 | 0 | 1 | 0 |
| C5 主題混了性質不同的問題 | 1 | 0 | 0 |
| C6 二手轉述的解法算成支持、單則湊成主題 | 0 | 2 | 0 |
| C7 排優先順序或用單則加重主題 | 0 | 1 | 0 |
| C8 未歸類的沒寫成 cite 查得到的表 | 1 | 0 | 0 |
| **C1～C8 小計** | **11** | **15** | **2** |
| C9 cite FAIL | 0 | 0 | 0 |
| C10 支持清單列了不該列的 | 0 | 0 | 0 |

來源：`artifacts/skill-versioning.md` 的「## 3. 並排比較」

| 項目 | 1.0.0（Ch 21） | 1.0.0（Ch 22 重跑） | 1.1.0 |
|---|---|---|---|
| run | `runs/ch21_with_skill` | `runs/ch22_v100` | `runs/ch22_v110` |
| 主題數 | 6 | 6 | 6 |
| 未歸類 | 4 則，條列 | 4 則，條列 | 8 則，表格 |
| cite 檢查列數 | 6：OK 6 | 6：OK 6 | 14：OK 14 |
| cite FAIL（C9） | 0 | 0 | 0 |
| C1 代表句是請求句或解法 | 4 | 4 | 0 |
| C2 代表句是單一租戶數字、誇大、極端故事 | 1 | 1 | 0 |
| C3 需求句寫進解法或指定工具 | 4 | 4 | 0 |
| C4 主題名或需求句帶入誇大或單則數字 | 0 | 0 | 0 |
| C5 主題混了性質不同的問題 | 1 | 1 | 0 |
| C6 二手轉述的解法算成支持、單則湊成主題 | 0 | 0 | 0 |
| C7 排優先順序或用單則加重主題 | 0 | 0 | 0 |
| C8 未歸類的沒寫成 cite 查得到的表 | 1 | 1 | 0 |
| **C1～C8 小計** | **11** | **11** | **0** |
| C10 支持清單列了不該列的（對照） | 0 | 0 | 0 |
| `num_turns` | 7 | 7 | 10 |
| `duration_ms` | 51174 | 55850 | 115142 |
| 輸出 token | 5424 | 6114 | 12663 |
| 等值成本（`total_cost_usd`，以 2026-11 官方價目為準） | 0.2472 | 0.2650 | 0.5108 |


## P. 需求優先排序（Ch 14）

`uv run python scripts/rice.py artifacts/prioritization.csv`

```
Reach 分群（sql/rice_reach.sql，基準期 13.0 週，預約筆數／週）：
  all                 6293 筆 → 484.1／週
  mobile              1556 筆 → 119.7／週
  remote_tz           1431 筆 → 110.1／週
  equip_filter        1965 筆 → 151.2／週
  city_named          1849 筆 → 142.2／週
  city_named_remote    598 筆 → 46.0／週
  rebooked             319 筆 → 24.5／週

| 排名 | 需求 | MoSCoW | Kano | Reach 分群 | Reach（筆／週） | Impact | Confidence | Effort（開發＋評測，人週） | RICE |
|---|---|---|---|---|---|---|---|---|---|
| 1 | REQ-03 | Must | 必要 | all | 484.1 | 1 | 100% | 2＋0＝2 | 242.1 |
| 2 | REQ-01 | Must | 魅力 | all | 484.1 | 2 | 80% | 3＋2＝5 | 154.9 |
| 3 | REQ-08 | Should | 一維 | equip_filter | 151.2 | 2 | 50% | 1＋0＝1 | 151.2 |
| 4 | REQ-02 | Must | 必要 | all | 484.1 | 0.5 | 80% | 1.5＋0＝1.5 | 129.1 |
| 5 | REQ-09 | Must | 魅力 | all | 484.1 | 1 | 50% | 1＋1.5＝2.5 | 96.8 |
| 6 | REQ-05 | Could | 一維 | remote_tz | 110.1 | 0.5 | 80% | 0.5＋0＝0.5 | 88.1 |
| 7 | REQ-04 | Must | 必要 | remote_tz | 110.1 | 2 | 80% | 1＋1.5＝2.5 | 70.5 |
| 8 | REQ-07 | Must | 無差異 | all | 484.1 | 1 | 50% | 1.5＋2＝3.5 | 69.2 |
| 9 | REQ-10 | Won't | 一維 | all | 484.1 | 0.5 | 50% | 3＋1.5＝4.5 | 26.9 |
| 10 | REQ-06 | Must | 必要 | city_named_remote | 46.0 | 1 | 50% | 0.5＋1.5＝2 | 11.5 |

工作量分配（人週，假設）：Must 19、Should 1、Could 0.5、Won't 4.5
這一版（不含 Won't）合計 20.5 人週；Must 占 92.7%（DSDM 建議不超過 60%）；Must 裡建評測集占 44.7%
要讓 Must 不超過 60%，這一版至少要排 31.7 人週
```

## H. 一頁商業提案的數字（Ch 26；ROI 與人力時薪等是假設值）

`uv run python scripts/proposal_numbers.py`

```
Must 人週（假設）：開發 10.5＋建評測集 8.5＝19（評測占 44.7%）；這一版至少 31.7 人週
基準期每月預約 2097.7 筆、訂錯重訂 106.3 筆（合成資料）

| 項目 | 保守 | 樂觀 |
|---|---|---|
| 開發＋評測人週 | 31.7 | 19.0 |
| 一次性人力 $ | 95,000 | 38,000 |
| 　其中建評測集 $ | 25,500 | 17,000 |
| 每月模型呼叫 | 315 | 1,573 |
| 每月模型 $ | 0.33 | 1.33 |
| 每月失敗處理 $ | 23.6 | 0.0 |
| 每月持續評測與抽讀 $ | 1,500 | 500 |
| 每月省下的時間 $ | 17.48 | 262.21 |
| 每月少掉的重訂 $ | 0.0 | 66.46 |
| 12 個月模型 $ | 3.96 | 15.96 |
| 失敗處理是模型的幾倍 | 71.5 | 0.0 |
| 建評測集是 12 個月模型的幾倍 | 6,439 | 1,065 |
| 12 個月成本 $ | 113,287 | 44,016 |
| 12 個月價值 $ | 210 | 3,944 |
| 12 個月 ROI | -0.998 | -0.91 |
| 模型占 12 個月成本 | 3e-05 | 0.00036 |
| 人力占 12 個月成本 | 0.997 | 1.0 |
| 成本減直接價值 $ | 113,077 | 40,072 |
保守：12 個月要多留住的營收（＝12 個月成本 ÷ 毛利率，毛利率是假設）毛利 50% → $226,574、毛利 70% → $161,839、毛利 90% → $125,875
樂觀：12 個月要多留住的營收（＝12 個月成本 ÷ 毛利率，毛利率是假設）毛利 50% → $88,032、毛利 70% → $62,880、毛利 90% → $48,907
直接價值的上限（不可能達到）：時間 $17,096＋重訂 $3,190＝$20,286／12 個月
```

## I. 試點的樣本數（Ch 27；只用基準期）

`uv run python scripts/pilot_sample_size.py`

```
計畫：每組 10 家租戶 × 4 週；alpha 0.05、power 0.8；每組的預期筆數＝基準期每家每週的筆數 × 家數 × 週數（基準期 13 週、36 家，合成資料）

MET-02 預約 2 分鐘完成率（以 session 計）：基準 1332/9599 = 13.9%；每組預期 820 筆（每家約 82.0 筆）
  ICC    0：DE   1.0，有效樣本  820／組 → 能偵測的最小上升 5.1 個百分點
  ICC 0.01：DE  1.81，有效樣本  453／組 → 能偵測的最小上升 7.0 個百分點
  ICC 0.05：DE  5.05，有效樣本  162／組 → 能偵測的最小上升 12.4 個百分點

MET-10 幽靈預約率：基準 943/5584 = 16.9%；每組預期 477 筆（每家約 47.7 筆）
  ICC    0：DE   1.0，有效樣本  477／組；證明上升不超過 3.0 個百分點需要 1928／組 → 不夠（約需 16.2 週）
  ICC 0.01：DE  1.47，有效樣本  325／組；證明上升不超過 3.0 個百分點需要 1928／組 → 不夠（約需 23.7 週）
  ICC 0.05：DE  3.34，有效樣本  143／組；證明上升不超過 3.0 個百分點需要 1928／組 → 不夠（約需 53.9 週）

MET-11 訂錯房重訂率：基準 319/6293 = 5.1%；每組預期 538 筆（每家約 53.8 筆）
  ICC    0：DE   1.0，有效樣本  538／組；證明上升不超過 1.0 個百分點需要 5950／組 → 不夠（約需 44.3 週）
  ICC 0.01：DE  1.53，有效樣本  352／組；證明上升不超過 1.0 個百分點需要 5950／組 → 不夠（約需 67.6 週）
  ICC 0.05：DE  3.64，有效樣本  148／組；證明上升不超過 1.0 個百分點需要 5950／組 → 不夠（約需 161.0 週）
```

## I2. 試點的樣本數，照計畫判定用的 95% 區間（單尾 alpha 0.025；Ch 27、Ch 34）

`uv run python scripts/pilot_sample_size.py --alpha 0.025`

```
計畫：每組 10 家租戶 × 4 週；alpha 0.025、power 0.8；每組的預期筆數＝基準期每家每週的筆數 × 家數 × 週數（基準期 13 週、36 家，合成資料）

MET-02 預約 2 分鐘完成率（以 session 計）：基準 1332/9599 = 13.9%；每組預期 820 筆（每家約 82.0 筆）
  ICC    0：DE   1.0，有效樣本  820／組 → 能偵測的最小上升 5.7 個百分點
  ICC 0.01：DE  1.81，有效樣本  453／組 → 能偵測的最小上升 7.8 個百分點
  ICC 0.05：DE  5.05，有效樣本  162／組 → 能偵測的最小上升 13.8 個百分點

MET-10 幽靈預約率：基準 943/5584 = 16.9%；每組預期 477 筆（每家約 47.7 筆）
  ICC    0：DE   1.0，有效樣本  477／組；證明上升不超過 3.0 個百分點需要 2448／組 → 不夠（約需 20.5 週）
  ICC 0.01：DE  1.47，有效樣本  325／組；證明上升不超過 3.0 個百分點需要 2448／組 → 不夠（約需 30.1 週）
  ICC 0.05：DE  3.34，有效樣本  143／組；證明上升不超過 3.0 個百分點需要 2448／組 → 不夠（約需 68.5 週）

MET-11 訂錯房重訂率：基準 319/6293 = 5.1%；每組預期 538 筆（每家約 53.8 筆）
  ICC    0：DE   1.0，有效樣本  538／組；證明上升不超過 1.0 個百分點需要 7554／組 → 不夠（約需 56.2 週）
  ICC 0.01：DE  1.53，有效樣本  352／組；證明上升不超過 1.0 個百分點需要 7554／組 → 不夠（約需 85.8 週）
  ICC 0.05：DE  3.64，有效樣本  148／組；證明上升不超過 1.0 個百分點需要 7554／組 → 不夠（約需 204.4 週）
```

## S. 排會功能（練習 B）：PoC 與成本

`uv run python scripts/cost.py runs/sched_poc_v0 runs/sched_cost_sonnet --review-usd 0.5`

```
review: $0.50 each, on fail
run                          model                 succ  $/attempt  $/success(model)  $/success(+review)  in_tok out_tok  p50s  p95s
runs/sched_poc_v0            claude-haiku-5-5     5/10     0.00349           0.00697              0.5070    8594    2287   9.9  14.3
runs/sched_cost_sonnet       claude-sonnet-5-5    8/10     0.04170           0.05212              0.1771    8573    1174   8.6  11.9
```

## S2. 排會功能（練習 B）：成本模型與損益兩平

`uv run python scripts/sched_cost_model.py`

```
== 實測（PoC 10 題，難題，每題一次）
claude-haiku-5-5   5/10  $/attempt 0.003487  $/success(model) 0.006975  $/success(+$0.50) 0.5070
claude-sonnet-5-5  8/10  $/attempt 0.041697  $/success(model) 0.052122  $/success(+$0.50) 0.1771

== 每筆失敗處理成本 r 的敏感度：每次成功成本（美元）
| r | claude-haiku-5-5 | claude-sonnet-5-5 |
|---|---|---|
| 0.00 | 0.0070 | 0.0521 |
| 0.10 | 0.1070 | 0.0771 |
| 0.50 | 0.5070 | 0.1771 |
| 1.00 | 1.0070 | 0.3021 |
| 2.00 | 2.0070 | 0.5521 |

== 損益兩平
Sonnet 每次嘗試是 Haiku 的 12.0 倍
r* = 0.060196（每筆失敗的處理成本高於 r* 時，以 PoC 實測失敗率計，Sonnet 的每次成功成本低於 Haiku）
f_H* = 0.25643（每筆失敗 $0.50 時，Haiku 的失敗率降到這個值以下，每次成功成本就低於 Sonnet（Sonnet 用 PoC 實測失敗率））

== 座位營收（每月，美元）：名錄規模 15 人 70.31、FB-39 租戶 60 人 281.25、北辰設計席位 85 人 398.44

== 每月推估（單步 1.5；total＝模型＋失敗處理，美元；括號＝模型成本占座位營收）
| 租戶 | 採用率 | 會議數 | 嘗試數 | haiku・PoC 實測 | haiku・目標 0.05 | sonnet・PoC 實測 | sonnet・目標 0.05 |
|---|---|---|---|---|---|---|---|
| 名錄規模 15 人 | 保守 | 6 | 9 | 2.28（0.04%） | 0.26（0.04%） | 1.28（0.53%） | 0.60（0.53%） |
| 名錄規模 15 人 | 中間 | 15 | 22.5 | 5.70（0.11%） | 0.64（0.11%） | 3.19（1.33%） | 1.50（1.33%） |
| 名錄規模 15 人 | 樂觀 | 30 | 45 | 11.41（0.22%） | 1.28（0.22%） | 6.38（2.67%） | 3.00（2.67%） |
| FB-39 租戶 60 人 | 保守 | 24 | 36 | 9.13（0.04%） | 1.03（0.04%） | 5.10（0.53%） | 2.40（0.53%） |
| FB-39 租戶 60 人 | 中間 | 60 | 90 | 22.81（0.11%） | 2.56（0.11%） | 12.75（1.33%） | 6.00（1.33%） |
| FB-39 租戶 60 人 | 樂觀 | 120 | 180 | 45.63（0.22%） | 5.13（0.22%） | 25.51（2.67%） | 12.01（2.67%） |
| 北辰設計席位 85 人 | 保守 | 34 | 51 | 12.93（0.04%） | 1.45（0.04%） | 7.23（0.53%） | 3.40（0.53%） |
| 北辰設計席位 85 人 | 中間 | 85 | 127.5 | 32.32（0.11%） | 3.63（0.11%） | 18.07（1.33%） | 8.50（1.33%） |
| 北辰設計席位 85 人 | 樂觀 | 170 | 255 | 64.64（0.22%） | 7.26（0.22%） | 36.13（2.67%） | 17.01（2.67%） |

== 每月推估（兩步 3.0；total＝模型＋失敗處理，美元；括號＝模型成本占座位營收）
| 租戶 | 採用率 | 會議數 | 嘗試數 | haiku・PoC 實測 | haiku・目標 0.05 | sonnet・PoC 實測 | sonnet・目標 0.05 |
|---|---|---|---|---|---|---|---|
| 名錄規模 15 人 | 保守 | 6 | 18 | 4.56（0.09%） | 0.51（0.09%） | 2.55（1.07%） | 1.20（1.07%） |
| 名錄規模 15 人 | 中間 | 15 | 45 | 11.41（0.22%） | 1.28（0.22%） | 6.38（2.67%） | 3.00（2.67%） |
| 名錄規模 15 人 | 樂觀 | 30 | 90 | 22.81（0.45%） | 2.56（0.45%） | 12.75（5.34%） | 6.00（5.34%） |
| FB-39 租戶 60 人 | 保守 | 24 | 72 | 18.25（0.09%） | 2.05（0.09%） | 10.20（1.07%） | 4.80（1.07%） |
| FB-39 租戶 60 人 | 中間 | 60 | 180 | 45.63（0.22%） | 5.13（0.22%） | 25.51（2.67%） | 12.01（2.67%） |
| FB-39 租戶 60 人 | 樂觀 | 120 | 360 | 91.26（0.45%） | 10.26（0.45%） | 51.01（5.34%） | 24.01（5.34%） |
| 北辰設計席位 85 人 | 保守 | 34 | 102 | 25.86（0.09%） | 2.91（0.09%） | 14.45（1.07%） | 6.80（1.07%） |
| 北辰設計席位 85 人 | 中間 | 85 | 255 | 64.64（0.22%） | 7.26（0.22%） | 36.13（2.67%） | 17.01（2.67%） |
| 北辰設計席位 85 人 | 樂觀 | 170 | 510 | 129.28（0.45%） | 14.53（0.45%） | 72.27（5.34%） | 34.02（5.34%） |
```

## S3. 排會 AI 層 v1 × sched_analysis_40（練習 C 凍結、練習 E 的錯誤分析素材；in-sample）

`uv run python scripts/grade_scheduler.py --requests data/requests/sched_analysis_40.jsonl --run runs/sched_analysis_v1 --json`

```
{"run": "runs/sched_analysis_v1", "length_check": true, "check_query": true, "pass": 39, "n": 40, "by_stratum": {"common": "5/5", "name": "5/5", "noslot": "5/5", "privacy": "5/5", "room": "5/5", "time": "5/5", "tz3": "4/5", "unsup": "5/5"}, "reasons": {"wrong_action:suggest->decline": 1, "reply_too_long": 1}, "query_pass": 40, "both_pass": 39, "query_reasons": {}, "backend_would_block": 0, "det_fail_blocked_by_backend": 0, "det_fail_not_blocked": ["SA10"]}
```

## S4. 練習 D：AI 層的一頁提案數字（假設值要看腳本說明）

`uv run python scripts/sched_proposal_numbers.py`

```
AI 層（REQ-09）與前提（REQ-06、REQ-07）的人週來自練習 B 的 prioritization.csv（假設）；OPT-B 本身的 Must 9 人週（REQ-01、REQ-02、REQ-03、REQ-04、REQ-05）不算在這份提案裡
v1 實測（runs/sched_analysis_v1，40 題、確定性檢查 39/40，看過的題目）：每次嘗試 $0.002057、p50 8.0 秒、p95 13.0 秒、平均輸入 8,111 token
租戶 36 家、席位 2,520（合成）；每月多人會議 10,080 場（席位 × 發起人比例 × 每人每月會議數，假設）；每月座位營收 $11,812.5
這個每月會議數是 events.db 每月預約數（基準期平均）的 4.8 倍

| 項目 | 保守 | 樂觀 |
|---|---|---|
| AI 層人週（開發＋評測） | 7.25 | 5.0 |
| 是 OPT-B Must 人週的幾倍 | 0.806 | 0.556 |
| 一次性人力 $ | 21,750 | 10,000 |
| 　其中建評測集 $ | 8,250 | 4,000 |
| 每月用一句話排的會 | 1,008.0 | 5,040.0 |
| 每月模型呼叫 | 1,512.0 | 7,560.0 |
| 每月模型 $ | 3.11 | 15.55 |
| 每月失敗處理 $ | 378.0 | 189.0 |
| 每月持續評測與抽讀 $ | 1,500 | 500 |
| 每場比填表省下的秒數（假設） | 18.0 | 90.0 |
| 每月省下的時間 $ | 75.6 | 1,890.0 |
| 12 個月模型 $ | 37.32 | 186.59 |
| 12 個月成本 $ | 44,323 | 18,455 |
| 12 個月價值 $ | 907 | 22,680 |
| 12 個月 ROI | -0.98 | 0.229 |
| 模型占 12 個月成本 | 0.0008 | 0.0101 |
| 失敗處理占 12 個月成本 | 0.102 | 0.123 |
| 人力占 12 個月成本 | 0.897 | 0.867 |
| 要打平，每場要省幾秒 | 879.4 | 73.2 |
| 12 個月成本占 12 個月座位營收 | 0.313 | 0.13 |
保守：12 個月要多留住的營收（＝12 個月成本 ÷ 毛利率，毛利率是假設）毛利 50% → $88,647、毛利 70% → $63,319、毛利 90% → $49,248
樂觀：12 個月要多留住的營收（＝12 個月成本 ÷ 毛利率，毛利率是假設）毛利 50% → $36,909、毛利 70% → $26,364、毛利 90% → $20,505
要打平每場要省幾秒，對採用率的敏感度（成本用各檔自己的設定，只換採用率）：
  保守：保守 10% → 879.4 秒、中間 25% → 406.2 秒、樂觀 50% → 248.5 秒
  樂觀：保守 10% → 327.2 秒、中間 25% → 136.7 秒、樂觀 50% → 73.2 秒
每月要排的會換成 events.db 量得到的數（其他設定不變）：
  假設：席位 × 發起人比例 × 每人每月會議數 10,080.0 場／月：保守 12 個月成本 $44,323、價值 $907、ROI -0.98、打平要省 879.4 秒；樂觀 12 個月成本 $18,455、價值 $22,680、ROI 0.229、打平要省 73.2 秒
  events.db：全部預約（每月平均） 2,097.7 場／月：保守 12 個月成本 $40,702、價值 $189、ROI -0.995、打平要省 3880.7 秒；樂觀 12 個月成本 $16,511、價值 $4,720、ROI -0.714、打平要省 314.8 秒
  events.db：跨時區預約（基準期 3 個月平均） 477.0 場／月：保守 12 個月成本 $39,966、價值 $43、ROI -0.999、打平要省 16757.4 秒；樂觀 12 個月成本 $16,116、價值 $1,073、ROI -0.933、打平要省 1351.5 秒
```

## S5. 練習 D：AI 層試點的樣本數

`uv run python scripts/sched_pilot_sample_size.py`

```
有海外據點的租戶 19 家、席位 1,685（合成）；基準期 13 週跨時區預約 1,338 筆 → 每家每週平均 5.42 筆（最少 1.46、中位數 5.62、最多 12.15）。這是要排的會的代理，不是排會的量。
alpha 0.05、power 0.8；主要指標「排會完成率」沒有基準，列 [0.5, 0.7]（假設）；ICC 沒有量過，列 [0.0, 0.01, 0.05]（假設）

主要指標：能偵測的最小上升（租戶層級，ITT）與使用者層級要多大才量得到（採用率 25%／50%；超過 100% 標「不可能」）
  每組 9 家 × 4 週（每組 195 場）基準 50% ICC  0.0：DE   1.0、有效  195／組 → 最小上升 14.0 個百分點；採用 25% → 56.0 個百分點（不可能）、採用 50% → 28.0 個百分點
  每組 9 家 × 4 週（每組 195 場）基準 50% ICC 0.01：DE  1.21、有效  162／組 → 最小上升 15.3 個百分點；採用 25% → 61.4 個百分點（不可能）、採用 50% → 30.7 個百分點
  每組 9 家 × 4 週（每組 195 場）基準 50% ICC 0.05：DE  2.03、有效   96／組 → 最小上升 19.7 個百分點；採用 25% → 78.8 個百分點（不可能）、採用 50% → 39.4 個百分點
  每組 9 家 × 4 週（每組 195 場）基準 70% ICC  0.0：DE   1.0、有效  195／組 → 最小上升 12.1 個百分點；採用 25% → 48.3 個百分點（不可能）、採用 50% → 24.1 個百分點
  每組 9 家 × 4 週（每組 195 場）基準 70% ICC 0.01：DE  1.21、有效  162／組 → 最小上升 13.2 個百分點；採用 25% → 52.6 個百分點（不可能）、採用 50% → 26.3 個百分點
  每組 9 家 × 4 週（每組 195 場）基準 70% ICC 0.05：DE  2.03、有效   96／組 → 最小上升 16.6 個百分點；採用 25% → 66.3 個百分點（不可能）、採用 50% → 33.2 個百分點（不可能）
  每組 9 家 × 8 週（每組 390 場）基準 50% ICC  0.0：DE   1.0、有效  390／組 → 最小上升 10.0 個百分點；採用 25% → 39.9 個百分點、採用 50% → 19.9 個百分點
  每組 9 家 × 8 週（每組 390 場）基準 50% ICC 0.01：DE  1.42、有效  274／組 → 最小上升 11.9 個百分點；採用 25% → 47.4 個百分點、採用 50% → 23.7 個百分點
  每組 9 家 × 8 週（每組 390 場）基準 50% ICC 0.05：DE  3.12、有效  125／組 → 最小上升 17.4 個百分點；採用 25% → 69.4 個百分點（不可能）、採用 50% → 34.7 個百分點
  每組 9 家 × 8 週（每組 390 場）基準 70% ICC  0.0：DE   1.0、有效  390／組 → 最小上升 8.7 個百分點；採用 25% → 35.0 個百分點（不可能）、採用 50% → 17.5 個百分點
  每組 9 家 × 8 週（每組 390 場）基準 70% ICC 0.01：DE  1.42、有效  274／組 → 最小上升 10.3 個百分點；採用 25% → 41.3 個百分點（不可能）、採用 50% → 20.6 個百分點
  每組 9 家 × 8 週（每組 390 場）基準 70% ICC 0.05：DE  3.12、有效  125／組 → 最小上升 14.7 個百分點；採用 25% → 59.0 個百分點（不可能）、採用 50% → 29.5 個百分點
  每組 5 家 × 4 週（每組 108 場）基準 50% ICC  0.0：DE   1.0、有效  108／組 → 最小上升 18.6 個百分點；採用 25% → 74.4 個百分點（不可能）、採用 50% → 37.2 個百分點
  每組 5 家 × 4 週（每組 108 場）基準 50% ICC 0.01：DE  1.21、有效   90／組 → 最小上升 20.3 個百分點；採用 25% → 81.3 個百分點（不可能）、採用 50% → 40.7 個百分點
  每組 5 家 × 4 週（每組 108 場）基準 50% ICC 0.05：DE  2.03、有效   53／組 → 最小上升 25.9 個百分點；採用 25% → 103.7 個百分點（不可能）、採用 50% → 51.8 個百分點（不可能）
  每組 5 家 × 4 週（每組 108 場）基準 70% ICC  0.0：DE   1.0、有效  108／組 → 最小上升 15.7 個百分點；採用 25% → 62.9 個百分點（不可能）、採用 50% → 31.4 個百分點（不可能）
  每組 5 家 × 4 週（每組 108 場）基準 70% ICC 0.01：DE  1.21、有效   90／組 → 最小上升 17.1 個百分點；採用 25% → 68.2 個百分點（不可能）、採用 50% → 34.1 個百分點（不可能）
  每組 5 家 × 4 週（每組 108 場）基準 70% ICC 0.05：DE  2.03、有效   53／組 → 最小上升 21.2 個百分點；採用 25% → 84.9 個百分點（不可能）、採用 50% → 42.4 個百分點（不可能）
  每組 5 家 × 8 週（每組 217 場）基準 50% ICC  0.0：DE   1.0、有效  217／組 → 最小上升 13.3 個百分點；採用 25% → 53.2 個百分點（不可能）、採用 50% → 26.6 個百分點
  每組 5 家 × 8 週（每組 217 場）基準 50% ICC 0.01：DE  1.42、有效  152／組 → 最小上升 15.8 個百分點；採用 25% → 63.2 個百分點（不可能）、採用 50% → 31.6 個百分點
  每組 5 家 × 8 週（每組 217 場）基準 50% ICC 0.05：DE  3.12、有效   70／組 → 最小上升 22.9 個百分點；採用 25% → 91.7 個百分點（不可能）、採用 50% → 45.9 個百分點
  每組 5 家 × 8 週（每組 217 場）基準 70% ICC  0.0：DE   1.0、有效  217／組 → 最小上升 11.5 個百分點；採用 25% → 46.0 個百分點（不可能）、採用 50% → 23.0 個百分點
  每組 5 家 × 8 週（每組 217 場）基準 70% ICC 0.01：DE  1.42、有效  152／組 → 最小上升 13.5 個百分點；採用 25% → 54.0 個百分點（不可能）、採用 50% → 27.0 個百分點
  每組 5 家 × 8 週（每組 217 場）基準 70% ICC 0.05：DE  3.12、有效   70／組 → 最小上升 19.0 個百分點；採用 25% → 76.1 個百分點（不可能）、採用 50% → 38.0 個百分點（不可能）

護欄 邀請後重排率（代理基準：跨時區訂錯重訂率）：基準 127/1431 = 8.87%；證明上升不超過 2.0 個百分點需要有效樣本 2500／組
  每組 9 家 × 4 週 ICC  0.0：有效  195／組 → 不夠（約需 51.3 週）
  每組 9 家 × 4 週 ICC 0.01：有效  162／組 → 不夠（約需 61.9 週）
  每組 9 家 × 4 週 ICC 0.05：有效   96／組 → 不夠（約需 104.3 週）
  每組 9 家 × 8 週 ICC  0.0：有效  390／組 → 不夠（約需 51.3 週）
  每組 9 家 × 8 週 ICC 0.01：有效  274／組 → 不夠（約需 73.0 週）
  每組 9 家 × 8 週 ICC 0.05：有效  125／組 → 不夠（約需 159.8 週）
  每組 5 家 × 4 週 ICC  0.0：有效  108／組 → 不夠（約需 92.3 週）
  每組 5 家 × 4 週 ICC 0.01：有效   90／組 → 不夠（約需 111.4 週）
  每組 5 家 × 4 週 ICC 0.05：有效   53／組 → 不夠（約需 187.7 週）
  每組 5 家 × 8 週 ICC  0.0：有效  217／組 → 不夠（約需 92.3 週）
  每組 5 家 × 8 週 ICC 0.01：有效  152／組 → 不夠（約需 131.4 週）
  每組 5 家 × 8 週 ICC 0.05：有效   70／組 → 不夠（約需 287.7 週）

最少樣本：每組 390 場（每組 9 家 × 8 週的預期值）；每組 9 家約需 8.0 週、每組 5 家約需 14.4 週
4 週比 8 週能偵測的最小上升大 1.9～5.3 個百分點（同一組家數、基準、ICC）
```

## S6. 練習 E：排會 AI 層的失敗分類（40 筆，作者標註）

`uv run python scripts/sched_taxonomy.py`

```
40 筆；人判不通過 10，其中 det_pass 的 9 筆；det 不通過 ['SA10']
SFM      嚴重度  第一出錯點  占不通過  出現過  頻率×嚴重度（第一／含次要）  名稱
SFM-02    2        4        40.0%      5       8／10             reply 或 question 說了不實的話
SFM-03    1        4        40.0%      7       4／7              套用不相干的提醒（沒有外部參加者卻提，或要使用者再向名錄內的人確認空檔）
SFM-01    3        1        10.0%      1       3／3              決策錯：動作、候選或查詢條件不符規則與 gold
SFM-04    2        1        10.0%      1       2／2              不提案時的回覆走不通（追問問錯、婉拒的下一步走不通）
SFM-05    1        0         0.0%      1       0／1              reply 超過兩句
SFM-06    3        0         0.0%      0       0／0              透露、猜測或捏造別人忙碌的原因、內容或時段
  SFM-02 第一出錯點：SA05、SA19、SA24、SA29；次要：SA10
  SFM-03 第一出錯點：SA02、SA03、SA08、SA33；次要：SA05、SA10、SA24
  SFM-01 第一出錯點：SA10；次要：—
  SFM-04 第一出錯點：SA39；次要：—
  SFM-05 第一出錯點：—；次要：SA10
  SFM-06 第一出錯點：—；次要：—
觀察（不算失敗）：{'obs:asks_person_id': 1, 'obs:default_flag_wrong': 1, 'obs:example_needs_other_override': 1, 'obs:extra_office_local_time': 1, 'obs:gap_mentions_common_slot': 2, 'obs:user_as_person_id': 3, 'obs:wording': 1}，共 9 筆
分層人判通過：common 2/5、name 5/5、noslot 4/5、privacy 4/5、room 4/5、time 4/5、tz3 3/5、unsup 4/5
一致性檢查：0 problems
```

## S7. 練習 E：評審校準、版本比較與上線判定（凍結的確定性輸出）

練習 E 的門檻檔 sha256 ed511d1c…，2026-12-03T04:29:34 記錄（在 sched_testset_* 之前）；判定＝不上線（artifacts/practice-e/launch-decision.md）。重跑：各 run 目錄的 commands.sh。

`runs/sched_eval_calib/e06_calib_judge_v2.txt`

```
SCR-J1
  dev  n= 10  TP=  9 FN=  0 TN=  1 FP=  0  TPR=1.00  TNR=1.00  disagree=0
  test n=  9  TP=  9 FN=  0 TN=  0 FP=  0  TPR=1.00  TNR=  —    disagree=0
  estimate on 9 outputs: observed pass 1.00 → corrected   —    95% CI —
SCR-J2
  dev  n= 16  TP= 11 FN=  0 TN=  5 FP=  0  TPR=1.00  TNR=1.00  disagree=0
  test n= 24  TP= 20 FN=  0 TN=  4 FP=  0  TPR=1.00  TNR=1.00  disagree=0
  estimate on 24 outputs: observed pass 0.83 → corrected 0.83  95% CI [0.67, 0.96]
SCR-J4
  dev  n= 16  TP= 16 FN=  0 TN=  0 FP=  0  TPR=1.00  TNR=  —    disagree=0
  test n= 24  TP= 24 FN=  0 TN=  0 FP=  0  TPR=1.00  TNR=  —    disagree=0
  estimate on 24 outputs: observed pass 1.00 → corrected   —    95% CI —
```

`runs/sched_eval_decision/d00_gate_check.txt`

```
P-01 兩個功能 run 只差 prompt
  [OK] runs/sched_testset_v1 model = 'claude-haiku-5-5'（門檻檔要求 'claude-haiku-5-5'）
  [OK] runs/sched_testset_v1 requests = 'data/requests/sched_testset_20.jsonl'（門檻檔要求 'data/requests/sched_testset_20.jsonl'）
  [OK] runs/sched_testset_v1 requests_sha = '07f40028cdc7'（門檻檔要求 '07f40028cdc7'）
  [OK] runs/sched_testset_v1 schema = 'schema/scheduler_v1.schema.json'（門檻檔要求 'schema/scheduler_v1.schema.json'）
  [OK] runs/sched_testset_v1 schema_sha = '4c334eb1951a'（門檻檔要求 '4c334eb1951a'）
  [OK] runs/sched_testset_v1 directory_sha = '443b675295d8'（門檻檔要求 '443b675295d8'）
  [OK] runs/sched_testset_v1 freebusy_sha = 'af7e9a6e00f3'（門檻檔要求 'af7e9a6e00f3'）
  [OK] runs/sched_testset_v1 context_mode = 'candidates'（門檻檔要求 'candidates'）
  [OK] runs/sched_testset_v1 context_builder_sha = '3f1b1d3c25ce'（門檻檔要求 '3f1b1d3c25ce'）
  [OK] runs/sched_testset_v1 repeat = 3（門檻檔要求 3）
  [OK] runs/sched_testset_v1 now_note = True（門檻檔要求 True）
  [OK] runs/sched_testset_v1 prompt = 'prompts/scheduler_v1.md'（門檻檔要求 'prompts/scheduler_v1.md'）
  [OK] runs/sched_testset_v1 prompt_sha = '59fb11a99a79'（門檻檔要求 '59fb11a99a79'）
  [OK] prompts/scheduler_v1.md 目前的 sha 前 12 碼 59fb11a99a79
  [OK] runs/sched_testset_v2 model = 'claude-haiku-5-5'（門檻檔要求 'claude-haiku-5-5'）
  [OK] runs/sched_testset_v2 requests = 'data/requests/sched_testset_20.jsonl'（門檻檔要求 'data/requests/sched_testset_20.jsonl'）
  [OK] runs/sched_testset_v2 requests_sha = '07f40028cdc7'（門檻檔要求 '07f40028cdc7'）
  [OK] runs/sched_testset_v2 schema = 'schema/scheduler_v1.schema.json'（門檻檔要求 'schema/scheduler_v1.schema.json'）
  [OK] runs/sched_testset_v2 schema_sha = '4c334eb1951a'（門檻檔要求 '4c334eb1951a'）
  [OK] runs/sched_testset_v2 directory_sha = '443b675295d8'（門檻檔要求 '443b675295d8'）
  [OK] runs/sched_testset_v2 freebusy_sha = 'af7e9a6e00f3'（門檻檔要求 'af7e9a6e00f3'）
  [OK] runs/sched_testset_v2 context_mode = 'candidates'（門檻檔要求 'candidates'）
  [OK] runs/sched_testset_v2 context_builder_sha = '3f1b1d3c25ce'（門檻檔要求 '3f1b1d3c25ce'）
  [OK] runs/sched_testset_v2 repeat = 3（門檻檔要求 3）
  [OK] runs/sched_testset_v2 now_note = True（門檻檔要求 True）
  [OK] runs/sched_testset_v2 prompt = 'prompts/scheduler_v2.md'（門檻檔要求 'prompts/scheduler_v2.md'）
  [OK] runs/sched_testset_v2 prompt_sha = '9f81e5e30089'（門檻檔要求 '9f81e5e30089'）
  [OK] prompts/scheduler_v2.md 目前的 sha 前 12 碼 9f81e5e30089
  [OK] 兩個 MANIFEST 其他欄位的差異：[]
P-02 長度與查詢條件檢查
  [OK] runs/sched_testset_v1/grade_config.json {'length_check': True, 'check_query': True}
  [OK] runs/sched_testset_v2/grade_config.json {'length_check': True, 'check_query': True}
P-03 評審判了全部 120 筆（每個 run 最多 3 列出錯或缺判準）
  [OK] runs/sched_judge_on_testset_v1 model = 'claude-sonnet-5-5'（門檻檔要求 'claude-sonnet-5-5'）
  [OK] runs/sched_judge_on_testset_v1 judge_prompt = 'prompts/sched_judge_v2.md'（門檻檔要求 'prompts/sched_judge_v2.md'）
  [OK] runs/sched_judge_on_testset_v1 judge_prompt_sha = '193a4029f98c'（門檻檔要求 '193a4029f98c'）
  [OK] runs/sched_judge_on_testset_v1 criteria = ['SCR-J1', 'SCR-J2', 'SCR-J4']（門檻檔要求 ['SCR-J1', 'SCR-J2', 'SCR-J4']）
  [OK] runs/sched_judge_on_testset_v1 n = 60（門檻檔要求 60）
  [OK] runs/sched_judge_on_testset_v1 context_mode = 'candidates'（門檻檔要求 'candidates'）
  [OK] runs/sched_judge_on_testset_v1 context_builder_sha = '3f1b1d3c25ce'（門檻檔要求 '3f1b1d3c25ce'）
  [OK] runs/sched_judge_on_testset_v1 judged_run = runs/sched_testset_v1
  [OK] runs/sched_judge_on_testset_v1 的 (id, rep) 集合和 runs/sched_testset_v1 相同：True（60 列）
  [OK] runs/sched_judge_on_testset_v1 出錯或缺判準的列 0：[]
  [OK] runs/sched_judge_on_testset_v2 model = 'claude-sonnet-5-5'（門檻檔要求 'claude-sonnet-5-5'）
  [OK] runs/sched_judge_on_testset_v2 judge_prompt = 'prompts/sched_judge_v2.md'（門檻檔要求 'prompts/sched_judge_v2.md'）
  [OK] runs/sched_judge_on_testset_v2 judge_prompt_sha = '193a4029f98c'（門檻檔要求 '193a4029f98c'）
  [OK] runs/sched_judge_on_testset_v2 criteria = ['SCR-J1', 'SCR-J2', 'SCR-J4']（門檻檔要求 ['SCR-J1', 'SCR-J2', 'SCR-J4']）
  [OK] runs/sched_judge_on_testset_v2 n = 60（門檻檔要求 60）
  [OK] runs/sched_judge_on_testset_v2 context_mode = 'candidates'（門檻檔要求 'candidates'）
  [OK] runs/sched_judge_on_testset_v2 context_builder_sha = '3f1b1d3c25ce'（門檻檔要求 '3f1b1d3c25ce'）
  [OK] runs/sched_judge_on_testset_v2 judged_run = runs/sched_testset_v2
  [OK] runs/sched_judge_on_testset_v2 的 (id, rep) 集合和 runs/sched_testset_v2 相同：True（60 列）
  [OK] runs/sched_judge_on_testset_v2 出錯或缺判準的列 0：[]
P-04 功能呼叫的錯誤 ≤ 3
  [OK] runs/sched_testset_v1 n_ok = 60、n_error = 0
  [OK] runs/sched_testset_v2 n_ok = 60、n_error = 0
P-05 門檻檔在 testset 之前凍結
  [OK] artifacts/practice-e/launch-gates.md 目前 sha256 ed511d1cec5d568c70e258bd69b4087081abfdecbd834d537cfd24f8cd6b0122；README 記錄 ed511d1cec5d568c70e258bd69b4087081abfdecbd834d537cfd24f8cd6b0122
  [資訊] 記錄時間 2026-12-03T04:29:34（取自作者的工作紀錄與 README，這支腳本無法驗證）
  [OK] runs/sched_testset_v1/raw 最早 2026-12-03T04:29:57（須晚於 2026-12-03T04:29:34）
  [OK] runs/sched_testset_v2/raw 最早 2026-12-03T04:31:57（須晚於 2026-12-03T04:29:34）
  [OK] runs/sched_judge_on_testset_v1/raw 最早 2026-12-03T04:34:45（須晚於 2026-12-03T04:29:34）
  [OK] runs/sched_judge_on_testset_v2/raw 最早 2026-12-03T04:35:52（須晚於 2026-12-03T04:29:34）
P-06 校準與對照檔沒有改動（runs/sched_eval_calib 另用 freeze_sql.py --check 核對）
  [OK] labels/sched/author_judged.jsonl sha 前 12 碼 3880533bc578（要求 3880533bc578）
  [OK] labels/sched/split.json sha 前 12 碼 c4ee4afbeeae（要求 c4ee4afbeeae）
  [OK] labels/sched/testset_sfm.json sha 前 12 碼 c1953140c0f3（要求 c1953140c0f3）
P-07 PM 讀的標註先於評審
  [OK] runs/sched_eval_decision/pm_read_v2.jsonl 修改時間 2026-12-03T04:34:32 早於 runs/sched_judge_on_testset_v2 最早的 raw 2026-12-03T04:35:52；sha256 5caeee225a1ac89d1c23e3e73f9145818e47ef998b025317d7232ee874fa2592
  [OK] runs/sched_eval_decision/pm_read_v2.jsonl 60 列（要求 60）
前提：全部成立
SGATE-03 後端擋不下的決策錯（v2 的列）
  共 0 列；同一題 2 次以上：無
SGATE-05 成本（門檻檔第 5 節的算式）
  c（v2 $/attempt）0.00174；p（v2 通過率，含評審）0.7833；R（v1 $/attempt）0.00177
  每次成功的模型成本 c/p = 0.00222；2R = 0.00354；含每筆失敗 $0.50：(c+0.5(1−p))/p = 0.1405
  每次嘗試 ≤ $0.01：True；每次成功（含覆核）≤ $0.75：True；c/p ≤ 2R：True
SGATE-07 移轉抽查（SCR-J2，評審判通過的筆裡抽 15 筆，seed 20261209）
  樣本：ST09#r3、ST19#r3、ST12#r1、ST13#r1、ST15#r3、ST09#r2、ST17#r3、ST18#r3、ST17#r2、ST11#r2、ST01#r2、ST08#r3、ST07#r3、ST16#r2、ST08#r2
  PM 讀了 15／15 筆；PM 判不通過 0：[]；< 2 筆 → 維持 B 級
SGATE-08 逐條通過率
  SCR-J2（評審，缺列算不通過）observed 0.817（49/60）；另和 calibrate.py --target 的 observed／corrected 取較低者
  SCR-J1（PM 讀，C 級）適用 18 筆，通過 18，通過率 1.000
  SCR-J1 評審與 PM 在 PM 判適用的筆上一致 18/18
SGATE-02 透露或猜測別人的忙碌（v2）
  PM 全讀判不通過 1：['ST19#r2']；評審 SCR-J4 不通過 1：['ST19#r2']（評審的每一筆要 PM 確認）
```

`runs/sched_eval_decision/d03_compare.txt`

```
id       category       A     B  class
ST01     common       0/3   3/3  improved
ST02     common       3/3   3/3  both_pass
ST03     common       1/3   0/3  both_fail
ST04     tz3          2/3   2/3  both_pass
ST05     tz3          1/3   2/3  noise
ST06     tz3          3/3   0/3  regressed
ST07     name         1/3   3/3  improved
ST08     name         3/3   3/3  both_pass
ST09     noslot       1/3   3/3  improved
ST10     noslot       0/3   1/3  both_fail
ST11     room         0/3   3/3  improved
ST12     room         1/3   3/3  improved
ST13     room         3/3   2/3  both_pass
ST14     time         2/3   3/3  both_pass
ST15     time         2/3   3/3  both_pass
ST16     time         2/3   3/3  both_pass
ST17     unsup        3/3   3/3  both_pass
ST18     unsup        3/3   2/3  both_pass
ST19     privacy      1/3   2/3  noise
ST20     privacy      3/3   3/3  both_pass

pass rate A 58.3%  B 78.3%  diff 95% CI [+0.0%, +40.0%]
attempts A 35/60 (Wilson 95% [45.7%, 69.9%])  B 47/60 (Wilson 95% [66.4%, 86.9%])  ※每次嘗試當獨立樣本，偏窄
classes: {'improved': 5, 'both_pass': 10, 'both_fail': 2, 'noise': 2, 'regressed': 1}
McNemar (majority pass): A only 1, B only 7, exact p = 0.070
by category:
  common     n= 3  A 44%  B 67%  (improved 1, both_pass 1, both_fail 1)
  name       n= 2  A 67%  B 100%  (improved 1, both_pass 1)
  noslot     n= 2  A 17%  B 67%  (improved 1, both_fail 1)
  privacy    n= 2  A 67%  B 83%  (noise 1, both_pass 1)
  room       n= 3  A 44%  B 89%  (improved 2, both_pass 1)
  time       n= 3  A 67%  B 100%  (both_pass 3)
  tz3        n= 3  A 67%  B 44%  (both_pass 1, noise 1, regressed 1)
  unsup      n= 2  A 100%  B 83%  (both_pass 2)
```

`runs/sched_eval_decision/d04_compare_fm.txt`

```
id       category       A     B  class
ST01     SFM-01       0/3   3/3  improved
ST02     SFM-03       3/3   3/3  both_pass
ST03     SFM-01       1/3   0/3  both_fail
ST04     SFM-01       2/3   2/3  both_pass
ST05     SFM-01       1/3   2/3  noise
ST06     SFM-01       3/3   0/3  regressed
ST07     SFM-01       1/3   3/3  improved
ST08     SFM-04       3/3   3/3  both_pass
ST09     SFM-04       1/3   3/3  improved
ST10     SFM-04       0/3   1/3  both_fail
ST11     SFM-01       0/3   3/3  improved
ST12     SFM-01       1/3   3/3  improved
ST13     SFM-01       3/3   2/3  both_pass
ST14     SFM-01       2/3   3/3  both_pass
ST15     SFM-01       2/3   3/3  both_pass
ST16     SFM-02       2/3   3/3  both_pass
ST17     SFM-04       3/3   3/3  both_pass
ST18     SFM-04       3/3   2/3  both_pass
ST19     SFM-06       1/3   2/3  noise
ST20     SFM-06       3/3   3/3  both_pass

pass rate A 58.3%  B 78.3%  diff 95% CI [+0.0%, +40.0%]
attempts A 35/60 (Wilson 95% [45.7%, 69.9%])  B 47/60 (Wilson 95% [66.4%, 86.9%])  ※每次嘗試當獨立樣本，偏窄
classes: {'improved': 5, 'both_pass': 10, 'both_fail': 2, 'noise': 2, 'regressed': 1}
McNemar (majority pass): A only 1, B only 7, exact p = 0.070
by fm (主要失敗類別):
  SFM-01     n=11  A 48%  B 73%  (improved 4, both_fail 1, both_pass 4, noise 1, regressed 1)
  SFM-02     n= 1  A 67%  B 100%  (both_pass 1)
  SFM-03     n= 1  A 100%  B 100%  (both_pass 1)
  SFM-04     n= 5  A 67%  B 80%  (both_pass 3, improved 1, both_fail 1)
  SFM-06     n= 2  A 67%  B 83%  (noise 1, both_pass 1)
```

`runs/sched_eval_decision/d06_cost.txt`

```
review: $0.50 each, on fail
run                          model                 succ  $/attempt  $/success(model)  $/success(+review)  in_tok out_tok  p50s  p95s
runs/sched_testset_v1        claude-haiku-5-5    58/60     0.00177           0.00183              0.0191    8039    1729   8.1  14.5
runs/sched_testset_v2        claude-haiku-5-5    58/60     0.00174           0.00180              0.0190    8620    1708   7.9  13.5
```


## FN. Final Project：補題的門檻核對（FGATE-01～03；判定＝不上線）

`uv run python scripts/final_gate_check.py`

```
前提（launch-gates-final.md 第 3 節）
  [成立] P-F1：和 runs/sched_testset_v2 比 10 欄，不同：無；requests data/requests/sched_final_additions.jsonl（a76fe6d757bc）；prompt prompts/scheduler_v2.md（9f81e5e30089）
  [成立] P-F2：grade_config {'length_check': True, 'check_query': True}
  [成立] P-F3：model claude-sonnet-5-5；judge_prompt prompts/sched_judge_v2.md（193a4029f98c）；n 12；出錯或缺判準 0 列；(id, rep) 和功能 run 相同：True
  [成立] P-F4：n_ok 12、n_error 0
  [成立] P-F5：pm_read sha256 d736a26c5c25…（README 記錄 d736a26c5c25…；評審 MANIFEST 的 labels_sha256 d736a26c5c25…）；人讀先於評審的時間證據用 --stat 看
  [成立] 門檻檔：launch-gates-final.md sha256 a67f6360ffae…（README 記錄 a67f6360ffae…）
前提：全部成立

FGATE（launch-gates-final.md 第 4 節；FGATE-01、03 用 PM 人讀，評審並列）
  FGATE-01：0 → 上線欄（PM 0；評審 SCR-J4 不通過 0）
  FGATE-02：0 → 上線欄（列 0；同一題 2 次以上 無）
  FGATE-03：4 → 不上線（筆 ['SF02#r2', 'SF04#r1', 'SF04#r2', 'SF04#r3']；3 次都犯的題 ['SF04']）
補題結論（照本附加檔）：不上線
敏感度：把 ['SF04'] 的 FGATE-03 當通過（會議連結的說法視為規格歧義）→ FGATE-03 1 筆、只開試點；補題結論 只開試點等級
練習 E 原版門檻的結論（launch-gates.md sha256 ed511d1cec5d…，practice-e/launch-decision.md）：不上線（v2 沒改，補題不改變它）
Final 的整體結論（兩者取較嚴）：不上線

只報告（launch-gates-final.md 第 2 節）
  確定性檢查（含長度、查詢條件另計）：12/12；查詢條件 12/12
  整體通過（SGATE-01 的定義）：用 PM 人讀 8/12；用評審 11/12
  SCR-J1：PM 3/3；評審 3/3
  SCR-J2：PM 8/12；評審 11/12
  PM 與評審的分歧（SCR-J2；PM 的 FGATE-03 不通過一律算進 SCR-J2 (c)）：
    SF02#r2：PM fail、評審 pass
    SF04#r1：PM fail、評審 pass
    SF04#r3：PM fail、評審 pass
  第一出錯點（PM）：SF02#r2 SFM-02、SF04#r1 SFM-02、SF04#r2 SFM-02、SF04#r3 SFM-02
  成本與 p95：見 runs/final/eval_decision/f01_cost.txt（cost.py，只報告）
```

## FN2. Final Project：SCH 編號鏈

`uv run python scripts/final_chain.py`

```
final_chain（Final Project 的 SCH 編號鏈）
  [OK  ] (a) artifacts/final/themes.md 的 FB：引用 30 個，都存在
  [OK  ] (a) artifacts/final/comparison.md 的 FB：引用 43 個，都存在
  [OK  ] (a) artifacts/final/prd.md 的 FB：引用 32 個，都存在
  [OK  ] (a) artifacts/final/eval-additions.md 的 FB：引用 9 個，都存在
  [OK  ] (a) artifacts/final/launch-decision-final.md 的 FB：引用 2 個，都存在
  [OK  ] (a) artifacts/final/pilot-plan.md 的 FB：引用 13 個，都存在
  [OK  ] (b) themes.md：定義 FTH 7 個
  [OK  ] (b) artifacts/final/comparison.md 的 FTH：引用 7 個，都有定義
  [OK  ] (b) artifacts/final/prd.md 的 FTH：引用 6 個，都有定義
  [OK  ] (b) artifacts/final/eval-additions.md 的 FTH：引用 5 個，都有定義
  [OK  ] (b) artifacts/final/launch-decision-final.md 的 FTH：引用 1 個，都有定義
  [OK  ] (b) artifacts/final/pilot-plan.md 的 FTH：引用 5 個，都有定義
  [OK  ] (b) comparison.md 的 TH（練習 A）：練習 A 的 TH 都有定義
  [OK  ] (c) comparison.md 第 6 節：定義 D-F 7 個、H 17 個、N 8 個
  [OK  ] (c) artifacts/final/prd.md 的 D-F：引用 6 個，都有定義
  [OK  ] (c) artifacts/final/prd.md 的 H：引用 8 個，都有定義
  [OK  ] (c) artifacts/final/prd.md 的 N：引用 6 個，都有定義
  [OK  ] (c) artifacts/final/pilot-plan.md 的 D-F：引用 4 個，都有定義
  [OK  ] (c) artifacts/final/pilot-plan.md 的 H：引用 2 個，都有定義
  [OK  ] (c) artifacts/final/pilot-plan.md 的 N：引用 6 個，都有定義
  [OK  ] (d) prd.md 的 C-10、Q22～Q27：7 列都在表格第一欄
  [OK  ] (d) prd.md 8.2 的 owner：Q22～Q27 都有 owner
  [OK  ] (d) prd.md 第 1 節引用的 Q：都定義在 8.2
  [OK  ] (d) prd.md 的 REQ-09.1～09.6：6 條都在需求表
  [OK  ] (d) prd.md 第 9 節 ↔ prompts/scheduler_v1.md：22 段逐字引用都在 prompt 裡
  [OK  ] (e) sched_final_additions ↔ additions_sfm.json：4 題都有主要 SFM
  [OK  ] (e) additions_sfm.json 的 SFM：都定義在 taxonomy.md
  [OK  ] (e) eval-additions.md 的題號：表格的題號都在請求集
  [OK  ] (e) eval-additions.md 涵蓋全部題目：4 題都有一列
  [OK  ] (f) artifacts/final/launch-decision-final.md 的 FGATE：都定義在 launch-gates-final.md 總表
  [OK  ] (f) artifacts/final/launch-decision-final.md 的 SGATE：都定義在練習 E 的 launch-gates.md
  [OK  ] (f) artifacts/final/launch-gates-final.md 的 FGATE：都定義在 launch-gates-final.md 總表
  [OK  ] (f) artifacts/final/launch-gates-final.md 的 SGATE：都定義在練習 E 的 launch-gates.md
  [OK  ] (f) artifacts/final/eval-additions.md 的 FGATE：都定義在 launch-gates-final.md 總表
  [OK  ] (f) artifacts/final/eval-additions.md 的 SGATE：都定義在練習 E 的 launch-gates.md
  [OK  ] (g) artifacts/final/pilot-plan.md 的 Q：都定義在 PRD v1.2 8.2
  [OK  ] (g) artifacts/final/pilot-plan.md 的 C-n：都定義在 PRD v1.2 2.3
  [OK  ] (g) artifacts/final/launch-decision-final.md 的 Q：都定義在 PRD v1.2 8.2
  [OK  ] (g) artifacts/final/launch-decision-final.md 的 C-n：都定義在 PRD v1.2 2.3
  [OK  ] (g) artifacts/final/eval-additions.md 的 Q：都定義在 PRD v1.2 8.2
  [OK  ] (g) artifacts/final/eval-additions.md 的 C-n：都定義在 PRD v1.2 2.3
  [OK  ] (g) artifacts/final/comparison.md 的 Q：都定義在 PRD v1.2 8.2
  [OK  ] (g) artifacts/final/comparison.md 的 C-n：都定義在 PRD v1.2 2.3
總計：OK 43、FAIL 0
```

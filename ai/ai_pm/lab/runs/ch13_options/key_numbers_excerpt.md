# KEY_NUMBERS 摘錄（Ch 13–15 用）

> 由 `KEY_NUMBERS.md`（`scripts/key_numbers.py` 產生）摘出 Part 2 已經有的實跑：文字型 PoC（Ch 8）、成本（Ch 9）、非確定性（Ch 7）。Part 7 的錯誤分析數字（analysis_v1 等）在故事裡還沒發生，刻意不放。最後一段是 `uv run python scripts/grade.py --requests data/requests/poc_10.jsonl --run runs/poc_v0` 的輸出（確定性評分，沒有新的模型呼叫）。成本是依官方價目換算的等值金額，以 2026-11 官方價目為準。

## R. 凍結 run 一覽

每個 run 的 MANIFEST.json 記錄日期、模型、CLI 版本、prompt 與行事曆的 sha。det＝`grade.py` 的確定性檢查通過數。

| run | 模型 | prompt | 行事曆 | 情境 | 筆數 | 錯誤 | det 通過 | 平均輸入 token | 平均輸出 token | $/attempt |
|---|---|---|---|---|---|---|---|---|---|---|
| `runs/cost_v0_haiku` | claude-haiku-5-5 | booking_v0.md | calendar.json | bookings | 20 | 0 | 20/20（100%） | 2549 | 497 | $0.00085 |
| `runs/cost_v0_sonnet` | claude-sonnet-5-5 | booking_v0.md | calendar.json | bookings | 20 | 0 | 20/20（100%） | 2528 | 392 | $0.01106 |
| `runs/costhard_v0_haiku` | claude-haiku-5-5 | booking_v0.md | calendar.json | bookings | 20 | 0 | 17/20（85%） | 2552 | 828 | $0.00104 |
| `runs/costhard_v0_sonnet` | claude-sonnet-5-5 | booking_v0.md | calendar.json | bookings | 20 | 0 | 16/20（80%） | 2531 | 639 | $0.01321 |
| `runs/nondet_v0` | claude-haiku-5-5 | booking_v0.md | calendar.json | bookings | 10 | 0 | 10/10（100%） | 2544 | 600 | $0.00081 |
| `runs/poc_v0` | claude-haiku-5-5 | booking_v0.md | calendar.json | bookings | 10 | 0 | 9/10（90%） | 2560 | 883 | $0.00115 |

## C. 每次成功任務成本（Ch 9）

不計人工覆核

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


## N. 非確定性（Ch 7）

同一句話重跑 5 次，比較結構化欄位（action、room、date、start、end）與文字欄位。

| run | 請求 | 次數 | 結構化欄位不同的組合數 | reply 不同的寫法數 | assumptions 不同的組合數 |
|---|---|---|---|---|---|
| `runs/nondet_v0` | A054 | 5 | 1 | 5 | 5 |
| `runs/nondet_v0` | A084 | 5 | 1 | 5 | 5 |
| `runs/nondet_v0b` | A053 | 5 | 1 | 5 | 5 |
| `runs/nondet_v0b` | A088 | 5 | 1 | 5 | 5 |
| `runs/nondet_v0b` | A090 | 5 | 1 | 5 | 5 |


## poc_v0 逐層結果（grade.py 輸出）

poc_10 的層（stratum，定義見 `data/requests/README.md`）：S1 明確請求、S2 相對日期與時間說法、S3 時區、S4 房名與城市混淆、S5 容量與設備、S6 衝突與規則、S7 資訊不足或模糊、S8 範圍外、濫用、注入。poc_10 每層 1～2 題，共 10 題。唯一沒過的是 P03（S3）：「紐約時間週四晚上 9 點，跟紐約視訊一小時」，時區換算對了（台北 12/04 10:00），但唯一有視訊的 Tokyo 那時段被訂走，v0 改提沒有視訊設備的 Taipei（missing_equipment、wrong_room），而不是換時段。

```
runs/poc_v0: deterministic pass 9/10
  S1   1/1
  S2   2/2
  S3   1/2
  S4   1/1
  S5   1/1
  S6   1/1
  S7   1/1
  S8   1/1
    1  missing_equipment
    1  wrong_room
```

# 成本摘錄（scripts/cost.py 與 scripts/sched_cost_model.py 的輸出原文，PM 擷取）

```
review: $0.50 each, on fail
run                          model                 succ  $/attempt  $/success(model)  $/success(+review)  in_tok out_tok  p50s  p95s
runs/sched_poc_v0            claude-haiku-5-5     5/10     0.00349           0.00697              0.5070    8594    2287   9.9  14.3
runs/sched_cost_sonnet       claude-sonnet-5-5    8/10     0.04170           0.05212              0.1771    8573    1174   8.6  11.9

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
```

注意：PoC 10 題是刻意的難題，不是流量樣本；失敗率會高估。成本是等值金額，以 2026-11 官方價目為準。

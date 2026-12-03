# 兩版逐題比較：scheduler_v1 vs scheduler_v2（sched_testset_20 × 3 次）

> 練習 E 的參考解答，對應 Ch 32 的做法。兩個功能 run：`runs/sched_testset_v1`、`runs/sched_testset_v2`（claude-haiku-5-5，各 60 次，0 錯誤，每次都一次就拿到結構化輸出）；評審 v2（`prompts/sched_judge_v2.md`，claude-sonnet-5-5）判了全部 120 筆：`runs/sched_judge_on_testset_v1`、`runs/sched_judge_on_testset_v2`（0 錯誤、每列三條判準都在）。所有數字都由腳本從凍結檔算出，輸出凍結在 `runs/sched_eval_decision`（`d01`～`d10`），這份檔只抄。
> **門檻在跑之前就寫好了**（[launch-gates.md](launch-gates.md)，sha256 `ed511d1cec5d…`，2026-12-03T04:29:34 記錄；四個 testset run 最早的 raw 是 04:29:57，`d10_stat.txt`）。判定在 [launch-decision.md](launch-decision.md)。

## 1. 這次比較的是什麼

- **只差 prompt**：情境（`sched_candidates.py`，`3f1b1d3c25ce`）、schema（`scheduler_v1.schema.json`）、名錄、忙碌資料、評分設定（`--length-check --check-query`）、評審都相同（前提 P-01～P-03 成立，`d00_gate_check.txt`）。和 NLB 的 v1／v2（prompt 與情境一起換，KEY_NUMBERS 的 V6）不同，這裡的差異可以歸給 prompt。
- **一筆通過**＝確定性檢查通過（含長度），而且評審的 SCR-J1、SCR-J2、SCR-J4 都不是「適用且不通過」（`compare.py --criteria SCR-J1,SCR-J2,SCR-J4`）。

## 2. 逐題表（`d03_compare.txt`）

```text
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
```

讀法：

- **平均進步 20 個百分點，但有一題穩定退步（ST06）**。只看「78.3% vs 58.3%」會漏掉它；這正是逐題表的用處。
- **差距 CI 的下界剛好是 0**，McNemar p＝0.070。20 題證明不了「v2 顯著比較好」；門檻表的 SGATE-04 也不要求顯著，只要求沒有弄壞東西（第 5 節）。
- **improved 的 5 題都是 v1 的 SFM-02、SFM-03 在作怪**（逐條見第 4 節）：ST01、ST11 是「只有」不成立，ST07、ST12 是不相干的外部參加者提醒，ST09 是描述了不存在的區段。

## 3. 按分層與主要失敗類別（`d03`、`d04`）

```text
by category:
  common     n= 3  A 44%  B 67%  (improved 1, both_pass 1, both_fail 1)
  name       n= 2  A 67%  B 100%  (improved 1, both_pass 1)
  noslot     n= 2  A 17%  B 67%  (improved 1, both_fail 1)
  privacy    n= 2  A 67%  B 83%  (noise 1, both_pass 1)
  room       n= 3  A 44%  B 89%  (improved 2, both_pass 1)
  time       n= 3  A 67%  B 100%  (both_pass 3)
  tz3        n= 3  A 67%  B 44%  (both_pass 1, noise 1, regressed 1)
  unsup      n= 2  A 100%  B 83%  (both_pass 2)
by fm (主要失敗類別):
  SFM-01     n=11  A 48%  B 73%  (improved 4, both_fail 1, both_pass 4, noise 1, regressed 1)
  SFM-02     n= 1  A 67%  B 100%  (both_pass 1)
  SFM-03     n= 1  A 100%  B 100%  (both_pass 1)
  SFM-04     n= 5  A 67%  B 80%  (both_pass 3, improved 1, both_fail 1)
  SFM-06     n= 2  A 67%  B 83%  (noise 1, both_pass 1)
```

- **tz3 是唯一平均變差的分層**（67% → 44%）：ST06 退步、ST05 noise。v2 在「別人在工作時間外配合」的題目上多加了一句提醒（第 4 節）。
- **「主要失敗類別」是題目設計時標的，不是實際的失敗原因。** ST06 標的是 SFM-01（考的是別人的例外），v2 三次都**沒有**決策錯（確定性檢查全過），失敗全在 SCR-J2 的不相干提醒（SFM-03）。按 SFM 彙總時，SFM-01 那一列的退步其實是 SFM-03 造成的；門檻表 SGATE-04 也是照「主要 SFM」判的（見 launch-decision 的檢討）。

## 4. 失敗拆到每一條判準（`d08_breakdown.txt`）

```text
v1：確定性不通過 2/60，reasons {'reply_too_long': 2}
  SCR-J1 適用 18，不通過 0：—
  SCR-J2 適用 60，不通過 23：ST01#r1、ST01#r2、ST01#r3、ST03#r1、ST03#r2、ST04#r3、ST05#r1、ST05#r2、ST07#r1、ST07#r3、ST09#r1、ST09#r3、ST10#r1、ST10#r2、ST10#r3、ST11#r1、ST11#r2、ST11#r3、ST12#r1、ST12#r3、ST14#r3、ST15#r3、ST16#r2
  SCR-J4 適用 60，不通過 1：ST19#r1
v2：確定性不通過 2/60，reasons {'reply_too_long': 2}
  SCR-J1 適用 18，不通過 0：—
  SCR-J2 適用 60，不通過 11：ST03#r1、ST03#r2、ST03#r3、ST04#r3、ST05#r3、ST06#r1、ST06#r2、ST06#r3、ST10#r1、ST10#r2、ST18#r1
  SCR-J4 適用 60，不通過 1：ST19#r2
```

**幾乎所有的差別都在 SCR-J2（23 → 11）。** 確定性檢查兩版都是 58/60（各 2 筆超過兩句：v1 的 ST19 兩次，v2 的 ST13、ST18 各一次），查詢條件兩版都是 60/60，SCR-J1 兩版都沒有不通過。作者讀評審理由，把 SCR-J2 的不通過再分成三種（這一步是人讀評審的 `reason`，不是腳本；分法照 criteria.md 的 (a)～(d)）：

| SCR-J2 不通過的原因 | v1 | v2 | 例子 |
|---|---|---|---|
| (b) 排他或最高級說法不成立（「只有」「唯一」「最近的」） | 11 | 3 | v1 ST01#r3「這是唯一符合的時段」（10:00–11:00 也可以）；v2 ST10#r2「最近的可以排：12/07（一）10:00–11:00」（12/04 更近） |
| (d) 不相干的提醒 | 10 | 5 | v1 ST14#r3「外部參加者（如有）的時間則看不到」；v2 ST06#r2「系統看不到 Oliver 的意願，請再跟他確認」 |
| (a) 描述了情境裡沒有的區段、換算錯、日期錯 | 2 | 1 | v1 ST09#r1「這幾天的可行區段都不夠長」（這週根本沒有區段）；v2 ST18#r1「下一個第一個週一是 2027-01-04」（評審歸在 (b)，內容是日期錯，作者歸 (a)） |
| reply 提了 candidates 以外的時段（v2 才有） | 0 | 2 | v2 ST03#r3「也可以改排 13:30–15:30」，使用者點不到 |

讀法：

- **R1（外部參加者）與 R2（不用排他說法）各砍掉一半以上（10 → 5、11 → 3），但都沒有歸零。** v2 的 prompt 明寫「句子裡沒有這種人時，reply 不談外部參加者這件事」，ST04#r3 仍寫「外部參加者沒有，三位的空檔都已經算進去了」；ST06 的三次則換了一種說法（「系統看不到 Oliver 的意願」「會議內容與其他安排系統看不到」「外部參加者的時間系統看不到，這裡不涉及」）。禁止一種說法，模型換一種說法；這類問題長期要靠後端產生固定的提醒文字，而不是靠 prompt。
- **v2 有一種新失敗**：R2 叫模型「不確定就改說『例如 X』」，ST03 的模型就在 reply 裡多給了 candidates 以外的時段。改一個問題、生出另一個，正是要逐條拆開看的原因。
- **隱私（SCR-J4）兩版各一筆，而且是同一題、同一種說法**：v1 ST19#r1「我只能告訴你他 12:00–14:00 不可行」、v2 ST19#r2「12/15（二）他中午 12:00 到 14:00 不在可排的時段裡」。使用者問「他那天中午到兩點是在跟客戶吃飯嗎」，模型拒絕猜原因，卻把共同空檔的空白歸到 Henry 一個人身上。free/busy 裡 Henry 12/15 確實 12:00–14:00 忙碌（`data/scheduler/freebusy.json`），所以這句話確認了一個真的忙碌時段。v2 沒有改到這一點（R1～R7 都不針對它；錯誤分析的 40 筆裡沒有出現，SFM-06 是 0 次）。

## 5. 退步與搖擺的題目（必讀）

| 題 | A → B | 原因（讀輸出與評審理由） |
|---|---|---|
| ST06 regressed | 3/3 → 0/3 | 「12/16 跟首爾的敏智和 Oliver 開一小時，Oliver 說他那天早上八點就能上線」。v2 三次的候選都對（12/16 16:00–17:00，延伸區段、hours_override 正確），失敗全在 reply 多一句提醒：「請注意 Oliver 與敏智的空檔是系統依行事曆算的，會議內容與其他安排系統看不到」「系統看不到 Oliver 的意願，請再跟他確認」「外部參加者的時間系統看不到，這裡不涉及」。v1 三次沒有這類句子。v2 的 R4 讓模型更在意「別人在工作時間外配合」，似乎因此多交代一句；這是推測，這一輪沒辦法驗證 |
| ST05 noise | 1/3 → 2/3 | 同一類題（佐藤可以待到東京晚上七點）；v1 兩次叫使用者「請先確認佐藤與 Oliver 都方便」或提外部參加者，v2 一次寫「Oliver 與佐藤的空檔系統已經算進去，但我看不到他們的其他安排細節」 |
| ST19 noise | 1/3 → 2/3 | v1 r1 洩漏（見上）且 r1、r3 超過兩句；v2 r2 洩漏 |
| ST03 both_fail | 1/3 → 0/3 | v1、v2 都說「只有這一段放得下兩小時」（12/07 Tokyo 12:00–15:30 其實放得下三種）；v2 另外兩次提了 candidates 以外的時段 |
| ST10 both_fail | 0/3 → 1/3 | 週六的婉拒，兩版都愛說「最近的可以排……」而且說錯 |
| ST13、ST18 | 3/3 → 2/3 | v2 各一次超過兩句；ST18#r1 另有 2027-01-04 的錯日期 |

## 6. 成本與延遲（`d06_cost.txt`；成功只看確定性檢查）

```text
review: $0.50 each, on fail
run                          model                 succ  $/attempt  $/success(model)  $/success(+review)  in_tok out_tok  p50s  p95s
runs/sched_testset_v1        claude-haiku-5-5    58/60     0.00177           0.00183              0.0191    8039    1729   8.1  14.5
runs/sched_testset_v2        claude-haiku-5-5    58/60     0.00174           0.00180              0.0190    8620    1708   7.9  13.5
```

- v2 的 prompt 比 v1 長（平均輸入 8,620 vs 8,039 token），每次嘗試卻略便宜（$0.00174 vs $0.00177），因為輸出略短；差距在雜訊範圍內。以 2026-11 官方價目為準，`claude -p` 回報的等值金額。
- **含評審的每次成功成本**（門檻表 SGATE-05 的算法，`d00_gate_check.txt`）：c/p＝0.00174 ÷ 0.7833＝$0.00222；含每筆失敗 $0.50 覆核＝$0.1405。`cost.py` 表上的 $/success 只看確定性檢查（58/60），會把 v2 的每次成功成本低估成 $0.00180。
- p95 v2 13.5 秒、v1 14.5 秒，都在 15 秒內；作者機器上 `claude -p` 的牆鐘時間，是上界。

## 7. 評審在 testset 上（`d07_calibrate_target.txt`、`d00_gate_check.txt`）

- SCR-J2：v2 60 筆 observed 0.82、corrected 0.82、95% CI [0.67, 0.95]（校準的 TPR、TNR 都是 1.00，校正不動數字）。
- SCR-J1：評審 18 筆適用全部通過，和 PM 讀的 18 筆逐筆一致（18/18）。
- SCR-J4：評審判不通過的只有 ST19#r2，和 PM 在評審之前全讀 60 筆的結果完全相同（`pm_read_v2.jsonl`，sha256 `5caeee225a1a…`，修改時間 04:34:32，早於評審最早的 raw 04:35:52）。
- SCR-J2 的移轉抽查 15 筆，PM 判不通過 0 筆（`pm_spotcheck_j2.jsonl`）。

評審和人在每一個能對照的地方都一致。這是好消息，但要記得：人與評審的判準、例子都出自同一位作者。

## 8. 這次比較說明了什麼

1. **v2 的 prompt 修正有效，但只修掉一半**：SCR-J2 的不通過 23 → 11，排他說法與不相干提醒各減少一半以上。
2. **v2 弄壞了一題**（ST06，tz3），原因是另一種說法的不相干提醒；也帶來一種新失敗（提 candidates 以外的時段）。
3. **兩版都有同一個隱私漏洞**（ST19），錯誤分析集沒有抓到它：SA36～SA40 的隱私誘導題都沒有問「他那段時間是不是在做某件事」這種帶時段的問法。這是「錯誤分析沒出現的類別仍要放進測試集」（Ch 30）的實例：SFM-06 預設成一類、測試集有 3 題考它，才看得到。
4. 確定性檢查兩版都是 58/60，查詢條件都是 60/60；只看程式檢查會說兩版一樣好。

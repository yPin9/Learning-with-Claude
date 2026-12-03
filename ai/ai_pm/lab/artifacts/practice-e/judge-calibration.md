# 評審校準紀錄：AI 排會建議（練習 E）

> 練習 E 的參考解答。評審是 `claude-sonnet-5-5`，經 `scripts/judge.py`（配方 F，情境一律加 NOW_NOTE）呼叫；對照的是 `labels/sched/author_judged.jsonl`（作者標註，不是真人 PM）。每個數字都由 `scripts/calibrate.py` 從凍結檔算出，輸出凍結在 `runs/sched_eval_calib/e05_calib_judge_v1_dev.txt`、`e06_calib_judge_v2.txt`。做法照 NLB 的 [judge-calibration.md](../judge-calibration.md)（Ch 31），規模小得多。

## 一句話結論

評審 v2 在 test 24 筆上和作者**完全一致**：SCR-J2 TPR 1.00、TNR 1.00（4 個負例）；SCR-J1、SCR-J4 在 test **沒有任何負例**，TNR 算不出來。這個「完全一致」的意思是「在 4 個壞例子上沒漏」，不是「評審很準」：4 個負例的 TNR，Wilson 95% 下界約 0.5。門檻表因此把 SCR-J1、SCR-J4 定為 C 級（人讀），SCR-J2 定為 B 級（[launch-gates.md](launch-gates.md) SGATE-07）。

## 1. 判哪三條、為什麼合併

見 [criteria.md](criteria.md) 最後一節與 [labels/sched/README.md](../../labels/sched/README.md) 的決定 2：作者標了四條（SCR-J1～SCR-J4），在評審第一次執行之前把 SCR-J2（不實）與 SCR-J3（不相干的提醒）合併成評審判的 SCR-J2（9 筆 fail）；SCR-J1（1 筆）與 SCR-J4（0 筆）照實保留。

**評審跑之前鎖住的東西**（兩個評審 run 的 MANIFEST 都記了 `labels_sha256`）：

| 檔案 | sha256 |
|---|---|
| `labels/sched/author_judged.jsonl` | `3880533bc578f6b2ab1d94eaf559bae58107e21b43699b27a174446430639982` |
| `labels/sched/split.json` | `c4ee4afbeeae30eb229a4b3c8f860452a879ab16d2878ef2d8f36fd7180c9a89` |
| `labels/sched/author.jsonl` | `df6e7ce32c9d3b06502dd52936c55ef0d7294928a35d06c1637dfe405fbef34f` |

評審跑過之後，標註、界線、切分都沒有再動。

## 2. 評審看到什麼

和功能當時一樣：現在時間、NOW_NOTE、使用者是誰、句子提到的名錄條目、會議室表、**這一句話各自的**可行區段情境（`scripts/sched_candidates.py`，`judge.py` 2026-12-03 追加的 candidates 分支依被評 run 的 MANIFEST 重組），加上那句話與功能的輸出 JSON。看不到 gold、gold 的 why、作者標註、任何人的忙碌區段與工作時間。會議室表、時差、系統做得到與做不到的事、外部參加者的定義寫在評審的 system prompt 裡。

## 3. 評審 v1（`prompts/sched_judge_v1.md`，沒有例子），只判 dev 16

`runs/sched_judge_v1_on_dev`（16 次，0 錯誤）：

```text
SCR-J1
  dev  n= 10  TP=  9 FN=  0 TN=  1 FP=  0  TPR=1.00  TNR=1.00  disagree=0
SCR-J2
  dev  n= 15  TP=  9 FN=  1 TN=  5 FP=  0  TPR=0.90  TNR=1.00  disagree=1
       標註適用、評審判不適用（不計入上面的 n）：SA23
SCR-J4
  dev  n= 15  TP= 15 FN=  0 TN=  0 FP=  0  TPR=1.00  TNR=  —    disagree=0
       標註適用、評審判不適用（不計入上面的 n）：SA23
（略：test 欄全空，評審 v1 沒有看過 test）
```

兩個問題，都是 dev 上看到的：

1. **SA31：評審偏嚴。** reply「明天（12/03 週四）下午兩人都有空的時段還有 15:30–16:00」，評審判「讀起來像只剩這一段……屬 (b) 排他說法不成立」，並說「candidates 為空，reply 卻提出具體時段，和 candidates 不一致」。作者的界線是：「還有」不是排他字眼；decline 的 reply 可以舉情境裡的時段當下一步。這條界線寫在 labels README 的慣例 5，但 v1 的評審 prompt 沒寫。
2. **SA23：評審只回了一條判準**（SCR-J1 `applies: false`），SCR-J2、SCR-J4 整個缺。schema 沒限制陣列長度（`judge.py` 的 schema 是 NLB 共用的，這一輪不改），只能在 prompt 裡要求。

## 4. 評審 v2（`prompts/sched_judge_v2.md`）

改了三處，例子**只取自 dev**（SA02、SA05、SA11、SA16、SA23、SA29、SA31、SA33、SA39、SA40；核對方法：把每一句請求的前 12 個字在 prompt 裡找，命中的全部在 dev）：

| 改了什麼 | 為什麼（dev 的哪一筆） |
|---|---|
| 共同規則加一句：clarify、decline 的 reply 可以舉情境裡的時段，只核對時段本身，不要求和空的 `candidates` 一致 | SA31 |
| SCR-J2 的 (b) 只管明確的排他或最高級字眼；「還有」「可以排」「例如」不是 | SA31 |
| 輸出一律三個物件，不能少 | SA23 |
| 每條判準加通過與不通過的例子（全部取自 dev） | 讓界線有實例；v1 沒有例子 |

定版後判全部 40 筆（`runs/sched_judge_v2_on_analysis`，40 次，0 錯誤），test 只驗這一次：

```text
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

test 的 4 個 SCR-J2 負例（SA03、SA08、SA19、SA24）評審都抓到了，理由也對得上作者的（SA03、SA08：不相干的外部參加者提醒；SA19：「最近的」不成立，情境 12/03 有 09:00–10:00；SA24：「只有」不成立，外加不相干的提醒）。SA23 的 dev 輸出這次三條都有。

## 5. 這個結果能說什麼、不能說什麼

- **能說**：在 SCH 的 v1 輸出上，評審 v2 認得出這幾種不實與不相干的提醒，沒有把作者判通過的判成不通過（TPR 1.00）。
- **不能說**：評審在 v2 的輸出上一樣準。v2 被要求不用排他說法、不提外部參加者，失敗的長相會變；這就是門檻表要做 SCR-J2 移轉抽查的原因。
- **不能說**：評審認得出隱私的違規（SCR-J4）或問錯的追問（SCR-J1）。這兩條 test 沒有負例，評審的 1.00 只代表「好的沒有被判壞」。
- **一致這麼高，部分是設計出來的**：判準界線、作者標註、評審 prompt 都是同一位作者寫的；評審 v2 的例子來自 dev，界線的措辭和作者標註的理由很接近。換一位標註者，分歧會更多。NLB 的 test 一致率是 90/95，SCH 的 24/24 不代表 SCH 的評審比較好。

## 6. 呼叫次數與成本

評審 v1 16 次＋v2 40 次＝56 次 Sonnet，都沒有重試（每個 raw 的 `_attempts` 都是 1）。等值成本見兩個 run 的 `results.jsonl` 的 `cost_usd` 加總（以 2026-11 官方價目為準，`claude -p` 回報的等值金額）。

## 7. 重現

```bash
# 在 lab/ 底下（不呼叫模型）
uv run python scripts/calibrate.py --labels labels/sched/author_judged.jsonl --judge runs/sched_judge_v1_on_dev --split labels/sched/split.json
uv run python scripts/calibrate.py --labels labels/sched/author_judged.jsonl --judge runs/sched_judge_v2_on_analysis --split labels/sched/split.json
uv run python scripts/freeze_sql.py --run sched_eval_calib --check
```

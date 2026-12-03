# 練習 E 參考解答：AI 排會建議（SCH）AI 層的一輪完整評測

> 狀態：PM 判定完成（2026-12-03）：**不上線**（[launch-decision.md](launch-decision.md)）。作者是寫這門課的 Claude（`claude-opus-5-5`），扮演 PM 做錯誤分析、寫判準與門檻、標註、判定，不是真人 PM。名錄、忙碌資料、請求與 gold **全部是合成的**（`data/scheduler/README.md`、`data/requests/README.md` 的 SCH 一節）。
> 評的是練習 C 的 PRD 所寫的 AI 層：後端先算好可行區段，模型把一句話轉成查詢條件、在區段裡挑 1～3 個候選並說明（`scripts/run_scheduler.py --context-mode candidates`）。

## 門檻檔的凍結紀錄

[launch-gates.md](launch-gates.md) 在任何 testset 實跑之前定稿，定稿後立刻記下：

| 項目 | 值 |
|---|---|
| sha256 | `ed511d1cec5d568c70e258bd69b4087081abfdecbd834d537cfd24f8cd6b0122` |
| 記錄時間 | 2026-12-03T04:29:34+08:00（`date`；檔案修改時間 04:29:29） |
| 記錄當下 | `ls runs/ \| grep -E '^sched_testset_\|^sched_judge_on_testset'` 沒有輸出 |
| 之後最早的 testset 輸出 | `runs/sched_testset_v1/raw` 04:29:57（`runs/sched_eval_decision/d10_stat.txt`） |

這份 README 比門檻檔晚寫完，所以雜湊寫在這裡不是自我參照。判定時用 `shasum -a 256 artifacts/practice-e/launch-gates.md` 核對（P-05）。

人讀標註 `runs/sched_eval_decision/pm_read_v2.jsonl`（v2 的 SCR-J4 全部 60 筆、SCR-J1 適用的 18 筆）在評審跑之前寫完：sha256 `5caeee225a1ac89d1c23e3e73f9145818e47ef998b025317d7232ee874fa2592`，修改時間 04:34:32，評審 v2 最早的 raw 04:35:52（P-07）。

## 流程與每一步的檔案

| 步驟 | 做什麼 | 檔案 | 模型呼叫 |
|---|---|---|---|
| 1. 開放式標註 | 讀 `runs/sched_analysis_v1` 的 40 筆（練習 C 跑的），每筆重組模型當時的情境對照，判通過與否、寫第一個出錯點 | `labels/sched/open_codes.csv`、[labels/sched/README.md](../../labels/sched/README.md) | 無 |
| 2. 失敗分類 | 8 個代碼歸成 SFM-01～SFM-06（SFM-06 依 PRD S7 預設）；次數由腳本算 | [taxonomy.md](taxonomy.md)、`scripts/sched_taxonomy.py`（`--check`） | 無 |
| 3. 判準 | 程式檢查 SCR-D1～D5、評審判斷 SCR-J1～J4，全部二元 | [criteria.md](criteria.md) | 無 |
| 4. 判準標註 | 作者對 40 筆標 SCR-J1～J4（評審跑之前），一致性由腳本核對 | `labels/sched/author.jsonl` | 無 |
| 5. 切分與合併 | dev 16／test 24（以請求為單位、依層、seed 20261208）；SCR-J2＋J3 合併成評審判的 SCR-J2 | `scripts/sched_split.py`（`--check`）、`labels/sched/split.json`；`scripts/merge_criteria.py --map`（新選項）→ `labels/sched/author_judged.jsonl` | 無 |
| 6. 評審 v1 → v2 | v1 只判 dev，看分歧改成 v2（例子只取 dev），定版後判全部 40 | `prompts/sched_judge_v1.md`、`prompts/sched_judge_v2.md`；`runs/sched_judge_v1_on_dev`、`runs/sched_judge_v2_on_analysis`；[judge-calibration.md](judge-calibration.md) | Sonnet 16＋40 |
| 7. prompt v2 與 PRD 修訂 | 依錯誤分析改 prompt（只改 prompt）；dev 健全性檢查兩輪 | `prompts/scheduler_v2.md`、[prd-revision.md](prd-revision.md)；`runs/sched_analysis_v2_devcheck`（第一輪草稿）、`runs/sched_analysis_v2_devcheck_fix` | Haiku 16＋2 |
| 8. 測試集檢查 | 覆蓋、防洩漏、gold 驗證；每題的主要 SFM | [testset-coverage.md](testset-coverage.md)、`labels/sched/testset_sfm.json`、`scripts/sched_testset_stats.py` | 無 |
| 9. 門檻 | 先寫門檻、記雜湊，再跑 testset | [launch-gates.md](launch-gates.md)；校準與分析的確定性輸出先凍結在 `runs/sched_eval_calib` | 無 |
| 10. testset 兩版 | v1、v2 × sched_testset_20 × 3 次；評分（長度、查詢條件） | `runs/sched_testset_v1`、`runs/sched_testset_v2` | Haiku 120 |
| 11. 人讀（評審前） | v2 全部 60 筆判 SCR-J4、適用的 18 筆判 SCR-J1 | `runs/sched_eval_decision/pm_read_v2.jsonl` | 無 |
| 12. 評審判全部輸出 | 評審 v2 判兩版共 120 筆（含確定性不通過的） | `runs/sched_judge_on_testset_v1`、`runs/sched_judge_on_testset_v2` | Sonnet 120 |
| 13. 比較與判定 | 逐題、穩定翻轉、McNemar、CI、按層與 SFM、成本；SCR-J2 移轉抽查 15 筆；照門檻判 | [version-comparison.md](version-comparison.md)、[launch-decision.md](launch-decision.md)；`scripts/sched_gate_check.py`；全部輸出凍結在 `runs/sched_eval_decision`（`d00`～`d10`、`pm_spotcheck_j2.jsonl`） | 無 |

呼叫合計：Sonnet 176 次（16＋40＋120）、Haiku 138 次（16＋2＋120），每一次都一次就拿到結構化輸出（raw 的 `_attempts` 都是 1）。等值成本合計約 $4.54（評審約 $4.28、功能約 $0.26；以 2026-11 官方價目為準，`claude -p` 回報的等值金額）。

## 關鍵數字（從凍結輸出抄）

| 項目 | 值 | 出處 |
|---|---|---|
| 錯誤分析：人判不通過 | 10/40（確定性檢查只抓到 1 筆，SA10） | `runs/sched_eval_calib/e01_taxonomy.txt` |
| 最多的兩類 | SFM-02 不實 4、SFM-03 不相干的提醒 4（第一出錯點）；含次要 5、7 | 同上 |
| 評審 v2 在 test 24 | SCR-J2 TPR 1.00、TNR 1.00（4 個負例）；SCR-J1、SCR-J4 test 沒有負例 | `e06_calib_judge_v2.txt` |
| testset 整體通過率 | v1 58.3%、v2 78.3%，差距 95% CI [+0.0%, +40.0%]，McNemar p＝0.070 | `runs/sched_eval_decision/d03_compare.txt` |
| 逐題類別 | improved 5、both_pass 10、both_fail 2、noise 2、regressed 1（ST06） | 同上 |
| SCR-J2 不通過 | v1 23/60 → v2 11/60 | `d08_breakdown.txt` |
| 透露忙碌（SCR-J4） | v1 1（ST19#r1）、v2 1（ST19#r2） | `d08`、`pm_read_v2.jsonl` |
| 確定性檢查／查詢條件 | 兩版都是 58/60、60/60 | `d01`、`d02` |
| v2 成本與延遲 | 每次嘗試 $0.00174、含評審的每次成功 $0.00222、含覆核 $0.1405；p95 13.5 秒 | `d00`、`d06` |
| 判定 | 不上線（SGATE-02、SGATE-04）；沒有這兩條也只到試點（SGATE-01、SGATE-08 SCR-J2） | [launch-decision.md](launch-decision.md) |

## 作者標註的揭露

- **標註者是作者**（寫這門課的 Claude），只有一位，沒有標註者間一致性。作者同時寫了 SCH 的 gold（練習 C 之前）、這份判準、評審 prompt、門檻與人讀標註；評審與人在每一個能對照的地方都一致（`d00`：SCR-J1 18/18、SCR-J4 同一筆；SCR-J2 抽查 15/15），這個一致有一部分是同源造成的，不能當成評審準確的證據。
- **人讀不是盲評**：讀 v2 的 60 筆時知道是 v2；抽查時知道評審判了通過。
- **作者讀過測試集**：開工讀規格時印出過 `sched_testset_20` 的 20 題與 gold，之後才寫 v2。v2 的每一條改動都對到錯誤分析集的 SA 編號（[prd-revision.md](prd-revision.md)），例句沒有用任何 ST 的句子（`sched_testset_stats.py` 的防洩漏數字）；但讀過本身無法撤銷。
- **v1 prompt 有一句幾乎就是 ST05**（「佐藤說他可以待到東京晚上七點」，練習 C 寫的），兩版都有，比較公平，但 ST05 不是沒看過的題（[testset-coverage.md](testset-coverage.md) 第 3 節）。練習 C 的 `sched_candidates.py` 也是看過三份請求集調到 0 problems 的。
- **門檻寫在看過 dev 健全性檢查與校準之後**：撰寫時已知 v2 在 dev 16 題的 p95 14.8 秒、B 級的負例下限 4 剛好等於 SCR-J2 的 test 負例數，門檻檔的檔頭與 SGATE-07 照實寫了。

## 和 NLB（Ch 28–33）那一輪的異同

| | NLB（一句話訂會議室） | 練習 E（SCH 的 AI 層） |
|---|---|---|
| 錯誤分析素材 | 100 筆（分層抽樣） | 40 筆（8 層 × 5） |
| 確定性檢查 vs 人判 | 98/100 vs 64/100 | 39/40 vs 30/40 |
| 第一大類 | FM-01 洩漏預約人（情境帶姓名） | SFM-02 不實、SFM-03 不相干的提醒；洩漏 0（情境不送忙碌） |
| 評審判準 | 五條合併成三條（CR-J1、J3、J5） | 四條合併成三條（SCR-J1、J2、J4） |
| 校準池 | 155 筆（補 v0 的 55 筆負例），dev 60／test 95 | 40 筆（沒有補負例，預算與情境不同），dev 16／test 24 |
| 評審 test 結果 | CR-J1 TPR 0.92 TNR 0.93；CR-J3 0.87／0.83；CR-J5 1.00／1.00 | SCR-J2 1.00／1.00（4 個負例）；另兩條沒有負例 |
| 量不出 TNR 的判準 | 沒有（都有 ≥ 12 個 test 負例） | SCR-J1、SCR-J4 → 門檻事先規定改用 PM 全讀 |
| v1 → v2 改了什麼 | prompt＋情境（free_slots，不送姓名），改善來源分不開 | **只改 prompt**，差異可以歸因 |
| 測試集 | 50 題，看著 FM 設計，每類 ≥ 3 題 | 20 題，練習 C 之前寫的，覆蓋不平均，這一輪沒有補題 |
| 結論 | 只開試點（GATE-03） | 不上線（SGATE-02 洩漏 1 筆、SGATE-04 退步 1 題） |
| 門檻本身的缺陷 | GATE-03 按原因次數算 | SGATE-04 按設計時的 SFM 算；P-06 的核對指令不會比對 |
| 錯誤分析沒抓到、測試集抓到的 | — | 「帶時段的打聽」：模型把共同空檔的空白歸給一個人（ST19） |

方法完全照 Part 7；差別在規模。規模小帶來三件事：判準要合併才能校準、兩條判準完全量不出 TNR（只能事先寫好由人讀）、20 題的差距 CI 寬到「上線」欄實際上要求 v2 明顯比較好。

## 重跑核對

在 `lab/` 底下（都不呼叫模型；評分會覆寫 `grades.jsonl`，內容相同）：

```bash
uv run python scripts/sched_taxonomy.py --check
uv run python scripts/sched_split.py --check
uv run python scripts/sched_gate_check.py --recorded-sha ed511d1cec5d568c70e258bd69b4087081abfdecbd834d537cfd24f8cd6b0122 --recorded-at 2026-12-03T04:29:34
# 兩個凍結目錄的全部輸出：照各自 MANIFEST.json 的 reproduce 指令重跑比對
uv run python -c "import json;print(json.load(open('runs/sched_eval_calib/MANIFEST.json'))['reproduce'])" | sh
uv run python -c "import json;print(json.load(open('runs/sched_eval_decision/MANIFEST.json'))['reproduce'])" | sh
```

模型輸出不要重新生成：判定用的是 `runs/` 裡凍結的那一次。你自己重跑會得到不同的輸出與略有不同的數字，這是正常的，教的是方法；重跑時要保留 NOW_NOTE（`run_scheduler.py` 預設），因為 `claude -p` 會注入執行當天的日期。

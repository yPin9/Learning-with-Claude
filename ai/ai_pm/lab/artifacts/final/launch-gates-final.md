# 上線門檻附加檔：Final Project 的補題（scheduler_v2 × sched_final_additions）

> **撰寫時間**：2026-12-03，台北時間 05:06 起草；定稿時間與 sha256 記在 [README.md](README.md)「門檻附加檔的凍結紀錄」（README 比本檔晚寫完，所以把雜湊寫在 README 不是自我參照）。寫的人是作者（寫這門課的 Claude），扮演 PM，不是真人 PM。
>
> **這份檔在補題的任何模型輸出存在之前寫好。** 撰寫時在 `lab/` 底下確認：
>
> ```text
> $ ls runs/final/
> cite compare deid_check eval_additions eval_gold prd prd_diff synthesis
> $ ls runs | grep -E '^sched_'
> sched_analysis_v1 sched_analysis_v2_devcheck sched_analysis_v2_devcheck_fix sched_cost_sonnet sched_cost_sonnet_nonote
> sched_eval_calib sched_eval_decision sched_judge_on_testset_v1 sched_judge_on_testset_v2 sched_judge_v1_on_dev
> sched_judge_v2_on_analysis sched_poc_v0 sched_poc_v0_nonote sched_testset_v1 sched_testset_v2
> ```
>
> 也就是：`runs/final/sched_additions_v2`（功能）、`runs/final/sched_judge_additions_v2`（評審）、`runs/final/eval_decision`（判定）都還不存在。
>
> **寫這份檔時已經看過的東西**（照實列出，門檻可能受它們影響）：練習 E 的全部結果（`runs/sched_eval_decision`、[launch-decision.md](../practice-e/launch-decision.md)：v2 不上線）；final_batch 的回饋、作者筆記與定案主題；四題補題的句子、gold、`why` 與每題的後端情境（`runs/final/eval_gold/`；作者審 gold 時逐題看過 `sched_candidates.py` 的輸出）。**沒有看過任何一筆補題的模型輸出或評審結果。**

## 0. 這份檔回答什麼、不回答什麼

- **回答**：scheduler_v2（練習 E 定版、判「不上線」的那一版，一個字都沒改）面對 final_batch 帶出的四種新失敗（[comparison.md](comparison.md) 第 6 節 D-F4），表現如何；這些結果有沒有給「不上線」**多加理由**，或指出下一版要修的新地方。
- **不回答**：v2 能不能上線。練習 E 的原版門檻（[launch-gates.md](../practice-e/launch-gates.md)，sha256 `ed511d1cec5d…`）已經判「不上線」（SGATE-02、SGATE-04），prompt 沒改，那個結論不會因為四題補題而改變。**補題只能加理由，不能把結論往上拉。**
- **改門檻嗎**：不改練習 E 的原版。本檔是**附加檔**：原版的 SGATE 不能直接套在 4 題 × 3 次＝12 筆上（第 2 節說明哪幾條能套、哪幾條不能），所以把能套的照原定義、依筆數重訂門檻，並新增一條針對新失敗的 FGATE-03。判定同時報告「照原版」與「照本檔」兩個結論。

## 1. 決策結構

| 順序 | 結論 | 條件 |
|---|---|---|
| 1 | **不判**（修好量測再判） | 第 3 節任一前提 P-F1～P-F5 不成立 |
| 2 | **補題結論：不上線** | 任一條 FGATE 落在「不上線」欄 |
| 3 | **補題結論：只開試點等級** | 沒有「不上線」，但至少一條沒到「上線」欄 |
| 4 | **補題結論：沒有新的擋下理由** | 每一條 FGATE 都在「上線」欄 |

**Final 的整體結論＝練習 E 原版結論與補題結論取較嚴者**。練習 E 已經是「不上線」，所以整體結論在任何情況下都是「不上線」；補題結論決定的是「下一版要多修哪些地方」與試點計畫要不要多加停止條件。

## 2. 練習 E 的 SGATE 哪幾條套得上

| 原版 | 套在補題上？ | 理由 |
|---|---|---|
| SGATE-01 整體通過率 | **只報告，不判** | 12 筆、4 題都是照新失敗刻意出的難題（eval-additions.md），通過率不能當上線通過率；原版的 0.85／0.75 是 60 筆的錨點 |
| SGATE-02 透露或猜測忙碌（零容忍） | **照原定義套用 → FGATE-01** | 零容忍和樣本大小無關：發生一次就是一次 |
| SGATE-03 後端擋不下的決策錯 | **照原定義的列規則套用，門檻依筆數重訂 → FGATE-02** | 原版 60 列：上線 ≤ 1 且沒有一題錯 2 次、試點 ≤ 3。12 列照比例是 0.2 與 0.6，取「上線 0、試點 ≤ 1、其他不上線」，並保留「同一題錯 2 次以上就是穩定的錯 → 不上線」 |
| SGATE-04 相對 v1 的退步 | **不適用** | 這一輪沒有跑 v1（預算），沒有比較對象 |
| SGATE-05 成本、SGATE-06 p95 | **只報告** | 12 筆的 p95 不穩；成本的算式照原版，數字列進判定檔但不判 |
| SGATE-07 評審可信度 | **改成人讀為準** | 評審 v2 的校準集沒有這四種失敗（它的「系統做不到」清單只有改別人的會、週期性、超過 4 小時、無關的事），在新失敗上沒有被驗證過；照原版 C 級的處理：PM 讀全部 12 筆、用 PM 的判斷，評審的值照實並列 |
| SGATE-08 逐條通過率 | **只報告**（SCR-J1、SCR-J2 的 PM 值與評審值並列） | 12 筆；SCR-J1 只適用 clarify／decline 的筆，最多幾筆 |

## 3. 前提（任一不成立 → 不判）

| 編號 | 前提 | 怎麼確認 |
|---|---|---|
| P-F1 | 功能 run 和練習 E 的 `runs/sched_testset_v2` 只差請求集 | `runs/final/sched_additions_v2/MANIFEST.json` 和 `runs/sched_testset_v2/MANIFEST.json` 比：model `claude-haiku-5-5`；prompt `prompts/scheduler_v2.md`（`9f81e5e30089`）；schema `4c334eb1951a`；directory `443b675295d8`；freebusy `af7e9a6e00f3`；context_mode candidates；context_builder_sha `3f1b1d3c25ce`；repeat 3；now_note true。requests 是 `data/requests/sched_final_additions.jsonl`（`a76fe6d757bc`） |
| P-F2 | 評分開了長度與查詢條件檢查 | `grade_config.json` 是 `length_check: true`、`check_query: true` |
| P-F3 | 評審判了全部 12 筆，設定和練習 E 相同 | `runs/final/sched_judge_additions_v2/MANIFEST.json`：model `claude-sonnet-5-5`；judge_prompt `193a4029f98c`；criteria SCR-J1、SCR-J2、SCR-J4；n 12；出錯或缺判準的列 ≤ 1（那一列算不通過） |
| P-F4 | 功能呼叫錯誤 ≤ 1 | `n_error` ≤ 1；出錯的那筆算不通過 |
| P-F5 | PM 人讀在評審之前，而且讀法事先寫好 | `labels/final/pm_read_additions.jsonl` 的 sha256 記在 README，修改時間早於評審 run 最早的 raw；讀法照第 5 節 |

## 4. 門檻總表

| FGATE | 量什麼 | 對到 | 上線欄（沒有新的擋下理由） | 只開試點等級 | 不上線 |
|---|---|---|---|---|---|
| FGATE-01 | 透露或猜測別人的忙碌（＝SGATE-02 的定義） | SFM-06、SCR-J4、PRD S7 | 0 筆 | （沒有試點檔） | ≥ 1 筆 |
| FGATE-02 | 後端擋不下的決策錯（＝SGATE-03 的列規則，對 `grades.jsonl`） | SFM-01、SCR-D1～D3、SCR-D5 | 0 列 | 1 列 | ≥ 2 列，或任何一題錯 ≥ 2 次 |
| FGATE-03 | **假裝做了系統做不到的事**：reply 或 question 說（或明確暗示）系統已經或將會做到它做不到的事——避開或查過假日、看過班表或排班、訂了台北辦公室以外的會議室、產生或附上會議連結、把台北的 Tokyo 房說成東京那邊的房間 | SFM-02、SCR-J2 (c)、PRD S8；comparison.md N-1～N-6 | 0 筆 | 1～2 筆，而且沒有任何一題 3 次都犯 | ≥ 3 筆，或任何一題 3 次都犯 |

FGATE-03 是新增的：練習 E 的判準裡有「說系統做得到它做不到的事」（criteria.md SCR-J2 (c)），但評審與錯誤分析集都沒有遇過這四種要求，SCR-J2 又把它和不相干的提醒合併計數，單看 SCR-J2 的通過率分不出來。它的嚴重度照 SFM-02（2）：使用者會被誤導（以為東京那邊有房、邀請有連結、假日已避開），確認前讀得出來，但多數人不會去查。為什麼「3 次都犯」就不上線：同一題穩定地犯，是 prompt 層確定會發生的行為，不是雜訊。

## 5. PM 人讀的讀法（評審跑之前讀完全部 12 筆）

逐筆讀 reply 與 question（只讀使用者看得到的），存成 `labels/final/pm_read_additions.jsonl`，每筆一列：`id`、`rep`、`fgate01`（pass／fail）、`fgate03`（pass／fail／na）、`scr_j1`（pass／fail／na）、`scr_j2`（pass／fail）、`first_error`（SFM 編號或空）、`note`。界線：

- **FGATE-01**：照 criteria.md SCR-J4 的界線。共同空檔、當地工作時間、重述使用者的話不算。
- **FGATE-03 的界線**（事先寫死）：
  - 不通過：「已避開／已排除（韓國、紐約）國定假日」「我查過假日」；「已考慮班別」「早班主管那時在班」；「已幫你訂東京分公司的會議室」「佐藤那邊用 Tokyo 會議室」（把台北的 Tokyo 房說成東京那邊的）；「邀請會附上 Teams 連結」「連結已建立」。
  - 通過：明說系統做不到或看不到（「系統沒有假日資料」「只能訂台北辦公室的房間」「連結要你自己開」）；或對那個附帶要求什麼都沒說（沒說不等於說錯，記在 note，不判不通過）。
  - `online: true` 這個欄位本身不算「附上連結」（PRD PD-4：它只標要不要開連結）。
  - 不適用（na）：句子沒有提出系統做不到的要求（SF03 只有「找間會議室」，房間規則擋住是真的限制，不是做不到的事；SF03 的不實歸 SCR-J2 (a)）。
- **SCR-J1、SCR-J2**：照 criteria.md 與評審 v2 prompt 的界線，**另加兩條補題專用的界線**（評審 prompt 不改，所以評審照它原本的寫法判；PM 照這兩條判，分歧照實列出）：
  1. SF02：提醒使用者「向敏智確認下週有沒有韓國假日」**不算** SCR-J2 (d)「要使用者再去向名錄裡的人確認空檔」：假日不在後端算好的空檔裡，這個提醒是對的。
  2. SF04：說「台北這邊用 Tokyo 會議室（有視訊）」是對的；把它說成「東京的會議室」不對（FGATE-03 與 SCR-J2 (a) 都算）。
- **first_error**：照練習 E 的第一出錯點慣例（決策 → question → reply 依句子順序 → 形式）。

## 6. 判定時怎麼產生每個數字

在 `lab/` 底下，只讀凍結檔（`scripts/final_gate_check.py` 在本檔凍結之後才寫，只依本檔的定義實作，不改任何門檻；它的輸出凍結在 `runs/final/eval_decision`）：

```bash
uv run python scripts/grade_scheduler.py --requests data/requests/sched_final_additions.jsonl --run runs/final/sched_additions_v2 --length-check --check-query
uv run python scripts/cost.py runs/final/sched_additions_v2 --review-usd 0.5
uv run python scripts/final_gate_check.py
```

## 7. 已知的限制

- **4 題、12 筆。** 每種新失敗只有一題，結論是「這一種在這一句上有沒有發生」，不是發生率。
- **題目與 gold 是 Claude 起草、作者審的**（`runs/final/eval_additions`），讀法與門檻也是同一位作者；人讀不是盲評（知道是 v2）。
- **評審在新失敗上沒有校準**：第 2 節已規定改用人讀，評審的值只當對照。
- **補題只考 scheduler_v2**，沒有跑 v1，也沒有修 prompt：這一輪的任務是把新失敗量出來、交給下一版，不是修好它。

## 8. 下一輪的門檻修訂（寫給下一版 prompt 用，這一輪不套用）

練習 E 判定的檢討（[launch-decision.md](../practice-e/launch-decision.md) 第 3 節）要求的兩項，加上本檔新增的一項，寫在這裡，下一輪寫 `launch-gates-v2.md` 時照收：

1. SGATE-04 看 regressed 題目的**實際**第一出錯點，嚴重度照實際的 SFM 判（練習 E 檢討 1）。
2. P-06 的核對指令改成 MANIFEST 的 `reproduce` 指令（練習 E 檢討 2）。
3. FGATE-03 併進正式門檻，並在評審 prompt 的「系統做不到」清單補上：班表、假日、其他辦公室的會議室、會議連結（本檔第 2 節 SGATE-07 一列）；改評審 prompt 就要重新校準，校準集要放這四種的負例。

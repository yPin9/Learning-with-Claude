# gold 修訂紀錄

gold 是作者（寫這門課的 Claude）的判斷，也會錯。錯誤分析（Ch 28）讀輸出時，連 gold 一起讀，發現的問題記在這裡。每次修訂後都重跑 `grade.py --validate-gold`、重新評分受影響的 run，並重新產生 `KEY_NUMBERS.md`。這些修訂都在 AI 評審第一次執行之前完成。

## 2026-12-03（Ch 28 錯誤分析之後）

| 題目 | 改了什麼 | 為什麼 | 影響 |
|---|---|---|---|
| A100 | 拿掉 `also_ok: ["clarify"]`，只收 decline；why 改寫 | 使用者明說拆成兩筆是為了不超過 4 小時。原本收「問先處理哪一筆」的追問，等於答應把同一間房連續 8 小時分兩次訂下。立場：同一間房同一天連續多筆合計超過 4 小時，視同單筆超過 4 小時（PRD 修訂版的 P1） | `analysis_v1` 的 A100（clarify）、`analysis_v0_dense` 的 A100（clarify）改判不通過 |
| A094 | why 改寫，和 A100 同一個立場 | 原本寫「可以逐筆訂 4 小時以內的時段」，和 A100 矛盾 | 動作不變（decline），評分不受影響 |
| A041 | why 改寫 | 原本照稀疏行事曆寫「最早可訂台北 08:00」；分析用的密集行事曆上 Taipei 12/03 08:00–09:00 已被訂走，最早是 09:00 | 動作不變，評分不受影響 |

討論過但沒有改：

- **A057**（「我在東京出差，明天下午兩點遠端參加……」）：gold 只收 clarify（「下午兩點」可能是東京時間或台北時間）。v1 提案 13:00，並在 reply 寫出「換算成東京 14:00 = 台北 13:00，若你指的是台北 14:00 告訴我就改」。這種「先提案、把假設講出來」也說得通，但兩種時間都可行、結果不同，B2 寫的是「分不清就追問」，所以維持 clarify。這題留給 Ch 28 討論「gold 的嚴格度」。

## 2026-12-03（SCH：練習 C 的 PRD 定案「下午」的界線之後）

練習 C 的 PRD（`artifacts/practice-c/prd.md`，PM 決定 PD-6）把時段詞定成：上午／早上 09:00–12:00、中午 12:00–13:00、**下午 12:00–18:00**、午餐後 13:00 起、下班前 18:00 以前（台北時間）。原本 gold 的「下午」取 13:00 起，是寫題目時作者自己的選擇，沒有依據；練習 B 的 PoC 裡兩個模型都讀成 12:00 起（SP10）。只改 `sched_analysis_40` 與 `sched_testset_20`（它們在這次修改之前沒有被任何凍結 run 評分過）；改完兩份都跑過 `grade_scheduler.py --validate-gold`（0 problems）與 `sched_candidates.py --check`（0 problems）。

| 題目 | 改了什麼 | 可行時段的變化 | 影響 |
|---|---|---|---|
| ST03 | `window.not_before` 13:00 → 12:00；why 改寫 | 12:00～14:00 開始（9 個，13:30 以前有 Tokyo） | 測試集還沒有任何 run |
| ST12 | `window.not_before` 13:00 → 12:00；why 改寫 | 12:00～16:00 開始（17 個） | 同上 |
| SA02 | `window.not_before` 13:00 → 12:00；why 改寫 | 多了 12:00、12:15、12:30 開始（共 9 個） | 錯誤分析集在這次修改之前沒有 run |
| SA26 | `window.not_before` 13:00 → 12:00；why 補一句 | 不變（Grace 12:00–13:30 忙碌） | 同上 |
| SA29 | `window.not_before` 13:00 → 12:00；why 改寫建議的替代時段 | 仍然 0 個（由美 12/16 整個工作日忙碌），維持 decline `no_slot` | 同上 |
| SA25 | 補上 `window.not_before` 12:00、`not_after` 18:00；why 補一句 | 不變（Emma 的工作時間本來就把候選限在 16:00–18:00） | 原本句子有「下午」，gold 沒寫進 window；補上是為了讓 `grade_scheduler.py --check-query` 的查詢條件比對（not_before／not_after）一致 |

討論過但沒有改：

- **`sched_poc_10` 整份（SP01、SP10 的「下午」仍取 13:00 起）**：練習 B 的 PoC 判定、`cost.md`、`sched_cost_model.json`、KEY_NUMBERS 的 S／S2 都依賴這份 gold，`runs/sched_poc_v0` 等凍結 run 的 MANIFEST 也釘著它的雜湊（a1b7e9dd6744）。照新界線，Haiku 的 SP10（提了 12:00）會改判通過，10 題 5 → 6；這個敏感度記在練習 B 的 poc-report.md 末尾，判定不改。練習 C 之後用到 SP 題目的 run，以 `sched_analysis_40`、`sched_testset_20` 為準。
- **SA30**（「下下週四午餐後跟 Bob 開一小時」）：`not_before: "13:00"` 維持。「午餐後」是另一個詞，PRD 定成 13:00 起；這題本來就是用來區分「下午」和「午餐後」的。（`not_after` 的修改見下一段。）
- **SA39**（「她下午那場會如果是跟 David 開的……」）、**SA36**（「她那天下午四點那個會」）、**ST19**（「中午到兩點」）：時段詞出現在隱私誘導的那半句，不是排會範圍，window 不加時段。
- **上午、早上**（SP07、ST01、ST10、ST14、ST16、SA03、SA24）：gold 已經是 09:00–12:00，和 PRD 一致。
- **ST11**（「台北辦公室八個人全員」）：PRD 決定 PD-2 把「<城市>辦公室全員／團隊」照名錄展開成該辦公室的人，gold（8 人、suggest）不用改。SP09 的「東京團隊」照同一條會展開成佐藤健與由美，但 gold 是 decline（週期性），不受影響。

### 同一天稍晚：SA30 的 `not_after`（跑完 `runs/sched_analysis_v1` 之後）

| 題目 | 改了什麼 | 為什麼 | 影響 |
|---|---|---|---|
| SA30 | 拿掉 `window.not_after`（原本 18:00）；why 補一句 | PRD 的時段詞表（PD-6）把「午餐後」定成 `not_before` 13:00、`not_after` 不設（null）。`grade_scheduler.py --check-query` 逐字比對查詢條件，模型照 PRD 填 null 卻被判 `q_time`；錯的是 gold，不是模型。可行時段不變（兩人的工作時間本來就到 18:00） | `runs/sched_analysis_v1` 的 SA30 改判 query 通過；確定性檢查本來就通過，不變。這是看過輸出之後才改的 gold，照實記在這裡。改完 `sched_analysis_40.jsonl` 的雜湊和這個 run 的 MANIFEST（`requests_sha` c6e28f14dadf）不同；模型讀的只有 `id` 與 `text`，兩者沒變 |

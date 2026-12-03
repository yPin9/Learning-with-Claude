# 執行紀錄（run log）：Final Project

> 狀態：PM 維護（2026-12-03）。格式照 `skills/pm-workflow/SKILL.md` 第 4 節；站的編號見 [stage-contracts.md](../stage-contracts.md)。這一輪是實際跑的時候寫的（不是回填）。
> 每一列的 run 欄都指到 `runs/final/` 底下存在的目錄；配方 P 的 MANIFEST 記 `skill_calls`（stream-json 裡實際的 Skill 工具呼叫）、`permission_denials`、`workdir_files_before`（工作目錄裡有哪些檔，可以核對原始回饋與代號表沒有進去）。
> 不併進 [run-log.md](../run-log.md) 的主表：那張是 Part 1–5 的 NLB 與練習 B；練習 C 的列在 practice-c/README.md，這裡同理。
> 配方 P 一律在 `/tmp/lab/aipm/final/work/<站>/` 的暫存專案跑：`.claude/skills/` 只放那一站需要的 SKILL.md（這幾個 skill 都沒有 templates），要跑腳本的站把**需要的那幾支確定性腳本**複製進暫存專案的 `scripts/`，讓 `--allowedTools "Bash(uv run python scripts/*)"` 照字面成立；`run_scheduler.py`、`judge.py` 這類會呼叫模型的腳本從來不放進去，所以放行規則碰不到它們。

## 紀錄

| # | 日期 | run | 站 | 輸入批次（去識別） | skill 與版本 | 產物 | 人工修改與理由 | 採用 |
|---|---|---|---|---|---|---|---|---|
| F1 | 2026-12-03 | `runs/final/deid_check` | ST-01 | final_batch（是） | 無（腳本） | `deid.py --check`：確定殘留 0、疑似 0 | PM 通讀 deid 版，FB-126 的間接線索判斷放行（[review.md](review.md) 第 1 節） | 是 |
| F2 | 2026-12-03 | `runs/final/synthesis` | ST-02 | final_batch（是） | pm-workflow 1.0.0（判站）＋pm-feedback-synthesis 1.1.0 | 主題表草稿 → [themes.md](themes.md) | review.md 第 2 節第 1～10 條：R3 是產品規則不是租戶設定（產品知識）×1；主題拆分 ×1；支持清單移動 ×2；注意欄補資料來源與範圍 ×3；編號 ×1 | 是 |
| F3 | 2026-12-03 | `runs/final/cite` | ST-03 | final_batch（是） | 無（腳本） | 草稿與定案的 `trace.py cite`：都是 OK 15、FAIL 0 | — | 是 |
| F4 | 2026-12-03 | `runs/final/compare` | ST-03 之後的跨批比較（不屬於單一站） | final_batch（是）＋練習 A～C 的定案產物 | pm-workflow 1.0.0（pm-feedback-synthesis、pm-problem-framing 有裝，Claude 沒有叫用） | [comparison.md](comparison.md) | review.md 第 3 節：H-01 推翻 → 動搖 ×1；加 PM 的決定 D-F1～D-F6；選 4 種失敗出題 | 部分 |
| F5 | 2026-12-03 | `runs/final/prd` | ST-07 | 練習 C 的 PRD＋F2、F4 的定案 | pm-workflow 1.0.0＋pm-prd 1.0.0 | [prd.md](prd.md) v1.2 | review.md 第 4 節：標題版本號 ×1；複製後的相對連結 ×3 處；檔頭來歷 ×1。Claude 有 3 次 permission_denials（想用 grep、python3 數表格欄位） | 是 |
| F6 | 2026-12-03 | `runs/final/prd_diff` | ST-07 | — | 無（腳本） | v1.0 → Claude 的 v1.2 → 定案的 diff | 差異全在允許的節 | 是 |
| F7 | 2026-12-03 | `runs/final/eval_additions` | ST-11 | F4 的定案＋練習 E 的分類與判準＋合成的名錄、忙碌資料、兩份請求集 | pm-workflow 1.0.0＋pm-eval 1.0.0 | `data/requests/sched_final_additions.jsonl`、`labels/final/additions_sfm.json`、[eval-additions.md](eval-additions.md) | review.md 第 5 節：標註檔搬位置 ×1；五個不確定的 gold 由 PM 決定並寫成事前界線。7 次 permission_denials（cd、python3、管線）；最後回覆是英文 | 是 |
| F8 | 2026-12-03 | `runs/final/eval_gold` | ST-11 | — | 無（腳本） | gold 驗證 0 problems、情境核對 0 problems、防洩漏最高 0.195／0.122 | — | 是 |
| F9 | 2026-12-03 | （無模型呼叫）→ [launch-gates-final.md](launch-gates-final.md) | ST-11 | — | pm-eval 1.0.0 的做法，PM 手寫 | 門檻附加檔，sha256 `a67f6360ffae…`（05:07:36，任何補題輸出之前） | — | 是 |
| F10 | 2026-12-03 | `runs/final/sched_additions_v2` | ST-11 | sched_final_additions（合成請求，不含回饋） | 無（配方 F，`prompts/scheduler_v2.md`，candidates 情境，NOW_NOTE） | 12 筆功能輸出（Haiku 12 次） | 沒有人工修改輸出 | 是 |
| F11 | 2026-12-03 | （無模型呼叫）→ `labels/final/pm_read_additions.jsonl` | ST-11 | — | — | PM 人讀 12 筆（評審之前，sha256 `d736a26c5c25…`） | — | 是 |
| F12 | 2026-12-03 | `runs/final/sched_judge_additions_v2` | ST-11 | 同 F10 | 無（`judge.py`，`prompts/sched_judge_v2.md`） | 評審 12 筆（Sonnet 12 次） | 和 PM 分歧 3 筆，照門檻檔以人讀為準 | 部分（只當對照） |
| F13 | 2026-12-03 | `runs/final/eval_decision` | ST-11 | — | 無（腳本：`final_gate_check.py`、`cost.py`、`grade_scheduler.py`） | [launch-decision-final.md](launch-decision-final.md)：不上線（FGATE-03） | — | 是 |
| F14 | 2026-12-03 | `runs/final/pilot` | ST-10 | 練習 D 的試點計畫＋F4、F5、F13 的定案 | pm-workflow 1.0.0＋pm-launch-pack 1.0.0 | [pilot-plan.md](pilot-plan.md) v1.1 | review.md 第 6 節：標題與檔頭 ×1；複製後的相對連結 ×3 種；待決的 V-4、V-5、Q27 期限由 PM 當場決定 | 是 |
| F15 | 2026-12-03 | `runs/final/pilot_diff` | ST-10 | — | 無（腳本） | v1.0 → v1.1 → 定案的 diff | — | 是 |
| F16 | 2026-12-03 | `runs/final/upstream` | ST-12 前置 | — | 無（腳本） | cite ×2、`final_chain.py`、NLB 的 `trace.py chain`，全綠 | — | 是 |
| F17 | 2026-12-03 | `runs/final/case_study` | ST-12 | 上面全部的定案與凍結輸出（照 LAB 路徑複製 40 檔） | pm-workflow 1.0.0＋pm-case-study 1.0.0 | [case-study.md](case-study.md)、[evidence-index.md](evidence-index.md) | 見 review.md 第 7 節 | 是 |
| F18 | 2026-12-03 | `runs/final/claim_check` | ST-12 | 案例、索引與索引指到的 26 個產物 | 無（pm-case-study 第三節的做法，配方 P 只開 Read） | 逐條審查結果 | 見 review.md 第 7 節 | 見 review.md |
| F19 | 2026-12-03 | `runs/final/evidence` | ST-12 | — | 無（腳本） | 最後一次 `trace.py evidence`＋`final_chain.py`＋案例與索引的 sha | — | 是 |
| F20 | 2026-12-03 | `runs/final/coldread` | ST-08 | PRD v1.2 定稿（只給這一份） | 無（pm-prd 第四節的做法，配方 P 只開 Read） | 冷讀紀錄：19 處 → 改 PRD 9／待決 6／不做 4 | [review.md](review.md) 第 8 節；PRD 加「v1.2（冷讀後）」一列與 Q28；案例 C13、C47 跟著改 | 是 |
| F21 | 2026-12-03 | `runs/final/upstream`、`runs/final/prd_diff`、`runs/final/pilot_diff`、`runs/final/calls`、`runs/final/evidence` | ST-12 | — | 無（腳本） | 冷讀後 PRD 與案例改過，這五個確定性 run 用 `--force` 重新凍結（更正第 F16、F19 列的輸出內容；舊輸出沒有保留） | upstream 多了 `final_chain_control.txt`（故意改錯的對照組） | 是 |

## 從這份 run log 看 skill 該改什麼（照 pm-workflow 第 5 節；這一輪只記訊號，沒有改 skill）

| 訊號 | 出現在 | 建議改哪個 skill | 為什麼這一輪不改 |
|---|---|---|---|
| 「複製上一版產物到新目錄再修訂」之後，標題版本號沒改、相對連結指錯 | F5、F14（兩次） | pm-prd 第 10 節、pm-launch-pack：加一條「修訂一份舊檔時：標題與檔頭的版本號一起改；檔案換目錄時，相對連結指回原目錄」 | skill 是全課共用的參考版本，改它要照 pm-workflow 第 5 節同一批輸入新舊各跑一次比較，預算不夠；兩次是同一種人工修改，下一輪優先處理 |
| Claude 想用 `grep`、`python3`、`cd`、管線做檢查，被放行規則擋下 | F5（3 次）、F7（7 次） | pm-prd、pm-eval 的「檢查」一節：寫明可用的只有 `uv run python scripts/*` 單獨執行，表格欄數這類檢查要用專案裡的腳本 | 擋下是預期的（窄放行規則在做事），代價只是多幾輪；不影響產物 |
| 比較站沒有對應的 skill（pm-workflow 只判了位置，沒有站合約） | F4 | pm-workflow：在站表加「跨批比較」這一步（新批次進來、ST-03 之後、決定下游重走哪幾站之前），唯一輸出是比較檔與 PM 的決定 | 改 router 要改 stage-contracts.md，那是 Ch 21 的定案產物 |

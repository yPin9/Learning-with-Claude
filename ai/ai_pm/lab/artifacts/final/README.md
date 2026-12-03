# Final Project 參考解答：AI 排會建議，從新一批回饋到 go/no-go

> 狀態：PM 完成（2026-12-03）。作者是寫這門課的 Claude（`claude-opus-5-5`），扮演 PM 審查 Claude 的草稿並定案，不是真人 PM。回饋、名錄、忙碌資料、請求與 gold **全部是合成的**（`data/feedback/README.md`、`data/scheduler/README.md`、`data/requests/README.md`）。
> 情境：練習 A～E 用 batch2 一路做到 scheduler_v2 判「不上線」；另一群租戶的回饋 final_batch（FB-101～FB-130）進來，用 `skills/` 的 pm-* skills 依 pm-workflow 的站序重走一輪。每一站的 Claude 輸出凍結在 `runs/final/<站名>/`，人改了什麼在 [review.md](review.md)，執行紀錄在 [run-log.md](run-log.md)。

## 產物

| 檔案 | 站 | 內容 |
|---|---|---|
| [themes.md](themes.md) | ST-02／03 | FTH-01～FTH-07（cite OK 15、FAIL 0） |
| [comparison.md](comparison.md) | ST-03 之後 | 和練習 A 的主題對照、新需求 N-1～N-8、假設 H-01～H-17 的支持／動搖／推翻、「表單是瓶頸」（C-9）的檢驗、PM 的決定 D-F1～D-F6 |
| [prd.md](prd.md) | ST-07／08 | 練習 C 的 PRD 修訂成 v1.2：只改檔頭、第 1 節「不在這一案」、2.3（C-9 狀態、新增 C-10）、8.2（Q22～Q28）、修訂紀錄；冷讀一輪（`runs/final/coldread`，19 處）後補過一次 |
| [eval-additions.md](eval-additions.md) | ST-11 | 補題 SF01～SF04（`data/requests/sched_final_additions.jsonl`，gold 驗證 0 problems）與結果 |
| [launch-gates-final.md](launch-gates-final.md) | ST-11 | 門檻附加檔：哪幾條 SGATE 套得上、FGATE-01～03、人讀的讀法；在任何補題輸出之前凍結 |
| [launch-decision-final.md](launch-decision-final.md) | ST-11 | 判定：**不上線**（練習 E 原版不變；補題多了 FGATE-03） |
| [pilot-plan.md](pilot-plan.md) | ST-10 | 練習 D 的試點計畫修訂成 v1.1：C-10 事前篩、新的抽讀項目與停止條件 |
| [case-study.md](case-study.md)、[evidence-index.md](evidence-index.md) | ST-12 | 一頁案例（C1～C47）與證據索引（EV-01～EV-88） |
| [review.md](review.md) | 全部 | 每一站人改了什麼、為什麼 |
| [run-log.md](run-log.md) | 全部 | F1～F21，與「從 run log 看 skill 該改什麼」 |

新增的資料、標註與腳本：`data/requests/sched_final_additions.jsonl`、`labels/final/additions_sfm.json`、`labels/final/pm_read_additions.jsonl`、`scripts/final_gate_check.py`（`--check`、`--stat`、`--calls`）、`scripts/final_chain.py`（Final 的 SCH 編號鏈）。

## 驗收清單

| 項目 | 結果 | 出處 |
|---|---|---|
| 去識別（G-資料） | `deid.py --check`：確定殘留 0、疑似 0；PM 通讀 | `runs/final/deid_check/deid_check.txt` |
| `trace.py cite` 全綠 | 主題表 OK 15、FAIL 0；比較檔 OK 40、FAIL 0 | `runs/final/upstream/cite_themes.txt`、`cite_comparison.txt` |
| chain 全綠 | **這一項由 `scripts/final_chain.py` 達成，不是 `trace.py chain`**：`scripts/final_chain.py`（SCH 的編號鏈：FB → FTH → H／N／D-F → PRD v1.2 的 C-10、Q22～Q27 與第 9 節逐字對應 → SF／SFM → FGATE／SGATE → 試點）OK 43、FAIL 0；故意改錯的對照組（副本改一個 FTH 編號、一個 Q 編號）FAIL 7（`runs/final/upstream/final_chain_control.txt`）。NLB 的 `trace.py chain` OK 51、FAIL 0（只確認課程上游沒被改壞；它讀不了 SCH 的產物，見下面「已知限制」） | `runs/final/upstream/final_chain.txt`、`final_chain_control.txt`、`chain_nlb.txt`；`runs/final/evidence/final_chain.txt` |
| `trace.py evidence` 全綠 | 宣稱 47（數字類 27）、證據 88；OK 132、WARN 3、FAIL 0（WARN 的理由在案例檔尾） | `runs/final/evidence/evidence.txt` |
| 逐條審查 | 支持 41、部分支持 6、不支持 0；六條全部採用、改宣稱（之後因補做冷讀又改了 C13、C47，這兩條沒有再審） | `runs/final/claim_check/result.txt`；案例檔尾 |
| 評測 | 補 4 題（gold 驗證 0 problems、防洩漏最高 0.195），scheduler_v2 × 3 次（Haiku 12）＋評審（Sonnet 12）；確定性 12/12、查詢條件 12/12；整體通過 PM 人讀 8/12、評審 11/12（只報告） | `runs/final/eval_gold/`、`runs/final/eval_decision/f00_gate_check.txt`、`f02_grade.txt` |
| 門檻與結論 | 原版（練習 E）：不上線；附加檔：FGATE-01 0、FGATE-02 0、FGATE-03 4 筆（SF04 三次都犯）→ 不上線；敏感度（SF04 的連結說法視為規格歧義）→ 只開試點等級；**整體：不上線** | [launch-decision-final.md](launch-decision-final.md)；`f00_gate_check.txt` |
| 案例與證據索引 | 六段、誠實清單每項至少一條宣稱 | [case-study.md](case-study.md)、[evidence-index.md](evidence-index.md) |

## 門檻附加檔的凍結紀錄

[launch-gates-final.md](launch-gates-final.md) 在任何補題輸出之前定稿，定稿後立刻記下：

| 項目 | 值 |
|---|---|
| sha256 | `a67f6360ffaefdecc4506354fefac580ca93af4c5163939f7f6cdc5adcb6d906` |
| 記錄時間 | 2026-12-03T05:07:36+08:00（檔案修改時間 05:07:32） |
| 記錄當下 `ls runs/final/` | `cite compare deid_check eval_additions eval_gold prd prd_diff synthesis`（沒有 `sched_additions_v2`、`sched_judge_additions_v2`、`eval_decision`） |
| 之後最早的補題輸出 | `runs/final/sched_additions_v2/raw` 05:07:46（`runs/final/eval_decision/f03_stat.txt`） |
| PM 人讀（評審之前） | `labels/final/pm_read_additions.jsonl` sha256 `d736a26c5c25b967db0cfaf396e9e4471eb1de49069e78b65ea71d125cabb7dc`，修改時間 05:09:08；評審最早的 raw 05:09:18 |

這份 README 比門檻檔晚寫完，所以雜湊寫在這裡不是自我參照。`scripts/final_gate_check.py` 的前提一節會核對兩個雜湊。

## 模型呼叫（`runs/final/calls/calls.txt`）

| 種類 | 次數（上限） | 等值金額 |
|---|---|---|
| 配方 P（PM 工作，`claude-opus-5-5`） | 8（10） | $11.93 |
| 配方 F 功能（`claude-haiku-5-5`，scheduler_v2） | 12（15） | $0.0286 |
| 評審（`claude-sonnet-5-5`，sched_judge_v2） | 12（15） | $0.3338 |

每一次都一次就成功（raw 的 `_attempts` 都是 1，配方 P 的 `is_error` 都是 false）。金額以 2026-11 官方價目為準，是 `claude -p` 回報的等值金額。配方 P 的做法：每一站在 `/tmp` 的暫存專案跑，`.claude/skills/` 只放那一站要的 SKILL.md；要跑腳本的站把需要的確定性腳本複製進暫存專案的 `scripts/`（放行規則 `Bash(uv run python scripts/*)` 照字面成立，碰不到會呼叫模型的腳本）；逐條審查與冷讀只開 Read。全部用 `stream-json --verbose`，MANIFEST 的 `skill_calls` 是 stream-json 裡實際的 Skill 工具呼叫，六個有 skill 的站都先叫 pm-workflow 判站、再叫那一站的 skill（比較站只叫了 pm-workflow）。

## 整合了全課哪些核心概念

核心概念取每章的主要概念（Ch 0～Ch 35，選修 Ch 36～39 不算），共 39 項。「用在哪一站」寫實際用到的地方；沒用到的照實寫理由。

| # | 概念（章） | 用在哪一站 | 用到 |
|---|---|---|---|
| 1 | 兩種配方與隔離旗標（Ch 0） | 全部：配方 F 跑功能與評審、配方 P 跑 PM 工作 | 是 |
| 2 | `claude -p` 注入執行日期，功能與評審一律加 NOW_NOTE（Ch 0、7） | ST-11：`sched_additions_v2` 的 MANIFEST `now_note: true`、`cli_injected_date` | 是 |
| 3 | 非互動模式的權限：acceptEdits＋窄放行規則（Ch 0、21） | 全部配方 P 的站；10 次 permission_denials 都是窄規則擋下的預期行為 | 是 |
| 4 | 人負責目標、取捨與驗收，AI 負責草稿（Ch 1） | 每一站都有 Claude 草稿與 review.md 的人改紀錄 | 是 |
| 5 | 合成資料的誠實標示（Ch 2） | 每份產物的檔頭；案例的誠實清單 | 是 |
| 6 | 去識別與貼上前檢查（Ch 3） | ST-01：`deid.py --check`、通讀；原始檔與代號表不進工作目錄 | 是 |
| 7 | 回饋整理：觀察、主題、需求句、不放大單則（Ch 4） | ST-02：pm-feedback-synthesis 1.1.0 | 是 |
| 8 | 回到原始資料核對（cite）；腳本全綠不代表主題切得對（Ch 5） | ST-03：cite 全綠，PM 仍改 10 處 | 是 |
| 9 | 起點卡與一頁需求（Ch 6） | 沒有重寫：D-F1 決定不併進 PRB-01、不重走 ST-04 | 否 |
| 10 | 能力邊界換成產品風險（Ch 7） | ST-11：模型（與評審）用自己的知識補系統沒有的資料（SF02），規格歧義變成模型行為（SF04） | 是 |
| 11 | 文字型 PoC 與事前門檻（Ch 8） | 沒有重做 PoC（AI 層的 PoC 在練習 B） | 否 |
| 12 | 每次成功任務成本（Ch 9） | ST-11：`cost.py`，只報告（12 筆） | 是 |
| 13 | 資料分級：只送 free/busy（Ch 10） | 比較與 PRD Q22：班表、課表是新的資料來源，要重做分級 | 是 |
| 14 | 可行性 × 價值、有條件 go（Ch 11） | PRD 2.3 新增 C-10：AI 層的價值前提只在一部分租戶成立 | 是 |
| 15 | 觀察與推論分開、矛盾時寫成待驗證（Ch 12） | 比較站：假設逐條判支持／動搖／推翻，H-01 由推翻改判動搖 | 是 |
| 16 | 擴散交給 Claude，收斂留給人（Ch 13） | 比較站：Claude 列 9 種失敗與多條建議，PM 的 D-F1～D-F6 收斂 | 是 |
| 17 | 排序（RICE、MoSCoW）與盲點（Ch 14） | 沒有重排；只記下 OPT-B 的使用者價值分數對新租戶動搖（H-15） | 否 |
| 18 | 最危險的假設與最小驗證（Ch 15） | 比較站第 4 節檢驗 C-9「表單是瓶頸」；試點 v1.1 的盤點問卷 | 是 |
| 19 | AI 功能的 PRD、修訂要有日期與版本（Ch 16） | ST-07：v1.2，只改有新證據的地方，差異凍結 | 是 |
| 20 | 驗收情境（Ch 17） | 沒有改 acceptance.md（S 規則沒改） | 否 |
| 21 | 指標字典（Ch 18） | 沒有（SCH 的 PRD 本來就沒有指標字典，練習 C 已記為缺口） | 否 |
| 22 | 事件規格：每個要觀測的條件都要指得到事件（Ch 19） | ST-10：試點 v1.1 的 V-3 指出「不在班被回報」沒有事件 | 是 |
| 23 | 冷讀：全新 context、只給文件、三桶處理（Ch 20） | ST-08：PRD v1.2 冷讀一輪（`runs/final/coldread`，19 處分成改 PRD 9／待決 6／不做 4，review.md 第 8 節）；只讀一輪，修完沒有再讀 | 是 |
| 24 | 站、唯一輸出、閘門與 router skill（Ch 21） | 全部：pm-workflow 在六個站都先判站 | 是 |
| 25 | run log 與 skill 版本管理（Ch 22） | [run-log.md](run-log.md) F1～F21 與 skill 該改的訊號 | 是 |
| 26 | 可點擊原型（Ch 23） | 沒有做（Final 不要求） | 否 |
| 27 | 分享權限與設計回饋（Ch 24） | 沒有 | 否 |
| 28 | 工程交付文件（Ch 25） | 沒有更新（練習 D 的 handoff 不動） | 否 |
| 29 | 一頁商業提案（Ch 26） | 沒有重算；案例 C37 照實寫「這一輪不知道」 | 否 |
| 30 | 試點計畫：事前寫門檻與停止條件（Ch 27） | ST-10：v1.1 的出口條件 6、兩條停止條件，在任何試點資料之前凍結 | 是 |
| 31 | 讀真實輸出、第一出錯點（Ch 28） | ST-11：PM 在評審之前讀全部 12 筆，記 first_error | 是 |
| 32 | 失敗分類與二元判準、嚴重度（Ch 29） | ST-11：補題對到 SFM；FGATE-03 是二元、照 SFM-02 的嚴重度 | 是 |
| 33 | 測試集：不和錯誤分析集重疊、防洩漏、gold 驗證（Ch 30） | ST-11：`sched_final_additions` 新檔、兩次防洩漏、`--validate-gold` 0 problems | 是 |
| 34 | 評審校準：沒校準過的判準不能單獨當證據（Ch 31） | ST-11：SGATE-07 改人讀為準；評審偏寬 3 筆 | 是 |
| 35 | 版本比較時設定只差一件事；看過的題不能再當測試集（Ch 32） | ST-11：P-F1 用 MANIFEST 核對和練習 E 的 v2 run 只差請求集；判定第 4 節第 6 點 | 是 |
| 36 | 事前門檻、記雜湊、結果不好看也照判；要改另立新檔（Ch 33） | ST-11：門檻附加檔先凍結；敏感度分析不改界線；兩個結論都報告 | 是 |
| 37 | 上線後觀測：抽樣複評、新失敗補進測試集（Ch 33） | ST-10：影子模式的抽讀項目；ST-11：新失敗補成 SF01～SF04 | 是 |
| 38 | 一頁案例、證據索引、修宣稱不修證據（Ch 34） | ST-12：`trace.py evidence`、逐條審查後改 6 條宣稱 | 是 |
| 39 | 展示稿與 30 天計畫（Ch 35） | 沒有做（Final 的驗收不含） | 否 |

**用到 29／39 項（74%）**。其中第 22 項（事件規格：試點 V-3 指出「不在班被回報」沒有事件）與第 35 項（版本比較：P-F1 只核對了設定一致，沒有做兩版比較）用得比較淺；嚴格不算這兩項是 27／39（69%），照實寫在這裡讓讀者自己判斷。沒用到的 10 項集中在 Part 6 的原型與交付（Ch 23～26）和 Part 4 的驗收、指標（Ch 17、18），原因都一樣：這批回饋沒有改到 S 規則與原型範圍（PRD v1.2 只動範圍、上線條件與待解問題），D-F1 決定不重走上游，所以那些站的唯一輸出沒有過期。

## 已知限制

- **`trace.py chain` 讀不了 SCH 的產物**：它要 insights.md、metrics.md、events.md，需求編號是兩位數的 REQ-nn（練習 C 的 README 已記）。所以 Final 的 chain 用另寫的 `scripts/final_chain.py`，NLB 的 `trace.py chain` 只當「上游沒被改壞」的確認。
- **4 題 × 3 次**只回答「這一句會不會發生」，量不出發生率；題目、門檻、人讀與判定都出自同一位作者，人讀不是盲評。
- 作者在審主題之前讀過 final_batch 的作者筆記（review.md 開頭）。
- PRD v1.2 只冷讀一輪，修完沒有再讀；試點計畫 v1.1 沒有重跑樣本數腳本；逐條審查之後補改的 C13、C47 沒有再送審。

## 重跑核對

在 `lab/` 底下（都不呼叫模型；`grade_scheduler.py` 會覆寫 `grades.jsonl`，內容相同）：

```bash
uv run python scripts/deid.py --check data/feedback/deid/final_batch.csv
uv run python scripts/trace.py cite artifacts/final/themes.md --csv data/feedback/deid/final_batch.csv
uv run python scripts/trace.py cite artifacts/final/comparison.md --csv data/feedback/deid/final_batch.csv
uv run python scripts/final_chain.py
uv run python scripts/grade_scheduler.py --requests data/requests/sched_final_additions.jsonl --validate-gold
uv run python scripts/grade_scheduler.py --requests data/requests/sched_final_additions.jsonl --run runs/final/sched_additions_v2 --length-check --check-query
uv run python scripts/final_gate_check.py --check
uv run python scripts/trace.py evidence --case artifacts/final/case-study.md --index artifacts/final/evidence-index.md
```

模型輸出不要重新生成：判定用的是 `runs/final/` 裡凍結的那一次。自己重跑會得到不同的輸出與略有不同的數字，這是正常的；重跑功能與評審時要保留 NOW_NOTE（`run_scheduler.py` 預設、`judge.py` 一律加）。

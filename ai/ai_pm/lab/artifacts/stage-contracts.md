# 階段合約表：從回饋到上線決策（Ch 21）

> 狀態：PM 定案（2026-12-03，Ch 21）。寫的人是作者（寫這門課的 Claude）扮演 PM，依 Part 1–4 已經跑過的流程與參考產物整理，**沒有模型呼叫**；Part 6–8 的站依課程規格先寫合約，寫這張表時產物還沒做出來的標「尚未產出」。
> 用途：把 Part 1–7 的工作流拆成站，每站只有一個交給下一站的輸出。pm-* skills（`skills/`）照這張表分工，router 是 `skills/pm-workflow/SKILL.md`；每跑一次記一列 [run-log.md](run-log.md)。
> PRD 以 v1.0 為準（[prd.md](prd.md) 第 1–9 節）。

## 怎麼讀

- **唯一輸出**：下一站只讀這一份。站內還有中間產物（例如洞察卡、方案比較），列在「站內」欄，但下一站的合約不依賴它們。
- **檢查**：`scripts/` 的子命令是確定性的，exit 0 才算過；沒有腳本的寫人工檢查清單。檢查沒過不交給下一站。
- **失敗時回哪站**：檢查沒過、或人審時發現問題的根源在上游，就回到那一站重做，**不在下游補洞**（例如主題切錯，不在一頁需求裡繞過去）。
- **人負責的決定**：這一欄是 AI 不能替代的部分。凡是有 Claude 草稿的站，人改了什麼另寫審查紀錄（`*-review.md` 或產物末尾的「審查紀錄」），不算第二個輸出。
- 指令都在 `lab/` 底下跑。

## 總表

| 站 | 名稱 | skill | 唯一輸出 | 閘門 |
|---|---|---|---|---|
| ST-01 | 去識別 | pm-deidentify | `data/feedback/deid/<批次>.csv` | 是：貼上前檢查 |
| ST-02 | 回饋整理 | pm-feedback-synthesis | 主題表草稿（cite 格式） | 否 |
| ST-03 | 核對與定案 | pm-feedback-synthesis（第四步）＋人審 | [themes.md](themes.md) | 是：cite 0 FAIL＋人審 |
| ST-04 | 起點卡／一頁需求 | pm-one-pager | [one-pager.md](one-pager.md) | 否 |
| ST-05 | 可行性 | pm-feasibility | [feasibility-value.md](feasibility-value.md)（go／有條件 go／no-go） | 是：no-go 就停 |
| ST-06 | 問題定義 | pm-problem-framing | [prioritization.csv](prioritization.csv)（REQ 與 MoSCoW） | 否 |
| ST-07 | PRD 包 | pm-prd | [prd.md](prd.md)（v1.0） | 是：chain、metrics 0 FAIL |
| ST-08 | 冷讀 | pm-prd（第四節） | [cold-read-log.md](cold-read-log.md) | 是：PRD 定版 |
| ST-09 | 原型 | pm-prototype | [prototype/index.html](prototype/index.html) | 否 |
| ST-10 | 交付／提案／試點 | pm-launch-pack | 交付包：`artifacts/handoff.md`、`artifacts/proposal.md`、`artifacts/pilot-plan.md` | 是：簽核 |
| ST-11 | 評測 | pm-eval | [launch-gates.md](launch-gates.md) 的判定（上線／只開試點／不上線／不判） | 是：門檻判定 |
| ST-12 | 案例 | pm-case-study | `artifacts/case-study.md`＋`artifacts/evidence-index.md` | 否 |

ST-10 的三份文件同一次交給簽核，合約上當成一個「交付包」；它們的輸入、檢查與退路相同。

## 各站合約

### ST-01 去識別（Ch 3）

| 項目 | 內容 |
|---|---|
| 輸入 | `data/feedback/raw/<批次>.csv`、名冊 `data/feedback/private/roster.csv`、人工複核清單。**原始檔與 private/ 不進 Claude 的工作目錄** |
| 唯一輸出 | `data/feedback/deid/<批次>.csv`（格式：`id,date,channel,tenant,role,text`，人名、公司、聯絡方式換成代號或類型標記） |
| 站內 | 複核紀錄 [deid-review.md](deid-review.md)、`private/deid_log_<批次>.csv` |
| 檢查 | `uv run python scripts/deid.py --check data/feedback/deid/<批次>.csv` exit 0；人工檢查清單：從頭到尾讀過一次輸出、代號表不在要交給 Claude 的資料夾、保留了分析要用的欄位 |
| 失敗時回哪站 | ST-01：把漏掉的詞寫進 `private/review_terms.csv`，整批重跑（不直接改 CSV） |
| 人負責的決定 | 哪些詞認得出是誰（補遮）、哪些保留（允許清單）；這批能不能交給外部模型 |

### ST-02 回饋整理（Ch 4）

| 項目 | 內容 |
|---|---|
| 輸入 | ST-01 的去識別 CSV |
| 唯一輸出 | 主題表草稿：逐則觀察表＋主題表（`主題 | 支持 | 則數 | 原句 | 需求句`）＋沒有歸進主題的回饋；凍結在 `runs/<run>/`（參考：`runs/ch04_synthesis/result.md`） |
| 檢查 | Claude 自己跑 `uv run python scripts/trace.py cite <草稿> --csv <CSV>` 到 0 FAIL |
| 失敗時回哪站 | ST-02 重跑；發現輸入裡有個資 → ST-01 |
| 人負責的決定 | 無（這一站是草稿；決定都在 ST-03） |

### ST-03 核對與定案（Ch 5）

| 項目 | 內容 |
|---|---|
| 輸入 | ST-02 的草稿、ST-01 的 CSV |
| 唯一輸出 | 定案主題表 [themes.md](themes.md)：主題編號由人定（TH-01…），後面各章沿用；格式多一欄「注意」，未歸類的寫成有「支持、則數、原句、處理」的表 |
| 站內 | 審查紀錄 [themes-review.md](themes-review.md)；cite 凍結輸出 `runs/ch05_grounding/` |
| 檢查 | `uv run python scripts/trace.py cite artifacts/themes.md --csv data/feedback/deid/batch1.csv` exit 0；人工檢查清單（themes-review.md「這份審查怎麼重做」）：每個主題逐則讀支持的原文、代表句是痛點還是解法、需求句有沒有先決定做法、未歸類的每一則不是漏掉 |
| 失敗時回哪站 | cite FAIL → ST-02；主題大面積切錯（例如半數主題要拆）→ ST-02 改 prompt 或 skill 後重跑，不在定案時重寫全部 |
| 人負責的決定 | 主題邊界、代表原句、哪些單則不成主題、編號 |

### ST-04 起點卡／一頁需求（Ch 6）

| 項目 | 內容 |
|---|---|
| 輸入 | [themes.md](themes.md)、PM 給定的方向（一句話）、產品規則 |
| 唯一輸出 | [one-pager.md](one-pager.md)（問題、目標使用者、目標與成功指標、範圍與不做、主要需求、待解問題；每條標出處） |
| 站內 | [starter-card.md](starter-card.md)（七欄）、[one-pager-review.md](one-pager-review.md) |
| 檢查 | 人工：每條列都有出處（TH、FB、產品規則或假設），括號裡的 FB 在該 TH 的支持清單裡；沒選的主題在「不做」都找得到；60 行以內 |
| 失敗時回哪站 | 出處對不上 → ST-03（主題表本身有問題）或本站改寫 |
| 人負責的決定 | 方向（做哪個功能）、不做什麼、成功指標的門檻（先訂、標假設） |

### ST-05 可行性（Part 2，Ch 7–11）

| 項目 | 內容 |
|---|---|
| 輸入 | [one-pager.md](one-pager.md)、陽春 prompt（`prompts/booking_v0.md`）、PoC 與成本題組（`data/requests/poc_10.jsonl`、`cost_20.jsonl`）、事件基準 [baseline_numbers.json](baseline_numbers.json) |
| 唯一輸出 | [feasibility-value.md](feasibility-value.md)：go／有條件 go／no-go，有條件 go 附條件表（條件、完成的定義、交給哪一站） |
| 站內 | [capability-map.md](capability-map.md)、[poc-report.md](poc-report.md)、[cost-model.md](cost-model.md)、[cost_model.json](cost_model.json)、[data-classification.md](data-classification.md)；凍結 run `runs/poc_v0`、`runs/cost_v0_*`、`runs/costhard_v0_*`、`runs/nondet_v0`、`runs/nondet_v0b` |
| 檢查 | `uv run python scripts/grade.py --requests data/requests/poc_10.jsonl --run runs/poc_v0`；`uv run python scripts/cost.py runs/cost_v0_haiku runs/cost_v0_sonnet`；`uv run python scripts/cost_model.py --check`；人工：PoC 門檻是事前還是事後寫的（事後的照實標）、每個送給模型的欄位都有分級與理由 |
| 失敗時回哪站 | no-go → 停，回 ST-04 換方向；有條件 go → 條件逐條交給指定的站（例如「後端擋得下設備不符」交給 ST-06、ST-07） |
| 人負責的決定 | PoC 門檻、資料政策（送不送預約人姓名）、go／no-go |

### ST-06 問題定義（Part 3，Ch 12–15）

| 項目 | 內容 |
|---|---|
| 輸入 | [themes.md](themes.md)、ST-01 的 CSV、[baseline_numbers.json](baseline_numbers.json)、ST-05 的結論與條件 |
| 唯一輸出 | [prioritization.csv](prioritization.csv)：每條 REQ 的需求文字、來源、RICE 輸入、MoSCoW、Kano（PRD 只讀這一份決定範圍） |
| 站內 | [insights.md](insights.md)、[problem-statement.md](problem-statement.md)、[options.md](options.md)（評分標準在打分前凍結於 `runs/ch13_options/rubric.md`）、[prioritization.md](prioritization.md)、[validation-plan.md](validation-plan.md) 與各自的 review |
| 檢查 | `uv run python scripts/trace.py cite artifacts/insights.md --csv data/feedback/deid/batch1.csv`；`uv run python scripts/rice.py artifacts/prioritization.csv`；人工：評分標準每個分數都有文字定義、問題陳述每欄有依據或標「缺依據」 |
| 失敗時回哪站 | 洞察引不到回饋 → ST-03；驗證計畫的「想要」假設被推翻 → 回本站改選方案（options.md 的退路是規則式改良） |
| 人負責的決定 | 評分標準、選哪個方案、MoSCoW 的 Must 界線、最危險的假設 |

### ST-07 PRD 包（Ch 16–19）

| 項目 | 內容 |
|---|---|
| 輸入 | [one-pager.md](one-pager.md)、[prioritization.csv](prioritization.csv)、[problem-statement.md](problem-statement.md)、[insights.md](insights.md)、[options.md](options.md)、[cost-model.md](cost-model.md)、[data-classification.md](data-classification.md) |
| 唯一輸出 | [prd.md](prd.md) v1.0（第 1–9 節：問題與目標、Must 需求、行為規格 B1–B9、後端重驗、品質門檻的形狀、失敗退路、成本與資料上限、待解問題、PRD 與 prompt 的對應表） |
| 站內 | [acceptance.md](acceptance.md)（AC）、[metrics.md](metrics.md)（MET）、[events.md](events.md)（EVT）、[prd-review.md](prd-review.md)；依 PRD 寫成的 `prompts/booking_v1.md` |
| 檢查 | `uv run python scripts/trace.py chain`（REQ→PRB／INS／OPT、Must 都在、AC→REQ、MET／EVT 存在、對應表逐字）；`uv run python scripts/trace.py metrics` |
| 失敗時回哪站 | REQ 對不到 PRB／INS／OPT → ST-06；指標 SQL 跑不出數字 → 本站改指標或事件 |
| 人負責的決定 | B 規則的必須／不得、「做完」的定義、待解問題的 owner 與期限 |

### ST-08 冷讀（Ch 20）

| 項目 | 內容 |
|---|---|
| 輸入 | PRD 包四份的副本（prd、acceptance、metrics、events），全新 context，不給上游產物 |
| 唯一輸出 | [cold-read-log.md](cold-read-log.md)：三句話重述、必須用猜的地方、每處分到「改 PRD／待決／不做」 |
| 站內 | 兩輪凍結 `runs/ch20_coldread/round1`、`round2`；每輪讀的版本 [prd-r1.md](prd-r1.md)、[prd-r2.md](prd-r2.md)、[acceptance-r1.md](acceptance-r1.md) |
| 檢查 | `uv run python scripts/coldread_count.py`；人工：每一處都有桶、待決都有 owner 與期限；改完再冷讀一輪 |
| 失敗時回哪站 | 改 PRD 的那一桶 → ST-07（改完重跑 chain 再冷讀）；冷讀暴露需求本身缺漏 → ST-06 |
| 人負責的決定 | 每一處分哪一桶；PRD 何時定版（定版後 prompt 依它寫，B 規則不在冷讀後改字） |

### ST-09 原型（Ch 23）

| 項目 | 內容 |
|---|---|
| 輸入 | [prd.md](prd.md) v1.0 的行為規格與失敗退路 |
| 唯一輸出 | [prototype/index.html](prototype/index.html)：單一路徑、四種狀態、假資料、變體在同一切換器（說明與審查紀錄在 [prototype/README.md](prototype/README.md)） |
| 檢查 | `uv run python artifacts/prototype/check_prototype.py`（Playwright 走過每個狀態、用 `get_by_role` 斷言、截圖）；人工：一句話目的在動手前寫好、截圖逐張看 |
| 失敗時回哪站 | 原型做到一半發現 PRD 沒定的行為（例如後端驗證失敗時顯示什麼）→ ST-07 |
| 人負責的決定 | 原型要回答什麼、刻意不做什麼、給誰看 |

### ST-10 交付／提案／試點（Ch 24–27）

| 項目 | 內容 |
|---|---|
| 輸入 | [prd.md](prd.md)、ST-09 的原型、[cost-model.md](cost-model.md)、[metrics.md](metrics.md)、[data-classification.md](data-classification.md) |
| 唯一輸出 | 交付包：`artifacts/handoff.md`（只寫 PRD 沒有、RD 開工需要的）、`artifacts/proposal.md`（七欄一頁提案）、`artifacts/pilot-plan.md`（影子模式→小群體＋對照組） |
| 檢查 | 人工：交付文件用 SDD Ch 43 的 checklist 自查、新段落冷讀一次；提案請 Claude 扮財務主管挑最站不住的三個數字；試點的成功門檻與停止條件在試點開始前寫好 |
| 失敗時回哪站 | 交付文件冷讀出 PRD 層的缺口 → ST-07；提案的 ROI 撐不住 → ST-05 重估價值 |
| 人負責的決定 | 簽核分工、ROI 的假設、試點範圍與停損 |

### ST-11 評測（Part 7，Ch 28–33）

| 項目 | 內容 |
|---|---|
| 輸入 | 依 PRD 寫成的 prompt、錯誤分析集與測試集（彼此不重疊）、功能的凍結輸出 |
| 唯一輸出 | [launch-gates.md](launch-gates.md) 的判定：上線／只開試點／不上線／不判。門檻在看到版本比較結果**之前**寫好並記雜湊 |
| 站內 | [taxonomy.md](taxonomy.md)（FM）、[criteria.md](criteria.md)（CR-D、CR-J）、[testset-design.md](testset-design.md)（TC）、[judge-calibration.md](judge-calibration.md)；`labels/`、`runs/analysis_v1`、`runs/judge_*` |
| 檢查 | `uv run python scripts/taxonomy_counts.py`；`uv run python scripts/grade.py --requests data/requests/testset_50.jsonl --validate-gold --calendar data/calendar_testset.json`；`uv run python scripts/calibrate.py --labels labels/calib_pool_author_judged.jsonl --judge runs/judge_v2_on_calib --split labels/split.json`；版本比較用 `scripts/compare.py`（參數見 launch-gates.md 第 7 節）；人工：門檻檔的雜湊和判定當下一致 |
| 失敗時回哪站 | 不上線 → 依沒過的 GATE 的「未達標動作」回 ST-07（規格缺口）或只改 prompt；改完要用新的測試題重測；不判 → 修量測（腳本、評審漏判）後重判 |
| 人負責的決定 | 每一筆的通過與否與第一出錯點、嚴重度、判準界線、門檻數字、最終簽核 |

### ST-12 案例（Part 8，Ch 34–35）

| 項目 | 內容 |
|---|---|
| 輸入 | 前面所有站的唯一輸出、ST-11 的判定 |
| 唯一輸出 | `artifacts/case-study.md`＋`artifacts/evidence-index.md`：每句宣稱 C1… 對到證據 EV-… |
| 檢查 | 人工：每條 EV 的路徑與段落存在；上游的 `trace.py cite`、`chain`、`metrics` 全綠；全新 context 的 Claude 逐條找不支持的宣稱 |
| 失敗時回哪站 | 宣稱沒有證據 → 改宣稱（不回頭補證據）；證據本身有錯 → 回產生它的那一站 |
| 人負責的決定 | 選哪些宣稱、學到什麼 |

## 閘門

閘門是「沒過就不能往下走」的檢查，由人簽：

| 閘門 | 在哪站之後 | 過的條件 | 誰簽 |
|---|---|---|---|
| G-資料 | ST-01 | `deid.py --check` exit 0＋人工通讀＋貼上前檢查清單全勾 | PM |
| G-主題 | ST-03 | cite 0 FAIL＋審查紀錄寫完 | PM |
| G-可行 | ST-05 | go 或有條件 go（條件表每列有交給哪一站） | PM；資料政策另需資料負責人 |
| G-規格 | ST-07、ST-08 | chain、metrics 0 FAIL；冷讀兩輪、每一處有桶 | PM |
| G-交付 | ST-10 | 交付包簽核分工寫完、試點門檻事前寫好 | PM、RD 負責人 |
| G-上線 | ST-11 | launch-gates.md 判定（前提 P-01～P-07 成立） | PM；洩漏門檻另由資料負責人簽 |

## 這張表本身的檢查

- 每站的唯一輸出只有一個（ST-10 的交付包是同一次簽核的三份，例外寫在總表下）。
- 每個「失敗時回哪站」都指向這一站或上游，沒有指向下游的。
- 指令只用 `scripts/` 裡存在的子命令；`trace.py` 只有 `cite`、`metrics`、`chain` 三個子命令。

## 之後

- Part 7 的錯誤分析（ST-11 站內）會讓「回哪站」這一欄實際走一次：讀輸出發現 PRD v1.0 沒有規範的洩漏問題，回到 ST-07 修成 PRD v1.1（[prd-v1.1-revision.md](prd-v1.1-revision.md)）。這是本表寫成之後的事，寫在這裡只為了說明這一欄會被用到。
- Part 6、Part 8 的產物已全部產出（2026-12-03 更新總表）。

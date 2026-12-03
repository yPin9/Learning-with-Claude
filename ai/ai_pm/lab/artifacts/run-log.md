# 執行紀錄（run log）：Part 1–5

> 狀態：PM 維護（Ch 22 起，2026-12-03）。格式依 `skills/pm-workflow/SKILL.md` 第 4 節；站的編號見 [stage-contracts.md](stage-contracts.md)。
> 第 1～20 列是 Ch 22 **回填**的：當時還沒有 run log，作者（寫這門課的 Claude，扮演 PM）從各 run 的 `MANIFEST.json` 與審查紀錄補寫。第 21 列起是 Ch 21–22 實際跑的時候寫的。
> 每一列的 run 欄都指到 `runs/` 底下存在的目錄。日期取 MANIFEST 的 `created`；Part 2 的功能 run（配方 F）的 MANIFEST 沒有記開始時間，同一天內依站的順序排列，不代表實際先後。
> 第 28 列起是 Ch 22 回填時漏掉的練習 B（排會，Part 2–3）：練習 B 的參考解答由另一條工作線同時在做，回填當下沒有列到。照 run log 的規則不改舊列、不插隊，補在最後。
> **不在表上的 run**（`ls runs/` 逐一對過）：`ch00_flags`、`ch00_skill_trigger`、`ch00_permissions`、`datecheck_v1_1203`、`datecheck_v1_1203_note` 是 Ch 0／Ch 7 的環境與旗標實驗，不屬於任何一站；`analysis_*`、`calib_pool`、`judge_*`、`testset_*`、`ch32_*`、`ch33_*` 屬於 Part 7（時間線在 Part 5、6 之後），`ch23_*`、`ch24_*` 屬於 Part 6，`ch38_*`、`ch39_*` 是選修 B，這些由各自的章節記錄，不在 Part 1–5 的回填範圍。
> ST-01 去識別（Ch 3）沒有模型呼叫、也沒有 run 目錄（確定性腳本 `scripts/deid.py`，紀錄在 [deid-review.md](deid-review.md)），所以不在表上；batch1、batch2 都在 2026-12-02 去識別，下面所有列用的都是去識別後的版本。

## 怎麼讀

- **skill 與版本**：Part 1–4 還沒有 skill，寫「無（只有 prompt）」；功能呼叫寫「無（配方 F）」；確定性腳本寫「無（腳本）」。
- **人工修改與理由**：只寫摘要，條號指向審查紀錄；這一欄是 Ch 22 改 skill 的依據（見 [skill-versioning.md](skill-versioning.md)）。
- **採用**：是＝草稿經人改後成為定案；部分＝定案保留了一部分、結論或結構被人推翻；否＝沒用上，留作紀錄。

## 紀錄

| # | 日期 | run | 站 | 輸入批次（去識別） | skill 與版本 | 產物 | 人工修改與理由 | 採用 |
|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-02 | `runs/poc_v0` | ST-05 | poc_10（合成請求，不含回饋） | 無（配方 F，`prompts/booking_v0.md`） | [poc-report.md](poc-report.md) | 沒有 Claude 草稿，PM 讀 10 筆輸出寫報告。門檻 T1–T5 是看過結果才補寫的，照實標「事後補寫」（poc-report.md 第 3 節） | 是 |
| 2 | 2026-12-02 | `runs/nondet_v0`、`runs/nondet_v0b` | ST-05 | 同一句話重跑（合成請求） | 無（配方 F） | [capability-map.md](capability-map.md) 第 3 節 | 沒有 Claude 草稿；PM 用 `scripts/observe_outputs.py` 數欄位組合 | 是 |
| 3 | 2026-12-02 | `runs/cost_v0_haiku`、`runs/cost_v0_sonnet` | ST-05 | cost_20（合成請求） | 無（配方 F） | [cost-model.md](cost-model.md)、[cost_model.json](cost_model.json) | 沒有 Claude 草稿；數字由 `scripts/cost.py`、`scripts/cost_model.py` 算 | 是 |
| 4 | 2026-12-02 | `runs/costhard_v0_haiku`、`runs/costhard_v0_sonnet` | ST-05 | cost_hard_20（合成請求） | 無（配方 F） | [cost-model.md](cost-model.md) 第 4 節 | 同上 | 是 |
| 5 | 2026-12-02 | `runs/ch04_synthesis` | ST-02 | batch1（是） | 無（只有 prompt） | 主題表草稿 → [themes.md](themes.md) | [themes-review.md](themes-review.md) 第 1–11 條：設備維護的單則拆出主題（1）；代表句換成描述痛點的句子，不用請求句、解法句、單一租戶的數字（2、5、6、8、9）；需求句拿掉解法與介面設計（7、8、9）；不接受用單則加重主題的排序建議（3）；支持清單補漏（4）；未歸類改成可核對的表、標單則（11） | 是 |
| 6 | 2026-12-02 | `runs/ch05_grounding` | ST-03 | batch1（是） | 無（腳本） | `trace.py cite` 對草稿與定案的輸出 | 草稿與定案都 0 FAIL；另做四個故意改錯的對照組確認腳本抓得到 | 是 |
| 7 | 2026-12-02 | `runs/practice_a/synthesis` | ST-02 | batch2（是） | 無（只有 prompt；和第 5 列同一份） | 主題表草稿 → [practice-a/themes.md](practice-a/themes.md) | [practice-a/review.md](practice-a/review.md) 一、第 1–10 條：痛點與請求混在同一主題，拆開（1）；二手轉述的解法不算支持（2）；代表句與需求句拿掉評論者的誇大（3）；主題收窄、性質不同的單則不湊成主題（4、5、7）；最生動的單一故事不當代表句（6）；代表句從請求句換成描述現況的句子（8）；未歸類改成可核對的表、標單則（10） | 是 |
| 8 | 2026-12-02 | `runs/ch06_drafts/starter_card` | ST-04 | batch1 定案主題表 | 無（只有 prompt） | [starter-card.md](starter-card.md) | [one-pager-review.md](one-pager-review.md)「起點卡」第 1–8 條：產品規則不是假設；跨時區換算改回要做；一位使用者的描述不能當基準；補資料與成本限制 | 是 |
| 9 | 2026-12-02 | `runs/ch06_drafts/one_pager` | ST-04 | 同上＋起點卡 | 無（只有 prompt） | [one-pager.md](one-pager.md) | [one-pager-review.md](one-pager-review.md)「一頁需求」第 1–5 條：問題段交代不在範圍的主題；重複的需求合併；刪文件外附註 | 是 |
| 10 | 2026-12-02 | `runs/practice_a/one_pager` | ST-04 | batch2 定案主題表 | 無（只有 prompt） | [practice-a/one-pager.md](practice-a/one-pager.md) | [practice-a/review.md](practice-a/review.md) 二、第 1–11 條：補最大前提（讀得到行事曆）；外部參加者有資料；台北與紐約沒有共同上班時間；成功指標補基準 | 是 |
| 11 | 2026-12-03 | `runs/ch12_insights_attempt1` | ST-06 | batch1（是）＋主題表＋基準數字摘錄 | 無（只有 prompt） | 無 | 配方 P 沒給寫檔權限，Write 被拒（MANIFEST `permission_denials` 1），回覆只有摘要；改成只讀檔、全文寫在回覆裡重跑（第 12 列） | 否 |
| 12 | 2026-12-03 | `runs/ch12_insights` | ST-06 | 同上 | 無（只有 prompt） | [insights.md](insights.md) | [insights-review.md](insights-review.md)「洞察卡」第 1–5 條：推論漏了現有的釋放機制；信心判準改寫；PM 去查 SQL 補兩處；補資料線索、總覽與未進卡的表 | 是 |
| 13 | 2026-12-03 | `runs/ch12_problem` | ST-06 | 定案洞察卡＋batch1（是） | 無（只有 prompt） | [problem-statement.md](problem-statement.md) | [insights-review.md](insights-review.md)「問題陳述」第 1–4 條：三個候選併成兩個；比較改成同一種單位；另案的下一步改成調查 | 是 |
| 14 | 2026-12-03 | `runs/ch13_options` | ST-06 | 問題陳述、洞察卡、Part 2 摘錄 | 無（只有 prompt；評分標準 `rubric.md` 打分前凍結） | [options.md](options.md) | [options-review.md](options-review.md) 第 1–8 條：依評分標準的文字改三格使用者價值，結論從 OPT-A 翻成 OPT-B；嫁接改寫；OPT-C 改成延後 | 部分 |
| 15 | 2026-12-03 | `runs/ch14_prioritization` | ST-06 | 方案、問題陳述、洞察卡、Reach 查詢輸出 | 無（只有 prompt） | [prioritization.md](prioritization.md)、[prioritization.csv](prioritization.csv) | [prioritization-review.md](prioritization-review.md) 第 1–7 條：時區重算移到 REQ-03；REQ-09 擴大並升 Must；補 `rice.py` 算出的發現與三者不一致處 | 是 |
| 16 | 2026-12-03 | `runs/ch15_validation` | ST-06 | 起點卡、方案、排序、洞察卡 | 無（只有 prompt） | [validation-plan.md](validation-plan.md) | [validation-plan-review.md](validation-plan-review.md) 第 1–6 條：綠野仙蹤的規矩；事先算 12 人分辨得出什麼；人數不足的規則；標明是計畫 | 是 |
| 17 | 2026-12-03 | `runs/ch16_prd_draft` | ST-07 | 一頁需求、問題陳述、洞察卡、方案、排序、成本模型、資料分級 | 無（只有 prompt） | [prd.md](prd.md) v1.0 | [prd-review.md](prd-review.md) 第 1–7 節：13 條行為規格換成 B1–B9；品質門檻壓成形狀；把三件待決的退路決定掉；待解問題 21 條剩 5 條、每條有 owner | 部分 |
| 18 | 2026-12-03 | `runs/ch20_coldread/round1` | ST-08 | PRD 包四份（[prd-r1.md](prd-r1.md)、[acceptance-r1.md](acceptance-r1.md)、metrics、events） | 無（只有 prompt） | [cold-read-log.md](cold-read-log.md) 第一輪 | 20 處必須用猜的地方，PM 分成改 PRD／待決／不做三桶；另從三句話重述抓到「做完」的誤讀 | 是 |
| 19 | 2026-12-03 | `runs/ch20_coldread/round2` | ST-08 | 修過的 PRD 包（[prd-r2.md](prd-r2.md)） | 無（只有 prompt） | [cold-read-log.md](cold-read-log.md) 第二輪 | 18 處，PM 再改 4 處後定版（cold-read-log.md「第二輪之後的修改」） | 是 |
| 20 | 2026-12-03 | `runs/ch16_chain` | ST-07 | 定版的 prd.md、acceptance.md | 無（腳本） | `trace.py chain` 輸出 | OK 51、FAIL 0；另有故意改錯的對照組 | 是 |
| 21 | 2026-12-03 | `runs/ch21_trigger/pm-feedback-synthesis`、`runs/ch21_trigger/pm-prd`、`runs/ch21_trigger/pm-eval` | （skill 觸發測試，不屬於任何一站） | 15 句測試請求（`data/skill_prompts/`）；專案裡放 batch1（是） | pm-feedback-synthesis 1.0.0、pm-prd 1.0.0、pm-eval 0.1.0（三個一起裝） | `results.jsonl`；整理在 [skill-comparison.md](skill-comparison.md) 第 5 節 | 15 句全對，description 不改、不重跑 | 是 |
| 22 | 2026-12-03 | `runs/ch21_with_skill` | ST-02 | batch1（是） | pm-feedback-synthesis 1.0.0 | 主題表草稿（`workdir_after/themes-draft.md`）；比較在 [skill-comparison.md](skill-comparison.md) | 依 [skill-review-checklist.md](skill-review-checklist.md) 計 11 處：代表句是請求句 ×4、單一租戶數字 ×1、需求句寫進解法 ×4、設備故障併進設備主題 ×1、未歸類不是表 ×1。比較用，不取代定案 themes.md | 否（比較用） |
| 23 | 2026-12-03 | `runs/ch21_without_skill` | ST-02 | batch1（是） | 無（同一句任務文字，專案裡沒有 skill） | 主題表草稿（`workdir_after/artifacts/themes.md`） | 計 15 處；另外跑 cite 的指令用 `python3` 被拒，沒有自我核對；回覆替 PM 排了優先順序 | 否（比較用） |
| 24 | 2026-12-03 | `runs/ch21_compare` | ST-03 | batch1（是） | 無（腳本） | 第 22、23 列草稿的 `trace.py cite` 輸出 | 兩份都 0 FAIL（OK 6、OK 12） | 是 |
| 25 | 2026-12-03 | `runs/ch22_v100` | ST-02 | batch1（是） | pm-feedback-synthesis 1.0.0（`versions/1.0.0/SKILL.md`） | 主題表草稿；比較在 [skill-versioning.md](skill-versioning.md) | 計 11 處，位置和第 22 列幾乎相同（雜訊底線） | 否（比較用） |
| 26 | 2026-12-03 | `runs/ch22_v110` | ST-02 | batch1（是） | pm-feedback-synthesis 1.1.0 | 主題表草稿；比較在 [skill-versioning.md](skill-versioning.md) | 清單上 0 處；清單外 4 處（兩則該併回主題被拆成單則、一則業務轉述的情境沒算支持、一句代表句和主題對不上）。決定採用 1.1.0，過度拆分列為下一版候選 | 是（採用新版；草稿本身比較用） |
| 27 | 2026-12-03 | `runs/ch22_compare` | ST-03 | batch1（是） | 無（腳本） | 第 25、26 列草稿的 `trace.py cite` 輸出 | 兩份都 0 FAIL（OK 6、OK 14） | 是 |
| 28 | 2026-12-03 | `runs/sched_poc_v0`、`runs/sched_poc_v0_nonote` | ST-05（練習 B） | scheduler 的 PoC 題組（合成請求與 free/busy，不含回饋） | 無（配方 F，`prompts/scheduler_v0.md`） | `artifacts/practice-b/poc-report.md`、`artifacts/practice-b/poc-gates.md` | 練習 B 的審查紀錄在寫這一列時還沒定稿；定稿後加一列摘要，不改這一列 | 待定 |
| 29 | 2026-12-03 | `runs/sched_cost_sonnet`、`runs/sched_cost_sonnet_nonote` | ST-05（練習 B） | 同上（Haiku 組沿用第 28 列的輸出） | 無（配方 F，`prompts/scheduler_v0.md`） | `artifacts/practice-b/cost.md`、`artifacts/practice-b/sched_cost_model.json` | 同上 | 待定 |
| 30 | 2026-12-03 | `runs/practice_b/problem_statement` | ST-06（練習 B） | 練習 A 的定案主題表與一頁需求（batch2，是）＋證據摘錄 | 無（只有 prompt） | `artifacts/practice-b/problem-statement.md` | 同上 | 待定 |
| 31 | 2026-12-03 | `runs/practice_b/options` | ST-06（練習 B） | 練習 B 的問題陳述、PoC 報告、練習 A 主題表、評分標準與成本摘錄 | 無（只有 prompt） | `artifacts/practice-b/options.md` | 同上 | 待定 |

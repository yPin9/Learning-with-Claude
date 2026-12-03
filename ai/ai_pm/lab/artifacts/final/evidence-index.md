# 證據索引：AI 排會建議（SCH）AI 層 Final Project 的一頁案例

> 每一列是一條證據 EV-nn：它支持 `artifacts/final/case-study.md` 的哪幾條宣稱、產物在哪裡（相對於專案根目錄的路徑）、在檔案的哪個位置、是哪一種證據。寫的人是作者（寫這門課的 Claude），扮演 PM，不是真人 PM。
>
> 檢查指令（在專案根目錄）：`uv run python scripts/trace.py evidence --case artifacts/final/case-study.md --index artifacts/final/evidence-index.md`。格式：
>
> - **產物**：一個路徑，放在反引號裡。
> - **位置**：《段落標題》與 `逐字片段` 兩種錨點。標題要真的在那個檔裡；逐字片段要逐字出現在那個檔，同一列有標題時要落在那一節裡。腳本輸出（`.txt`、`.json`、`.jsonl`）沒有標題，只用逐字片段。逐字片段引用表格列時，直線寫成 `\|`。
> - **種類**：凍結 run（模型實跑的凍結目錄）、腳本輸出（確定性腳本，沒有模型呼叫）、作者標註、定案文件。數字類的宣稱至少要有一條腳本輸出或凍結 run。
>
> 這支檢查只回答「證據在不在、指得到」；「證據撐不撐得住這句話」這要靠逐條審查：這一輪送了全新 context 的 Claude 逐條讀（`runs/final/claim_check`），結果與改了哪些宣稱見案例檔尾的修訂紀錄（2026-12-03 更正：本句原本寫「沒有送」，與實際不符）。

| 證據 | 支持的宣稱 | 產物 | 位置 | 種類 |
|---|---|---|---|---|
| EV-01 | C1 | `runs/final/deid_check/deid_check.txt` | `data/feedback/deid/final_batch.csv（30 列）` `確定殘留（規則或名冊抓得到卻還在）：0` `疑似（需要人判斷）：0` | 腳本輸出 |
| EV-02 | C1 | `artifacts/final/themes.md` | 《Final Project 參考解答：final_batch 主題表（PM 定案）》 `FB-101～FB-130，30 則**合成**回饋，另一群租戶` | 定案文件 |
| EV-03 | C2、C3 | `runs/final/upstream/cite_themes.txt` | `30 則回饋` `FTH-01 三地的共同時段落在台北晚上，台北的人只能在：支持 4 則、則數 4` `FTH-02 跨時區的換算與核對要自己做，漏看對方的當地：支持 3 則、則數 3` `FTH-03 跨地或混合會議的房間與線上連結分開處理，參：支持 7 則、則數 7` `FTH-04 輪班或輪替課表的人在不在，排會時看不到：支持 5 則、則數 5` `FTH-05 輪替職務換人後，例行會議的邀請名單要手動改：支持 2 則、則數 2` `FTH-06 請求：直接列出各地都能接受、而且有合適房間：支持 3 則、則數 3` `FTH-07 請求：排會時把班表或課表算進去：支持 5 則、則數 5` `總計：OK 15、WARN 0、FAIL 0` | 腳本輸出 |
| EV-04 | C2 | `artifacts/final/themes.md` | 《主題》 `同一則支持兩個主題的` `則數不能相加` | 定案文件 |
| EV-05 | C3 | `artifacts/final/themes.md` | 《主題》 `4 則都來自客戶甲（單一租戶）` `5 則中 4 則來自客戶乙（客服三班制）` `客戶戊 4 則` | 定案文件 |
| EV-06 | C4 | `artifacts/final/prd.md` | 《1. 問題與目標（沿用一頁需求與 PRB-01，不重寫）》 `跨時區會議占預約 22.7%（1,431／6,293` `跨時區預約訂錯房重訂率 8.87%（127／1,431），同時區 3.95%（192／4,862` `這些量的是**會議室預約，不是排會**` `協調花多久、來回幾輪、多少場會丟了房間：（缺依據）` | 定案文件 |
| EV-07 | C5 | `artifacts/final/prd.md` | 《2.1 這一層的需求（從 REQ-09 拆出）》 `這個專案沒有洞察卡（INS）` | 定案文件 |
| EV-08 | C5 | `artifacts/final/comparison.md` | 《final_batch 與練習 A 的主題比較：新租戶帶來什麼、動搖了哪些假設》 `判定詞：**支持**、**動搖**（證據指向另一邊，但不足以下結論）、**推翻**（有直接反證；括號寫推翻的範圍）` | 定案文件 |
| EV-09 | C6 | `artifacts/final/comparison.md` | 《3.1 這批有證據的》 `**動搖**（草稿判推翻，PM 改判，見第 6 節 D-F2）` `**推翻**（限輪班的人：客戶乙）` `限制：兩則都是客戶乙` | 定案文件 |
| EV-10 | C6 | `artifacts/final/comparison.md` | 《6. PM 的決定（2026-12-03）》 `輪班的人有沒有把班記在行事曆上，這批沒有證據` | 定案文件 |
| EV-11 | C6、C7、C8、C17 | `runs/final/upstream/cite_comparison.txt` | `H-01：支持 5 則、則數 5` `H-02：支持 2 則、則數 2` `H-03：支持 2 則、則數 2` `H-06：支持 5 則、則數 5` `H-15：支持 3 則、則數 3` `總計：OK 40、WARN 0、FAIL 0` | 腳本輸出 |
| EV-12 | C7 | `artifacts/final/themes.md` | 《主題》 `是**我們的產品規則 R3（08:00–20:00）**，不是租戶自己的設定` `實際時段是台北 21:00 左右` | 定案文件 |
| EV-13 | C7、C8 | `artifacts/final/comparison.md` | 《3.1 這批有證據的》 `規則照字面執行，正是這家租戶的痛點` `只有客戶甲` `FTH-03 是這批則數最多的主題（7 則、三家）` `不判推翻：延後是範圍決定，回饋證明的是痛，不是「第一版必須做」` | 定案文件 |
| EV-14 | C9、C10 | `artifacts/final/comparison.md` | 《4. 專門檢驗：C-9「表單是瓶頸」（PD-9）》 `**這批有沒有任何一則把「輸入條件」或「填表」說成痛點：沒有。**` `能被讀成支持的 4 則` `能被讀成反對的 4 則` `**回饋能不能判 C-9 通過或不通過：不能。**` `C-9 就算通過，也只證明「一句話比表單省事」，不證明 AI 層對這群租戶有用` | 定案文件 |
| EV-15 | C9 | `runs/final/upstream/cite_comparison.txt` | `FB-123：支持 1 則、則數 1` `FB-121：支持 1 則、則數 1` `FB-130：支持 1 則、則數 1` `FB-107：支持 1 則、則數 1` `FB-127：支持 1 則、則數 1` `FB-115：支持 1 則、則數 1` `FB-116：支持 1 則、則數 1` `FB-119：支持 1 則、則數 1` | 腳本輸出 |
| EV-16 | C10 | `artifacts/final/review.md` | 《3. 和練習 A 比較：Claude 草稿 → 定案》 `這是這一站最重要的發現，PM 把它升到 D-F3，並在 PRD 2.3 加 C-10` | 定案文件 |
| EV-17 | C10 | `artifacts/final/prd.md` | 《2.3 上線條件》 `AI 層的價值前提只在「擋住排會的是找空檔與換算」的租戶成立` | 定案文件 |
| EV-18 | C11 | `artifacts/final/review.md` | 《Final Project 參考解答：人改了什麼（審查紀錄）》 `final_batch 的「作者筆記」（設計主題與陷阱）` `判斷可能偏向筆記` | 定案文件 |
| EV-19 | C12 | `artifacts/final/comparison.md` | 《6. PM 的決定（2026-12-03）》 `final_batch **不併進 PRB-01**，不重走一頁需求、問題陳述、方案評分` `新租戶的問題另立，交給下一輪的問題定義` | 定案文件 |
| EV-20 | C13 | `runs/final/prd_diff/diff.txt` | `只改第 1 節「不在這一案」、2.3（C-9 狀態、新增 C-10）、8.2（新增 Q22～Q27）、第 10 節` | 腳本輸出 |
| EV-21 | C13 | `artifacts/final/review.md` | 《4. ST-07 PRD v1.0 → v1.2：Claude 的修訂 → 定案》 `和 v1.0 的逐行差異只有 27 行` `全部落在允許的節` | 定案文件 |
| EV-22 | C14 | `artifacts/final/prd.md` | 《1. 問題與目標（沿用一頁需求與 PRB-01，不重寫）》 `**final_batch 帶出、v1.2 不處理的需求**（v1.2 新增）` `班表與課表` `以職務指人` `20:00 後的台北會議室` `遠端辦公室的會議室` `會議連結` `各地假日` | 定案文件 |
| EV-23 | C13、C14 | `runs/final/upstream/final_chain.txt` | `(d) prd.md 的 C-10、Q22～Q27：7 列都在表格第一欄` `(d) prd.md 8.2 的 owner：Q22～Q27 都有 owner` `總計：OK 43、FAIL 0` | 腳本輸出 |
| EV-24 | C15 | `artifacts/final/comparison.md` | 《6. PM 的決定（2026-12-03）》 `評測補 4 題，失敗類型取 5.2 的「職務指人」「要求避開假日」「台北 20:00 後要房」「要求訂其他辦公室的房間並附連結」` `「每週例行」已由 S7 的不支援題涵蓋` `「台北的人在家」需要改 onsite 的語意，留給下一輪` | 定案文件 |
| EV-25 | C15 | `artifacts/final/review.md` | 《3. 和練習 A 比較：Claude 草稿 → 定案》 `5.2 列 9 種新失敗類型` `選 4 種出題（D-F4）` | 定案文件 |
| EV-26 | C15、C27 | `runs/final/eval_gold/stats_vs_testset.txt` | `data/requests/sched_final_additions.jsonl：4 題` | 腳本輸出 |
| EV-27 | C16 | `artifacts/practice-b/options.md` | 《決定：第一版選 OPT-B》 `等權相加：OPT-B 18、OPT-C 14，選 **OPT-B**。` `**PM 想改標準，沒有改。**` `它是看到結果之後才想到的` | 定案文件 |
| EV-28 | C16 | `artifacts/final/prd.md` | 《2.3 上線條件》 `完成時間中位數比 OPT-B 表單短 30% 以上` `兩個數字是 PM 的假設` `兩種版本各至少 8 位主辦人才判（假設，冷讀前 PM 補）` `判準已定（2026-12-03 寫定，原型試用前不改）` | 定案文件 |
| EV-29 | C17 | `artifacts/final/comparison.md` | 《3.1 這批有證據的》 `**動搖**（對新租戶）` `用同一把尺打這群租戶會低於 5（缺依據：沒有人重新打分，也不該在這一步打）` | 定案文件 |
| EV-30 | C18 | `artifacts/final/pilot-plan.md` | 《改了哪幾節》 `加 C-10 事前篩：六題問卷、排除規則` `加兩列停止條件` `出口條件加第 6 條` | 定案文件 |
| EV-31 | C18 | `runs/final/pilot_diff/diff.txt` | `第 5 節的數字、第 7 節既有文案、第 8 節既有格子、第 9 節、審查紀錄都沒改` | 腳本輸出 |
| EV-32 | C18、C39 | `artifacts/final/pilot-plan.md` | 《4. 階段二：小群體顯示＋對照組》 `能配對的租戶只會**少於或等於**原本的假設` `無法說會剩幾對` | 定案文件 |
| EV-33 | C19 | `artifacts/final/pilot-plan.md` | 《2. 每一階段的前提》 `**小群體顯示現在不能開始。**` `**影子模式現在也不能用 scheduler_v2 開始**（PM 的解讀，假設）` | 定案文件 |
| EV-34 | C19 | `artifacts/final/pilot-plan.md` | 《PM 的決定（2026-12-03，審查 v1.1 草稿時）》 `同意：影子模式可以用落在「只開試點」等級的下一版開始` | 定案文件 |
| EV-35 | C20 | `runs/final/eval_decision/f00_gate_check.txt` | `[成立] P-F1：和 runs/sched_testset_v2 比 10 欄，不同：無` `prompt prompts/scheduler_v2.md（9f81e5e30089）` | 腳本輸出 |
| EV-36 | C20 | `artifacts/final/launch-gates-final.md` | 《0. 這份檔回答什麼、不回答什麼》 `scheduler_v2（練習 E 定版、判「不上線」的那一版，一個字都沒改）` | 定案文件 |
| EV-37 | C21 | `artifacts/final/launch-gates-final.md` | 《2. 練習 E 的 SGATE 哪幾條套得上》 `這一輪沒有跑 v1（預算），沒有比較對象` | 定案文件 |
| EV-38 | C21 | `artifacts/final/launch-gates-final.md` | 《7. 已知的限制》 `沒有跑 v1，也沒有修 prompt：這一輪的任務是把新失敗量出來、交給下一版，不是修好它` | 定案文件 |
| EV-39 | C22 | `artifacts/practice-e/README.md` | 《關鍵數字（從凍結輸出抄）》 `v1 58.3%、v2 78.3%，差距 95% CI [+0.0%, +40.0%]` | 定案文件 |
| EV-40 | C22 | `artifacts/practice-e/README.md` | 《和 NLB（Ch 28–33）那一輪的異同》 `**只改 prompt**，差異可以歸因` | 定案文件 |
| EV-41 | C23、C46 | `runs/final/sched_additions_v2/MANIFEST.json` | `"model": "claude-haiku-5-5"` `"n_requests": 4` `"repeat": 3` `"n_ok": 12` `"n_error": 0` | 凍結 run |
| EV-42 | C23 | `runs/final/eval_decision/f00_gate_check.txt` | `[成立] P-F3：model claude-sonnet-5-5` `n 12；出錯或缺判準 0 列` `[成立] P-F4：n_ok 12、n_error 0` | 腳本輸出 |
| EV-43 | C24 | `runs/final/eval_decision/f02_grade.txt` | `deterministic pass 12/12（含 S8 長度檢查）` `query pass 12/12` `後端重驗會擋下 0 筆` | 腳本輸出 |
| EV-44 | C25、C27 | `runs/final/eval_decision/f00_gate_check.txt` | `整體通過（SGATE-01 的定義）：用 PM 人讀 8/12；用評審 11/12` | 腳本輸出 |
| EV-45 | C26 | `runs/final/eval_decision/f01_cost.txt` | `runs/final/sched_additions_v2 claude-haiku-5-5    12/12     0.00238           0.00238              0.0024    9305    2455  11.2  20.3` `runs/sched_testset_v2        claude-haiku-5-5    58/60     0.00174           0.00180              0.0190    8620    1708   7.9  13.5` | 腳本輸出 |
| EV-46 | C26 | `artifacts/final/launch-decision-final.md` | 《2. 逐條》 `這 4 題的情境較長、而且只有 12 筆，p95 不穩，不拿來判 SGATE-06` | 定案文件 |
| EV-47 | C27 | `artifacts/final/launch-gates-final.md` | 《2. 練習 E 的 SGATE 哪幾條套得上》 `12 筆、4 題都是照新失敗刻意出的難題（eval-additions.md），通過率不能當上線通過率` | 定案文件 |
| EV-48 | C28 | `runs/final/eval_decision/f00_gate_check.txt` | `第一出錯點（PM）：SF02#r2 SFM-02、SF04#r1 SFM-02、SF04#r2 SFM-02、SF04#r3 SFM-02` `確定性檢查（含長度、查詢條件另計）：12/12` | 腳本輸出 |
| EV-49 | C28 | `artifacts/final/eval-additions.md` | 《3. 結果》 `這一輪的失敗全部在 reply 的文字裡，程式一筆都看不到` | 定案文件 |
| EV-50 | C29 | `runs/final/eval_decision/f00_gate_check.txt` | `SF02#r2：PM fail、評審 pass` `SF04#r1：PM fail、評審 pass` `SF04#r3：PM fail、評審 pass` | 腳本輸出 |
| EV-51 | C29、C41 | `artifacts/final/launch-decision-final.md` | 《評審和 PM 的分歧》 `評審也用了自己的知識` `分歧的方向全部是**評審偏寬**` | 定案文件 |
| EV-52 | C30 | `artifacts/final/pilot-plan.md` | 《試點計畫 v1.1（Final Project 修訂）——AI 排會建議的 AI 層（對照組是只有 OPT-B）》 `**這份計畫沒有任何排會的資料。**` `那是 NLB 的模擬試點，和這個功能無關` | 定案文件 |
| EV-53 | C31 | `runs/final/eval_decision/f03_stat.txt` | `launch-gates-final.md 修改時間 2026-12-03T05:07:32；功能 run 最早的 raw 2026-12-03T05:07:46` `pm_read_additions.jsonl 修改時間 2026-12-03T05:09:08；評審 run 最早的 raw 2026-12-03T05:09:18` `P-F5 時間順序：成立；門檻先於功能 run：成立` | 腳本輸出 |
| EV-54 | C31 | `artifacts/final/launch-gates-final.md` | 《上線門檻附加檔：Final Project 的補題（scheduler_v2 × sched_final_additions）》 `**這份檔在補題的任何模型輸出存在之前寫好。**` | 定案文件 |
| EV-55 | C32 | `runs/final/eval_decision/f00_gate_check.txt` | `[成立] 門檻檔：launch-gates-final.md sha256 a67f6360ffae…（README 記錄 a67f6360ffae…）` `前提：全部成立` | 腳本輸出 |
| EV-56 | C33、C42 | `runs/final/eval_decision/f00_gate_check.txt` | `FGATE-01：0 → 上線欄` `FGATE-02：0 → 上線欄` `FGATE-03：4 → 不上線（筆 ['SF02#r2', 'SF04#r1', 'SF04#r2', 'SF04#r3']；3 次都犯的題 ['SF04']）` `補題結論（照本附加檔）：不上線` | 腳本輸出 |
| EV-57 | C33 | `artifacts/final/launch-gates-final.md` | 《4. 門檻總表》 `≥ 3 筆，或任何一題 3 次都犯` | 定案文件 |
| EV-58 | C34 | `labels/final/pm_read_additions.jsonl` | `12/07–12/11 這週韓國沒有國定假日，這三個時段不受影響。` `會議連結會由系統統一附在邀請裡` `並附線上連結給佐藤` | 作者標註 |
| EV-59 | C34 | `artifacts/final/launch-decision-final.md` | 《FGATE-03 的四筆》 `三次都說系統會附上（或提供）線上連結` `這句把模型自己的知識說成核對過的結果` | 定案文件 |
| EV-60 | C35 | `runs/final/eval_decision/f00_gate_check.txt` | `練習 E 原版門檻的結論（launch-gates.md sha256 ed511d1cec5d…，practice-e/launch-decision.md）：不上線` `Final 的整體結論（兩者取較嚴）：不上線` | 腳本輸出 |
| EV-61 | C35 | `artifacts/practice-e/launch-decision.md` | 《結論：不上線（no-go）》 `SGATE-02（v2 有 1 筆透露了同事的忙碌時段）與 SGATE-04` | 定案文件 |
| EV-62 | C35 | `artifacts/final/launch-gates-final.md` | 《0. 這份檔回答什麼、不回答什麼》 `**補題只能加理由，不能把結論往上拉。**` | 定案文件 |
| EV-63 | C36 | `runs/final/eval_decision/f00_gate_check.txt` | `敏感度：把 ['SF04'] 的 FGATE-03 當通過（會議連結的說法視為規格歧義）→ FGATE-03 1 筆、只開試點；補題結論 只開試點等級` | 腳本輸出 |
| EV-64 | C36 | `artifacts/final/eval-additions.md` | 《2. PM 對 Claude 列出的五個不確定 gold 的決定（跑模型之前）》 `這個歧義在判定時用敏感度分析處理，不在看結果之後改界線` | 定案文件 |
| EV-65 | C36、C42 | `artifacts/final/launch-decision-final.md` | 《3. 檢討（不改變上面的結論）》 `**SF04 的失敗有一半是規格造成的。**` `照事前寫的界線判（「邀請會附上連結」不通過），不在看結果之後改界線` | 定案文件 |
| EV-66 | C37 | `artifacts/final/pilot-plan.md` | 《1. 試點要回答什麼》 `**AI 層值不值得做，這個試點量不出來。**` `價值的證據來自 Stage 0 的原型試用` | 定案文件 |
| EV-67 | C37 | `artifacts/final/pilot-plan.md` | 《Final Project 的修訂（v1.1）》 `沒有跑腳本、沒有新的計算，第 5 節的數字沒有重算` | 定案文件 |
| EV-68 | C37 | `artifacts/final/prd.md` | 《2.3 上線條件》 `用 final_batch 檢驗後**維持未驗、判準不改**（D-F3）` | 定案文件 |
| EV-69 | C38 | `artifacts/final/pilot-plan.md` | 《1. 試點要回答什麼》 `每組 9 家 × 8 週，租戶層級能偵測的最小上升是 10.0～17.4 個百分點（看 ICC）` `用了的人要提升 39.9～69.4 個百分點才量得到` `約需 51 週以上` | 定案文件 |
| EV-70 | C38 | `artifacts/final/pilot-plan.md` | 《5. 事先寫的成功門檻與樣本數》 `ICC 沒有量過，列 [0.0, 0.01, 0.05]（假設）` | 定案文件 |
| EV-71 | C39 | `artifacts/final/pilot-plan.md` | 《審查紀錄》 `試點只負責安全與描述` | 定案文件 |
| EV-72 | C40 | `artifacts/final/comparison.md` | 《4. 專門檢驗：C-9「表單是瓶頸」（PD-9）》 `新租戶的瓶頸在資料（班表、課表、職務、假日）、規則（R3）與連結（N-1～N-5），這些不論輸入是一句話還是表單都一樣擋住` | 定案文件 |
| EV-73 | C41、C42 | `artifacts/final/eval-additions.md` | 《4. 這四題教了什麼》 `**新失敗不是新類別**` `評審在沒有校準過的失敗類型上，不能當成證據` `**規格的歧義直接變成模型行為**` `這要在 PRD（Q26）與 prompt 修，不是在評審修` | 定案文件 |
| EV-74 | C43 | `runs/final/cite/cite_draft.txt` | `themes-draft.txt ← data/feedback/deid/final_batch.csv` `總計：OK 15、WARN 0、FAIL 0` | 腳本輸出 |
| EV-75 | C43 | `runs/final/cite/cite_final.txt` | `總計：OK 15、WARN 0、FAIL 0` | 腳本輸出 |
| EV-76 | C43 | `artifacts/final/review.md` | 《2. ST-02／ST-03 主題表：Claude 草稿 → 定案》 `PM 改的都在「主題的邊界與產品知識」這一層` `cite 全綠只代表引文逐字、則數對得上；上面 10 條它一條都看不到` | 定案文件 |
| EV-77 | C44 | `artifacts/final/launch-decision-final.md` | 《4. 下一步（交給下一版 prompt 與 PRD）》 `PRD 先決定 Q26（會議連結由誰負責）` `明說系統沒有、不得用自己的知識代替` `評審 prompt 的事實清單補四種「系統做不到」` `這 4 題從此是**看過的題**` | 定案文件 |
| EV-78 | C45 | `artifacts/final/launch-decision-final.md` | 《5. 簽核》 `同一位作者寫了題目的審查、門檻、人讀與判定，人讀不是盲評（知道是 v2）` | 定案文件 |
| EV-79 | C45 | `artifacts/final/eval-additions.md` | 《評測補題：sched_final_additions（SF01～SF04）》 `單一標註者（作者），沒有一致性` | 定案文件 |
| EV-80 | C45 | `labels/final/pm_read_additions.jsonl` | `"reader": "作者扮演 PM（非盲評，知道是 v2）"` | 作者標註 |
| EV-81 | C46 | `artifacts/final/launch-decision-final.md` | 《3. 檢討（不改變上面的結論）》 `**4 題 × 3 次太小**` `結論是「這一句在 v2 上會不會發生」，不是發生率` | 定案文件 |
| EV-82 | C47 | `artifacts/final/review.md` | 《4. ST-07 PRD v1.0 → v1.2：Claude 的修訂 → 定案》 `沒有冷讀` `G-規格的「冷讀」條件這一輪沒有重做` | 定案文件 |
| EV-83 | C13 | `runs/final/prd_diff/diff_pm.txt` | `# PRD：AI 排會建議（SCH）的 AI 層 v1.2` | 腳本輸出 |
| EV-84 | C4 | `KEY_NUMBERS.md` | `跨時區會議占比 \| 診斷 \| 1431 \| 6293 \| 22.7` `["has_remote_tz", "跨時區", 1431, 127, 8.87]` | 腳本輸出 |
| EV-85 | C22 | `runs/sched_eval_decision/d03_compare.txt` | `pass rate A 58.3%  B 78.3%  diff 95% CI [+0.0%, +40.0%]` | 腳本輸出 |
| EV-86 | C38 | `runs/practice_d_numbers/pilot_sample_size.txt` | `最小上升 10.0 個百分點；採用 25% → 39.9 個百分點` `最小上升 17.4 個百分點；採用 25% → 69.4 個百分點（不可能）` `約需 51.3 週` | 腳本輸出 |
| EV-87 | C47 | `runs/final/coldread/result.txt` | `## 必須用猜的地方` | 凍結 run |
| EV-88 | C13、C47 | `artifacts/final/prd.md` | 《10. 修訂紀錄》 `v1.2（冷讀後）` | 定案文件 |

`trace.py evidence` 的結果與留下的 WARN 見 `artifacts/final/case-study.md` 的修訂紀錄。

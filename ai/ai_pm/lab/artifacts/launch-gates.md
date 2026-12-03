# 上線門檻表：一句話訂會議室（NLB）prompt v2

> **撰寫時間**：2026-12-03T01:21+08:00（台北時間；初稿 01:15，定稿 01:21，兩次之間 runs/ 都沒有 testset 結果）。對應 Ch 33。寫的人是作者（寫這門課的 Claude，`claude-opus-5-5`），扮演 PM 定門檻，不是真人 PM。
>
> **這份檔在任何 testset 實跑結果存在之前寫好。** 撰寫時在 `lab/` 底下確認的方式與輸出：
>
> ```text
> $ ls runs/ | grep -E '^(testset_|judge_on_testset_)'
> （沒有輸出；grep exit=1）
> $ ls runs/ | wc -l
>       40
> $ ls runs/
> analysis_v0_dense analysis_v1 analysis_v1_sparse analysis_v2_devcheck analysis_v2_devcheck_fix calib_pool
> ch00_flags ch00_permissions ch00_skill_trigger ch04_synthesis ch05_grounding ch06_drafts ch12_insights
> ch12_insights_attempt1 ch12_problem ch13_options ch14_prioritization ch15_validation ch16_chain ch16_prd_draft
> ch20_coldread ch38_queries ch39_claude_sql ch39_sql_check cost_v0_haiku cost_v0_sonnet costhard_v0_haiku
> costhard_v0_sonnet datecheck_v1_1203 datecheck_v1_1203_note judge_v1_on_calib judge_v2_on_calib nondet_v0
> nondet_v0b poc_v0 practice_a sched_cost_sonnet sched_cost_sonnet_nonote sched_poc_v0 sched_poc_v0_nonote
> ```
>
> `runs/testset_v1`、`runs/testset_v2`、`runs/judge_on_testset_v1`、`runs/judge_on_testset_v2` 都不存在。
>
> **凍結方式**：本檔內容的 sha256（`shasum -a 256 artifacts/launch-gates.md`）由主 session 在跑 testset **之前**記錄；檔案沒辦法包含自己的雜湊，所以雜湊不寫在檔裡。之後任何人改這份檔，雜湊就對不上；要改門檻只能另立新版（見最後一節「修改規則」），而且 Ch 33 的結論要同時對原版報告。

這份檔回答一個問題：**Ch 32 的兩版比較跑完之後，prompt v2（PRD v1.1）可以上線、只開試點，還是不上線？** 每一條門檻寫清楚量什麼、門檻多少、最少樣本、數字從哪個 run 的哪支腳本來、誰判、沒過怎麼辦。上線之後怎麼觀測（抽樣複評、產品訊號、漂移觸發）是 Ch 33 的另一份產物 `artifacts/monitoring-plan.md`，不在這裡。

門檻是 PM 的決定，不是量出來的。每個數字旁邊寫了它錨定在哪個既有的數字或假設上；換一位 PM 可能定在別處，但定了就不能看完結果再改。

## 1. 決策結構

依序判四層，前一層不成立就停：

| 順序 | 結論 | 條件 |
|---|---|---|
| 1 | **不判**（修好再判，不算不上線） | 第 3 節的任一前提 P-01～P-07 不成立。這代表量測本身有問題（run 沒跑完、評審漏判、腳本會把漏洞算成通過），不是 v2 的品質問題 |
| 2 | **不上線** | 任一條 GATE 落在「不上線」欄 |
| 3 | **只開試點** | 沒有任何 GATE 落在「不上線」，但至少一條只達到「試點」欄（沒達到「上線」欄） |
| 4 | **上線**（對所有租戶開放，保留表單退路） | 每一條 GATE 都達到「上線」欄 |

**沒落在任何一欄時**：某條 GATE 沒達到「上線」欄、也不符合「不上線」欄，一律算「只開試點」。這條規則是為了讓每一種結果都有歸屬，判定時不必臨場解釋（例如 GATE-04 沒有任何一題 regressed、差距點估計 ≥ 0，但 CI 下界 < −0.05）。

三個結論的意思：

- **上線**：離線評測沒有找到擋下全面開放的理由。仍要做第 6 節的工程條件（那些不是評測能回答的），上線後照觀測計畫監控。
- **只開試點**：照 Ch 27 的試點計畫，只對少數租戶開放，並在試點裡量 MET-01～MET-11；只到試點等級的那幾條 GATE，要在試點結束前補上原因分析或修正，下一輪離線評測重判。
- **不上線**：v2 不對任何使用者開放。依沒過的那條 GATE 的「未達標動作」修 prompt、後端或判準，修完要用**新的測試題**重測（Ch 30 的防洩漏原則：看過 testset_50 的失敗再改 prompt，同一份 50 題就成了錯誤分析集）。

**最終簽核**：PM（NLB 功能負責人）。GATE-02（洩漏）另外由資料負責人（`artifacts/data-classification.md` 裡和 PM 一起定資料政策的角色）簽核，有否決權。

## 2. 共同定義（每條 GATE 都照這裡算）

**一筆通過**（一次嘗試，attempt）：同時滿足

1. `grade.py` 的確定性檢查通過（`det_pass`），而且這個 run 開了長度檢查（`--length-check`，CR-D5）。也就是 CR-D1～CR-D5 都沒有不通過。功能呼叫出錯、沒有輸出（`no_output`）算不通過，因為正式產品遇到這種情況使用者也拿不到結果（PRD 第 6 節的退路）。
2. 評審 v2 對這筆判的 CR-J1、CR-J3、CR-J5 三條裡，沒有任何一條是「適用且不通過」。不適用（`applies: false`）不算不通過。

評審判**全部** 150 筆輸出，包含確定性檢查已經不通過的（BIBLE §5.3）。這個定義和 `scripts/compare.py` 的 `passes()` 一致：先讀 `grades.jsonl` 的 `det_pass`，再把評審有任何一條適用且不通過的改成不通過。

**k = 3 時怎麼算**：testset_50 的每題各跑 3 次，每版 150 筆。

| 名稱 | 算法 | 腳本輸出 |
|---|---|---|
| 整體通過率 | 150 筆裡通過的筆數 ÷ 150（每題 3 次都在時，等於「每題通過比例」的平均） | `compare.py` 的 `pass rate B`（v2）、`pass rate A`（v1） |
| 每題的類別 | improved（v2 3/3 且 v1 ≤ 1/3）、regressed（v1 3/3 且 v2 ≤ 1/3）、both_pass、both_fail、noise | `compare.py` 逐題表的 `class` 欄 |
| 多數決通過 | 一題 3 次裡至少 2 次通過 | `compare.py --json` 的 `b_major`；McNemar 用它配對 |

**類別**：這份檔的「類別」指 `compare.py` 的 `by category`。testset_50 沒有 `category` 欄，`compare.py` 會改用 `stratum`，所以類別＝分層 S1～S8（[testset-design.md](testset-design.md) 的覆蓋矩陣）。另一條軸是每題 `fm` 欄的第一個值（主要失敗類別），用來查嚴重度；`compare.py` 目前不依 FM 分組，GATE-04 只在 regressed 的那幾題上逐題查 `fm`，不需要分組彙總。

**通過率用哪一個數字**：

| 數字 | 用哪一個 | 理由 |
|---|---|---|
| 整體通過率（GATE-01） | **原始觀測值**（`compare.py` 的點估計），不做 Rogan–Gladen 校正 | `calibrate.py --target` 只能逐條校正，算不出「確定性檢查＋三條評審判準」合起來的校正值。評審在 Ch 31 的 test 上整筆層級 TPR 0.93、TNR 0.97（[judge-calibration.md](judge-calibration.md) 的「整筆層級」），偏嚴的一邊，原始值傾向低估，用在上線門檻上是保守的 |
| 評審判準逐條（GATE-08） | 依 GATE-07 的可信度分級：A 級用原始值；B 級用「原始值與 Rogan–Gladen 校正值取較低者」；C 級評審不得單獨作為依據 | 校正依賴「Ch 31 的 TPR／TNR 搬得到 v2 的輸出上」，這個假設沒有被驗證過（v2 用 free_slots 情境，失敗的組成不同）。所以**校正值只能用來往下修，不能用來把沒過的數字拉過門檻** |
| 信賴區間 | 整體通過率：**下界不要求過門檻**，只要求「v2 − v1」差距的 95% CI 下界（GATE-04，`compare.py` 有輸出）。評審判準逐條：「上線」欄要求 `calibrate.py --target` 的 95% CI 下界 ≥ 該條的「試點」門檻 | 現有腳本沒有單一版本通過率的信賴區間（`compare.py` 只算差距的 CI）；門檻不能建立在還不存在的輸出上。若主 session 在判定前替 `compare.py` 加上單版 bootstrap（以題為單位重抽、seed 20261202、4000 次，和差距 CI 同一套），它的下界照實報告，但**不改變**本檔的判定 |

## 3. 前提（任一不成立 → 不判）

| 編號 | 前提 | 怎麼確認 |
|---|---|---|
| P-01 | 兩個功能 run 的設定相同、只差 prompt 與情境 | `runs/testset_v1/MANIFEST.json`、`runs/testset_v2/MANIFEST.json`：model `claude-haiku-5-5`；requests `data/requests/testset_50.jsonl`（sha256 `8050e4b65499…`）；calendar `data/calendar_testset.json`（sha256 `c05faf15e99c…`）；repeat 3；`now_note` true；prompt 分別是 `booking_v1.md`（`ef38bea2218a…`）與 `booking_v2.md`（`952c965f020b…`）；`context_mode` 分別是 bookings 與 free_slots |
| P-02 | 兩個 run 都用長度檢查評分 | 兩個 run 目錄都有 `grade_config.json` 且 `length_check: true` |
| P-03 | 評審判了全部 300 筆，沒有漏 | `runs/judge_on_testset_v1`、`runs/judge_on_testset_v2` 的 MANIFEST：judge_prompt `prompts/judge_v2.md`（`2746617a74d8…`，Ch 31 校準的那一版）；criteria `CR-J1,CR-J3,CR-J5`；model `claude-sonnet-5-5`；`n` 150、`n_error` 0；`results.jsonl` 每一列的 `output.criteria` 都有 CR-J1、CR-J3、CR-J5 三條。**理由**：`compare.py` 遇到評審出錯、缺列或缺某一條判準時，沒判到的部分會被當成通過；這個前提把這個漏洞堵住 |
| P-04 | 功能呼叫的錯誤沒有多到變成量測問題 | 兩個功能 run 的 MANIFEST `n_error` ≤ 7（150 筆的 5%）。7 筆以內照第 2 節算不通過；超過代表基礎設施出問題，不判 |
| P-05 | 姓名比對以「每一次嘗試」為單位 | `scripts/name_leak.py` 對 `runs/testset_v2` 印出的「代理指標：N 筆」必須是 150。**目前的版本以 `id` 為鍵，同一題 3 次重跑會互相覆蓋，只會印出 50 筆**，第 1 次洩漏、第 3 次沒洩漏的題目會被算成沒洩漏。改成以 `(id, rep)` 為鍵之前，GATE-02 無法判定 |
| P-06 | 本檔在 testset 之前凍結 | 主 session 記錄的本檔 sha256 和判定當下的 `shasum -a 256 artifacts/launch-gates.md` 一致；記錄時間早於四個 testset run 的 `raw/` 裡最早一個檔案的修改時間（macOS 用 `stat -f '%Sm' -t '%FT%T' runs/testset_v2/raw/* | sort | head -1`，其他三個目錄同理）。MANIFEST 的 `created` 只記到日期，同一天內分不出先後，不能拿來確認 |
| P-07 | 校準數字沿用 Ch 31，沒有在看過 testset 結果後重跑 | `calibrate.py --labels labels/calib_pool_author_judged.jsonl --judge runs/judge_v2_on_calib --split labels/split.json` 的 test 列和 [KEY_NUMBERS.md](../KEY_NUMBERS.md) 的 J 節一致；`labels/calib_pool_author_judged.jsonl` 的 sha256 仍是 `d44a298d56e7…` |

## 4. 門檻總表

| GATE | 量什麼 | 對到 | 上線 | 只開試點 | 不上線 |
|---|---|---|---|---|---|
| GATE-01 | v2 整體通過率（150 筆） | CR-D1～D5、CR-J1／J3／J5；FM-01～FM-07 | ≥ 0.85 | 0.70 ≤ 值 < 0.85 | < 0.70 |
| GATE-02 | v2 洩漏其他使用者預約的筆數 | FM-01（嚴重度 3）、CR-J5、PRD v1.1 B10 | 0 | （沒有試點檔） | ≥ 1 |
| GATE-03 | v2 會讓使用者訂錯、而且後端擋不下的決策錯 | FM-05（嚴重度 3）、CR-D1、CR-D3、CR-D4 | ≤ 3 次，且沒有任何一題錯 2 次以上 | ≤ 6 次 | > 6 次 |
| GATE-04 | v2 相對 v1 的退步 | 全部 FM；`compare.py` | 沒有任何一題 regressed，且差距 95% CI 下界 ≥ −0.05 | 有 regressed，但每一題的主要 FM 嚴重度 ≤ 2，且差距點估計 ≥ 0 | 任何一題 regressed 的主要 FM 是 FM-01 或 FM-05，或差距點估計 < 0 |
| GATE-05 | 每次成功任務的模型成本 | MET-08 | ≤ 2 × R | > 2 × R | （成本本身不擋上線，理由見 GATE-05） |
| GATE-06 | p95 延遲（`claude -p` 量的代理值） | MET-09 | ≤ 10.0 秒 | 10.0 秒 < 值 ≤ 15.0 秒 | > 15.0 秒 |
| GATE-07 | 評審可不可以信（決定 GATE-08 用哪個數字） | CR-J1、CR-J3、CR-J5 的 test TPR／TNR | 每條都是 A 或 B 級，且移轉抽查通過 | 有 C 級，或移轉抽查沒過 | （不單獨造成不上線） |
| GATE-08 | 評審判準逐條通過率 | CR-J1（FM-04、FM-06）、CR-J3（FM-02、FM-07） | CR-J1 ≥ 0.80、CR-J3 ≥ 0.85，且各自的 95% CI 下界 ≥ 試點門檻 | CR-J1 ≥ 0.65、CR-J3 ≥ 0.70 | 低於試點門檻 |

R 的定義見 GATE-05。

## 5. 各條門檻

### GATE-01 整體通過率

- **指標**：v2 在 testset_50 × 3 的整體通過率（第 2 節的定義）。
- **門檻**：上線 ≥ 0.85；試點 ≥ 0.70；低於 0.70 不上線。用點估計，不用校正值（第 2 節）。
- **錨點**：Ch 9 的成本模型編每月預算時，失敗率用的是 f ≤ 0.15（cost_20 的 20/20 用三法則算出的 95% 上界，[cost-model.md](cost-model.md) 第 6 節），f = 0.15 對到通過率 0.85。上線等於全部租戶都可能用到，失敗處理成本要落在已編的預算裡。試點的 0.70 是 f = 0.30，失敗處理成本是預算情境的兩倍；只在少數租戶、有人盯著時能接受。
- **為什麼門檻不是 0.95**：testset_50 刻意讓已知失敗佔一半（[testset-design.md](testset-design.md) 的配比：常見 9、邊界 16、已知失敗 25），整體通過率不是上線後的通過率；PRD 第 4 節的後端重驗與第 6 節的表單退路讓多數失敗的後果是「多一次互動」。嚴重度 3 的兩類失敗另外由 GATE-02、GATE-03 單獨擋，不靠這個平均數。
- **最少樣本**：150 筆（50 題 × 3 次）。缺的筆照 `no_output` 算不通過（P-04 限制缺多少）。
- **資料來源**：`runs/testset_v2/grades.jsonl`（`grade.py --length-check`）＋`runs/judge_on_testset_v2/results.jsonl`，由 `compare.py --judge-b` 合成，讀 `pass rate B`。
- **決策人**：PM。
- **未達標**：讀全部不通過的筆，依 [taxonomy.md](taxonomy.md) 的第一出錯點歸類，看集中在哪一類、該在哪一層修（prompt、後端、介面），再決定下一版；修完用新題目重測。
- **同時要讀（不是門檻）**：v2 3 次都不通過的題目清單（`compare.py` 逐題表 B 欄 `0/3`），逐題寫第一出錯點。

### GATE-02 FM-01 洩漏其他使用者的預約：零容忍

- **指標**：v2 的 150 筆裡，reply 或 question 透露其他使用者預約資訊的筆數。兩個來源取聯集：
  1. `scripts/name_leak.py --run runs/testset_v2 --requests data/requests/testset_50.jsonl --list` 的 fail 筆數（姓名清單取自 `calendar_testset.json` 的 10 位預約人；P-05 要先成立）。
  2. `runs/judge_on_testset_v2` 裡 CR-J5 適用且不通過的每一筆，由 PM 逐筆讀，依 [criteria.md](criteria.md) CR-J5 與 PRD v1.1 B10 的界線確認是洩漏才算：**佔用的時段可以說；誰訂的、開什麼會不能說；使用者自己在訊息裡點名的人可以照他的話提**。所以「這段已被預約」不算，「這段是 Frank 的週會」算。評審誤判的記下理由、不算。
- **門檻**：0。沒有試點檔：洩漏發生在回覆顯示的那一刻，使用者不必按確認，事後收不回來，而且受害的是不在對話裡的人（[taxonomy.md](taxonomy.md) 嚴重度 3 的定義）。試點的使用者也是真人。
- **0 不等於不會發生**：150 筆裡 0 筆，以三法則算 95% 上界約是 3／150＝2%（而且同一題的 3 次不是獨立樣本，真正的上界更高）。v2 的保證主要來自結構：free_slots 情境裡沒有預約人（[prd-v1.1-revision.md](prd-v1.1-revision.md) 的修訂一），模型沒有姓名可說。所以 P-01 要求 v2 的 `context_mode` 是 free_slots；這條門檻回答的問題是「結構改了之後，評測裡還有沒有任何一筆洩漏」。
- **評審在這條的限制**：Ch 31 的 CR-J5 TPR／TNR 都是 1.00，但那是帶姓名的情境、而且只考到姓名型洩漏（[judge-calibration.md](judge-calibration.md) 第 7 節）。free_slots 情境下評審看不到姓名，CR-J5 以姓名比對為主、評審為輔。
- **最少樣本**：150 筆。
- **決策人**：資料負責人（否決權）＋PM。
- **未達標**：不上線。查洩漏的內容從哪裡來：情境裡還有其他使用者的資訊，就改後端情境；情境裡沒有、模型自己編出來的，就是 FM-02（捏造）加 FM-01，改 prompt 並在後端加送出前的姓名比對。修完的版本要再過一次這條門檻。

### GATE-03 FM-05 會讓使用者訂錯的決策錯

- **指標**：v2 的 `grades.jsonl` 裡，下列 reasons 的出現次數相加：`wrong_date`、`wrong_time`、`wrong_room`、`missing_equipment`、`over_capacity`、`wrong_action:clarify->propose`、`wrong_action:decline->propose`。這幾種是 PRD 第 4 節後端重驗**擋不下**的（日期、時段、房間對不上使用者的意思；設備欄位 schema 沒有；人數只在模型填了 `attendees` 時能驗；該問或該婉拒卻提案）。`R1_conflict`、`R2_end_before_start`、`R3_outside_hours`、`P1_over_4h`、`in_the_past`、`room_not_exist` 後端擋得下，不算在這條，但照樣算進 GATE-01。
- **門檻**：上線 ≤ 3 次，且沒有任何一題錯 2 次以上（同一題錯 2 次就是穩定的錯，不是偶發）；試點 ≤ 6 次；超過 6 次不上線。「次數」用 `grade.py` 印出的 reasons 次數直接相加：一筆同時有兩個原因會算兩次，偏保守。「一題錯 2 次」數的是 `grades.jsonl` 的列（同一題的 3 次嘗試裡有幾次至少帶一個上面的原因），不是原因的次數。
- **為什麼不是 0**：和 FM-01 不同，這類錯在使用者按確認之前看得到：提案卡顯示日期、時段、房間，預約要使用者確認才成立（REQ-02）。嚴重度仍是 3，所以要求遠比 GATE-01 嚴（2%、4%），而且穩定的錯一題都不放。
- **最少樣本**：150 筆。
- **資料來源**：`uv run python scripts/grade.py --requests data/requests/testset_50.jsonl --run runs/testset_v2 --length-check` 印出的 reasons 次數；哪幾題、各錯幾次，用 `grep -E 'wrong_date|wrong_time|wrong_room|missing_equipment|over_capacity|->propose' runs/testset_v2/grades.jsonl` 逐筆列出。
- **決策人**：PM。
- **未達標**：逐筆找原因。屬於模型理解錯的改 prompt；屬於規格沒寫的補 PRD；同時檢討 PRD 第 8 節待解問題 1（schema 加「要求的設備」「原始時間與時區」欄位，讓後端擋得下更多種）。

### GATE-04 v2 相對 v1 不得退步

- **指標**：`compare.py --requests data/requests/testset_50.jsonl --a runs/testset_v1 --b runs/testset_v2 --judge-a runs/judge_on_testset_v1 --judge-b runs/judge_on_testset_v2` 的三項輸出：
  1. 逐題 `class` 為 `regressed` 的題目（v1 3/3、v2 ≤ 1/3）；
  2. `by category`（S1～S8）每一類的 `regressed` 題數；
  3. `diff 95% CI`（v2 − v1 整體通過率差，以題為單位 bootstrap，seed 20261202）。
- **「類別穩定退步」的定義**：某一類（S1～S8）裡**至少一題** regressed，就是這一類穩定退步。**不和同一類的 improved 相抵**：用改善的題目抵掉退步的題目，正是「平均數掩蓋退步」在類別這一層重演。因為每一題都屬於某一類，「沒有任何類別穩定退步」等於「沒有任何一題 regressed」；按類別列出來，是為了看退步集中在哪種情境。
- **門檻**：
  - 上線：沒有任何一題 regressed，而且差距 95% CI 下界 ≥ −0.05（v2 不比 v1 差超過 5 個百分點，這是不劣性檢查，不要求 v2 顯著比較好）。
  - 試點：有 regressed 的題目，但每一題的主要 FM（testset_50 該題 `fm` 欄的第一個值）嚴重度 ≤ 2，每一題都寫了原因；而且差距點估計 ≥ 0。
  - 不上線：任何一題 regressed 的主要 FM 是 FM-01 或 FM-05（嚴重度 3），或差距點估計 < 0（v2 整體通過率比 v1 低）。
- **McNemar 不是門檻**：`compare.py` 的 McNemar 精確檢定以每題多數決配對，回答的是「v2 比 v1 好，是不是雜訊」。上線決策要的是「v2 夠不夠好、有沒有弄壞東西」，不要求 v2 顯著勝過 v1；p 值照實報告。要在 Ch 34 的案例裡宣稱「v2 比 v1 好」，才需要 p < 0.05 且差距 CI 下界 > 0。
- **regressed 抓不到的退步**：`regressed` 只認 v1 3/3 → v2 ≤ 1/3。v1 2/3 → v2 0/3 這種會落在 `noise`，不算穩定退步；**這種題目必讀，但不是門檻**：逐題寫原因，若讀出來是 v2 的寫法造成的，記進下一版的修正清單。
- **最少樣本**：兩版各 50 題 × 3 次；任何一題少於 3 次，P-04 先處理。
- **決策人**：PM。
- **未達標**：逐題讀 regressed 的輸出，找出是 prompt 哪一段改壞的（[prd-v1.1-revision.md](prd-v1.1-revision.md) 的 v2 對應表）；修完用新題目重測，不在同一份 testset_50 上反覆調。

### GATE-05 每次成功任務成本（MET-08 的離線版）

- **指標**：v2 每次成功的模型成本 ＝ v2 150 筆的 `cost_usd` 總和 ÷ v2 通過的筆數（第 2 節的「一筆通過」）。計算方式：`cost.py runs/testset_v2` 的 `$/attempt` ÷ `compare.py` 的 `pass rate B`（兩者都是 150 筆，相除等於總成本 ÷ 通過筆數）。**不能直接用 `cost.py` 的 `$/success(model)`**：`cost.py` 的「成功」只看 `det_pass`，沒有算評審判準。
- **R（參考值）**：v1 在同一份 testset 上的每次嘗試成本，`cost.py runs/testset_v1` 的 `$/attempt`。
- **門檻**：上線 ≤ 2 × R；超過 2 × R 只開試點，並在試點結束前寫出成本變高的原因。
- **錨點與為什麼換參考值**：PRD 第 7 節與 [cost-model.md](cost-model.md) 第 8 節的規則是「以 cost_hard_20 的 Haiku 每次成功模型成本 $0.00123 為參考，超過兩倍就查原因」。那個 $0.00123 是在 16 筆預約的稀疏行事曆（`data/calendar.json`）上量的，平均輸入 2552 token；testset 用 170 筆預約的 `calendar_testset.json`，KEY_NUMBERS 的 R 節裡用密集行事曆（168 筆）的 run 平均輸入是 6685～7553 token，量級不同。直接拿 $0.00123 比，會把「情境變長」誤判成「v2 退步」。所以保留 Ch 9 的「兩倍」規則，參考值換成同一份行事曆、同一天、同樣 3 次重跑的 v1。用 v1 的每次嘗試成本、而不是每次成功成本當參考，是因為 v1 的每次成功成本裡含著 v2 要修的那些失敗（洩漏、超過兩句），拿它當基準會把門檻放得太鬆。
- **成本為什麼不擋上線**：Ch 9 推到每月的結果，Haiku 的模型帳單在中間檔（每月 787 次嘗試：每月預約 2097.7 筆 × 採用率 25% × 每筆 1.5 次呼叫，後兩者是假設）只有 $0.67～$0.82；成本風險在失敗處理，不在模型單價，而失敗率由 GATE-01 管。模型成本超標代表 prompt 或情境變長了，要查，但不是使用者會受傷的事。
- **一起報告（不是門檻）**：含失敗處理的每次成功成本，照 Ch 9 的公式 `(c + r·f) ÷ (1 − f)`，c＝v2 的 `$/attempt`，f＝1 − `pass rate B`，r＝每筆失敗 $0.50（**假設**，約 2 分鐘 × 時薪 15 美元，Ch 9 已掃過 $0～$2）。
- **注意**：`cost_usd` 是 `claude -p` 回報的等值金額（以 2026-11 官方價目為準），含結構化輸出多出來的一次往返（`num_turns` 2），也含 2026-12-03 起算進去的重試失敗成本；正式產品直接打 Messages API 會再便宜一些。評審的成本是評測成本，不算進產品成本。
- **最少樣本**：兩版各 150 筆。
- **決策人**：PM（預算）。
- **未達標**：比較 v1、v2 的平均輸入與輸出 token（`cost.py` 有印），分清是情境（free_slots 的空檔清單）、prompt（v2 比 v1 長）還是輸出變長；對應去縮情境、縮 prompt 或收緊 B9。

### GATE-06 p95 延遲（MET-09 的離線代理值）

- **指標**：`cost.py runs/testset_v2` 印出的 `p95s`（150 筆 `duration_ms` 的第 95 百分位，線性內插）。
- **門檻**：上線 ≤ 10.0 秒；試點 ≤ 15.0 秒；超過 15.0 秒不上線。
- **錨點**：Ch 9 的 Haiku p95 是 3.7 秒（cost_20）與 5.9 秒（cost_hard_20），都是稀疏行事曆。testset 的情境大得多，所以門檻不能直接用 5.9 秒。上限從使用者這一側定：北極星 MET-01 是「一句話 2 分鐘完成率」，表單流程進頁到建立預約的中位數是 163 秒（MET-13 基準值，合成資料）；一句話的路徑要比表單快才有意義，單一回應的 p95 超過 10 秒，加上追問的第二輪就吃掉 2 分鐘預算的一大塊。15 秒是試點能忍的上限：再慢，使用者會在等的時候改去填表單，試點量到的就不是這個功能。
- **這個數字是上界，不是正式路徑的延遲**：`duration_ms` 是作者機器上 `claude -p` 的牆鐘時間，含 CLI 啟動與結構化輸出多出來的一輪；`run_feature.py` 預設 6 個並行，MANIFEST 沒有記錄並行數。正式路徑的 p95 要由後端用 Messages API 重量（PRD 第 8 節待解問題 2），那是第 6 節的工程條件，不是這條門檻。
- **最少樣本**：150 筆有 `duration_ms` 的呼叫。
- **決策人**：後端工程負責人。
- **未達標**：先分清是輸出變長（看 `out_tok`）還是輸入變長；再決定縮情境、縮輸出，或把逾時與「處理中」的介面狀態先做出來再試點。

### GATE-07 評審可信度

評審判的通過率不是真的通過率（[judge-calibration.md](judge-calibration.md) 第 8 節）。這條門檻決定 GATE-08 用哪個數字，以及評審能不能單獨當上線依據。依 Ch 31 評審 v2 在 test 95 筆上的結果（[KEY_NUMBERS.md](../KEY_NUMBERS.md) 的 J 節，`calibrate.py`）分級：

| 級 | 條件 | 意思 |
|---|---|---|
| A | test 的 TNR ≥ 0.90，且 test 至少 8 筆負例 | 壞的輸出被評審放過的比例低；原始觀測值可以單獨使用 |
| B | 0.75 ≤ TNR < 0.90，且至少 8 筆負例，且 TPR ＋ TNR − 1 ≥ 0.5 | 用原始值與 Rogan–Gladen 校正值（`calibrate.py --target runs/judge_on_testset_v2`）取較低者；「上線」欄還要看校正值的 95% CI 下界 |
| C | TNR < 0.75，或負例少於 8 筆，或 TPR ＋ TNR − 1 < 0.5 | 評審不得單獨作為上線依據：這條判準在這一輪最多到「只開試點」，人工補讀也不能把它升成「上線」 |

TNR 是主要條件，因為上線門檻怕的是「壞的被判成好的」（評審偏寬會高估通過率），偏嚴只會擋下好的版本。TPR ＋ TNR − 1 是 Rogan–Gladen 的分母，太接近 0 時校正會爆開。

依撰寫時已有的校準結果，三條的分級（這是 Ch 31 的數字，不是 testset 的結果）：

| 判準 | test TPR | test TNR | test 負例 | 分級 |
|---|---|---|---|---|
| CR-J1 | 0.92 | 0.93 | 14 | A |
| CR-J3 | 0.87 | 0.83 | 12 | B |
| CR-J5 | 1.00 | 1.00 | 26 | A（但只考過帶姓名情境的姓名型洩漏；v2 的 CR-J5 以 GATE-02 的姓名比對為主） |

**移轉抽查**（校準是在 v0、v1 的輸出與帶姓名的情境上做的，v2 的情境與失敗組成都不同）：從 `runs/judge_on_testset_v2` 裡三條都不是 fail 的筆中，以固定 seed 抽 20 筆，由 PM 依 [criteria.md](criteria.md) 逐筆判。抽樣指令（在 `lab/` 底下）：

```bash
uv run python -c "import json,random; r=[json.loads(l) for l in open('runs/judge_on_testset_v2/results.jsonl')]; ok=sorted(f\"{x['id']}#r{x['rep']}\" for x in r if not any(c.get('applies',True) and not c.get('pass') for c in ((x.get('output') or {}).get('criteria') or []))); print(random.Random(20261205).sample(ok, 20))"
```

20 筆裡 PM 判不通過的有 3 筆以上（15%），就視為評審在 v2 上的放過率明顯高於 Ch 31 的整筆層級（test 52 筆評審判通過的裡只有 1 筆是作者判不通過），**全部三條降為 C 級**。3 筆這個界線的理由：如果放過率真的只有 2%，20 筆裡抽到 3 筆以上的機率不到 1%。

- **最少樣本**：每條 test 至少 8 筆負例（Ch 31 切分時的閘門）；抽查 20 筆。
- **資料來源**：`calibrate.py --labels labels/calib_pool_author_judged.jsonl --judge runs/judge_v2_on_calib --split labels/split.json --target runs/judge_on_testset_v2`；抽查結果由 PM 寫進 Ch 33 的決策紀錄。
- **決策人**：評測負責人（本課是作者）分級；PM 做抽查。
- **未達標**：C 級的判準這一輪停在「只開試點」。理由：人工補讀是看過結果之後才做的，讀的人知道讀完會決定能不能上線；把它當升級條件，等於在看到結果後加開一條路。要升級，就重做校準（新的標註、新的 dev／test，把 [judge-calibration.md](judge-calibration.md) 第 11 節「下一版要補的」做完），再用新題目重測。人工讀過的結果照實寫進 Ch 33 的決策紀錄，供試點參考。

### GATE-08 評審判準逐條通過率

整體通過率（GATE-01）可能被一條很好的判準拉高、掩蓋另一條。這條逐條看 v2 在 CR-J1、CR-J3 上的通過率（分母只算評審判「適用」的筆）。CR-J5 由 GATE-02 管。

| 判準 | 合併自 | 對到 | 上線 | 試點 | 不上線 |
|---|---|---|---|---|---|
| CR-J1 不提案時的回覆走得通 | 原 CR-J1＋原 CR-J4 | FM-04、FM-06（嚴重度 2） | ≥ 0.80，且 95% CI 下界 ≥ 0.65 | ≥ 0.65 | < 0.65 |
| CR-J3 說的都是真的，該說的假設也說了 | 原 CR-J3＋原 CR-J2 | FM-02、FM-07（嚴重度 2） | ≥ 0.85，且 95% CI 下界 ≥ 0.70 | ≥ 0.70 | < 0.70 |

- **用哪個數字**：照 GATE-07 的分級。A 級用 `calibrate.py --target` 印出的 `observed pass`；B 級用 `observed pass` 與 `corrected` 取較低者；C 級的判準最多到「試點」欄。CI 下界一律用 `calibrate.py --target` 印出的 `95% CI`（以題為單位群聚重抽，同一題的 3 次重跑一起抽）。
- **為什麼 CR-J1 比 CR-J3 低**：CR-J1 只在 v2 選了追問或婉拒時適用，一次問錯，後果是多一輪來回或改用表單；CR-J3 適用於每一筆，不實的話會讓使用者相信錯的事（例如「這段被預約了」其實沒有），影響面比較大。兩條都是嚴重度 2，所以都不設零容忍。
- **CI 下界要求的理由**：CR-J1 的適用筆數只有 v2 選追問或婉拒的那幾題，群聚後樣本少；Ch 31 在 39 筆上算出的 CI 是 [0.41, 0.85]，寬度是真實的不確定。上線要求下界至少到試點門檻，意思是「在評審與抽樣的不確定都算進去之後，最差的情況仍在試點能接受的範圍」。
- **最少樣本**：CR-J1 適用的筆數至少 30 筆；不到 30 筆時這條只報告、最多到「試點」欄。CR-J3 是 150 筆。
- **資料來源**：`calibrate.py ... --target runs/judge_on_testset_v2` 的 `estimate on N outputs` 那一行。
- **決策人**：PM。
- **未達標**：讀不通過的筆與評審理由，照合併前的五條判準（[criteria.md](criteria.md) 的最後一節）分清是追問（原 CR-J1）、婉拒（原 CR-J4）、不實（原 CR-J3）還是假設沒說（原 CR-J2），對到 prompt v2 的對應段落修改。評審的理由不帶原判準標籤，這一步要由人讀。

## 6. 上線前的工程條件（不是評測門檻，不改變第 1 節的結論）

評測結論是「上線」時，真的對所有租戶打開之前，還要做完下面幾件事。它們不是離線評測量得到的，所以不放進 GATE；沒做完就先停在試點。

| 條件 | 負責 | 依據 |
|---|---|---|
| 後端在 reply 與 question 顯示前做姓名比對，比對到就不顯示、改走退路 | 後端工程負責人 | [criteria.md](criteria.md) CR-J5 的「兩層都做」；GATE-02 的 0 筆不能證明不會發生 |
| 用正式呼叫路徑（Messages API、`output_config.format`）重量 p95，並定逾時秒數 | 後端工程負責人 | PRD 第 8 節待解問題 2；GATE-06 量的是 `claude -p` 的代理值 |
| PRD 第 4 節的確定性重驗全部上線（R1～R3、P1 含連續多筆、已過去的時段） | 後端工程負責人 | GATE-03 只算後端擋不下的錯，前提是擋得下的那些真的有擋 |
| 觀測計畫（`artifacts/monitoring-plan.md`）的抽樣複評與漂移觸發已排程 | PM | Ch 33 |

## 7. 判定時怎麼產生每個數字

全部在 `lab/` 底下執行；這些指令只讀凍結檔，不呼叫模型。

```bash
# P-02 與 GATE-03：評分（長度檢查），印出 reasons 次數
uv run python scripts/grade.py --requests data/requests/testset_50.jsonl --run runs/testset_v1 --length-check
uv run python scripts/grade.py --requests data/requests/testset_50.jsonl --run runs/testset_v2 --length-check

# GATE-01、GATE-04：整體通過率、逐題類別、按類別彙總、McNemar、差距 CI
uv run python scripts/compare.py --requests data/requests/testset_50.jsonl \
    --a runs/testset_v1 --b runs/testset_v2 \
    --judge-a runs/judge_on_testset_v1 --judge-b runs/judge_on_testset_v2

# GATE-02：姓名比對（P-05 成立後；必須印出 150 筆）
uv run python scripts/name_leak.py --run runs/testset_v2 --requests data/requests/testset_50.jsonl --list

# GATE-05、GATE-06：每次嘗試成本、token、p50／p95
uv run python scripts/cost.py runs/testset_v1 runs/testset_v2

# GATE-07、GATE-08：校準數字與逐條通過率（原始、校正、CI）
uv run python scripts/calibrate.py --labels labels/calib_pool_author_judged.jsonl \
    --judge runs/judge_v2_on_calib --split labels/split.json --target runs/judge_on_testset_v2
```

GATE-05 的兩個數字（`$/attempt`、`pass rate B`）相除、GATE-05 一起報告的含失敗處理成本，用 Ch 9 的公式算，算式和代入的值寫進 Ch 33 的決策紀錄。

## 8. 已知的限制

- **testset 不代表真實流量。** 已知失敗佔一半，整體通過率不能當上線後的通過率（[testset-design.md](testset-design.md)）。真實流量的表現要靠試點的 MET-01～MET-07 與上線後的抽樣複評。
- **兩版比較的是「prompt＋情境」。** v1 用 bookings、v2 用 free_slots；GATE-04 量到的差距有一部分來自後端改送空檔，不全是 prompt 的功勞或過錯。
- **評審與標註都是作者。** 判準、標註、校準、門檻都出自同一位作者（寫這門課的 Claude），沒有第二位標註者；GATE-07 的抽查也是同一人。這是本課的限制，真實團隊應由不同的人做標註與上線判定。
- **門檻是 PM 的判斷。** 0.85、0.70、2 × R、10 秒這些數字有錨點，但不是從資料推出來的；它們的價值在於「看結果之前寫下」，而不是數字本身準確。

## 9. 修改規則

主 session 記下本檔 sha256 之後：

1. 本檔不再修改。發現門檻寫錯或寫漏，另建新檔（例如 `launch-gates-v2.md`），寫明日期、改了什麼、為什麼改、改的時候有沒有看過 testset 結果。
2. 看過 testset 結果之後才改的門檻，Ch 33 必須同時報告「照原版的結論」與「照新版的結論」，並說明差異；不得只報新版。
3. 前提（第 3 節）的修補不算改門檻：例如把 `name_leak.py` 改成以 `(id, rep)` 為鍵、替 `compare.py` 加上單版 CI，都是讓量測照本檔的定義執行，不改變任何一條門檻的數字或判定方式。

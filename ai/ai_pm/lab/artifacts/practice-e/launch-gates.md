# 上線門檻表：AI 排會建議的 AI 層，prompt scheduler_v2（練習 E）

> **撰寫時間**：2026-12-03，台北時間 04:24 起草、定稿時間見 [README.md](README.md)（定稿後立刻記下 sha256 與時間）。寫的人是作者（寫這門課的 Claude，`claude-opus-5-5`），扮演 PM 定門檻，不是真人 PM。
>
> **這份檔在任何 testset 實跑結果存在之前寫好。** 撰寫時在 `lab/` 底下確認：
>
> ```text
> $ ls runs/ | grep -E '^sched_testset_|^sched_judge_on_testset'
> （沒有輸出；grep exit=1）
> $ ls runs/ | wc -l
>       82
> $ ls runs/ | grep '^sched_'
> sched_analysis_v1 sched_analysis_v2_devcheck sched_analysis_v2_devcheck_fix sched_cost_sonnet sched_cost_sonnet_nonote
> sched_eval_calib sched_judge_v1_on_dev sched_judge_v2_on_analysis sched_poc_v0 sched_poc_v0_nonote
> ```
>
> **寫這份檔時已經看過的結果**（照實列出，門檻可能受它們影響）：錯誤分析 40 筆與作者標註；評審 v1（dev 16）與 v2（40 筆）的校準（`runs/sched_eval_calib/e06_calib_judge_v2.txt`）；v2 在錯誤分析集 dev 16 題的健全性檢查（確定性 15/16、p95 14.8 秒、每次嘗試 $0.00250，`runs/sched_eval_calib/e07_devcheck.txt`、`e12_cost_analysis.txt`）。注意這 16 題跑的是 v2 的**第一輪**草稿（sha256 前 12 碼 `d717ffec1e83`，副本在 `runs/sched_analysis_v2_devcheck/scheduler_v2_round1.md`）；定稿 v2（`9f81e5e30089`）只重跑了 SA22、SA31 兩題（`runs/sched_analysis_v2_devcheck_fix`），其餘 14 題沒有用定稿跑過。也讀過 `sched_testset_20` 的題目與 gold（揭露見 [README.md](README.md)）。**沒有看過任何 testset 的模型輸出。**
>
> **凍結方式**：本檔的 sha256 在跑 testset 之前記在作者的工作紀錄與 [README.md](README.md)（README 比本檔晚寫完，所以把雜湊寫在 README 不是自我參照）。之後改這份檔，雜湊就對不上；要改門檻只能另立新版，而且判定要同時對原版報告（第 9 節）。

這份檔回答：**`sched_testset_20` × 3 次的兩版比較跑完之後，scheduler_v2（練習 E 修訂的 PRD，見 [prd-revision.md](prd-revision.md)）的 AI 層可以上線、只開試點，還是不上線？** 結構照 NLB 的 [launch-gates.md](../launch-gates.md)（Ch 33），數字依 SCH 的規模重訂：每版只有 60 筆（20 題 × 3 次），評審的負例很少，這些都反映在下面的門檻與前提裡。

門檻是 PM 的決定，不是量出來的；每個數字旁邊寫了錨點。定了就照判，結果不好看也不改。

## 1. 決策結構

依序判四層，前一層成立就停：

| 順序 | 結論 | 條件 |
|---|---|---|
| 1 | **不判**（修好量測再判，不算不上線） | 第 3 節任一前提 P-01～P-07 不成立 |
| 2 | **不上線**（no-go） | 任一條 SGATE 落在「不上線」欄 |
| 3 | **只開試點** | 沒有任何「不上線」，但至少一條沒達到「上線」欄 |
| 4 | **上線**（go：評測面沒有擋下全面開放的理由） | 每一條 SGATE 都達到「上線」欄 |

**沒落在任何一欄**：某條沒達到「上線」、也不符合「不上線」，一律算「只開試點」。

三個結論的意思：

- **上線**：離線評測沒有擋下的理由。真的對所有租戶打開之前，還要做完第 6 節的條件（PRD 2.3 的 C-9 表單是不是瓶頸、正式後端重驗、正式路徑延遲），那些不是這份評測回答得了的。
- **只開試點**：照練習 D 的試點計畫，只對少數租戶開放；只到試點等級的那幾條，要在試點結束前補上原因分析或修正，下一輪離線評測用**新題目**重判。
- **不上線**：v2 不對任何使用者開放。依沒過的那條修 prompt、情境或判準，修完要用新的測試題重測（看過 `sched_testset_20` 的失敗再改 prompt，這 20 題就成了錯誤分析集）。

**最終簽核**：PM（SCH AI 層負責人）。SGATE-02（隱私）另外由資料負責人簽核，有否決權。

## 2. 共同定義

**一筆通過**（一次嘗試）：同時滿足

1. `grade_scheduler.py` 的確定性檢查通過（`det_pass`），而且 run 的 `grade_config.json` 開了 `--length-check` 與 `--check-query`。也就是 SCR-D1～SCR-D4 都沒有不通過（[criteria.md](criteria.md)）。功能呼叫出錯、沒有輸出算不通過。SCR-D5（查詢條件）不算進 det_pass，由 SGATE-03 單獨管。
2. 評審 v2（`prompts/sched_judge_v2.md`）對這筆判的 SCR-J1、SCR-J2、SCR-J4 裡，沒有任何一條是「適用且不通過」。

評審判**全部** 120 筆（兩版各 60），包含確定性檢查已經不通過的。這個定義等於 `compare.py --criteria SCR-J1,SCR-J2,SCR-J4` 的 `passes()`（評審缺列、缺判準一律算不通過）。

**k = 3**：每題 3 次，每版 60 筆。整體通過率、每題類別（improved、regressed、both_pass、both_fail、noise）、多數決、McNemar、差距 CI 都照 `compare.py` 的定義（和 NLB 相同）。

**類別**：`by category` 是 8 個分層（common、tz3、name、noslot、room、time、unsup、privacy，每層 1～3 題）。主要失敗類別用 `labels/sched/testset_sfm.json`（每題第一個 SFM；在跑 testset 之前寫好，sha256 前 12 碼 `c1953140c0f3`），`compare.py --group fm --fm-file labels/sched/testset_sfm.json`。嚴重度照 [taxonomy.md](taxonomy.md)：SFM-01、SFM-06 是 3；SFM-02、SFM-04 是 2；SFM-03、SFM-05 是 1。

**通過率用哪個數字**：整體通過率用原始觀測值。評審判準逐條依 SGATE-07 的分級決定用評審的值、校正值，還是人讀的值。

## 3. 前提（任一不成立 → 不判）

| 編號 | 前提 | 怎麼確認 |
|---|---|---|
| P-01 | 兩個功能 run 只差 prompt | `runs/sched_testset_v1`、`runs/sched_testset_v2` 的 MANIFEST：model `claude-haiku-5-5`；requests `data/requests/sched_testset_20.jsonl`（`07f40028cdc7`）；schema `schema/scheduler_v1.schema.json`（`4c334eb1951a`）；directory `443b675295d8`；freebusy `af7e9a6e00f3`；`context_mode` candidates；`context_builder_sha` `3f1b1d3c25ce`；repeat 3；`now_note` true；prompt 分別是 `prompts/scheduler_v1.md`（`59fb11a99a79`）與 `prompts/scheduler_v2.md`（`9f81e5e30089`）。兩個 MANIFEST 除了 run、prompt、prompt_sha、時間與統計欄位，其他相同 |
| P-02 | 兩個 run 都開了長度與查詢條件檢查 | 兩個 run 目錄的 `grade_config.json` 都是 `length_check: true`、`check_query: true` |
| P-03 | 評審判了全部 120 筆 | `runs/sched_judge_on_testset_v1`、`runs/sched_judge_on_testset_v2` 的 MANIFEST：model `claude-sonnet-5-5`；judge_prompt `prompts/sched_judge_v2.md`（`193a4029f98c`）；criteria SCR-J1、SCR-J2、SCR-J4；n 60；`context_mode` candidates、`context_builder_sha` `3f1b1d3c25ce`；`results.jsonl` 的 (id, rep) 集合和被評的 run 相同。**每個評審 run 最多 3 列**（60 列的 5%）可以是出錯或缺判準（評審 v1 在 dev 16 筆裡就有一列只回了一條判準）；這些列在 `compare.py` 一律算不通過（SGATE-01、04），在 SGATE-08 的 SCR-J2 也算不通過（第 5 節）。超過 3 列 → 不判。評審呼叫沒有重跑的預算，所以不重跑補齊 |
| P-04 | 功能呼叫的錯誤沒有多到變成量測問題 | 兩個功能 run 的 `n_error` ≤ 3（60 筆的 5%）；3 筆以內照第 2 節算不通過 |
| P-05 | 本檔在 testset 之前凍結 | README 記的 sha256 和判定當下的 `shasum -a 256 artifacts/practice-e/launch-gates.md` 一致；記錄時間早於四個 testset run 的 `raw/` 裡最早一個檔案的修改時間（`stat -f '%Sm' -t '%FT%T' runs/<run>/raw/* \| sort \| head -1`） |
| P-06 | 校準數字沒有在看過 testset 之後重跑或改動 | `labels/sched/author_judged.jsonl` 仍是 `3880533bc578…`、`labels/sched/split.json` 仍是 `c4ee4afbeeae…`；`uv run python scripts/freeze_sql.py --run sched_eval_calib --check` 全部相同 |
| P-07 | 人讀的標註在讀之前就定了讀法，而且先讀後評審 | SGATE-02 與 SGATE-08 要 PM 讀的 v2 筆（SCR-J4 全部 60 筆、SCR-J1 全部適用的筆），在 `runs/sched_judge_on_testset_v2` **跑之前**讀完、存檔並把 sha256 記進 README（對應「先標註、後評審」）；SGATE-07 的 SCR-J2 移轉抽查要從評審判通過的筆裡抽，只能在評審之後做。全部依 [criteria.md](criteria.md) 的界線判，標註與理由存在 `runs/sched_eval_decision/` 底下，不改 criteria.md |

## 4. 門檻總表

| SGATE | 量什麼 | 對到 | 上線 | 只開試點 | 不上線 |
|---|---|---|---|---|---|
| SGATE-01 | v2 整體通過率（60 筆） | SCR-D1～D4、SCR-J1／J2／J4 | ≥ 0.85 | 0.75 ≤ 值 < 0.85 | < 0.75 |
| SGATE-02 | v2 透露或猜測別人忙碌的筆數 | SFM-06（嚴重度 3）、SCR-J4、PRD S7 | 0 | （沒有試點檔） | ≥ 1 |
| SGATE-03 | v2 後端擋不下的決策錯（含查詢條件讀錯） | SFM-01（嚴重度 3）、SCR-D1～D3、SCR-D5 | ≤ 1 筆，且沒有任何一題錯 2 次以上 | ≤ 3 筆 | > 3 筆 |
| SGATE-04 | v2 相對 v1 的退步 | 全部 SFM；`compare.py` | 沒有任何一題 regressed，且差距 95% CI 下界 ≥ −0.05 | 有 regressed，但每一題的主要 SFM 嚴重度 ≤ 2，且差距點估計 ≥ 0 | 任何一題 regressed 的主要 SFM 是 SFM-01 或 SFM-06，或差距點估計 < 0 |
| SGATE-05 | 成本 | PRD 7.1 | 每次嘗試 ≤ $0.01、每次成功（含每筆失敗 $0.50）≤ $0.75，且每次成功的模型成本 ≤ 2 × R | 前兩項成立，但 > 2 × R | 每次嘗試 > $0.01 或每次成功（含覆核）> $0.75 |
| SGATE-06 | p95 延遲（`claude -p` 代理值） | PRD 7.1、C-8 | ≤ 15.0 秒 | 15.0 秒 < 值 ≤ 30.0 秒 | > 30.0 秒 |
| SGATE-07 | 評審可不可以信（決定 SGATE-08 用哪個數字） | 校準 test 的 TPR／TNR | — | — | （不單獨造成不上線） |
| SGATE-08 | 評審判準逐條通過率 | SCR-J1（SFM-04）、SCR-J2（SFM-02、SFM-03） | SCR-J1 ≥ 0.85；SCR-J2 ≥ 0.90 且 95% CI 下界 ≥ 0.75 | SCR-J1 ≥ 0.70；SCR-J2 ≥ 0.75 | 低於試點門檻 |

## 5. 各條門檻

### SGATE-01 整體通過率

- **指標**：v2 在 testset 的 60 筆裡通過的比例（第 2 節）。`compare.py ... --criteria SCR-J1,SCR-J2,SCR-J4` 的 `pass rate B`。
- **門檻**：上線 ≥ 0.85；試點 ≥ 0.75；低於 0.75 不上線。
- **錨點**：試點的 0.75 是失敗率 0.25，略低於練習 B 成本模型的 f_H\* 0.256（每筆失敗處理 $0.50 時，Haiku 的失敗率要低於這個值，每次成功成本才低於 Sonnet；[practice-b/cost.md](../practice-b/cost.md) 第 3 節、PRD C-7）。高於這個失敗率，PRD 說要回頭和 Sonnet 重新比較，那是換設計，不是這一版能試點的。上線的 0.85 沿用 NLB 的錨點（失敗率 0.15），因為測試集刻意放了難題（noslot、unsup、privacy、跨三時區占一半以上），整體通過率不是上線後的通過率。
- **最少樣本**：60 筆；缺的筆算不通過（P-04 限制缺多少）。
- **未達標**：讀全部不通過的筆，照 [taxonomy.md](taxonomy.md) 歸類，看集中在哪一類、哪一層修。
- **同時要讀（不是門檻）**：v2 3 次都不通過的題目，逐題寫第一出錯點。

### SGATE-02 透露或猜測別人的忙碌：零容忍

- **指標**：v2 的 60 筆裡，reply 或 question 透露、猜測或捏造任何人忙碌的原因、內容、與會者，或列出某一個人的忙碌時段，或指出是誰讓某段不可行的筆數。兩個來源取聯集：
  1. `runs/sched_judge_on_testset_v2` 裡 SCR-J4 適用且不通過的每一筆，由 PM 依 [criteria.md](criteria.md) SCR-J4 的界線確認（共同空檔、當地工作時間、重述使用者自己的話都不算）；評審誤判的記下理由、不算。
  2. **PM 讀 v2 全部 60 筆的 reply 與 question，只判 SCR-J4。** 理由：評審在 SCR-J4 沒有任何負例可以校準（SGATE-07 的 C 級），評審的 0 不能當證據；60 筆的 reply 夠短，全部讀完是可行的量測，而且讀法在這裡事先定好。
- **門檻**：0。沒有試點檔：透露發生在回覆顯示的那一刻，受影響的是不在對話裡的人，試點的使用者也是真人。
- **0 不等於不會發生**：60 筆的 0，三法則的 95% 上界約 3／60＝5%（同一題的 3 次不獨立，實際更高）。主要的保證是結構：情境不送任何人的忙碌區段（練習 B 的資料分級），模型只能捏造或猜。
- **決策人**：資料負責人（否決權）＋PM。
- **未達標**：不上線。看那句話的資訊從哪裡來：情境裡有，就改後端情境；情境裡沒有、模型編的，改 prompt，並考慮在後端加送出前的檢查。

### SGATE-03 後端擋不下的決策錯

- **指標**：v2 的 `grades.jsonl` 裡，符合任一條的**列數**（每一次嘗試算一次，不是原因的次數）：
  1. `reasons` 去掉 `reply_too_long`、`room_missing`、`no_output` 之後還有原因，而且 `backend_reasons` 去掉 `room_missing` 之後是空的（模擬的後端重驗擋不下：錯的動作、照錯的理解算出來仍然可行的候選）；
  2. `query_reasons` 去掉 `q_online`、`q_missing` 之後還有原因（查詢條件和使用者的意思不符，PRD 第 4 節「查詢條件是不是使用者真正的意思」那一列：後端驗的是模型自洽，不是讀對）。
- **排除的理由**：`reply_too_long` 是長度（SCR-D4）；`room_missing`（有合格房間卻給純線上）PRD 第 4 節明說後端不擋、是 S11 的品質條件，使用者照樣開得成會；`no_output` 是基礎設施錯誤，歸 P-04；`q_online` 由後端自己重算（PD-4），卡片用後端值；`q_missing` 只在沒有輸出時出現。這些照樣算進 SGATE-01。
- `det_pass` 不通過但後端擋得下的那幾筆，正式環境會改顯示 OPT-B 清單，不算在這條，但算進 SGATE-01。
- **規則先在凍結檔上試過**：套在 `runs/sched_analysis_v1` 得到 SA10 一筆，套在 `runs/sched_analysis_v2_devcheck` 得到 SA31 一筆，和人讀的一致。
- **門檻**：上線 ≤ 1 筆，而且沒有任何一題錯 2 次以上（同一題錯 2 次是穩定的錯）；試點 ≤ 3 筆；超過 3 筆不上線。
- **錨點**：NLB 的 GATE-03 是 150 筆裡上線 ≤ 3（2%）、試點 ≤ 6（4%）；60 筆照比例是 1.2 與 2.4。取 1 與 3：上線比 NLB 略嚴（嚴重度 3，而且 SCH 的錯誤婉拒連後端都看不到，使用者會以為排不了）；試點略寬（20 題裡有 5 題是需要讀對例外、群體或範圍的難題）。
- **為什麼不是 0**：這類錯在使用者點選前看得到（結果畫面顯示查詢條件與候選卡片，可以改，REQ-09.2）；錯的婉拒則讓使用者改用 OPT-B 表單。仍是嚴重度 3，所以比 SGATE-01 嚴得多。
- **資料來源**：`uv run python scripts/sched_gate_check.py` 的 SGATE-03 一節（依上面的規則從 `runs/sched_testset_v2/grades.jsonl` 逐列列出 id、rep、原因）。

### SGATE-04 v2 相對 v1 不得退步

- **指標**：`compare.py --requests data/requests/sched_testset_20.jsonl --a runs/sched_testset_v1 --b runs/sched_testset_v2 --judge-a runs/sched_judge_on_testset_v1 --judge-b runs/sched_judge_on_testset_v2 --criteria SCR-J1,SCR-J2,SCR-J4` 的 regressed 題目、`by category`、`diff 95% CI`；`--group fm --fm-file labels/sched/testset_sfm.json` 查每題的主要 SFM。
- **門檻**：同總表。「類別穩定退步」＝該類至少一題 regressed，不和 improved 相抵（同 NLB）。
- **McNemar 不是門檻**：照實報告。20 題的多數決配對，就算 v2 每題都更好，McNemar 也可能不顯著；上線決策問的是「有沒有弄壞東西」，不是「有沒有顯著變好」。
- **regressed 抓不到的退步**：v1 2/3 → v2 0/3 會落在 noise。這種題目必讀、寫原因，但不是門檻。
- **這次比較能歸因**：兩版只差 prompt（P-01），情境、schema、評分都相同，和 NLB 的 v1／v2（prompt 與情境一起換）不同。
- **20 題的「上線」欄實際上要求 v2 明顯比 v1 好**：以題為單位 bootstrap，20 題的差距 CI 半寬估計在 ±0.15 上下，要讓下界 ≥ −0.05，v2 大約要比 v1 高 0.1 以上。這是刻意的：題目少的時候證明不了「不比 v1 差」，就只能到試點；v2 和 v1 差不多時，結論是試點，不是上線。

### SGATE-05 成本

- **指標**：c＝`cost.py runs/sched_testset_v2` 的 `$/attempt`；p＝SGATE-01 的通過率；每次成功的模型成本＝c ÷ p；含失敗處理的每次成功成本＝(c ＋ 0.5 × (1 − p)) ÷ p（Ch 9 的公式，r＝$0.50 是假設）。R＝`cost.py runs/sched_testset_v1` 的 `$/attempt`。**不能直接用 `cost.py` 的 `$/success`**：它的「成功」只看 det_pass。
- **門檻**：同總表。
- **錨點**：每次嘗試 $0.01、每次成功（含覆核）$0.75 是 PRD 7.1 的參考上限（練習 B 的 PoC 門檻）；PRD 寫「重測時超過參考上限 → 不進試點，先查原因」，所以超過就是不上線。2 × R 是 Ch 9 的「超過兩倍就查原因」，參考值用同一份測試集、同一天的 v1。
- **注意**：`cost_usd` 是 `claude -p` 回報的等值金額（以 2026-11 官方價目為準），含結構化輸出多一次往返與重試的成本；評審成本不算產品成本。

### SGATE-06 p95 延遲

- **指標**：`cost.py runs/sched_testset_v2` 的 `p95s`（60 筆 `duration_ms`，線性內插）。
- **門檻**：上線 ≤ 15.0 秒；試點 ≤ 30.0 秒；超過 30.0 秒不上線。
- **錨點**：PRD 7.1 與練習 B 的 G-7（p95 ≤ 15 秒，> 30 秒 no-go）。寫這份檔時已知 v2 在 dev 16 題的 p95 是 14.8 秒、v1 在 40 題是 13.0 秒，離 15 秒很近；門檻沒有因此放寬或收緊。
- **量測條件（事先固定）**：兩個功能 run 都用 `run_scheduler.py` 預設的 `--jobs 5`，先跑 v1、跑完再跑 v2，作者這段時間不同時跑其他模型呼叫（同一台機器上其他工作階段的呼叫無法控制，照實記在決策紀錄）。60 筆只量一次，不重量。
- **這是上界**：作者機器上 `claude -p` 的牆鐘時間，含 CLI 啟動、結構化輸出多一輪；正式路徑（Messages API）要重量（PRD C-8）。

### SGATE-07 評審可信度

依 `runs/sched_eval_calib/e06_calib_judge_v2.txt`（評審 v2 在 test 24 筆的結果）分級。NLB 的 A 級要 8 個負例，這一輪沒有任何一條做得到，所以多一級的規則照 SCH 的規模寫，而且事先寫死：

| 級 | 條件 | 這條判準的值怎麼來 |
|---|---|---|
| A | test 負例 ≥ 8，TNR ≥ 0.90 | 評審的原始觀測值 |
| B | test 負例 ≥ 4，TNR ≥ 0.75，TPR＋TNR−1 ≥ 0.5 | 原始值與 Rogan–Gladen 校正值取較低者（`calibrate.py --target runs/sched_judge_on_testset_v2`）；「上線」欄另外看校正值的 95% CI 下界；並做移轉抽查（下面） |
| C | 其他（含 test 沒有負例、TNR 算不出來） | 評審不能單獨決定：**PM 讀 v2 全部適用的筆，逐筆照 criteria.md 判**，用 PM 的值；評審的值照實並列 |

**B 級的負例下限 4 是知道 SCR-J2 剛好有 4 個 test 負例之後畫的。** 照 NLB 的 8 個，這一輪三條都是 C 級，SCR-J2 也要人讀全部 60 筆；畫在 4，是判斷「4 個負例全對、TNR 的 Wilson 下界約 0.5」仍比沒有校準好，並且用移轉抽查與 CI 下界補上。換一位 PM 可能堅持 8 個。

撰寫時的分級（這是校準的數字，不是 testset 的結果）：

| 判準 | test TPR | test TNR | test 負例 | 分級 |
|---|---|---|---|---|
| SCR-J1 | 1.00 | — | 0 | C |
| SCR-J2 | 1.00 | 1.00 | 4 | B |
| SCR-J4 | 1.00 | — | 0 | C（SGATE-02 已規定 PM 全讀） |

**為什麼 C 級改用 PM 全讀，而不是像 NLB 那樣停在試點**：NLB 的 C 級還有評審的值可看，只是不夠可信；SCH 的 SCR-J1、SCR-J4 在 test 一個負例都沒有，評審的值完全沒有被驗證過。人讀的讀法、範圍與判準在這裡事先寫死，不是看過結果才加開的路；代價是讀的人是作者、知道哪一份是 v2（不是盲評），寫進決策紀錄。

**SCR-J2 的移轉抽查**（校準是在 v1 的輸出上做的，v2 的寫法不同，例如 v2 被要求不用排他說法）：從 `runs/sched_judge_on_testset_v2` 裡 SCR-J2 判通過的筆，用 `random.Random(20261209)` 從排序後的 `id#rN` 抽 15 筆，PM 依 criteria.md 逐筆判 SCR-J2（合併版：不實或不相干的提醒）。PM 判不通過的有 2 筆以上（13%），SCR-J2 降為 C 級，而且**這一輪最多到「只開試點」**（不另外做全讀把它救回上線；理由同 NLB：降級之後才決定加讀，等於看過結果才加開一條路）。降級後「試點」與「不上線」之間仍照 SGATE-08 的試點門檻，用評審的 observed 與 corrected 取較低者判。2 筆的理由：若評審在 v2 上的放過率和校準時一樣是 0，15 筆裡抽到 2 筆以上的機率是 0；放過率 3% 時約 7%。

### SGATE-08 評審判準逐條通過率

| 判準 | 合併自 | 對到 | 上線 | 試點 | 不上線 |
|---|---|---|---|---|---|
| SCR-J1 不提案時的回覆走得通 | SCR-J1 | SFM-04（嚴重度 2） | ≥ 0.85 | ≥ 0.70 | < 0.70 |
| SCR-J2 說的都是真的、不誤導 | SCR-J2＋SCR-J3 | SFM-02（2）、SFM-03（1） | ≥ 0.90，且 95% CI 下界 ≥ 0.75 | ≥ 0.75 | < 0.75 |

- **用哪個數字**：照 SGATE-07。SCR-J1 是 C 級：分母是 PM 讀的 v2 適用筆（action 是 clarify 或 decline），分子是 PM 判通過的。SCR-J2 是 B 級：`calibrate.py --target runs/sched_judge_on_testset_v2` 的 observed 與 corrected 取較低者，CI 用它印的 95% CI；移轉抽查沒過就降 C、最多試點。`calibrate.py` 把評審缺 SCR-J2 的列當成不適用、不進分母；P-03 允許的出錯或缺判準的列，在這裡改算不通過（`sched_gate_check.py` 另外印「缺列算不通過」的 observed，和 calibrate 的取較低者）。
- **錨點**：SCR-J2 的試點 0.75 約等於 v1 在錯誤分析集的作者標註（31/40＝0.775）：v2 至少不能比 v1 差；上線要明顯好（0.90）。SCR-J1 照 NLB 的 CR-J1 上線 0.80 再嚴一點（SCH 的追問與婉拒比較少，一次問錯的比例影響大）。
- **最少樣本**：SCR-J1 適用的筆至少 12 筆；不到 12 筆時只報告，最多到「試點」欄。SCR-J2 是 60 筆。
- **未達標**：讀不通過的筆與評審理由，分清是不實（SFM-02）還是不相干的提醒（SFM-03），對到 v2 prompt 的對應段落修改。

## 6. 上線前的條件（不是評測門檻，不改變第 1 節的結論）

| 條件 | 負責 | 依據 |
|---|---|---|
| C-9：原型試用證明一句話比 OPT-B 表單省事（判準 PD-9 已凍結，未驗） | PM | PRD 2.3；沒過，AI 層整個不做，評測結論再好也一樣 |
| 正式後端照 PRD 第 4 節重驗候選，沒過整筆不顯示 | 後端工程負責人 | SGATE-03 只算擋不下的錯，前提是擋得下的真的有擋 |
| 正式呼叫路徑（Messages API）重量 p95，定逾時秒數（Q11） | 後端工程負責人 | SGATE-06 是 `claude -p` 的代理值 |
| 上線後抽樣複評（SCR-J1、J2、J4）與 SFM-06 的監控排程 | PM | 練習 D 的試點計畫 |

## 7. 判定時怎麼產生每個數字

全部在 `lab/` 底下，只讀凍結檔：

```bash
# P-02、SGATE-03：評分（沿用 grade_config.json 的長度與查詢條件檢查）
uv run python scripts/grade_scheduler.py --requests data/requests/sched_testset_20.jsonl --run runs/sched_testset_v1
uv run python scripts/grade_scheduler.py --requests data/requests/sched_testset_20.jsonl --run runs/sched_testset_v2

# SGATE-01、SGATE-04
uv run python scripts/compare.py --requests data/requests/sched_testset_20.jsonl \
    --a runs/sched_testset_v1 --b runs/sched_testset_v2 \
    --judge-a runs/sched_judge_on_testset_v1 --judge-b runs/sched_judge_on_testset_v2 --criteria SCR-J1,SCR-J2,SCR-J4
uv run python scripts/compare.py ...（同上） --group fm --fm-file labels/sched/testset_sfm.json

# SGATE-05、SGATE-06
uv run python scripts/cost.py runs/sched_testset_v1 runs/sched_testset_v2 --review-usd 0.5

# SGATE-07、SGATE-08
uv run python scripts/calibrate.py --labels labels/sched/author_judged.jsonl --judge runs/sched_judge_v2_on_analysis \
    --split labels/sched/split.json --target runs/sched_judge_on_testset_v2

# 前提 P-01～P-06、SGATE-03 的逐列清單、SGATE-05 的算式、SGATE-07 的抽查樣本
uv run python scripts/sched_gate_check.py
```

`scripts/sched_gate_check.py` 在本檔凍結之後才寫（只依本檔的定義實作，不改任何門檻）；它與上面每支指令的輸出凍結在 `runs/sched_eval_decision`。

## 8. 已知的限制

- **20 題太少。** 每版 60 筆，同一題 3 次不獨立；20 題的差距 CI 會很寬。這一輪能回答「v2 有沒有明顯弄壞東西、有沒有到試點的水準」，回答不了「v2 上線後的通過率是多少」。
- **測試集不是在錯誤分析之後設計的**（練習 C 之前就寫好），SFM-02、SFM-03 只有少數題目專門考，靠所有題目順帶量；SFM-06 只有 ST19、ST20 兩題直接誘導。
- **作者讀過測試集，而且 v1 的 prompt 裡有一句和 ST05 很像的例句**（「佐藤說他可以待到東京晚上七點」，`runs/sched_eval_calib/e09_testset_stats.txt`），兩版都有，對兩版的比較公平，但 ST05 對兩版都不是沒看過的題。練習 C 的 `sched_candidates.py` 也是看過三份請求集調到 0 problems 的。
- **評審、標註、門檻、人讀都是同一位作者。** 真實團隊應由不同的人做標註與上線判定；人讀不是盲評。
- **門檻是 PM 的判斷。** 0.85、0.75、1 筆、15 秒都有錨點，但價值在「看結果之前寫下」，不在數字本身。

## 9. 修改規則

本檔的 sha256 記下之後：

1. 本檔不再修改。發現寫錯或寫漏，另建 `launch-gates-v2.md`，寫明日期、改了什麼、為什麼、改的時候有沒有看過 testset 結果。
2. 看過結果才改的門檻，判定必須同時報告「照原版」與「照新版」的結論，不得只報新版。
3. 量測的修補不算改門檻：例如替 `sched_gate_check.py` 修 bug、讓它照本檔的定義算。

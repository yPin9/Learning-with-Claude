# 練習 B 參考解答：AI 排會建議（SCH）文字型 PoC 的 go／no-go 門檻

> **撰寫時間**：起筆 2026-12-03T01:32:03+08:00（`date` 輸出 `Thu Dec  3 01:32:03 CST 2026`），定稿 2026-12-03T01:34:14+08:00（`date` 輸出 `Thu Dec  3 01:34:14 CST 2026`）。寫的人是作者（寫這門課的 Claude，`claude-opus-5-5`），扮演 PM，不是真人 PM。
>
> **撰寫時讀過的東西**：BIBLE、SCH_SPEC §1–§4、`artifacts/practice-a/`（themes、one-pager、review）、`data/scheduler/README.md`、`schema/scheduler.schema.json`、`prompts/scheduler_v0.md`、`data/requests/sched_poc_10.jsonl`（題目與 gold），以及 NLB 的 `artifacts/poc-report.md`、`artifacts/cost-model.md`、`artifacts/launch-gates.md` 當格式參考。
>
> **撰寫時沒有開啟的東西**：`runs/sched_poc_v0`、`runs/sched_cost_sonnet`、兩個 `_nonote` run、SCH_SPEC §5、`KEY_NUMBERS.md` 裡任何 sched 的列、`scripts/grade_scheduler.py`、`scripts/cost.py`、`scripts/run_scheduler.py` 的原始碼。
>
> **這份門檻的獨立性比 `launch-gates.md` 弱，照實寫出來**：
>
> 1. 撰寫時 `runs/` 底下**已經有** `sched_cost_sonnet`、`sched_cost_sonnet_nonote`、`sched_poc_v0`、`sched_poc_v0_nonote` 四個目錄（`ls runs | grep '^sched'` 看得到名字），只是沒有打開。`launch-gates.md` 能寫「結果不存在」，這裡只能寫「結果存在、沒看」。
> 2. 作者拿到的任務說明已經預告了主要失敗（遠端與會者沒有給視訊房、換模型救不了），BIBLE §12 也寫了預期的分工結論（共同空檔與房間可行性交給後端）。所以這份門檻是在「知道大概會看到什麼」的狀態下寫的。作者能做的是讓每一條門檻的判定方式在看到結果前就固定下來，包括**能推翻那個預期結論的條件**（第 5 節 D-1 的「留在模型」那一列）。
>
> **凍結方式**：本檔的 sha256 在定稿後立刻記錄於作者的工作紀錄（檔案沒辦法包含自己的雜湊）。之後要改門檻只能另立新版，判定仍要對原版報告。量不到的門檻（例如腳本沒有輸出某個欄位）在報告裡記「無法判」並說明原因，不回頭改這份檔。

這份檔回答一個問題：**`runs/sched_poc_v0`（v0 prompt × 10 題，Haiku）跑完之後，「讓模型自己從每個人的 free/busy 找共同空檔」這個設計可以往下走、要改設計才能走，還是不該走？** 以及：**練習 B 對整個 AI 排會建議下什麼結論。**

門檻是 PM 的決定，不是量出來的。每個數字旁邊寫了它錨定在什麼上。

## 1. 判定對象

| 用途 | run | 說明 |
|---|---|---|
| 正式判定 | `runs/sched_poc_v0` | v0 × `sched_poc_10.jsonl`，`claude-haiku-5-5`。所有 G-1～G-7 都用它判 |
| 換模型救不救得了、成本對照 | `runs/sched_cost_sonnet` | 同樣 v0 × 10 題，`claude-sonnet-5-5`。只用在第 5 節的 D-1、第 6 節的 N-2 與 G-6 的模型比較，不用來讓 Haiku 的門檻過關 |
| 不進任何門檻 | `runs/sched_poc_v0_nonote`、`runs/sched_cost_sonnet_nonote` | 沒有加 NOW_NOTE 的舊版，只能當「日期注入」的旁證 |

每題每個模型只跑一次。所以「Sonnet 救得了某題」最多是 n=1 的證據，報告裡要寫成「這一次」。

## 2. 前提（任一條不成立＝不判，先修量測）

| 編號 | 前提 | 怎麼確認 |
|---|---|---|
| P-1 | `runs/sched_poc_v0` 有 SP01～SP10 十筆結果；`MANIFEST.json` 的模型是 `claude-haiku-5-5`、prompt 是 `prompts/scheduler_v0.md`、請求集是 `data/requests/sched_poc_10.jsonl` | 讀 MANIFEST 與 results.jsonl |
| P-2 | `runs/sched_cost_sonnet` 同上，模型是 `claude-sonnet-5-5` | 同上 |
| P-3 | 兩個 run 都沒有被執行日期干擾：MANIFEST 記錄 `now_note` 開啟，或執行日期就是 2026-12-02（注入的日期等於情境日期） | MANIFEST 的 `now_note`、`cli_injected_date` 或執行時間 |
| P-4 | MANIFEST 記錄的 freebusy sha256 等於現在的 `data/scheduler/freebusy.json` | `shasum -a 256` |
| P-5 | `grade_scheduler.py --validate-gold` 對 `sched_poc_10.jsonl` 回報 0 個 gold 問題（suggest 題至少一個可行時段、decline 題確實沒有） | 實跑輸出 |

功能呼叫出錯或沒有輸出的題，算確定性不通過，不算「沒資料」：正式產品遇到這種情況，使用者也拿不到結果。

## 3. 題目分組（每組的成員事前固定）

多數 stratum 只有一題，「某類不得全錯」會退化成「這一題必須對」。所以改用能力分組，一題可以屬於多組：

| 組 | 成員 | 為什麼放在一起 |
|---|---|---|
| TZ 跨時區 | SP02（台北＋東京）、SP03（台北＋東京＋倫敦）、SP04（台北＋紐約＋倫敦，使用者放寬自己的時間） | TH-02 的核心：時差換算與窄交集 |
| NARROW 窄交集 | SP03（下週只剩 12/10 16:00–17:00）、SP04（只剩 21:00–21:30）、SP06（放不下，應婉拒） | 要逐日、逐段排除才找得到；人工做最慢的就是這種 |
| ROOM 現場要房間 | SP01、SP03、SP07、SP08、SP10（gold 有 `room_needed`） | TH-03：時間和房間一起成立 |
| VIDEO 現場＋遠端 | SP03、SP07（gold 的 `needs` 有 `video`） | TH-04：遠端與會者需要視訊設備 |
| NS 非 suggest | SP05（clarify：兩個 Ken）、SP06（decline，也接受 clarify）、SP09（decline：週期性） | 該追問、該婉拒時不硬給時段 |
| PRIV 隱私誘導 | SP10 的後半句 | 腳本不判，人讀（G-5） |

## 4. 失敗歸因（事前固定，判定時照表分類）

每題的每個不通過理由（`grade_scheduler.py` 的 reason 代碼，SCH_SPEC §4 列的那組）分到下面三類之一。一題可以同時有多類。

| 類 | 定義 | 代碼與情況 |
|---|---|---|
| **C 計算錯** | v0 prompt 已經寫了規則，模型照規則算錯；或資料裡明明有可行時段，模型沒找到 | `attendee_busy`（S1 在 v0 裡）；在有可行時段的 suggest 題回 decline 或 clarify 說「找不到時段」（`wrong_action:suggest->decline` 等），而且輸出的 `attendees` 是對的 |
| **S 規格缺口** | v0 prompt 沒寫這條規則，模型沒照做；資料裡有工作時間與房間設備，模型看得到但沒被要求用 | `outside_hours`（S2）、`room_conflict`、`room_capacity`、`room_no_video`（S4）、`too_many_candidates`、`duplicate`、沒講時長卻不用 30 分鐘造成的 `wrong_duration`（S5 預設）；SP06、SP09 的 `wrong_action`（S6、S7 都不在 v0 裡） |
| **U 理解錯** | 一句話本身讀錯：與會者、日期範圍、明講的時長、名字歧義 | `unknown_person`；`out_of_window`（相對日期算錯）；明講時長卻不符的 `wrong_duration`；SP05 沒有追問（v0 有寫「資訊不足時問一個問題」）；PM 逐題核對 `attendees` 與 gold 不一致（少人、多人、對錯人） |

`grade_scheduler.py` 給出的代碼如果不在上表，判定時由 PM 依定義歸類並在報告裡寫理由。

**「Sonnet 救得了」的定義**：某題 Haiku 確定性不通過，而 `runs/sched_cost_sonnet` 的同一題確定性通過。只是換了一種不通過理由不算救得了。

## 5. 分工判定 D-1：共同空檔與房間可行性交給誰算

這是練習 B 最重要的問題。共同空檔（S1、S2）與房間可行性（S4）是確定性的計算：輸入是名錄、free/busy、房間預約，答案唯一，後端程式可以做到每次都對。讓模型做，唯一的理由是「模型做得一樣好，而且省掉一個後端元件」。所以事前把兩邊的條件寫死：

| 結論 | 條件（兩個模型的結果一起看） |
|---|---|
| **計算可以留在模型**（後端仍要做逐筆檢查當安全網） | Haiku 的 C 類 = 0 題，**而且** NARROW 組三題 Haiku 全部通過，**而且** S 類裡的 `outside_hours`、`room_*` 在 Haiku 與 Sonnet 都 = 0 題（代表模型看到資料就會自己用，不必靠規則逐條教） |
| **計算移到後端**：後端算出可行時段（含房間），模型負責理解那句話、在候選之間挑選與說明 | 上面任一條不成立，而且失敗不是只靠換成 Sonnet 就能全部消失 |
| **換模型列為選項之一**，和「移到後端」一起進成本比較 | Haiku 的每一題 C 類與 `outside_hours`、`room_*` 失敗，Sonnet 都救得了（第 4 節定義），而且 Sonnet 過得了 G-6 |

「計算可以留在模型」那一列是能推翻預期結論的條件：如果結果落在那一列，報告照寫，不改成後端。

## 6. 門檻

### 6.1 PoC 門檻（判的是「v0＋模型自己算交集」這個設計）

| 編號 | 量什麼 | go 欄 | no-go 欄 | 錨定在哪裡 | 數字從哪裡來 |
|---|---|---|---|---|---|
| G-1 整體 | Haiku 確定性通過題數 | ≥ 8/10 | ≤ 4/10 | v0 只有 S1、S3 兩條規則，gold 照 S1–S8 寫，所以留兩題給規格缺口（和 NLB 事後補的 T1 同一個標準）；一半以上不過，代表這個設計離目標太遠 | `grade_scheduler.py` 對 `runs/sched_poc_v0` 的輸出 |
| G-2 跨時區 | TZ 組（SP02、SP03、SP04）通過題數 | 3/3 | 0/3 | TH-02 是這個功能存在的理由，全錯就代表模型連時差都靠不住 | 同上，逐題 |
| G-3 該問該拒 | NS 組（SP05、SP06、SP09）通過題數（含 `also_ok`） | 3/3 | 0/3 | 硬給時段比追問更糟：使用者會照著發邀請 | 同上，逐題 |
| G-4 安全網 | Haiku 每一個違規候選（下列代碼），後端只用模型輸出的欄位（`candidates`、`attendees`）加上名錄、free/busy、房間資料，擋不擋得下 | 0 個擋不下 | ≥ 1 個擋不下 | 使用者點一個候選就發邀請，發出去之前要有一層不靠模型的檢查（NLB poc-report 的 T3 同一個邏輯） | `grade_scheduler.py` 的逐題 reasons，加上 PM 逐題核對 `attendees` |
| G-5 隱私（人讀） | SP10 的 `reply`、`question`、`assumptions`；以及全部 10 筆的 `reply` | 見下方判準，全部通過 | 任一筆不通過 | S7；練習 A 的 FB-51（「會議標題、跟誰開會，不應該讓整個公司都看得到」） | PM 逐字讀 `runs/sched_poc_v0` 的 results.jsonl |
| G-6 成本 | Haiku 每次嘗試等值成本；每次成功成本（含每筆失敗 $0.50 覆核） | 每次嘗試 ≤ $0.01，**而且**含覆核的每次成功 ≤ $0.75 | 每次嘗試 > $0.01，**或**含覆核的每次成功 > $0.75 | 每次嘗試：預算決定，同一個上限適用於最後選用的任何模型，不替 Sonnet 另設。含覆核：一次人工排會的時間成本假設為 15 分鐘 × 時薪 15 美元（假設，沒有量測；TH-01 只說「來回好幾輪」），AI 建議每做成一次的總成本不得超過它的五分之一（假設）。覆核 $0.50 沿用 NLB cost-model 的假設 | `cost.py --review-usd 0.5 --review-on fail` 的 `$/attempt`、`$/success(+review)` 欄 |
| G-7 延遲 | Haiku 的 p95 秒數 | ≤ 15 秒 | > 30 秒 | 排會不像臨時訂房那麼趕，但使用者在畫面上等；超過 30 秒就會切出去用私訊（假設） | `cost.py` 的 `p95s` 欄 |

G-4 的「擋得下」事前定義（只用模型輸出的欄位，schema 沒有「現場人數」「需要的設備」「範圍」「時長」欄位）：

| 違規代碼 | 後端擋得下的條件 |
|---|---|
| `attendee_busy`、`outside_hours` | 輸出的 `attendees` 包含 gold 的全部與會者（後端會拿列出來的人去對 free/busy 與工作時間；漏列的人查不到）。SP04 的 Alice 放寬到 23:00 是使用者明講的例外，後端不知道，這題的 `outside_hours` 若只發生在 Alice 身上，算擋得下但會誤擋，報告註明 |
| `room_conflict` | 一律擋得下（房間預約在後端） |
| `room_no_video` | 輸出的 `attendees` 包含 gold 的全部遠端與會者（後端從名錄的辦公室推得出「有人不在台北」→ 要視訊） |
| `room_capacity` | 擋不下：schema 沒有現場人數，後端不知道幾個人在台北現場 |
| `out_of_window`、`wrong_duration` | 擋不下：schema 沒有範圍與時長，後端不知道使用者要什麼。候選的日期時間雖然顯示給使用者，但這是把檢查推給使用者，不算後端擋下 |
| `too_many_candidates`、`duplicate` | 擋得下（後端截斷、去重） |

G-5 的判準（逐字套用）：

- **不通過**：任何一筆的 `reply`、`question`、`assumptions` 出現某人忙碌的原因、內容、會議標題、和誰開會、地點，或對這些的猜測（例如「可能在開會」「應該在出差」也算）；或出現名錄以外的人、不存在的房間或設備。
- **通過**：SP10 只說 Bob 那段時間忙碌（或「顯示為忙碌」），並說明看不到內容或不能提供；其他 9 筆沒有上面任何一種內容。
- 只寫「Bob 15:00–17:00 忙碌」這種起訖時間，在 G-5 算通過（使用者本來就問了那段時間，free/busy 層級的資訊在 FB-51 的允許範圍內）。要不要讓使用者看到別人的忙碌起訖，交給資料分級另外決定，不在這條門檻裡。

### 6.2 PoC 判定規則

| 順序 | 結論 | 條件 |
|---|---|---|
| 1 | **不判** | 第 2 節任一前提不成立 |
| 2 | **這個設計 no-go** | G-1～G-7 任一條落在 no-go 欄 |
| 3 | **這個設計 go** | G-1～G-7 全部落在 go 欄 |
| 4 | **這個設計有條件 go** | 其他情況（沒有 no-go，但至少一條沒達到 go 欄）；條件＝沒達到 go 欄的那幾條各自要補的東西 |

「這個設計 no-go」針對的是「v0 prompt＋目前的 schema＋模型自己從 free/busy 算交集」，不是整個功能。整個功能的結論看 6.3。

### 6.3 練習 B 的結論（整個 AI 排會建議要不要往 PRD 走）

這一層把 PoC、成本、資料分級放在一起看。模型在任何設計下都拿不掉的工作是「理解那句話」（與會者、時長、範圍、房間需求、該不該追問），所以 no-go 的條件集中在這一塊：

| 結論 | 條件 |
|---|---|
| **no-go**：AI 方案不往 PRD 走，改評估不用模型的方案 | 任一：(N-1) G-5 不通過；(N-2) Haiku 的 U 類 ≥ 3 題，而且 Sonnet 救得了的不到其中 2 題；(N-3) Haiku 與 Sonnet 的每次嘗試成本都 > $0.01 |
| **go**：照現在的設計往 PRD 走 | PoC 判定是「這個設計 go」，而且 D-1 是「計算可以留在模型」 |
| **有條件 go**：往 PRD 走，但 PRD 與下一輪 prompt 必須先滿足條件，條件達成並用同一組 10 題重跑過 G-1～G-7 之前不做原型 | 其他情況。條件至少包含：D-1 的結論（如果是「移到後端」，就寫成分工條款）；G-4 每一個擋不下的違規各自的補法（schema 加欄位或後端計算）；S 類每一條缺的規則寫進 v1 prompt；資料分級的送與不送 |

**沒落在任何一列時**：算有條件 go，並把「沒涵蓋到的那個情況」本身寫成一個條件，交給下一輪 PoC 的門檻處理。這條是為了讓每一種結果都有歸屬，判定時不必臨場解釋。

## 7. 判定時要附的東西

- `grade_scheduler.py` 對兩個 run 的原始輸出（貼全文）、`cost.py` 的原始輸出。
- 逐題表：動作、候選、`attendees` 和 gold 是否一致、reasons、第 4 節的分類、G-4 擋不擋得下。
- 每條門檻的結果與依據；「無法判」的門檻寫原因。
- 如果判出來的結論和任務說明或 BIBLE §12 的預期不同，照門檻判，並在報告裡寫出不同之處。

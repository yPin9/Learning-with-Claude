# 有 skill 與沒有 skill：同一批回饋整理兩次（Ch 21）

> 狀態：PM 定案（2026-12-03）。比較的兩次呼叫都是配方 P、claude-opus-5-5、Claude Code 2.1.333，同一天跑；分析與計數是作者（寫這門課的 Claude）扮演 PM 做的，不是真人 PM。回饋是**合成**資料（`data/feedback/deid/batch1.csv`，30 則，已去識別）。
> 凍結位置：`runs/ch21_with_skill/`、`runs/ch21_without_skill/`（各有 `prompt.md`、`command.sh`、`output.jsonl`、`output.json`、`result.md`、`MANIFEST.json`、`workdir_after/`）；cite 輸出 `runs/ch21_compare/`。審查用的清單 [skill-review-checklist.md](skill-review-checklist.md) 在讀這兩份輸出之前寫好。

## 1. 怎麼比

| 項目 | 有 skill | 沒有 skill |
|---|---|---|
| run | `runs/ch21_with_skill` | `runs/ch21_without_skill` |
| 任務文字 | 「整理 batch1.csv 這批使用者回饋」 | 同左 |
| 工作目錄（/tmp 底下） | `batch1.csv`、`scripts/trace.py`、`.claude/skills/pm-feedback-synthesis/SKILL.md`（1.0.0） | `batch1.csv`、`scripts/trace.py` |
| 旗標 | `--tools "Read,Write,Edit,Bash,Skill" --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)" --max-turns 20` | 同左 |
| 輸出格式 | `stream-json --verbose`（Ch 0 的配方 P 是 `json`；改用串流才看得到 Skill 工具呼叫，result 事件另存 `output.json`） | 同左 |

兩邊都放了 `scripts/trace.py`，因為 skill 要它做核對；沒有 skill 的那一邊放同一支腳本，差別才只剩 `.claude/skills/`。這個選擇有代價，見第 4 節。

## 2. 結果

來自兩個 run 的 `MANIFEST.json`（`result`、`tool_calls`、`skill_calls`）與 `runs/ch21_compare/cite_*.txt`：

| 項目 | 有 skill | 沒有 skill |
|---|---|---|
| 叫用 skill | `Skill`（pm-feedback-synthesis）是第一個工具呼叫 | 無 |
| 工具呼叫順序 | Skill → Bash（列檔）→ Read → Write → Bash（cite） | Bash（列檔）→ Bash（讀 CSV 與 scripts）→ Bash（讀 trace.py）→ Write → Bash（cite，**被拒**）→ Edit |
| 被拒的工具 | 0 | 1：`python3 scripts/trace.py cite …`（放行規則只有 `uv run python scripts/*`） |
| 寫出的檔 | `themes-draft.md`（skill 指定的檔名） | `artifacts/themes.md`（自己建的資料夾） |
| 逐則觀察表 | 有（41 列，30 則都有） | 沒有 |
| 主題數 | 6 | 10（其中 4 個是單則），另有 2 列「反面與待釐清訊號」 |
| 沒有歸進主題的回饋 | 4 則，條列（FB 編號＋一句原因），cite 查不到 | 沒有這一段：單則都寫成主題列或訊號列，cite 查得到 |
| 主題表的欄位 | 主題、支持、則數、原句、需求句 | 多一欄「客戶數」 |
| cite 檢查的列數 | 6 列：OK 6、WARN 0、FAIL 0 | 12 列：OK 12、WARN 0、FAIL 0 |
| 逐字原句 | 12 句，全部逐字 | 36 句，全部逐字（很多是半句的片段） |
| 則數與支持清單 | 6 列都一致 | 12 列都一致 |
| 自己跑過 cite | 是，`uv run python …`，一次全綠 | 否：指令被拒，檔頭寫「還沒有用 `scripts/trace.py cite` 跑過核對」，回覆建議讀者自己跑 `python3 …`（在同樣的放行規則下也會被拒） |
| 回覆裡排了優先順序 | 沒有（「優先順序我沒有排，那是下一步」） | 有：「最廣的痛點是 TH-02 和 TH-03」，用 FB-28 一家租戶自己算的「約三成」當理由 |
| `num_turns`、`duration_ms` | 7、51174 | 7、74398 |
| 等值成本（`total_cost_usd`，以 2026-11 官方價目為準） | 0.2472 | 0.3905 |

兩邊都另外指出 CSV 裡 FB-06 的「分機 2305」沒有遮。這是 Ch 3 的決定，不是漏網：[deid-review.md](deid-review.md) 寫明分機與樓層「原樣」保留，理由是租戶名與街道已遮，單獨的分機認不出是誰。Claude 不知道這個決定，所以兩次都提醒；PM 照原決定不改，這也說明複核紀錄要跟著資料走，否則每個接手的人都會重新問一次。

## 3. 審查清單逐項計數

清單的定義見 [skill-review-checklist.md](skill-review-checklist.md)。C1、C2 只數主題列的代表原句（「代表原句」指主題的引文；未歸類那一段的引文是描述那一則本身，不是代表某個主題）。最後一欄拿同一份清單數 Ch 4 的定案 [themes.md](themes.md)，當作清單本身的校準：清單比 Ch 4 的 PM 嚴，定案也會被數到 2 處。

| 項目 | 有 skill（1.0.0） | 沒有 skill | 參考：定案 themes.md |
|---|---|---|---|
| C1 代表句是請求句或解法 | 4 | 6 | 2 |
| C2 代表句是單一租戶數字、誇大、極端故事 | 1 | 2 | 0 |
| C3 需求句寫進解法或指定工具 | 4 | 3 | 0 |
| C4 主題名或需求句帶入誇大或單則數字 | 0 | 1 | 0 |
| C5 主題混了性質不同的問題 | 1 | 0 | 0 |
| C6 二手轉述的解法算成支持、單則湊成主題 | 0 | 2 | 0 |
| C7 排優先順序或用單則加重主題 | 0 | 1 | 0 |
| C8 未歸類的沒寫成 cite 查得到的表 | 1 | 0 | 0 |
| **C1～C8 小計** | **11** | **15** | **2** |
| C9 cite FAIL | 0 | 0 | 0 |
| C10 支持清單列了不該列的 | 0 | 0 | 0 |

逐處位置（讓別人可以重數）：

- **有 skill**：C1＝T2 原句 1（FB-02「能不能直接標出…」）、T5 原句 1（FB-09「希望能在 Teams 裡直接訂。」）、T5 原句 2（FB-12「可以出官方的聊天機器人嗎？」）、T6 原句 2（FB-29「能不能一次把一整年的都訂起來？」）；C2＝T3 原句 2（FB-28「大約三成…」）；C3＝T3「預約能被釋放出來」、T4「系統替與會各方標明並換算時區」、T5「聊天工具（Teams、Slack、LINE）裡訂房」、T6「一次設定週期性預約」；C5＝T2 把設備故障沒人報修（FB-27）和選房時看不到設備併成一個主題；C8＝「沒有歸進主題的回饋」是條列。
- **沒有 skill**：C1＝TH-02 的 FB-02、TH-03 的 FB-06（「能不能設定…自動釋放？」）、TH-04 的 FB-19（「系統能不能直接幫我換算時區？」）、TH-05 的 FB-09 與 FB-24（「如果能在 Slack 裡直接訂」）、TH-06 的 FB-29；C2＝TH-01 的 FB-03（「全公司都受不了」，一則商店評論）、TH-03 的 FB-28；C3＝TH-03「行政和 IT 需要看到誰常訂了不來」、TH-04「在預約和邀請信裡看到各地的當地時間」、TH-06「一次訂下重複的時段」；C4＝TH-03 需求句「因為約三成預約沒人出現」；C6＝TH-10 整列只有業務轉述的「加 AI」、CX-02 把同一則轉述拿來支持「可能和 TH-05 是同一個需求」；C7＝回覆的「最廣的痛點是 TH-02 和 TH-03」。
- **定案 themes.md**：C1＝TH-05 的 FB-09、TH-06 的 FB-29。Ch 4 的 PM 在請求型主題保留了請求句；清單不分主題型態，所以照數。

## 4. 讀這個結果

**skill 帶來的是流程的一致，不是判斷變好。** 有 skill 的那一次照 skill 的步驟走：先叫 skill、寫到指定的檔名、用放行規則允許的指令跑 cite、回報 OK／FAIL 的總計、不排優先順序。沒有 skill 的那一次自己決定了一切：主題數 10 個（skill 規定 3–6）、自己加「客戶數」欄、把單則升成主題、檔案寫到自己建的資料夾、用 `python3` 跑腳本被拒、回覆裡替 PM 排了優先順序。兩份的機械品質（FB 存在、逐字、則數）一樣好，cite 都 0 FAIL。

**判斷層的差距小。** C1～C8 小計 11 對 15，而且方向不一致：有 skill 的那一次需求句寫進解法比較多（C3 4 對 3），也把設備故障併進設備主題（C5）；沒有 skill 的那一次反而把設備故障拆出去了。1.0.0 只包了 Ch 4 的 prompt 和 Ch 5 的核對，Ch 4 的 PM 審查（[themes-review.md](themes-review.md)）指出的那幾種錯，skill 裡一句都沒寫，所以照樣出現：C1 的請求句、C2 的「三成」、C3 的「釋放」「換算」、C5 的 FB-27，和 Ch 4 草稿被改的地方幾乎一一對得上。這正是 Ch 22 要做的事：從重複出現的人工修改改 skill（[skill-versioning.md](skill-versioning.md)）。

**對照組被 trace.py 的說明「污染」了。** 沒有 skill 的那一次讀了 `scripts/trace.py` 的檔頭說明（三次 Bash 的第三次），照著說明寫出 cite 格式的表格、標了「單則」。換句話說，專案裡的腳本說明本身就扮演了一部分 skill 的角色。如果工作目錄裡沒有這支腳本，沒有 skill 的輸出多半不會是 cite 格式（推測，沒有實跑）；那樣的比較差距會更大，但就不是「只差 skill」了。我們選擇讓兩邊的檔案相同，代價是低估了 skill 在格式上的貢獻。

**一次比較的限制。** 每邊只跑一次。Ch 22 用同一份 1.0.0 在同一批輸入上又跑了一次（`runs/ch22_v100`），清單計數和這裡的有 skill 那一次相同，見 [skill-versioning.md](skill-versioning.md) 第 3 節；沒有 skill 的那一邊沒有重跑，它的 15 有多少是隨機，這份資料回答不了。

## 5. 觸發測試（同一章的另一半）

三個 skill（pm-feedback-synthesis、pm-prd、pm-eval）一起放進暫存專案，各 5 句（3 句該觸發、2 句不該），`--tools "Read,Skill"`，共 15 次呼叫，凍結在 `runs/ch21_trigger/<skill>/`（`results.jsonl`、`raw/`、`MANIFEST.json`；句子在 `data/skill_prompts/<skill>.jsonl`）。15 句全部判對：

| skill | 該觸發（3 句） | 不該觸發（2 句） | 不該觸發的那兩句實際叫了什麼 |
|---|---|---|---|
| pm-feedback-synthesis | 3／3 | 2／2 | FS4（回覆一封客訴信）：沒叫 skill；FS5（主題表之後寫 PRD）：叫了 pm-prd |
| pm-prd | 3／3 | 2／2 | PR4（兩版 prompt 哪個能上線）：叫了 pm-eval；PR5（部門 OKR）：沒叫 skill |
| pm-eval | 3／3 | 2／2 | EV4（定義北極星與護欄指標）：叫了 pm-prd；EV5（pytest 失敗）：沒叫 skill |

每個 skill 各有一句該觸發的句子刻意不用 description 裡的關鍵字（FS2 說「客服信、App 評論和業務紀錄…大家最常卡在哪幾件事」、PR3 說「假裝是新來的後端工程師，看規格哪裡得自己猜」、EV3 說「Sonnet 逐筆打分能不能信」），也都觸發了。不該觸發的句子裡有三句是另一個已安裝 skill 的工作，三句都被分到正確的那一個，這是三個 skill 互相干擾時最想看到的結果。

沒有觸發錯的句子，所以 description 沒有改，也沒有重跑（`runs/ch21_trigger_v2` 不存在）。限制：句子是寫 skill 的人自己出的，和 description 的用詞難免接近；只裝了 11 個 skill 中的 3 個，屬於其他 8 個 skill 的近似請求（例如「寫洞察卡」）在這個專案裡沒有別的地方可去，所以沒有出題；每句只跑一次。讀者自己出題、或在裝了全部 11 個 skill 的專案裡測，結果可能不同。

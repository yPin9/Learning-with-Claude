---
name: pm-workflow
description: AI PM 工作流的 router：使用者要從一批回饋一路走到上線決策、問「現在做到哪一站、下一步做什麼」、要跑完整流程、要檢查閘門有沒有過、或要記一筆執行紀錄（run log）時使用。它判斷目前在哪一站、該叫哪一個 pm-* skill、閘門條件是什麼，並在每次執行後寫一列 run log。使用者說「跑一輪完整流程」「新一批回饋進來了，從頭走一次」「下一步是什麼」「這一站可以往下走了嗎」「記一下這次 run」時使用。不該觸發：使用者已經明確在做某一站的工作（例如「整理這批回饋」「寫 PRD」「做錯誤分析」），直接用那一站的 skill；與產品工作流無關的專案管理或排程。
metadata:
  version: "1.0.0"
  course: ai/ai_pm Ch 21–22
---

# PM 工作流 router：站、閘門、run log

這個 skill 不做任何一站的內容，只做三件事：**判斷在哪一站、交給哪個 skill、記錄這次執行**。站的完整合約（輸入、唯一輸出、檢查、失敗時回哪站、人負責的決定）在 LAB 的 `artifacts/stage-contracts.md`。

## 1. 站與 skill

| 站 | 名稱 | 叫用的 skill | 唯一輸出 | 閘門 |
|---|---|---|---|---|
| ST-01 | 去識別 | pm-deidentify | 去識別 CSV | G-資料 |
| ST-02 | 回饋整理 | pm-feedback-synthesis | 主題表草稿 | — |
| ST-03 | 核對與定案 | pm-feedback-synthesis（核對）＋人審 | 定案主題表 | G-主題 |
| ST-04 | 起點卡／一頁需求 | pm-one-pager | 一頁需求 | — |
| ST-05 | 可行性 | pm-feasibility | go／有條件 go／no-go | G-可行 |
| ST-06 | 問題定義 | pm-problem-framing | 需求排序 CSV | — |
| ST-07 | PRD 包 | pm-prd | PRD | G-規格 |
| ST-08 | 冷讀 | pm-prd（冷讀） | 冷讀紀錄 | G-規格 |
| ST-09 | 原型 | pm-prototype | 原型 HTML | — |
| ST-10 | 交付／提案／試點 | pm-launch-pack | 交付包 | G-交付 |
| ST-11 | 評測 | pm-eval | 門檻判定 | G-上線 |
| ST-12 | 案例 | pm-case-study | 案例＋證據索引 | — |

## 2. 判斷在哪一站

1. 看專案裡已經有哪些唯一輸出（上表最後一欄），找到第一個「還沒有、或上游比它新」的站。
2. 上游產物改過（例如主題表改了），下游所有站都算過期，從被改的那一站的下一站重走；不要只改下游一處。
3. 使用者指定站時照做，但先確認那一站的輸入都在；缺了就說缺哪一站的輸出。

## 3. 閘門

| 閘門 | 過的條件 |
|---|---|
| G-資料 | `uv run python scripts/deid.py --check <去識別 CSV>` exit 0，人工通讀過，代號表與原始檔不在交給 Claude 的資料夾 |
| G-主題 | `uv run python scripts/trace.py cite <主題表> --csv <CSV>` 0 FAIL，審查紀錄寫完 |
| G-可行 | 結論是 go 或有條件 go；條件表每列有交給哪一站 |
| G-規格 | `uv run python scripts/trace.py chain`、`uv run python scripts/trace.py metrics` 0 FAIL；冷讀每一處都分了桶 |
| G-交付 | 簽核分工寫好、試點的成功門檻與停止條件在開始前寫好 |
| G-上線 | 門檻表在看結果之前凍結；判定的前提全部成立 |

**閘門由人簽**。這個 skill 只回報條件有沒有滿足，不替人簽；沒過就說回哪一站（看站合約的「失敗時回哪站」），不在下游補洞。

## 4. run log（每次執行寫一列）

每次有模型呼叫、或人定案了一份產物，就在 run log 加一列。一次一列，不回頭改舊列；改了的話加新列並在「人工修改與理由」寫「更正第 n 列」。

```markdown
| # | 日期 | run | 站 | 輸入批次（去識別） | skill 與版本 | 產物 | 人工修改與理由 | 採用 |
|---|---|---|---|---|---|---|---|---|
| 1 | YYYY-MM-DD | runs/<目錄> | ST-02 | batch1（是） | pm-feedback-synthesis 1.0.0 | 主題表草稿 → 定案主題表 | 改了幾處、各自理由的一句話摘要（全文在審查紀錄） | 是／否／部分 |
```

欄位規則：

- **run**：凍結目錄的路徑，每列都要指得到一個存在的目錄；沒有模型呼叫的人工步驟寫「（無模型呼叫）」並指到產物。
- **輸入批次**：寫批次名，括號寫是否去識別；沒去識別的批次不該出現在有模型呼叫的列。
- **skill 與版本**：寫 frontmatter 的 `metadata.version`；當時還沒有 skill、只用 prompt 的寫「無（只有 prompt）」。
- **人工修改與理由**：寫最常出現的那幾種改動（例如「代表句換成痛點句 ×3」），這一欄是之後改 skill 的依據。
- **採用**：是（草稿經人改後成為定案）、部分（只採用一部分）、否（失敗或被丟掉，保留作紀錄）。

## 5. 從 run log 改 skill

同一種人工修改在兩次以上的 run 出現，就是 skill 該改的訊號：

1. 把那幾列的改動歸納成 2–3 條規則，寫進該 skill。
2. `metadata.version` 依 semver 升版：只改說明文字或修 bug 升 patch；加規則、改輸出格式升 minor；改了輸入或輸出的合約（下一站讀不了）升 major。
3. 舊版的 SKILL.md 存到 `versions/<舊版號>/SKILL.md`，`CHANGELOG.md` 寫改了什麼、為什麼、對應哪幾列 run log 的哪幾條修改。
4. 同一批輸入新舊兩版各跑一次，並排比較 cite 結果與人工修改點；同一版重跑一次的差異是雜訊底線，改善要超過它才算。
5. 新版沒有比較好就回滾：把 `versions/` 裡的舊版複製回來，CHANGELOG 記一筆。

## 回報

回報：目前在哪一站、叫了哪個 skill、閘門條件逐條的狀態、寫進 run log 的那一列。

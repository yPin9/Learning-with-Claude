# pm-* skills（參考版本）

這裡是作者寫的 11 個 PM skill 的參考版本（Ch 21 起）。它們刻意**不放在 `.claude/` 底下**：放在 LAB 裡只是給讀者讀、對答案，不會被任何 Claude Code 工作階段自動載入。要用時，把需要的目錄複製到自己專案的 `.claude/skills/`：

```bash
# 在你自己的專案根目錄
mkdir -p .claude/skills/pm-feedback-synthesis
cp <LAB 的路徑>/skills/pm-feedback-synthesis/SKILL.md .claude/skills/pm-feedback-synthesis/
```

複製時要帶的是 `SKILL.md`（以及該目錄若有的 `scripts/`、`templates/`）；`CHANGELOG.md` 與 `versions/` 是版本管理用的，留在 LAB 就好。skill 裡的指令都寫成 `uv run python scripts/…`，假設你的專案根目錄有 LAB 的 `scripts/`（或你自己的同名腳本）；用配方 P 跑時，`--allowedTools "Bash(uv run python scripts/*)"` 放行的正是這種寫法。

| skill | 版本 | 做什麼 | 站（`artifacts/stage-contracts.md`） |
|---|---|---|---|
| pm-workflow | 1.0.0 | router：判斷在哪一站、叫哪個 skill、閘門、寫 run log | 全部 |
| pm-deidentify | 1.0.0 | 去識別、代號對照、貼上前檢查 | ST-01 |
| pm-feedback-synthesis | 1.1.0 | 逐則觀察、主題表、需求句，附 cite 核對（變更紀錄見該目錄的 `CHANGELOG.md`） | ST-02、ST-03 |
| pm-one-pager | 1.0.0 | 起點卡與一頁需求 | ST-04 |
| pm-feasibility | 1.0.0 | 能力地圖、文字 PoC、成本、資料分級、可行性 × 價值 | ST-05 |
| pm-problem-framing | 1.0.0 | 洞察卡、問題陳述、三方案、排序、驗證計畫 | ST-06 |
| pm-prd | 1.0.0 | AI PRD、驗收情境、指標、事件、冷讀 | ST-07、ST-08 |
| pm-prototype | 1.0.0 | 單一路徑 HTML 原型與四種狀態 | ST-09 |
| pm-launch-pack | 1.0.0 | 分享與設計回饋、交付文件、一頁提案、試點計畫 | ST-10 |
| pm-eval | 1.0.0 | 錯誤分析、分類、判準、測試集、評審校準、版本比較、門檻與判定（變更紀錄見該目錄的 `CHANGELOG.md`） | ST-11 |
| pm-case-study | 1.0.0 | 一頁案例、證據索引（`trace.py evidence`）、逐條審查、展示稿、30 天計畫（變更紀錄見該目錄的 `CHANGELOG.md`） | ST-12 |

版本號在每個 `SKILL.md` 的 frontmatter `metadata.version`（semver）。觸發測試與有沒有 skill 的對照見 `artifacts/skill-comparison.md`，改版的做法見 `artifacts/skill-versioning.md`。

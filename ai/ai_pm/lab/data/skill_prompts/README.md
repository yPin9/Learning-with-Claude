# skill 觸發測試的句子（Ch 21）

每個 skill 一份 JSONL，每行一句：`id`（三份之間不重複）、`skill`（這一句的目標 skill）、`expect_skill`（該不該觸發）、`text`。每份 3 句該觸發、2 句不該觸發；不該觸發的句子裡，有一句是另一個一起安裝的 skill 的工作，另一句不屬於任何 pm-* skill。句子是作者寫的，在跑之前定好。

三個 skill 一起放進暫存專案、每份各跑一次（在 `lab/` 底下）：

```bash
uv run python scripts/skill_trigger.py --skill skills/pm-feedback-synthesis --skill skills/pm-prd \
  --skill skills/pm-eval --files data/feedback/deid/batch1.csv \
  --prompts data/skill_prompts/pm-prd.jsonl --tools "Read,Skill" --out runs/my_trigger/pm-prd
```

作者的結果凍結在 `runs/ch21_trigger/<skill>/`，整理在 `artifacts/skill-comparison.md` 第 5 節。自己跑請用新的 `--out`：對 `runs/ch21_trigger/` 重跑雖然不會呼叫模型（raw 檔已存在），卻會用今天的日期與現在的 SKILL.md 的 sha 改寫 `results.jsonl` 與 `MANIFEST.json`；作者測的是 pm-feedback-synthesis 1.0.0，現在的 SKILL.md 已經是 1.1.0（舊版在 `skills/pm-feedback-synthesis/versions/1.0.0/`）。

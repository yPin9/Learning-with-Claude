# Ch 0 示範 skill

`demo-feedback-mini/` 是 Ch 0 用來確認「skill 在 `claude -p` 底下會不會被叫用」的最小 skill，`fb.csv` 是三則合成回饋。正式的 pm-* skills 在 `lab/skills/`（Ch 21 起）。

`scripts/skill_trigger.py` 會把 skill 複製到一個暫存專案的 `.claude/skills/`，用配方 P 分別以 `--tools "Read,Skill"` 與 `--tools "Read"` 各跑一次，從 stream-json 找出有沒有 `Skill` 工具呼叫。

# lab — ai/agentic_verification 的實驗素材

- `env.sh`：`source` 它之後，本課所有工具鏈都從課程資料夾內的 `.toolchain/` 取用，不動系統與家目錄。
- `INSTALL-extra.md`：Ch 0 之後追加安裝的工具、指令與「會偷寫家目錄的工具」總表。
- `package.json`／`node_modules/`：全課共用的 Node 工具（各章範例往上層找得到）。
- `pyproject.toml`：本課共用的 Python 驗證工具（pytest、Hypothesis、mutmut、CrossHair、z3、pyright、ruff…），用 `uv sync` 安裝。
- `tabsplit/`：貫穿全課的多人分帳服務，刻意埋了 12 個 bug。**不要修改它**，各章都是複製一份再動手。
- `answers/`：劇透區。讀到對應章節前不要打開。
- `runs/`：凍結的 agent 輸出（agent 每次輸出不同，教材引用的是這裡的版本）。
- `tools/`：`check-chapter.mjs`（章節格式與語法速讀檢查）、`baseline.py`（確認 tabsplit 仍是凍結狀態、B1–B12 都在）、`agent-copy.sh`（產生拿掉教材線索的中性副本給受測 agent）、`scrub-runs.py`（清洗凍結的 agent 輸出：session id、家目錄路徑）、`home-diff.sh`（檢查工具有沒有偷寫家目錄）。
- `chNN/`、`practice-x/`、`final/`：各章的範例與 `run.sh`（重現章節裡所有引用的輸出；agent 呼叫一律不放在 run.sh，凍結在 `runs/`）。

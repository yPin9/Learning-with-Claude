# ai_pm lab：一句話訂會議室的資料、腳本、凍結輸出與參考產物

這個資料夾是課程 `ai/ai_pm` 的實驗素材。章節裡的指令都在這裡（`ai/ai_pm/lab/`）底下執行，除非章節另外指定暫存目錄 `W=/tmp/aipm/chNN`。

## 版本（作者環境，2026-12-02～03）

| 項目 | 版本 | 在哪裡釘 |
|---|---|---|
| 作業系統 | macOS 26（Apple Silicon，Darwin 25.6.0） | — |
| Claude Code | 2.1.333 | 每個 run 的 `MANIFEST.json` 的 `claude_cli` |
| uv | 0.13.1 | — |
| Python | 3.12.15 | `pyproject.toml` 的 `requires-python` |
| Playwright（Python） | 1.64.1 | `pyproject.toml`、`uv.lock` |
| sqlite3 | 3.51.0（命令列） | — |
| Node | v26.11.0 | — |
| axe-core | 4.14.1 | `package.json`、`package-lock.json`（只有 Ch 37 用） |

模型：功能本身 `claude-haiku-5-5`，評審 `claude-sonnet-5-5`，PM 工作 `claude-opus-5-5`；價格以 2026-11 官方價目為準。

## 建環境

```bash
cd ai/ai_pm/lab
uv sync
uv run playwright install chromium
npm ci
```

`uv sync` 裝 Python 3.12.15 與 Playwright；`playwright install chromium` 是 Ch 23、Ch 36、Ch 37 的瀏覽器檢查要用的；`npm ci` 只有 Ch 37 需要（axe-core），用完可以 `rm -rf node_modules`。用 zsh 的讀者先看 Ch 0 的 `setopt interactivecomments`：章節的指令區塊常有 `# 註解`，沒開這個選項時整段貼進 zsh 會出錯。

`sqlite3` 用系統內建的命令列工具（Ch 18、Ch 27、Ch 33、Ch 38、Ch 39）。

## 目錄

| 目錄或檔案 | 內容 |
|---|---|
| `KEY_NUMBERS.md` | 全課引用的數字。由 `scripts/key_numbers.py` 從凍結檔算出，不要手改；`--check` 確認和凍結檔一致 |
| `data/` | 合成資料：行事曆（`calendar.json` 稀疏、`calendar_dense.json` 密集、`calendar_testset.json` 測試集用）、回饋（`feedback/`）、請求與 gold（`requests/`）、產品事件資料庫 `events.db`、排會功能（`scheduler/`）、Ch 0 的示範 skill（`demo_skill/`）。說明見 [data/README.md](data/README.md)、[data/requests/README.md](data/requests/README.md)、[data/feedback/README.md](data/feedback/README.md)、[data/scheduler/README.md](data/scheduler/README.md) |
| `schema/` | 功能的輸出格式：`booking.schema.json`、`scheduler.schema.json` |
| `prompts/` | 功能 prompt（`booking_v0/v1/v2.md`、`scheduler_v0.md`…）與評審 prompt（`judge_v1/v2.md`） |
| `scripts/` | 所有確定性腳本與呼叫腳本（呼叫 `claude -p` 的只有 `run_feature.py`、`run_scheduler.py`、`judge.py`、`flag_overhead.py`、`skill_trigger.py`、`permission_check.py`） |
| `sql/` | 指標、漏斗、試點、監控與 Ch 38–39 的查詢（對 `data/events.db`） |
| `runs/` | **凍結的實跑輸出**。每個目錄有 `MANIFEST.json`（日期、模型、CLI 版本、指令、輸入檔的 sha） |
| `labels/` | 作者標註（Ch 28–31）：開放式標註、校準池的判準標註、dev／test 切分。說明見 [labels/README.md](labels/README.md) |
| `artifacts/` | 作者的參考產物（主題表、PRD、驗收情境、指標字典、判準、門檻表、提案…）。索引見 [artifacts/README.md](artifacts/README.md) |
| `skills/` | pm-* skills 的參考版本。用的時候把 `SKILL.md` 複製到你自己專案的 `.claude/skills/<name>/`，說明見 [skills/README.md](skills/README.md) |
| `facts/` | 查證過的事實表：`claude-ai-facts.md`（claude.ai 介面與資料政策，附來源與日期）、`reading-list.md`（延伸閱讀候選）、`cli-help-2.1.333.txt` |
| `tools/` | 章節結構檢查：`check-chapter.mjs`、`check-course.mjs` |

## 凍結輸出原則

模型輸出每次都不同。章節裡出現的模型輸出都來自 `runs/` 的凍結檔，統計數字都由腳本從凍結檔算出並列在 `KEY_NUMBERS.md`。你自己重跑模型會得到不同的輸出與略有不同的數字，這是正常的；要重跑時用新的 `--out`（例如 `--out runs/my_testset_v2`），不要覆寫凍結的目錄。

兩件會影響重跑的事（2026-12-03 實測，見 Ch 0）：

- `claude -p` 即使用了 `--system-prompt` 與隔離旗標，仍會在系統訊息裡加一句執行當天的日期。情境的「現在」固定是 2026-12-02，所以 `run_feature.py`、`run_scheduler.py` 預設在情境裡加一句「以情境時間為準」（`--now-note on`），重跑時不要關掉。
- `claude -p` 是非互動模式，沒有人能按「允許」。PM 工作呼叫要寫檔，得加 `--permission-mode acceptEdits`；要跑腳本，得用 `--allowedTools "Bash(uv run python scripts/*)"` 這類窄規則個別放行（`runs/ch00_permissions`）。

## 合成資料聲明

這裡的回饋、請求、行事曆、名錄與產品事件全部是合成的（生成方式、seed 與陷阱寫在各自的 README），人物與公司都是虛構的。作者標註是寫這門課的 Claude 依 gold 與判準逐筆寫理由標的，不是真人 PM。`events.db` 的 2027-01 試點資料是模擬的未來情境，只用來示範分析與監控查詢，不代表功能的實際成效。

## 產物裡提到的「BIBLE」

有些參考產物與腳本註解寫「BIBLE §N」，那是課程作者寫這門課時用的內部規格（不在 repo 裡）。對應到讀者看得到的地方：

| BIBLE 章節 | 內容 | 讀者在哪裡看 |
|---|---|---|
| §3 | 版本、模型與價格 | 本檔「版本」一節、Ch 0 |
| §4 | 兩種呼叫配方、`claude -p` 的日期注入與權限 | Ch 0、本檔「凍結輸出原則」、KEY_NUMBERS 的 E、D 節 |
| §5 | 貫穿案例（房間、規則、「現在」、時區） | Ch 2 |
| §5.3 | 故事線與 PRD 版本時間線 | Ch 16（v1.0）、Ch 29（v1.1）、Ch 32–33 |
| §6 | 編號鏈 | Ch 1 |
| §11 | 凍結 run 的目錄名 | 本檔「目錄」一節、各 run 的 `MANIFEST.json` |
| §12 | 寫課程時做的取捨（資料張力、方案選擇、決策） | 各章的「對比與取捨」與參考產物的審查紀錄 |

2026-12-03 起，非凍結的產物、腳本與事實表裡的「BIBLE」字樣已改成上表讀者看得到的位置；仍保留的只有兩類：`artifacts/launch-gates.md` 與 `artifacts/practice-b/poc-gates.md`（事前凍結、用雜湊核對的門檻檔），以及 `runs/` 底下凍結的 prompt、指令與輸出（那是當時實際送出的內容）。

## 凍結 run 裡的 `/tmp/lab/aipm/…` 路徑

`runs/` 底下的 `command.sh`、`MANIFEST.json` 與部分輸出會出現 `/tmp/lab/aipm/…`：那是作者實跑時的暫存目錄（lab 的副本，或配方 P 的暫存專案），照原樣保留以便核對當時怎麼跑。你重跑時換成自己的暫存目錄，章節用的是 `W=/tmp/aipm/chNN`。

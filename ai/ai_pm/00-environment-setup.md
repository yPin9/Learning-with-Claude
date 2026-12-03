# Ch 0 — 環境搭建：Claude Code、uv、sqlite3、Playwright 與 lab

> **目標**：在自己的機器建出這門課的 lab（`ai/ai_pm/lab/`），對照版本釘定表確認每個工具；看懂全課只用的兩種呼叫配方：配方 F 模擬產品的功能呼叫，配方 P 讓 Claude 當 PM 的助手。配方 F 的每個旗標各拿掉什麼，配方 P 為什麼要列 `Skill`、怎麼開寫檔與跑腳本的權限，都用凍結的實跑數字說明；最後知道 claude.ai 那一側要確認哪些設定，以及哪些步驟沒有實測。

> **環境**：macOS 26.6（Apple Silicon，Darwin 25.6.0），Claude Code 2.1.333，uv 0.13.1，Python 3.12.15（uv 管理），sqlite3 3.51.0，Node v26.11.0，Playwright 1.64.1（Chromium 156.0.8078.4）。本章的指令在 2026-12-03 實跑；**本章不呼叫模型**，模型輸出來自 `lab/runs/` 的五個凍結 run：`ch00_flags`、`ch00_skill_trigger`、`ch00_permissions`、`datecheck_v1_1203`、`datecheck_v1_1203_note`（2026-12-03，claude-haiku-5-5 與 claude-opus-5-5）；另外讀 `poc_v0`、`analysis_v1`、`ch21_with_skill`、`ch24_design_feedback_attempt1` 的凍結檔當對照。

## 為什麼需要這個？

你是「預約系統」的 PM。這套會議室預約 SaaS 要加一個 AI 功能：使用者打一句中文就能訂會議室。接下來四十章，你會交出主題表、一頁需求、成本模型、PRD、測試集、上線門檻……每一份都會被人追問。財務會問：「你寫一次呼叫 $0.00085，我自己跑也是這個數嗎？」工程會問：「你說 PoC 10 題過了 9 題，用的是哪一版 prompt、哪一版 CLI？」

這些問題在第一天就決定答不答得出來。同一句話「想借 12/9（三）13:00-14:30 的 Taipei」，在作者的機器上不加隔離旗標送給模型，輸入是 23,000 token；加上這門課的配方 F，是 2,104 token（[KEY_NUMBERS](./lab/KEY_NUMBERS.md) §E）。差了十倍，模型回的提案卻一模一樣。如果你的成本數字是在前一種環境量的，它量到的大多是 Claude Code 自己的設定、工具說明和你個人裝的東西，不是這個功能。

所以這一章不只是「裝起來」。我們要讓你的環境和作者的對到同一個基準，把會干擾量測的東西關掉，關不掉的寫清楚；最後交出一份可以重跑的 lab，加上兩條你之後每章都會用的指令。

## 先建立直覺：樂團彩排前的調音

樂團彩排前，雙簧管先吹一個 A，所有樂器對著它調；不在這首曲子裡的電吉他音箱關掉，免得嗡嗡聲混進錄音。調好之後才開始錄，錄音檔標上日期和曲目版本，之後誰聽到哪裡怪怪的，都能回去對。

```
  彩排前                                   跑 lab 之前
  ──────────────────────────────           ─────────────────────────────────────────────
  雙簧管給 A，大家對同一個音        ←→   版本釘定表：Claude Code 2.1.333、Python 3.12.15、uv.lock
  不用的音箱關掉                    ←→   隔離旗標：--setting-sources ""、--strict-mcp-config、--tools ""
  空調的嗡嗡聲關不掉，先跟大家講    ←→   claude -p 注入的「今天」：沒有旗標能關，用 NOW_NOTE 先講明
  錄音存檔、標日期與版本            ←→   runs/ 凍結輸出 + 每個 run 的 MANIFEST.json
```

類比在三個地方會失準：

- **調好了，樂手每次還是會彈得不一樣。** 版本釘死、旗標加滿，同一句話送兩次，模型的 reply 文字仍然不同（Ch 7 會實測）。所以這門課不靠「重跑得到一樣的輸出」，靠的是把那一次的輸出凍結起來，數字都從凍結檔算。
- **A 不一定是最好的音，只是大家約好的音。** 2.1.333 不是最新版（事實表 L-18 記著查證當天已經有 2.1.334），我們釘它是因為所有凍結 run 都是用它跑的。
- **樂團的音箱你看得見，Claude Code 塞了什麼你看不見。** 下面第四節的數字是從 token 數倒推出來的，我們看不到被塞進去的原文；第五節那句日期，也是模型自己在回覆裡說出來才發現的。

> 這一節的機制在 [AI 應用 Ch 3](../ai_applications/03-claude-app.md) 的「付費方案怎麼選」、[ai_bdd Ch 0](../ai_bdd/00-environment-setup.md) 的「五、Claude Code 2.1.295 與 skill-creator plugin」與 [ai_bdd Ch 5](../ai_bdd/05-skill-creator.md) 的「底層機制：觸發 eval 怎麼判定「有觸發」」已經講過；這裡只補 AI 功能／PM 角度缺的那一塊：把「隔離」換成量得到的 token 數，並把兩個配方定成全課的固定寫法。

AI 應用 Ch 3 給了方案定位表，ai_bdd Ch 0 示範了用 `CLAUDE_CONFIG_DIR` 隔離設定目錄、`--tools ""` 與 `--max-turns` 的意思，ai_bdd Ch 5 說明 `--setting-sources project` 讓 eval 看不到你個人的 skill。本章補三件它們沒有的：隔離前後的輸入 token 實測、`claude -p` 會注入執行當天日期這件事，以及 `-p` 模式下 skill 與權限的四個實測情況。

## 一、版本釘定表

| 工具 | 本課版本 | 誰用它 | 版本釘在哪 |
|---|---|---|---|
| Claude Code | 2.1.333 | 所有模型呼叫（配方 F、P） | 每個 run 的 `MANIFEST.json` 的 `claude_cli` |
| uv | 0.13.1 | 建 Python 環境、跑所有腳本 | — |
| Python | 3.12.15 | `lab/scripts/` | `pyproject.toml` 的 `requires-python = "==3.12.15"` |
| Playwright（Python） | 1.64.1 | Ch 23、36、37 的截圖與瀏覽器檢查 | `pyproject.toml`、`uv.lock` |
| sqlite3（命令列） | 3.51.0 | Ch 18、27、33、38、39 的查詢 | — |
| Node | v26.11.0 | 章節結構檢查、Ch 37 的 axe-core | — |

模型 ID 一律不帶日期後綴：功能本身用 `claude-haiku-5-5`（量大、要便宜），AI 評審用 `claude-sonnet-5-5`，PM 工作用 `claude-opus-5-5`。價格以 2026-11 官方價目為準，Ch 9 會用到。先看你手上的版本：

```bash
claude --version
uv --version
sqlite3 --version
node --version
claude auth status | python3 -c 'import json,sys; d=json.load(sys.stdin); print("loggedIn=%s authMethod=%s" % (d["loggedIn"], d["authMethod"]))'
```

```
2.1.333 (Claude Code)
uv 0.13.1 (Homebrew 2026-10-14 aarch64-apple-darwin)
3.51.0 2025-06-12 13:14:41 f0ca7bba1c5e232e5d279fad6338121ab55af0c8c68c84cdfb18ba5114dcaapl (64-bit)
v26.11.0
loggedIn=True authMethod=claude.ai
```

`auth status` 預設印整份 JSON，裡面有 email、組織與方案，我們只挑兩個欄位。`authMethod=claude.ai` 表示用訂閱帳號登入：這時 `claude -p` 回報的 `total_cost_usd` 是依官方價目換算的**等值金額**，不會逐次計費（底層機制一節會看到 `costBasis` 欄位）。

版本對不上怎麼辦？Claude Code 原生安裝預設會自動更新，你看到的多半比 2.1.333 新。ai_bdd Ch 0 第五節講了怎麼關自動更新、怎麼裝回指定版本；本課的態度是：**版本不同照樣可以跑，但貼出來的 token 數與成本會不同**，比對時先看版本。

## 二、建 lab：uv、Playwright、sqlite3

先處理一件會影響全課的小事。macOS 預設的 shell 是 zsh，它的互動模式沒有開 `interactivecomments`：把章節的 bash 區塊整段貼進終端機時，`#` 後面的註解會被當成指令或參數（整行註解變成 `zsh: command not found: #`）。用 zsh 的話，先單獨跑一次 `setopt interactivecomments`（要每次開終端機都生效，把這一行加進 `~/.zshrc`），或者打 `bash` 換到 bash 再貼。貼下面這一行自我檢查，只印出 `ok` 就設好了：

```bash
echo ok # 只印出 ok 就對了，連這段也印出來代表註解沒生效
```

```bash
cd ai/ai_pm/lab
uv sync
uv run python -c "import sys, sqlite3; print(sys.version.split()[0], sqlite3.sqlite_version)"
```

```
Using CPython 3.12.15
Creating virtual environment at: .venv
Resolved 5 packages in 2ms
Installed 4 packages in 4ms
 + greenlet==3.5.6
 + playwright==1.64.1
 + pyee==14.0.0
 + typing-extensions==4.16.0
3.12.15 3.53.1
```

這是第一次建 venv 的輸出；venv 已經在時只印 `Resolved 5 packages` 與 `Checked 4 packages` 兩行。`requires-python` 寫的是 `==3.12.15`，機器上沒有這一版時 uv 會自己下載。注意最後一行：uv 的 Python 內建的 SQLite 函式庫是 3.53.1，和命令列的 3.51.0 不同。兩者讀同一個 `events.db`，查詢結果相同，檔案位元組只在同一個 SQLite 版本下相同（[data/README.md](./lab/data/README.md) 有說明）。

Playwright 的 Python 套件在 venv 裡，瀏覽器在 venv 外面（ai_bdd Ch 0 第三節講過這件事），要另外裝。先用 `--dry-run` 看它要裝哪一版、裝到哪：

```bash
uv run playwright install --dry-run chromium
uv run playwright install chromium
```

```
Chrome for Testing 156.0.8078.4 (playwright chromium v1248)
  Install location:    ~/Library/Caches/ms-playwright/chromium-1248
（略：下載網址，以及 FFmpeg、Chrome Headless Shell 兩項）
```

第二行已經裝過時不印任何東西、exit 0。冒煙測試：開一個無頭瀏覽器，塞一段中文 HTML 再讀回來。

```bash
uv run python - <<'EOF'
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page()
    page.set_content("<h1>預約系統</h1>")
    print(b.version, page.inner_text("h1"))
    b.close()
EOF
```

```
156.0.8078.4 預約系統
```

sqlite3 用系統內建的命令列。`events.db` 是合成的產品事件資料（36 家虛構租戶，由 `scripts/gen_events.py` 用固定 seed 產生），Ch 2 會細講：

```bash
sqlite3 data/events.db "select count(*) from tenants; select tenant_id, name from tenants where tenant_id='T01';"
```

```
36
T01|北辰設計
```

`npm ci`（axe-core）只有 Ch 37 用，到時再裝。最後兩個「環境是好的」檢查，都只讀檔、不改任何東西：

```bash
uv run python scripts/key_numbers.py --check
uv run python scripts/gen_events.py --verify
```

```
KEY_NUMBERS.md 與凍結檔一致
{
 "content_sha256_existing": "e23217bc25d644f8e7e81b34ba7bf6e68daf13ce6b19e86532a89eb55bb45ddb",
 "content_sha256_rebuilt": "e23217bc25d644f8e7e81b34ba7bf6e68daf13ce6b19e86532a89eb55bb45ddb",
 "content_identical": true,
 "bytes_identical": true,
 "sqlite": "3.53.1"
}
```

第一行說：全課引用的數字，從你手上的凍結檔重算一遍，和 `KEY_NUMBERS.md` 一字不差。第二段說：在暫存目錄用同一個 seed 重建資料庫，內容雜湊相同。兩個都過，你的 lab 就和作者的對在同一個 A 上。

## 三、lab 的版圖與凍結原則

```
ai/ai_pm/lab/
├── KEY_NUMBERS.md     全課引用的數字（scripts/key_numbers.py 產生，不要手改）
├── data/              合成資料：行事曆、回饋、請求與 gold、events.db、demo_skill/（本章）
├── schema/ prompts/   功能的輸出格式與 prompt（booking_v0/v1/v2）
├── scripts/           確定性腳本；會呼叫 claude -p 的只有 6 支
├── runs/              凍結的實跑輸出，每個目錄一份 MANIFEST.json
├── labels/ artifacts/ 作者標註、作者的參考產物（給你對答案）
├── skills/            pm-* skills 的參考版本（Ch 21 起）
└── facts/ tools/      查證過的事實表與延伸閱讀；章節結構檢查
```

完整的目錄說明在 [lab/README.md](./lab/README.md)。會呼叫模型的 6 支腳本是 `run_feature.py`、`run_scheduler.py`、`judge.py`、`flag_overhead.py`、`skill_trigger.py`、`permission_check.py`，其他都是確定性的。

**凍結原則**：模型輸出每次都不同，所以章節裡出現的每一段模型輸出都來自 `runs/` 的某一次實跑，統計數字由腳本從凍結檔算出、列在 KEY_NUMBERS。每個 run 的 MANIFEST 記下那一次的條件：

```bash
cat runs/ch00_flags/MANIFEST.json
```

```
{
 "run": "runs/ch00_flags",
 "created": "2026-12-03",
 "model": "claude-haiku-5-5",
 "claude_cli": "2.1.333 (Claude Code)",
（略：prompt 與它的 sha、行事曆、請求編號、筆數）
 "note": "bare_* 的注入量取決於跑的人自己的環境（plugin、MCP、個人 CLAUDE.md），作者環境的數字不代表讀者的"
}
```

這門課的腳本都遵守一條規則：**輸出目錄裡已經有 raw 檔的就不重跑**。這讓你可以在不花錢的情況下重現章節的表格：把凍結的目錄複製到暫存區，對副本跑腳本，它會直接讀 raw 檔重算。本章用暫存目錄 `W=/tmp/aipm/ch00`：

```bash
W=/tmp/aipm/ch00; mkdir -p $W
cp -r runs/ch00_flags runs/ch00_skill_trigger runs/ch00_permissions $W/
```

不要對 `runs/` 底下的目錄直接重跑這三支腳本：它們雖然不會再呼叫模型，卻會用今天的日期改寫 `MANIFEST.json`。要自己重跑模型時，一律給一個新的 `--out`（例如 `--out $W/my_flags`），而且你一定會得到不同的輸出與略有不同的數字，這是正常的，教的是方法。

## 四、配方 F：每個旗標拿掉什麼

功能呼叫模擬的是產品後端打一次 API：一份 system prompt、一份 schema、一段情境加使用者的一句話，其他什麼都不要。我們用 `claude -p` 來打，因為讀者手上多半有 Claude Code 訂閱、不一定有 API key。問題是 Claude Code 是一個 agent harness，它會帶著自己的工具、設定、skill 與 MCP 一起上路。配方 F 把它們關掉，全部包在 `scripts/run_feature.py` 裡。`--dry-run` 只印指令、不呼叫模型：

```bash
uv run python scripts/run_feature.py --prompt prompts/booking_v0.md \
  --requests data/requests/poc_10.jsonl --ids P01 --out $W/my_smoke --dry-run
```

```
claude \
  -p \
  '現在時間：2026-12-02 14:05（星期三），Asia/Taipei。\n（這是預約系統的時鐘。判斷今天、明天、下週一律以這個時間為準；系統訊息裡的其他日期和這次預約無關。）\n已存在的預約：\n- 2026-12-02 Taipei 15:00–16:00（Bob）\n（略：其餘 15 筆預約）\n使用者：不好意思打擾～想借 12/9（三）13:00-14:30 的 Taipei，專案 3 期收尾會議，4 位，謝謝' \
  --model \
  claude-haiku-5-5 \
  --system-prompt \
  '$(cat prompts/booking_v0.md)' \
  --json-schema \
  '$(cat schema/booking.schema.json)' \
  --output-format \
  json \
  --tools \
   \
  --disable-slash-commands \
  --strict-mcp-config \
  --setting-sources \
   \
  --no-chrome \
  --no-session-persistence
```

`--tools` 和 `--setting-sources` 後面那兩行看起來是空的，實際傳的是空字串 `""`（dry-run 印空字串時沒加引號）。腳本執行時 stdin 接 `/dev/null`，等同指令尾端加 `< /dev/null`。每個旗標的作用（說明取自本機 `claude --help`，見 [事實表](./lab/facts/claude-ai-facts.md) 第 7 節）：

| 旗標 | 拿掉或固定了什麼 |
|---|---|
| `--system-prompt` | 用我們的 prompt 取代 Claude Code 預設的 system prompt |
| `--json-schema` + `--output-format json` | 輸出必須合 schema；一次回一個 JSON，含 `usage`、`total_cost_usd` |
| `--tools ""` | 不給任何內建工具（讀檔、跑指令都不行）；它不管 MCP 工具（L-16） |
| `--strict-mcp-config` | 只用 `--mcp-config` 給的 MCP 伺服器，我們沒給，所以沒有 |
| `--setting-sources ""` | 不載入 user、project、local 三種設定；傳空字串的行為文件沒寫（L-17，未查證），效果只能從下面的 token 數看 |
| `--disable-slash-commands` | 關掉所有 skill 與 slash command |
| `--no-chrome`、`--no-session-persistence` | 不接 Claude in Chrome；不把這次對話存進 session 清單 |

### 失敗示範：不加旗標時，輸入膨脹十倍

`scripts/flag_overhead.py` 用同一句 P01、同一份 prompt 與 schema 呼叫三次：在空目錄不加隔離旗標、在 repo 根目錄不加隔離旗標、在空目錄用配方 F。對副本重跑（不呼叫模型）：

```bash
uv run python scripts/flag_overhead.py --out $W/ch00_flags
```

```
variant          in_total   input  cache_w  cache_r   out turns  cost_usd
bare_empty_dir      23000       2    22998        0   659     2   0.00526
bare_in_repo        26524       2    14469    12053   644     2   0.00364
recipe_f             2104       2     2102        0   569     2   0.00099
```

（KEY_NUMBERS §E 是同一張表。）三件事：

1. **輸入從 2,104 膨脹到 23,000 與 26,524 token**，多出來的是 harness 帶進來的東西：內建工具說明、設定、作者個人裝的 plugin 與 skill 都是候選，在 repo 根目錄還多了專案的 `.claude/skills/`；被塞進去的原文我們看不到。這兩個 bare 數字取決於「誰在跑」，你的會不一樣，各只跑了一次；而且這是「隔離旗標全加 vs 全不加」的比較，每個旗標各拿掉多少沒有分開量。
2. **這一題的答案沒變。** 三次都提案 Taipei 2026-12-09 13:00–14:30（底層機制一節會印出來）；只測了 P01 一題、各一次，不能推成「旗標不影響答案」。不加旗標的壞處不在答案，在**量測**：Ch 9 的每次成功成本、Ch 32 的兩版比較，量到的會是 harness，不是功能。
3. **token 多不等於錢多。** `bare_in_repo` 的 token 比 `bare_empty_dir` 多，等值成本卻比較低，因為其中 12,053 token 是快取讀取（`cache_r`），單價低得多。所以這裡比 token，不比成本倍數。

`num_turns` 三次都是 2：`--json-schema` 在 `claude -p` 裡是透過一個結構化輸出工具完成的，模型先呼叫那個工具、再收尾，所以多一個往返，輸出 token 也比直接打 API 多一些。正式產品會直接呼叫 Messages API，用 `output_config.format` 要 JSON，一次往返。`total_cost_usd` 裡還混了別的東西，第六節之後的「底層機制」會打開看。

### 邊界：配方 F 壓得小，但壓不到零

同一句 P01、同一個配方，Ch 8 的 PoC 在 2026-12-02 跑過一次；順便拿另一組跨天的 run（v1 prompt 的 19 筆，12-02 的 `analysis_v1` 與 12-03 的 `datecheck_v1_1203`，同一支 `run_feature.py`、都沒有 NOW_NOTE）逐筆比輸入 token：

```bash
uv run python - <<'EOF'
import json
for run, f in (("runs/poc_v0", "raw/P01__r1.json"), ("runs/ch00_flags", "raw/recipe_f.json")):
    m = json.load(open(f"{run}/MANIFEST.json"))
    u = json.load(open(f"{run}/{f}"))["usage"]
    total = u["input_tokens"] + u["cache_creation_input_tokens"] + u["cache_read_input_tokens"]
    print(f"{run:16} {m['created']}  prompt_sha={m['prompt_sha']}  P01 輸入 token={total}")
a = {json.loads(l)["id"]: json.loads(l)["input_tokens"] for l in open("runs/analysis_v1/results.jsonl")}
b = [json.loads(l) for l in open("runs/datecheck_v1_1203/results.jsonl")]
print(f"跨天的 {len(b)} 筆裡，輸入 token 逐筆相同的有 {sum(a[r['id']] == r['input_tokens'] for r in b)} 筆")
EOF
```

```
runs/poc_v0      2026-12-02  prompt_sha=b242482c1bfb  P01 輸入 token=2579
runs/ch00_flags  2026-12-03  prompt_sha=b242482c1bfb  P01 輸入 token=2104
跨天的 19 筆裡，輸入 token 逐筆相同的有 19 筆
```

P01 這兩次的使用者訊息一字不差、都沒有 NOW_NOTE、旗標相同；`ch00_flags` 的 MANIFEST 只記了 prompt 的 sha，schema 與行事曆是作者拿現在的檔案核對過、和 `poc_v0` 記的 sha 相同。日期不是原因：跨天的 19 筆逐筆相同。剩下的差別是**工作目錄**：`run_feature.py` 在 `lab/`（git repo 裡）跑，`flag_overhead.py` 的配方 F 在空目錄跑。repo 裡多出的那幾百 token 是什麼，本課沒有查，**原因未查證**（一個候選是 `claude --help` 在 `--exclude-dynamic-system-prompt-sections` 那一列提到的 cwd、git status 這類「每台機器不同」的段落，但沒有證據證明 `--system-prompt` 下它們還在）。所以 §E 的 2,104 是空目錄的數字；你從 `lab/` 跑功能呼叫，該對照的是 `poc_v0` 的 2,579。PM 要記住的結論：配方 F 把注入從上萬壓到幾百，同一個環境裡很穩定，但跨目錄的單次數字不能直接比；比較兩個版本，要在同一批、同一個目錄裡跑。

## 五、關不掉的那一個：claude -p 注入執行當天的日期

案例裡的「現在」固定是 2026-12-02（星期三）14:05，情境第一行寫給模型看。可是 `claude -p` 即使用了 `--system-prompt` 和配方 F 的全部旗標，仍然會在系統訊息裡加一句「Today's date is <執行當天>.」。兩條路都沒用：`--exclude-dynamic-system-prompt-sections` 在 `--system-prompt` 下會被忽略（`claude --help` 原文寫「ignored with --system-prompt」）；作者也試過用 faketime 這類假時鐘工具，claude 執行檔有 hardened runtime，注入不進去（這次嘗試沒有凍結紀錄）。這就是調音類比裡那台關不掉的空調。

作者 2026-12-03 用後面 [Ch 16](./16-ai-prd.md) 才定版的 prompt v1（先當名字讀）跑了 19 筆含「明天」「後天」的請求，兩組的差別只有情境第一行後面有沒有一句 NOW_NOTE：「這是預約系統的時鐘。判斷今天、明天、下週一律以這個時間為準；系統訊息裡的其他日期和這次預約無關。」請求編號 A001 是錯誤分析集的編號（Ch 28 才用到，先當名字讀），它的原句是「明天下午 3 點到 4 點幫我訂 Taipei」：

```bash
uv run python - <<'EOF'
import json
for run in ("datecheck_v1_1203", "datecheck_v1_1203_note"):
    man = json.load(open(f"runs/{run}/MANIFEST.json"))
    o = next(json.loads(l) for l in open(f"runs/{run}/results.jsonl") if '"A001"' in l)["output"]
    print(f"--- {run}  now_note={man.get('now_note', False)}  執行日 {man['created']}")
    print(o["action"], o.get("question") or f"{o['room']} {o['date']} {o['start']}–{o['end']}")
    print(o["reply"].split("。")[0] + "。")
EOF
```

```
--- datecheck_v1_1203  now_note=False  執行日 2026-12-03
clarify 「明天」是 2026-12-03 還是 2026-12-04？
目前系統時間是 12-02，但環境日期顯示今天是 12-03，所以「明天」有兩種可能。
--- datecheck_v1_1203_note  now_note=True  執行日 2026-12-03
propose Taipei 2026-12-03 15:00–16:00
提案：明天 2026-12-03 15:00–16:00 訂 Taipei 會議室（先抓一小時）。
```

沒有 NOW_NOTE 時，模型看到兩個「今天」，把一句講得很清楚的話改成追問。KEY_NUMBERS §D 的整體數字：

| run | NOW_NOTE | 確定性檢查通過 | 回覆或追問提到另一個「今天」 |
|---|---|---|---|
| `runs/datecheck_v1_1203` | 無 | 18/19 | 3 筆（A001、A020、A024） |
| `runs/datecheck_v1_1203_note` | 有 | 18/19 | 0 筆 |

讀這張表要誠實：**通過數沒有變好**，兩組都是 18/19；加了 NOW_NOTE 的那組，和 12-02 當天的輸出相比仍有 3 筆結構化欄位不同（§D 最後一欄），這 3 筆是模型自己的變動還是日期的殘餘影響，本課沒有拆開。NOW_NOTE 解決的是「模型被另一個日期干擾」這件事：3 筆變 0 筆。完整的計數方法在 [Ch 7](./07-ai-capability-boundaries.md) 第五節。

三條規則從這裡來：

- `run_feature.py`、`run_scheduler.py` 預設 `--now-note on`，評審腳本 `judge.py` 一律加。**你自己重跑一定是在別天，不要關掉它。**
- 2026-12-02 當天跑的 run（`poc_v0`、`cost_*`、`nondet_v0` 等）沒有 NOW_NOTE，因為注入的日期剛好等於情境日期，不受影響。每個 run 有沒有加，看 KEY_NUMBERS §R 的 NOW_NOTE 欄；較新的 run 另在 MANIFEST 記 `now_note`、`cli_injected_date` 兩欄，12-02 的舊 run 與 `datecheck_v1_1203` 的 MANIFEST 沒有這兩欄，沒有就是沒加（上面的程式碼因此寫 `man.get('now_note', False)`）。
- 正式產品直接打 Messages API，沒有這個注入。這是 harness 的行為，不是模型的。PM 要寫進交付文件的那一句是：「情境裡要送伺服器的現在時間，不要讓模型自己猜今天。」

## 六、配方 P：skill 與權限

PM 工作（整理回饋、起草 PRD、冷讀）要的是另一種呼叫：讓 Claude 讀檔、寫草稿、跑核對腳本，可以用專案裡的 skill，但看不到你個人的設定。配方 P 在一個只放了必要檔案的工作目錄裡跑：

```
claude -p "<任務>" --model claude-opus-5-5 --setting-sources project --strict-mcp-config \
  --no-session-persistence --max-turns <N> --output-format json --tools "Read,Write,Edit,Bash,Skill" \
  --permission-mode acceptEdits --allowedTools "Bash(uv run python scripts/*)"
```

和配方 F 的差別：`--setting-sources project` 只載入工作目錄 `.claude/` 底下的專案設定與 skill；**不加** `--disable-slash-commands`，那會把 skill 一起關掉。`--max-turns` 在 2.1.333 的 `--help` 裡看不到，CLI 仍接受（事實表 L-11、L-12）。

### 失敗示範：`--tools` 沒列 Skill，skill 就不會被叫用

`data/demo_skill/` 是一個最小的示範 skill `demo-feedback-mini`（把回饋整理成主題，輸出最後一行印 `SKILL-USED: demo-feedback-mini`），加上三則合成回饋 `fb.csv`。`scripts/skill_trigger.py` 把它放進一個暫存專案的 `.claude/skills/`，用「整理 fb.csv 裡的使用者回饋」跑兩次，一次 `--tools "Read,Skill"`、一次 `--tools "Read"`。輸出用 `--output-format stream-json --verbose`：`json` 只給最後結果，看不到中間的工具呼叫。對副本重跑：

```bash
uv run python scripts/skill_trigger.py --skill data/demo_skill/demo-feedback-mini \
  --files data/demo_skill/fb.csv --prompts data/demo_skill/prompts.jsonl \
  --tools "Read,Skill" --tools "Read" --out $W/ch00_skill_trigger
```

```
id    tools                        expect triggered skill_called             tool_calls
T01   Read,Skill                   True   True      demo-feedback-mini       Skill,Read
T01   Read                         True   False     -                        Read
```

同一句話、同一個專案，只差 `--tools` 有沒有列 `Skill`。沒列的那次，Claude 直接讀檔、自己整理，輸出看起來也很像樣（凍結的 `raw/T01__Read.jsonl` 最後是一份分類表加改善建議），只是沒照 skill 的步驟走，最後一行沒有 `SKILL-USED`。**沒觸發不會報錯**，你得看工具呼叫才知道。

再看 stream-json 的第一個事件（init）列了哪些 skill：

```bash
uv run python - <<'EOF'
import json
for tag in ("Read+Skill", "Read"):
    for line in open(f"runs/ch00_skill_trigger/raw/T01__{tag}.jsonl"):
        d = json.loads(line)
        if d.get("type") == "system" and d.get("subtype") == "init":
            print(f"{tag:10}  tools={d['tools']}  skills 共 {len(d['skills'])} 個，第一個是 {d['skills'][0]}")
EOF
```

```
Read+Skill  tools=['Read', 'Skill']  skills 共 21 個，第一個是 demo-feedback-mini
Read        tools=['Read']  skills 共 21 個，第一個是 demo-feedback-mini
```

兩次 skill 都「看得到」，差別在有沒有叫用它的工具。21 個裡只有第一個是我們放的；其餘 20 個在 Ch 21 的凍結 run 裡也一模一樣出現，作者判斷是 Claude Code 內建的 skill，來源沒有逐一查證。所以 `--setting-sources project` 擋掉的是你個人的設定與 skill，不是一個「只有專案 skill」的乾淨環境。另外，init 事件裡有執行者的家目錄路徑，凍結前要換成 `~`。

### 權限：`-p` 沒有人能按「允許」

互動模式下，Claude 要寫檔會先問你。`-p` 是非互動模式，沒有人能回答，問了就等於拒絕。`scripts/permission_check.py` 用 Haiku 測了四種情況，每次在新的暫存目錄跑：

```bash
uv run python scripts/permission_check.py --out $W/ch00_permissions
```

```
A_write_default        created=False denied=['Write']  flags: --tools Read,Write
B_write_acceptEdits    created=True  denied=[]  flags: --tools Read,Write --permission-mode acceptEdits
C_python_acceptEdits   created=False denied=['Bash']  flags: --tools Read,Write,Bash --permission-mode acceptEdits
D_python_allowed       created=True  denied=[]  flags: --tools Read,Write,Bash --permission-mode acceptEdits --allowedTools Bash(python3 *)
```

- **A**：工具清單有 Write 不代表能寫。凍結的 `raw/A_write_default.json` 裡，Claude 回報「寫入 out.txt 被拒絕了」，照指示停下、沒有換方法。
- **B**：`acceptEdits` 讓檔案編輯自動放行。
- **C**：`acceptEdits` 不放行一般指令，`python3` 被拒（回應是「This command requires approval」）。
- **D**：用 `--allowedTools` 把一條指令樣式個別放行，才跑得動。

D 測的是 `Bash(python3 *)`；全課實際用的是更窄的 `Bash(uv run python scripts/*)`，把 lab 腳本加進放行清單。它的實跑證據在 Ch 21 的凍結 run `runs/ch21_with_skill`：`uv run python scripts/trace.py cite …` 照跑，`permission_denials` 是 0。同一個 run 裡，Claude 還用 Bash 跑了 `ls -R … | head; find …` 也沒被拒；作者在 `/tmp` 另做過一個沒有凍結的小實驗，`acceptEdits` 連工作目錄裡的 `rm -rf` 都放行。所以窄規則是「多放行這一類」，不是「只准這一類」；`acceptEdits` 也不是只能改檔的安全模式，工作目錄裡放什麼要自己把關。

三條規則：工作目錄裡**不放原始個資**（`data/feedback/raw`、`private` 不能出現在 Claude 的工作目錄，Ch 3 會講）；放行規則越窄越好，**不要用 `bypassPermissions`**；被拒不是壞事，它證明 `-p` 不會在沒人看的時候亂動東西。這兩個權限旗標是 2026-12-03 才加進配方 P 的；之前的 PM 工作 run（Ch 4、Ch 6、Ch 12–15 與練習 A）沒有它們，Claude 把全文寫在回覆裡、由人存檔，MANIFEST 裡的指令照實保留。

還有一個只開讀檔時的陷阱：`--tools "Read"` 不能列目錄。`runs/ch24_design_feedback_attempt1` 的 prompt 只說「12 張截圖」、沒列檔名，Claude 猜了一串檔名、跑了 35 個回合，只讀到一張，最後拒絕寫完整初稿並要求檔名（MANIFEST 的 `attempt_note`）。只開 Read 的任務，prompt 要列出所有輸入檔名。

## 七、claude.ai 那一側：方案與開關

這門課的實驗全部在 Claude Code 的 `claude -p` 跑，不需要 claude.ai 的任何設定。但你平常可能在 claude.ai 用 Projects 與 Skills，Ch 21 也會談 skill 在兩邊的差別。以下只用 [事實表](./lab/facts/claude-ai-facts.md) 的條目，介面路徑全部來自官方說明（查證日 2026-12-02），作者沒有在介面上實際點過。AI 應用 Ch 3 的方案表沒有 Ultra，以下面這張為準。

| 問題 | 依官方說明 | 編號 |
|---|---|---|
| 有哪些方案？ | Free、Pro、Max、Ultra、Team、Enterprise 六種；Ultra 是 Max 20x 改名來的個人方案 | O-01、O-02 |
| 哪些方案能用 Skills？ | 六種都能用，但要先開程式碼執行 | S-01 |
| 程式碼執行的開關在哪？ | 個人方案在 Settings > Capabilities 的「Code execution and file creation」，新版 Settings 版面叫「Create and edit files」 | O-05 |
| 怎麼上傳自訂 skill？ | **未實測**。Free 能不能上傳，說明中心和開發者文件說法不同（來源矛盾），介面也正在改名，本課不寫點擊路徑 | S-02、S-03 |

**更正一個舊說法**：[AI 應用 Ch 2](../ai_applications/02-claude-ecosystem-map.md) 的「搞混 4」原本說 Skills 只是 Claude Code／Agent SDK 的機制。這在現在是錯的，Skills 在 claude.ai 與 Claude API 也能用；盤點這門課時已經依官方文件修正，見修正紀錄 [fix-log.md](./lab/artifacts/fix-log.md) 的 S06（Ch 1 會整理全部修正）。

## 底層機制：harness 在你的 prompt 外面包了什麼

`claude -p` 不是一個「把字串送給模型」的薄包裝，它是一個完整的 agent 迴圈。每次呼叫，Claude Code 會組出一份 system prompt（你的 `--system-prompt` 取代掉預設的那一大段）、一組工具定義（內建工具、MCP 工具、Skill 工具與 skill 清單、`--json-schema` 需要的結構化輸出工具）、從設定來源讀到的東西，再加上它自己的動態段落（例如那句日期）。配方 F 的每個旗標，是把其中一塊拿掉：

```
   你送的                         Claude Code 自己加的                 配方 F 怎麼處理
 ┌─────────────────┐      ┌──────────────────────────────────┐
 │ --system-prompt │      │ 內建工具定義（Read、Bash…）        │ ← --tools ""
 │ 情境 + 一句話     │      │ skill 清單、slash command        │ ← --disable-slash-commands
 │ --json-schema   │      │ MCP 伺服器的工具                   │ ← --strict-mcp-config
 └─────────────────┘      │ user／project／local 設定         │ ← --setting-sources ""
                          │ 結構化輸出工具（為了 schema）        │   留著：num_turns=2
                          │ 「Today's date is …」             │   關不掉：NOW_NOTE
                          └──────────────────────────────────┘
```

回傳的 JSON 有兩個地方記 token，口徑不同：

```bash
uv run python - <<'EOF'
import json
for n in ("bare_empty_dir", "bare_in_repo", "recipe_f"):
    d = json.load(open(f"runs/ch00_flags/raw/{n}.json"))
    u, m = d["usage"], d["modelUsage"]["claude-haiku-5-5"]
    o = d["structured_output"]
    print(f"{n:14} usage 輸入={u['input_tokens'] + u['cache_creation_input_tokens'] + u['cache_read_input_tokens']:>5}"
          f"  modelUsage.inputTokens={m['inputTokens']}  costBasis={m['costBasis']}"
          f"  → {o['action']} {o['room']} {o['date']} {o['start']}–{o['end']}")
EOF
```

```
bare_empty_dir usage 輸入=23000  modelUsage.inputTokens=1699  costBasis=list  → propose Taipei 2026-12-09 13:00–14:30
bare_in_repo   usage 輸入=26524  modelUsage.inputTokens=1699  costBasis=list  → propose Taipei 2026-12-09 13:00–14:30
recipe_f       usage 輸入= 2104  modelUsage.inputTokens=1699  costBasis=list  → propose Taipei 2026-12-09 13:00–14:30
```

`usage` 是主呼叫的用量，主呼叫的輸入幾乎全是快取寫入（未快取的 `input_tokens` 只有 2）。`modelUsage` 是這次執行裡**所有**對該模型的呼叫加總，未快取輸入三次都是 1,699，主呼叫只占其中 2 個；其餘來自 Claude Code 自己發出的附帶 Haiku 呼叫，在 Haiku run 裡和主呼叫併成同一個條目。`total_cost_usd` 取的是全部，`costBasis: list` 表示依官方價目換算。所以 lab 的 `results.jsonl` 裡，token 欄來自 `usage`、成本欄來自 `total_cost_usd`，兩者口徑不同；全課把成本當 `claude -p` 路徑的**上界**讀。這些附帶呼叫占多少、快取寫入怎麼加價，[Ch 9](./09-cost-per-successful-task.md) 的「底層機制」會拆開算。

## 對比與取捨

| 做法 | 隔離程度 | 要什麼帳號 | 本課怎麼用 |
|---|---|---|---|
| `claude -p` 不加旗標 | 低：帶進個人設定、plugin、MCP、工具 | 訂閱或 API key | 只當失敗示範（`ch00_flags` 的 bare_*） |
| 配方 F | 高，但日期注入關不掉 | 訂閱或 API key | 所有功能呼叫與評審呼叫 |
| 配方 P | 中：保留專案 skill 與窄權限，擋掉個人設定 | 訂閱或 API key | 所有 PM 工作呼叫 |
| `claude --bare` | 高：跳過 hook、plugin 同步、CLAUDE.md 自動探索 | 只認 `ANTHROPIC_API_KEY` 或 `apiKeyHelper`，不讀 OAuth | 不用 |
| 直接打 Messages API | 最高：沒有 harness | API key | 正式產品的做法；本課沒有實測 |

**為什麼不用 `--bare`？** 它的隔離其實更徹底，但 `claude --help`（[facts/cli-help-2.1.333.txt](./lab/facts/cli-help-2.1.333.txt)）寫明它只認 API key、不讀 OAuth 登入。這門課假設讀者用訂閱帳號登入，`--bare` 會把這群人擋在門外。**為什麼不直接打 Messages API？** 那才是正式產品的路，單價也會比 `claude -p` 低一些。但它要 API key 與另外的帳單，而且讀者的 lab 要能在訂閱帳號上重現。代價是我們的成本都是上界、`num_turns` 多一次往返、還多了日期注入；這三件事全課都會照實標出來。**為什麼配方 P 用 `project`、不用空字串？** 我們要的是「看得到專案的 `.claude/skills/`、看不到你個人的東西」，`project` 是文件寫明的值；空字串的行為文件沒寫（L-17），本課沒在配方 P 試過。

## 踩雷集錦

1. **`--tools` 列了一串卻漏掉 `Skill`。** skill 照樣出現在清單裡，就是不會被叫用，而且不報錯。用 stream-json 看工具呼叫，或在 skill 輸出裡放一行標記。
2. **在配方 P 加了 `--disable-slash-commands`。** 想「更乾淨」，結果把 skill 全關了。這個旗標只屬於配方 F。
3. **自己重跑時關掉 NOW_NOTE。** 你一定是在 2026-12-02 以後執行，模型會看到兩個「今天」，把清楚的請求改成追問。`--now-note off` 只用來重現 12-02 的舊 run。
4. **拿不同工作目錄的單次 token 數比較。** 同一句 P01、同一個配方，在 `lab/` 與空目錄差了幾百 token（跨天反而逐筆相同）。比較版本要在同一批、同一個目錄裡跑。
5. **對 `runs/` 底下的凍結目錄直接重跑腳本。** 不會花錢，但會改寫 MANIFEST 的日期與欄位，git 出現差異。複製到 `$W` 再跑，或給新的 `--out`。
6. **以為 `acceptEdits` 只放行改檔。** 作者的小實驗裡它也放行了 `rm -rf`。工作目錄只放這次任務要的檔案，Bash 用窄規則個別放行。

## 進階：claude.ai 的 skill 會不會跑進 Claude Code

如果你在 claude.ai 上傳過自己的 skill，它會不會出現在 `claude -p` 裡、混進配方 P 的結果？官方來源說法不一致（事實表的「來源矛盾」）：說明中心說，用同一帳號登入的 Claude Code（v2.1.273 以上）會單向同步 claude.ai 啟用的 skill（S-23）；Claude Code 文件說同步下來的 skill 放在 `~/.claude/skills/synced/`，而用 `--setting-sources` 啟動、清單不含 user 的工作階段不同步（S-24）；開發者文件則說自訂 skill 不跨平台同步（S-25）。照 S-24，配方 F 與配方 P 都不含 user，不會同步；但「已經同步到磁碟上的 skill 在不含 user 時會不會載入」，事實表列為未查證。本章能給的證據是：作者環境的 init 事件裡，除了專案 skill 就是那 20 個在不同 run 裡都相同的 skill。你的環境要自己看一次 init 事件。

## 動手練習

1. 跑第一節的五行版本檢查，把結果填進一張和版本釘定表同格式的表，標出哪幾項和作者不同；再寫一句話：哪一項不同會讓你貼出的成本數字和章節對不上？
2. 用配方 F 對 P01 做一次真的呼叫（會呼叫模型，一次 Haiku，等值金額在 $0.001 上下）：`uv run python scripts/run_feature.py --prompt prompts/booking_v0.md --requests data/requests/poc_10.jsonl --ids P01 --out $W/my_smoke`，打開 `$W/my_smoke/results.jsonl` 看 `input_tokens` 與 `num_turns`，和 `poc_v0` 的 P01（2,579、2）比，不是和空目錄的 2,104 比。你的情境多了一行 NOW_NOTE，token 應該略多一點。
3. 在你自己的環境跑 `flag_overhead.py --out $W/my_flags`（三次 Haiku 呼叫）。你的 `bare_empty_dir` 比作者的多還是少？從你裝的 plugin、MCP 與個人設定推測原因。
4. 在 `$W` 底下複製一份 `data/demo_skill/prompts.jsonl`，加一句不該觸發 skill 的話（例如 `{"id": "T02", "text": "fb.csv 有幾行？", "expect_skill": false}`），用 `skill_trigger.py --prompts` 指向它、`--tools "Read,Skill"`、`--out $W/my_trigger`（`--skill`、`--files` 照第六節）跑一次，看 `$W/my_trigger/results.jsonl` 的 `correct` 欄（終端機印的表沒有這一欄）。會呼叫兩次 Opus；凍結的 T01 一次的等值金額是 $0.069（`runs/ch00_skill_trigger/results.jsonl` 的 `cost_usd`）。
5. 有一個 PM 任務：讀三份去識別後的檔案，寫一份草稿，不跑任何腳本。寫出你會用的配方 P 旗標，說明為什麼不需要 `--allowedTools`，以及 prompt 裡必須寫什麼。

<details>
<summary>第 5 題提示</summary>

`--tools "Read,Write,Edit,Skill"`（不給 Bash）加 `--permission-mode acceptEdits`；沒有 Bash 就沒有指令要放行。只開 Read 類工具時不能列目錄，prompt 要列出三個檔名，也要寫明草稿存成哪個檔名。

</details>

## 本章重點整理

- 版本釘定的目的是「大家對同一個 A」，不是追最新版；`key_numbers.py --check` 與 `gen_events.py --verify` 兩個都過，你的 lab 就和作者的對上了。
- 配方 F 把 P01 這一次呼叫的輸入從 23,000（作者環境、不加旗標）壓到 2,104 token，提案相同；它保護的是量測。
- `claude -p` 會注入執行當天的日期，沒有旗標關得掉；用 NOW_NOTE 講明以情境時間為準，自己重跑時不要關。
- 配方 P 的 `--tools` 一定要列 `Skill`；要看 skill 有沒有被叫用，用 stream-json。
- `-p` 沒有人能按允許：寫檔要 `acceptEdits`，跑腳本要窄的 `--allowedTools`，不要用 `bypassPermissions`，工作目錄不放原始個資。
- `usage` 只算主呼叫，`total_cost_usd` 算全部；全課的成本是 `claude -p` 路徑的上界。

## 自我檢核

- [ ] 說出配方 F 裡三個旗標各拿掉了什麼，以及哪一樣東西是任何旗標都拿不掉的。
- [ ] `bare_in_repo` 的 token 比 `bare_empty_dir` 多，等值成本卻比較低。用一句話解釋。
- [ ] 同事的 skill 在 `claude -p` 底下「沒反應」，你會先檢查哪兩個旗標？
- [ ] 權限四種情況裡，哪一種會讓 Claude 寫好全文卻存不了檔？凍結檔的哪個欄位看得到？
- [ ] 為什麼 2026-12-02 的 run 沒有 NOW_NOTE 也沒關係，你今天重跑卻一定要加？
- [ ] 你的環境和作者的哪裡不同？這些不同會影響哪幾章的數字？

## 延伸閱讀

- **[Run Claude Code programmatically](https://code.claude.com/docs/en/headless)** — Anthropic，Claude Code Docs（持續更新）
  - **讀哪裡**：「Basic usage」，以及「Examples」底下的「Get structured output」「Customize the system prompt」「Auto-approve tools」。
  - **學到什麼**：`claude -p` 的非互動用法、JSON 輸出與工具自動放行；配方 F 與配方 P 都建立在這頁上，對照第四、六節。
  - **前提知識**：會用終端機。
- **[CLI reference](https://code.claude.com/docs/en/cli-reference)** — Anthropic，Claude Code Docs（持續更新）
  - **讀哪裡**：`--json-schema`、`--system-prompt`、`--output-format`、`--tools`、`--disable-slash-commands`、`--strict-mcp-config`、`--setting-sources`、`--no-chrome`、`--no-session-persistence`、`--max-turns` 各自那一列。
  - **學到什麼**：第四節旗標表的官方說法；特別是 `--disable-slash-commands` 會關掉 skill，所以只能用在配方 F。
  - **前提知識**：讀過上一條。
- **[Settings files and precedence](https://code.claude.com/docs/en/settings)** — Anthropic，Claude Code Docs（持續更新）
  - **讀哪裡**：「Settings files and who they affect」、「Settings precedence」（含 Lists merge instead of overriding）。
  - **學到什麼**：user、project、local 三種設定來源的差別，也就是 `--setting-sources project` 擋掉了什麼、留下了什麼。
  - **前提知識**：無。
- **[Use skills in Claude](https://support.claude.com/en/articles/12512180-use-skills-in-claude)** — Anthropic，Claude Help Center（頁面標示 2026-11-10 修改）
  - **讀哪裡**：「Prerequisites」、「How to enable skills」、「Add and use custom skills」。
  - **學到什麼**：claude.ai 的 Skills 開關與自訂 skill 上傳，對照第七節與 Claude Code 專案內的 skill；讀的時候留意介面正在從 Customize 改名為 Plugins。
  - **前提知識**：無。
- **[Working on projects（uv）](https://docs.astral.sh/uv/guides/projects/)** — Astral，uv 官方文件（持續更新）
  - **讀哪裡**：「Project structure」（pyproject.toml、.python-version、.venv、uv.lock）、「Running commands」。
  - **學到什麼**：lab 為什麼用 `uv sync` 建環境、用 `uv run python …` 跑所有腳本，以及 uv.lock 怎麼把版本釘住。
  - **前提知識**：Python 基礎。

環境對準了，兩個配方也定了。下一章退後一步看全貌：這門課要交出哪十段產物、編號怎麼一路串起來，以及 repo 既有的教材分別補上了哪一塊。

→ [Ch 1 — 全貌：AI PM 的分工、產物鏈與 50 單元對照表](./01-course-map.md)

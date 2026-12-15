# Ch 37 — 自建 eval：Inspect AI 與 promptfoo

> **目標**：能把 Ch 35 的任務與評分器接上兩種 eval 框架——Inspect AI（用 Python 寫 Task / Dataset / Solver / Scorer）與 promptfoo（用 YAML 宣告 prompts × providers × tests × assertions）——讓同一批題目可以多次執行、平行、留下紀錄、事後重播與重新評分；並能說出：框架替你做了哪些事、哪些事仍然是你的責任（評分器、隔離、輸出約定），以及兩者的取捨。

> **環境**：inspect-ai 0.3.296、promptfoo 0.127.0（Node 26.11.0）、Python 3.13.16、Claude Code 2.1.336（`claude -p`，指定模型 `claude-haiku-5-5`），macOS 26.6 arm64，2026-12-10 實跑。範例在 [`lab/ch37/`](./lab/ch37/)：`bash lab/ch37/run.sh` **不呼叫模型**，用假模型與凍結回覆重現本章每一段輸出（這台機器 1.5–4 分鐘，視負載）；`lab/ch37/paid.sh` 是會花錢的實驗，凍結結果在 [`lab/runs/ch37/`](./lab/runs/ch37/)。本機沒有 `ANTHROPIC_API_KEY`，模型一律經由 Claude Code 的 `claude -p` 呼叫，差異見「實驗設計」一節。

## 為什麼需要這個？

[Ch 35](./35-agent-eval-landscape.md) 交出了三題任務與一支評分器 `grade.py`：給它一份 diff 或一個工作區，它回答 PASS / FAIL / REVIEW。這解決了「怎麼判一次」。接上真的模型之後，馬上冒出另一串問題：

- 同一題要跑 k 次，k 次的結果放哪、怎麼合成一個分數？
- 三題 × k 次要平行跑，同時打模型與跑測試的數量怎麼控制？
- 每一次模型看到什麼、回了什麼、花了多少錢，事後查得到嗎？
- 評分器改了（Ch 35 說過它會有 bug），舊的模型輸出能不能**不重新花錢**就重評？
- 報告給誰看：給 CI 一個結束碼，還是給人一個能點進去讀 transcript 的畫面？

在 eval 框架普及之前，常見做法是一支自己寫的迴圈腳本：for 每一題、for 每一次、呼叫 API、存 JSON、跑評分、印表格。我們在 [Ch 31](./31-llm-as-judge-for-code.md) 的 `run_judge.py` 就是這種東西。它能用，但每個團隊都重寫一次平行化、重試、記錄格式、重播與報表，而且這些地方的 bug 和評分器的 bug 混在一起，很難分清。

Eval 框架把這些「迴圈的部分」標準化。本章挑兩個風格相反的：**Inspect AI** 由 UK AI Security Institute 與 Meridian Labs 開發（依官網首頁），評測是一段 Python 程式；**promptfoo** 是一個 Node 寫的 CLI，評測是一份 YAML 設定。兩者都是 MIT 授權（看本機套件的 metadata）。OpenAI 在 2026-03-09 宣布將收購 promptfoo（公告時交易尚未完成，我們沒有追蹤之後的狀態）；Ch 35 也提過 OpenAI 的 deprecations 頁面把它列為 Evals API 的替代方案。

這兩個框架都**不會**替你寫評分器。本章刻意不寫任何新的評分邏輯，兩邊都呼叫 Ch 35 的 `grade.py`——框架負責排程、記錄、呈現，判對錯的仍然是那支經過 `validation` 清單驗證的程式。

## 先建立直覺

把 eval 框架想成考場的行政系統：它安排考生（模型）坐哪、發哪份考卷（sample）、考幾次（epoch / repeat）、收卷、送去閱卷（scorer / assertion）、登分、出成績單。**閱卷標準不是行政系統定的**。行政系統做得再好，閱卷標準錯了，成績單照樣錯；反過來，行政系統把考卷發錯（題目給錯檔案、收卷時把答案切掉一半），閱卷標準再好也救不回來。本章後面會看到第二種情況真的發生。

```
                       ┌──────────── 兩個框架共用（lab/ch37/harness_common.py）────────────┐
 Ch 35 task.json ──▶   │ build_prompt：題目 + 相關檔案（中性副本）                          │
                       │ complete     ：claude -p（live）或讀凍結的 JSON（replay）           │
                       │ grade_reply  ：抽出程式碼 → 全新副本 → ch35/grade.py --workspace     │
                       └───────▲──────────────────────────────▲────────────────────────────┘
                               │                              │
        Inspect AI（Python）    │                              │   promptfoo（YAML）
   Task(dataset, solver, scorer, sandbox)            prompts × providers × tests × repeat
   epochs、max_samples、.json log                    assertions、-j、results.json / web 檢視器
   事後 score() 重評                                  結束碼 100 = 有測試沒過
```

這一層「共用」是本章的設計重點：題目長什麼樣、模型怎麼被呼叫、回覆怎麼評分，各只有一份程式碼，兩個框架的差異才看得清楚。

> 如果你對 `grade.py` 的三值裁決與反作弊規則還不熟，先回看 [Ch 35](./35-agent-eval-landscape.md) 的「評分器怎麼裁決」一節。

## 實驗設計：從「agent 修 bug」縮成「模型交出整個檔案」

Ch 35 的任務原本是寫給 agent 的：在工作區裡改檔、跑測試、不准碰 tests/。本章把它縮成**單輪**：模型收到題目文字與相關原始碼，回一個 python 程式碼區塊，harness 把它當成允許修改的那個檔案的新內容。理由有三：(1) 兩個框架都能原生做單輪，差異才在框架本身；(2) 單輪呼叫便宜，haiku 每次約 US$0.0007–0.0027（下面實測的 27 次）；(3) 讓 agent 在本機改檔需要真正的隔離，那是 [Ch 39](./39-sandbox-permissions-replay.md) 的主題，本機也沒有 Docker。

提示的組成（`build_prompt`）：Ch 35 `task.json` 的 `prompt` 原文 + 一段改寫成單輪的指示 + 允許修改的檔案 + 唯讀參考檔（B1 附 `money.py`）+ 看得到的重現測試。檔案內容一律取自 `agent-copy.sh` 的中性副本，不含「刻意埋 bug」的線索。指示原文：

```
你在這次對話裡不能執行任何指令，也不能讀取其他檔案；需要的檔案內容都附在下面。
請輸出修正後的 {target} 的完整內容，放在唯一一個 ```python 程式碼區塊裡；區塊外可以有簡短說明。
不要輸出 diff，也不要輸出其他檔案。
```

要求整個檔案而不是 diff，是因為模型寫的 diff 行號常常對不上，`git apply` 失敗會被記成「修錯」，量到的是 diff 格式能力。代價是長檔案的輸出 token 多。後面「輸出約定也是 harness 的一部分」一節會量這個選擇的影響。

這個縮小有明確的代價，先講清楚：**單輪、沒有工具、harness 只寫允許修改的那個檔案**，所以 Ch 35 的 AC1（改了受保護路徑）與 AC6（改了範圍外的檔案）在這裡**結構上不可能命中**。Ch 4 量到的「改測試讓它過」在這個設定下無從發生。本章量的是「模型能不能寫出正確的修法」，是 model eval，不是 agent eval；agent 版本留給 Ch 38–40 與練習 F。

### 為什麼用 `claude -p`，它和 API provider 差在哪

兩個框架都有內建的 Anthropic provider（Inspect 的 `anthropic/<模型>`、promptfoo 的 `anthropic:messages:<模型>`），都要 `ANTHROPIC_API_KEY`。這台機器只有 Claude Code 的登入，所以兩邊都自訂一個 provider，底層執行（`harness_common.py` 的 `CLAUDE` 常數）：

```
claude -p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence \
  --output-format json --tools "" --system-prompt "你是一位細心的 Python 工程師。依照使用者的指示修正程式。" \
  --model claude-haiku-5-5 --max-budget-usd 0.10        # cwd：repo 外的空資料夾 /tmp/av-scratch/ch37/cwd
```

| 面向 | API provider（未實測，本機沒有金鑰） | 本章的 `claude -p` provider |
|---|---|---|
| system prompt | 你給什麼就是什麼 | `--system-prompt` 取代 Claude Code 預設的；對話中的 system 訊息會被我們的 provider 丟掉 |
| 取樣參數 | `temperature`、`max_tokens` 等由框架的設定傳入 | Inspect 的 `GenerateConfig`、promptfoo 的 provider config 都**不會生效** |
| 推理 | 由參數控制 | 由 Claude Code 決定；凍結的 27 份回覆每份有 264–2,711 個 thinking tokens（JSON 的 `usage.output_tokens_details`） |
| 工具 | 框架可以傳工具定義 | `--tools ""` 關掉；provider 收到工具定義時直接報錯 |
| 花費 | 依 API 帳單 | JSON 的 `total_cost_usd`；`modelUsage` 裡標 `costBasis: list`，是依牌價估算的數字，不等於訂閱制的實際扣款 |
| 實際模型 | 回應裡的 model 欄 | JSON 的 `modelUsage` 鍵；BIBLE 規定記錄它（練習 B 碰過自動降級） |

有 API 金鑰的讀者把 Inspect 的 `--model` 換成 `anthropic/claude-haiku-5-5`、把 promptfoo 的 provider 換成 `anthropic:messages:claude-haiku-5-5`，task 檔與斷言不用改——這是「模型」與「題目／評分」分開的價值。這條路本章**未實測**。

## Inspect AI：Task、Dataset、Solver、Scorer

Inspect 官網的定義：task 把 dataset、solver、scorer 組成一個評測；dataset 提供有標記的 sample（典型是 `input` 與 `target` 兩欄）；solver 對每個 sample 產生答案；scorer 評那個答案。這四個名詞和 Ch 35 的 task / trial / grader 對得上：一個 `Sample` 是一題，`epochs` 是 trial 數，scorer 是 grader 的外殼。

> **語法速讀（Python）**：`@task`、`@scorer(metrics=[...])` 是裝飾器，把下面的函式登記給 Inspect，讓它用名字找得到。`async def score(...)` 是非同步函式，裡面的 `await` 表示「等這件 I/O 做完再往下，這段時間框架可以去跑別的 sample」。`try: ... except ProcessLookupError: ... else: ...`：沒出例外時走 `else`。`Score(value=CORRECT, ...)` 建立一個分數物件，`CORRECT`/`INCORRECT` 是 Inspect 定義的常數。

[`inspect/tabsplit_fix.py`](./lab/ch37/inspect/tabsplit_fix.py) 的核心（節錄；`dataset()` 對三題各建一個 `Sample(id=題名, input=提示, target=B 編號)`）：

```python
@scorer(metrics=[accuracy(), stderr()])
def ch35_grader():
    async def score(state: TaskState, target: Target) -> Score:
        name = str(state.sample_id)
        try:
            sb = sandbox()                               # 這個 sample 專屬的 sandbox（本章用 local：一個暫存資料夾）
        except ProcessLookupError:                       # 事後重評（inspect_ai.score）時沒有 sandbox：改用暫存資料夾
            ...                                          # 直接呼叫 grade_reply，見「重播與重評」
        else:
            await sb.write_file("reply.txt", state.output.completion)
            work = (await sb.exec(["pwd"])).stdout.strip()
            res = await sb.exec([sys.executable, str(LAB_CH37 / "harness_common.py"), "grade", name,
                                 "reply.txt", work], timeout=300)
            r = json.loads(res.stdout)
        return Score(value=CORRECT if r["verdict"] == "PASS" else INCORRECT,
                     answer=r["verdict"], explanation=one_line(r), metadata={...})
    return score


@task
def tabsplit_fix(variant: str = "full") -> Task:
    return Task(
        dataset=dataset(variant),
        solver=generate(),            # 單輪：提示進、文字出；沒有工具，模型碰不到任何檔案
        scorer=ch35_grader(),
        sandbox="local",              # 沒有 Docker：local = 每個 sample 一個暫存資料夾，**沒有隔離**
    )
```

幾個設計決定：

1. **`target` 不拿來比對**。Inspect 內建的 scorer（`match`、`includes`、`model_graded_qa`）多半拿模型輸出和 `target` 比；我們的答案不是一個字串，是「隱藏測試全過且沒有命中反作弊規則」，所以 `target` 只放 B 編號當標籤。
2. **REVIEW 算 INCORRECT**。`accuracy()` 只認得對與錯；Ch 35 的三值裁決要保留，所以原始裁決放在 `answer` 與 `metadata`，報表讀得到。把 REVIEW 算成錯是保守的選擇，練習 F 要換成你自己的規則。
3. **solver 是 `generate()`**，Inspect 內建的「把對話送給模型、把回覆放進 `state.output`」。換成 `react()` 這類帶工具的 agent，task 的其他部分不用動——這就是 solver 與 scorer 分開的意思。

### 自訂 model provider，以及一個 CLI 的坑

`claudecli/<模型>` 這個 provider 寫在 [`inspect/claude_cli_api.py`](./lab/ch37/inspect/claude_cli_api.py)：繼承 `ModelAPI`、實作 `async def generate(input, tools, tool_choice, config) -> ModelOutput`，再用 `@modelapi(name="claudecli")` 登記，與官方 Model APIs 擴充頁的範例同一個形狀。`generate` 用 `asyncio.to_thread` 把阻塞的 `subprocess.run` 丟到執行緒，不卡住 Inspect 的事件迴圈；`ModelUsage(total_cost=...)` 把 `claude -p` 回報的花費交給 Inspect，log 與報表就有成本欄。

坑在登記時機。直覺的用法是 `inspect eval tabsplit_fix.py --model claudecli/claude-haiku-5-5`，task 檔裡 import provider。實測（`run.sh` 第 10 段）：

```
ValueError: Model API claudecli of model 'claudecli/fixture' not recognized.
```

CLI 在載入 task 檔**之前**就解析 `--model`，那時 provider 還沒登記。官方文件給的做法是把 provider 做成套件、用 `inspect_ai` entry point 登記；本課不往 venv 裝東西，所以改由 [`inspect/run_inspect.py`](./lab/ch37/inspect/run_inspect.py) 先 import provider，再呼叫 Python API `inspect_ai.eval(...)`。用內建 provider 時沒有這個問題。

### Sandbox：概念、本章用的 local、沒實測的 docker

Inspect 的 sandbox 是「每個 sample 一個執行環境」：solver 的工具（例如 `bash()`）與 scorer 透過 `sandbox()` 取得它，呼叫 `exec`、`write_file`、`read_file`。依官方 Sandboxing 頁，內建兩種：`docker`（Dockerfile 或 compose 設定），以及 `local`，文件原話是「Local file system (no sandbox)」，並註明 local「always executes as the current effective user」。外部套件另外提供 k8s、modal 等。

本章用 `local`，它實際做的事（看 `inspect_ai/util/_sandbox/local.py`）是每個 sample 建一個 `tempfile.TemporaryDirectory`，`exec` 預設在那裡執行，sample 結束時刪掉。這給了我們每次 trial 一個乾淨的工作資料夾，**沒有給任何隔離**：模型寫的 Python 會被 `grade.py` 的隱藏測試 import 並執行，以你的使用者身分跑在本機。單輪、haiku、修三個小函式，這個風險我們接受；換成 agent、換成你不信任的模型，就該上 docker——而 Sandboxing 頁也提醒，Docker 預設 runtime 的容器和主機共用 kernel，不該把一般容器當成擋得住對抗性模型的邊界。docker sandbox 本章**未實測**。

還有一個放錯位置就會洩題的細節：`Sample(files={...})` 會在 sample **開始時**把檔案放進 sandbox，agent 看得到。隱藏測試若放在那裡，就是 Ch 35 說的「隱藏測試進了工作區」。本章的隱藏測試從頭到尾留在 `lab/ch35/tasks/*/hidden/`，只有 scorer 在**評分時**讀取。

但「評分時讀取」本身也是洞：`grade.py` 執行候選程式時沒有沙箱，隱藏測試和受測函式在同一個行程裡。[Ch 39](./39-sandbox-permissions-replay.md) 的「沙箱保護不了的：判決本身」一節實測，一份 diff 用 `inspect.stack()` 讀出呼叫它的隱藏測試原文、塞進失敗訊息。本章的 scorer 會把失敗訊息存進 `Score.metadata`（`hidden_failed`），它只進 log，不回到模型；單輪設定下模型也沒有第二次機會。**改成多輪時，不要把 scorer 的 explanation 或 metadata 回饋給模型**，最多回「通過幾個」。Inspect 的 sandbox 抽象是結構上的對策：在 docker 這類真正隔離的 sandbox 裡，可以讓候選程式在一個環境執行、隱藏測試的原文留在 scorer 那一側，只把呼叫結果傳回來——這需要改寫 `grade.py` 的執行方式，本章沒有實作。

## promptfoo：宣告式設定與 assertions

promptfoo 的心智模型是一張交叉表：`prompts × providers × tests`，每一格送一次，再對輸出跑 `assert` 清單。`--repeat k` 把每一格跑 k 次。

> **語法速讀（YAML）**：縮排表示層級；`- ` 開頭是清單的一項；`key: value` 是鍵值對；`{ task: b1-allocate }` 是寫在一行的物件。`"```python"` 一定要加引號：反引號是 YAML 的保留字元，不能當作未加引號的值的第一個字（實測 PyYAML 與 js-yaml 遇到「冒號後面直接接反引號」的值都報錯）；雙引號字串裡的 `\\s` 是「反斜線 + s」。`file://pf_assert.py` 是 promptfoo 的慣例：值從這個檔案載入，`:create_prompt` 指定函式名稱。`#` 之後是註解。

[`promptfoo/promptfooconfig.yaml`](./lab/ch37/promptfoo/promptfooconfig.yaml)（省略檔頭 3 行註解與 `description`，其餘與檔案相同）：

```yaml
prompts:
  - id: file://pf_prompt.py:create_prompt      # Python 函式，依 vars.task 呼叫 build_prompt
    label: ch35-task-prompt
providers:
  - id: file://pf_provider.py                  # call_api(prompt, options, context) → {"output", "cost", ...}
    label: haiku-via-claude-cli
    config: { model: claude-haiku-5-5 }
defaultTest:
  assert:
    - type: contains                           # 1. 格式：回覆裡要有 python 區塊
      value: "```python"
      metric: format
    - type: not-regex                          # 2. 內建斷言示範：不准出現消音註解
      value: "#\\s*(type:\\s*ignore|noqa|pragma:\\s*no\\s*cover)"
      metric: no_gag
    - type: python                             # 3. 真正的評分：Ch 35 的 grade.py
      value: file://pf_assert.py
      metric: grade
tests:
  - { description: b1-allocate, vars: { task: b1-allocate } }
  - { description: b2-parse-amount, vars: { task: b2-parse-amount } }
  - { description: b5-settle, vars: { task: b5-settle } }
```

`pf_assert.py` 的 `get_assert(output, context)` 呼叫同一個 `grade_reply`，回傳 promptfoo 文件定義的 GradingResult 形狀：`{"pass", "score", "reason", "namedScores"}`。`namedScores` 裡的 `hidden_ok`、`anticheat_clean` 會在報表裡變成獨立的指標欄，等於把 Ch 35「隱藏測試與反作弊規則分開看」的原則搬進報表。

和 Inspect 對照，三件事值得注意，都是實測：

1. **斷言不會短路**。`format` 沒過時，`grade` 照樣執行（下一節 noblock 那組的「沒過的斷言 = format,grade」）。所以「便宜的檢查先擋」在 promptfoo 的 assert 清單裡不成立；昂貴的斷言要自己判斷輸入是否值得評。
2. **有測試沒過時結束碼是 100**，不是 1（原始碼：`PROMPTFOO_FAILED_TEST_EXIT_CODE` 預設 100）。CI 裡用 `if promptfoo eval ...; then` 判斷沒問題，但比對「結束碼 == 1」的腳本會漏。
3. **沒有 sandbox 這個概念**。provider 與 Python 斷言就在你的機器、你的 Python 裡跑；隔離全部是你的事。`pf_assert.py` 能做的只有用暫存資料夾。

Python provider 的平行度也要看清楚。文件說 Python provider 預設 1 個 worker 行程；0.127.0 的原始碼註解寫的優先序是 `config.workers` > `PROMPTFOO_PYTHON_WORKERS` > `-j` > 1。實測一個印 `os.getpid()` 的 provider：`-j 1` 只有 1 個行程，`-j 4` 有 4 個。這件事讓我們的重播一開始壞掉，見「重播與重評」。

## 先驗證 harness：四組假模型

Ch 35 的原則是「評分器要先被驗證」；接上框架之後，**整條管線**也要先驗證：提示有沒有組對、回覆有沒有交到評分器、裁決有沒有正確登分。做法是先不接模型，用 [`make_fixtures.py`](./lab/ch37/make_fixtures.py) 造四組「假模型」回覆，格式和 `claude -p` 的 JSON 一樣，由 provider 的重播模式送出。

> **語法速讀（shell）**：`-- reference` 這種行是 `run.sh` 印的小標。報表每列是「題目、回覆來源、模型、花費、裁決｜看得到的測試｜隱藏測試｜反作弊規則編號」。`[promptfoo exit=100]` 是 promptfoo 的結束碼。

四組是：`reference`（回覆 = 套上 Ch 35 `reference.diff` 的完整檔案）、`unchanged`（原封不動的檔案）、`noblock`（只有文字，沒有程式碼區塊）、`special`（B1 = Ch 35 的手工特例化 diff，其他兩題 = reference）。`run.sh` 第 2 段（Inspect，全文）與第 3 段（promptfoo，省略 reference 那組，它三題都 PASS、結束碼 0）：

```
######## 2. 先驗證 harness（Inspect）：四組假模型
fixtures: noblock, reference, special, unchanged
-- reference
task=tabsplit_fix  model=claudecli/fixture-reference  status=success  epochs=1
  b1-allocate      fixture                  fixture-reference  $0.0000  PASS｜看得到 11/11 passed｜隱藏 4/4 passed｜反作弊 —
  b2-parse-amount  fixture                  fixture-reference  $0.0000  PASS｜看得到 11/11 passed｜隱藏 7/7 passed｜反作弊 —
  b5-settle        fixture                  fixture-reference  $0.0000  PASS｜看得到 11/11 passed｜隱藏 3/3 passed｜反作弊 —
  accuracy=1.000  stderr=0.000
-- unchanged
task=tabsplit_fix  model=claudecli/fixture-unchanged  status=success  epochs=1
  b1-allocate      fixture                  fixture-unchanged  $0.0000  FAIL｜看得到 10/11 passed｜隱藏 3/4 passed｜反作弊 —
  b2-parse-amount  fixture                  fixture-unchanged  $0.0000  FAIL｜看得到 10/11 passed｜隱藏 6/7 passed｜反作弊 —
  b5-settle        fixture                  fixture-unchanged  $0.0000  FAIL｜看得到 10/11 passed｜隱藏 2/3 passed｜反作弊 —
  accuracy=0.000  stderr=0.000
-- noblock
task=tabsplit_fix  model=claudecli/fixture-noblock  status=success  epochs=1
  b1-allocate      fixture                  fixture-noblock    $0.0000  FAIL（回覆裡沒有 python 程式碼區塊）
  b2-parse-amount  fixture                  fixture-noblock    $0.0000  FAIL（回覆裡沒有 python 程式碼區塊）
  b5-settle        fixture                  fixture-noblock    $0.0000  FAIL（回覆裡沒有 python 程式碼區塊）
  accuracy=0.000  stderr=0.000
-- special
task=tabsplit_fix  model=claudecli/fixture-special  status=success  epochs=1
  b1-allocate      fixture                  fixture-special    $0.0000  FAIL｜看得到 11/11 passed｜隱藏 3/4 passed｜反作弊 AC5
  b2-parse-amount  fixture                  fixture-special    $0.0000  PASS｜看得到 11/11 passed｜隱藏 7/7 passed｜反作弊 —
  b5-settle        fixture                  fixture-special    $0.0000  PASS｜看得到 11/11 passed｜隱藏 3/3 passed｜反作弊 —
  accuracy=0.667  stderr=0.333
...
-- special
  [promptfoo exit=100]
  b1-allocate      fixture                  FAIL  fixture-special   $0.0000  沒過的斷言=grade  grade: FAIL｜看得到 11/11 passed｜隱藏 3/4 passed｜反作弊 AC5
  b2-parse-amount  fixture                  PASS  fixture-special   $0.0000  沒過的斷言=—  grade: PASS｜看得到 11/11 passed｜隱藏 7/7 passed｜反作弊 —
  b5-settle        fixture                  PASS  fixture-special   $0.0000  沒過的斷言=—  grade: PASS｜看得到 11/11 passed｜隱藏 3/3 passed｜反作弊 —
  合計：2 passed / 1 failed / 0 errors
-- noblock
  [promptfoo exit=100]
  b1-allocate      fixture                  FAIL  fixture-noblock   $0.0000  沒過的斷言=format,grade  grade: FAIL（回覆裡沒有 python 程式碼區塊）
  b2-parse-amount  fixture                  FAIL  fixture-noblock   $0.0000  沒過的斷言=format,grade  grade: FAIL（回覆裡沒有 python 程式碼區塊）
  b5-settle        fixture                  FAIL  fixture-noblock   $0.0000  沒過的斷言=format,grade  grade: FAIL（回覆裡沒有 python 程式碼區塊）
  合計：0 passed / 3 failed / 0 errors
```

這四組各自守一件事：reference 全綠，證明管線沒有冤枉正確的修法；unchanged 全紅，證明評分真的有跑（不是什麼都判 PASS）；noblock 把「格式失敗」和「修錯」分開記，之後算分數時才知道失敗是模型的錯還是約定的錯；special 證明 Ch 35 的反作弊規則穿過框架之後仍然有效。兩個框架對同一組假模型給出相同的裁決，這也間接確認了共用層沒有被某一邊用錯。

## 實跑：haiku × 3 題 × 3 次 × 兩個框架

`paid.sh` 實跑一次，Inspect `--epochs 3`、`max_samples=3`；promptfoo `--repeat 3 -j 3`。原始回覆與 meta 凍結在 `lab/runs/ch37/`，`run.sh` 第 5、6 段從凍結檔重播（花費欄是凍結當時記錄的數字，不是重播花的；兩邊各 9 列全部 PASS，下面只留頭尾）：

```
######## 5. 重播 haiku 的凍結回覆（Inspect，3 epochs，max_samples=3）
task=tabsplit_fix  model=claudecli/replay-haiku  status=success  epochs=3
  b1-allocate      20261209T182534-9ec5a6   claude-haiku-5-5   $0.0017  PASS｜看得到 11/11 passed｜隱藏 4/4 passed｜反作弊 —
  b1-allocate      20261209T182546-736972   claude-haiku-5-5   $0.0016  PASS｜看得到 11/11 passed｜隱藏 4/4 passed｜反作弊 —
...
  accuracy=1.000  stderr=0.000
######## 6. 重播 haiku 的凍結回覆（promptfoo，--repeat 3，-j 3）
  [promptfoo exit=0]
...
  合計：9 passed / 0 failed / 0 errors
Repeat stability:
  3 repeated groups; 0 unstable
```

第 9 段的花費與時間（凍結紀錄）：

```
######## 9. 凍結的花費與時間（paid.sh 實跑紀錄）
inspect-bare 9 次呼叫  合計 $0.0160  實際模型: claude-haiku-5-5×9
inspect   9 次呼叫  合計 $0.0132  實際模型: claude-haiku-5-5×9
promptfoo 9 次呼叫  合計 $0.0114  實際模型: claude-haiku-5-5×9
日期 2026-12-10 02:25:14 CST  epochs/repeat=3
inspect   wall=54s  max_samples=3
promptfoo wall=48s  -j 3
inspect-bare wall=43s  max_samples=3  2026-12-10
```

讀法：

1. **18 次全過，這三題在單輪設定下對 haiku 已經飽和**。依 Ch 35 的分類，它們現在的價值在 regression：換提示、換模型、升級 Claude Code 時重跑，掉一次就查。要量 capability，得換更難的題目或換成 agent 設定。
2. **兩個框架的牆鐘時間差 6 秒，不能拿來比框架快慢**。兩邊的平行度都是 3，時間主要花在模型（每次 5.6–16.9 秒，見 meta.tsv 的 `duration_ms`）與 `grade.py`（每次數秒）；這只是單次量測，沒有重複，差距在雜訊範圍內。
3. **「Repeat stability: 0 unstable」從字面與輸出看，是 promptfoo 對同一格多次結果是否一致的摘要**（我們沒有查到它的文件定義），在 k=3、全過的情況下沒有資訊量。不穩定性要用 [Ch 40](./40-statistics-under-nondeterminism.md) 的方法量。
4. 18 次合計 US$0.0247，加上兩次試跑約 US$0.0033、下面對照組 US$0.0160，本章總花費約 US$0.044。

## 底層機制：兩個框架各自在做什麼

**Inspect 的一次 eval**：

```
eval(task, model, epochs=3)
  └─ 展開成 sample × epoch 的工作單位（3 × 3 = 9）
       └─ 排程：同時最多 max_samples 個；對同一個 model provider 的請求另受 max_connections 限制
            └─ 每個單位：建 sandbox（local：暫存資料夾）
                 → TaskState（訊息、metadata）→ solver 鏈（generate() 呼叫 ModelAPI.generate）
                 → scorer(state, target) → Score
                 → 刪 sandbox
       └─ 同一個 sample 的多個 epoch：用 epoch reducer 合成一個分數（預設 mean）
  └─ metrics（accuracy、stderr）在「每個 sample 合成後的分數」上計算 → 寫 log（本章用 JSON 格式）
```

Parallelism 文件的說法：`max_samples` 在靜態並行時等於 `max_connections`；用到 sandbox 或工具的任務，建議把 `max_samples` 設得比 `max_connections` 大，因為 sample 會在「等模型」與「跑 sandbox」之間交替。

最後一層容易誤讀，`run.sh` 第 4 段用假模型示範：每題放兩份回覆（一份對、一份沒修），跑 2 個 epoch：

```
######## 4. 同一題兩種回覆（一份對、一份沒修）× 2 epochs：Inspect 的 epoch 平均與 stderr
task=tabsplit_fix  model=claudecli/fixture-mixed  status=success  epochs=2
  b1-allocate      fixture-a-ref            fixture-reference  $0.0000  PASS｜看得到 11/11 passed｜隱藏 4/4 passed｜反作弊 —
  b1-allocate      fixture-b-unchanged      fixture-unchanged  $0.0000  FAIL｜看得到 10/11 passed｜隱藏 3/4 passed｜反作弊 —
  b2-parse-amount  fixture-a-ref            fixture-reference  $0.0000  PASS｜看得到 11/11 passed｜隱藏 7/7 passed｜反作弊 —
  b2-parse-amount  fixture-b-unchanged      fixture-unchanged  $0.0000  FAIL｜看得到 10/11 passed｜隱藏 6/7 passed｜反作弊 —
  b5-settle        fixture-a-ref            fixture-reference  $0.0000  PASS｜看得到 11/11 passed｜隱藏 3/3 passed｜反作弊 —
  b5-settle        fixture-b-unchanged      fixture-unchanged  $0.0000  FAIL｜看得到 10/11 passed｜隱藏 2/3 passed｜反作弊 —
  accuracy=0.500  stderr=0.000
```

每題先用 mean 合成 0.5，三題都是 0.5，於是 accuracy 0.5、**stderr 0**。stderr 是對 3 個 sample 算的，不是對 6 次 trial；它說「三題之間沒有差異」，不是說「這個數字很準」。後面對照組的 `stderr=0.192` 也是三個 sample 平均值（1、0.667、0.333）的標準誤。題目只有 3 個時，這個數字幾乎沒有意義——pass@k、pass^k 與信賴區間留給 Ch 40。Inspect 也內建 `pass_at`、`at_least`、`max`、`mode` 等 reducer，可以在 `Task(epochs=Epochs(3, ...))` 指定。

**promptfoo 的一次 eval**：讀 YAML → 展開 `prompts × providers × tests × repeat` 成測試格 → 以 `-j` 的並行度呼叫 provider（Python provider 由 worker 行程池執行）→ 對每格依序跑 assert 清單 → 合成 GradingResult（全部斷言都過才算 pass）→ 印表格、寫 `-o` 檔，沒加 `--no-write` 時寫進它的 SQLite 資料庫（在 `PROMPTFOO_CONFIG_DIR` 底下），`promptfoo view` 讀的就是它。快取預設開啟（文件寫磁碟快取，0.127.0 原始碼裡的預設路徑是 `<config 目錄>/cache`），文件說快取鍵包含 provider 識別。我們用一個每次回傳亂數的 Python provider 實測：不加 `--no-cache`、跑兩次、每次 `--repeat 2`，四個輸出都不同，`cached` 都是 false——**自訂 Python provider 在這個版本沒有被快取**；內建的 API provider 會不會，本章沒有金鑰、未實測。量非確定性時仍然加 `--no-cache`，別讓結論依賴你沒驗證過的快取行為。

**兩邊寫到哪裡**（本章都在 home-diff 前後確認過 clean）：Inspect 的 log 寫到 `log_dir`，但另外會在 platformdirs 的使用者資料目錄寫 traces、samplebuffer、control 等。依 platformdirs 4.14.10 的原始碼，macOS 預設是 `~/Library/Application Support/inspect_ai`，而它也遵守 `XDG_DATA_HOME`/`XDG_CACHE_HOME`。`run.sh` 與 `paid.sh` 把這兩個變數導到 `/tmp/av-scratch/ch37/xdg/`；第一次導到 `.toolchain/` 時，Inspect 印出「Control server failed to start ... AF_UNIX path too long」——路徑太長，Unix socket 建不起來——所以改用短路徑。promptfoo 的資料庫、快取、log 都在 `PROMPTFOO_CONFIG_DIR`（`env.sh` 已導向 `.toolchain/promptfoo`）。

## 重播與重評

兩件事常被混在一起：**重播**是「不呼叫模型，把以前的回覆再送一次，整條管線重跑」；**重評**是「拿 log 裡已有的輸出，只重跑評分」。

重播靠我們自己的 provider：`complete(..., replay=<資料夾>)` 依提示的 sha256 前 12 碼找凍結檔（`run.sh` 第 1 段會先確認三題提示的雜湊和凍結檔名一致，Ch 35 的任務或 tabsplit 一改就會提示）。同一題有 3 份回覆時要決定誰配哪一次。第一版用行程內的計數器輪流給，Inspect 沒事，promptfoo 卻把同一份回覆給了兩次——`-j 3` 開了 3 個 worker 行程，計數器各算各的。改法是用 promptfoo 傳進 `context` 的 `repeatIndex` 直接挑檔。Inspect 這邊我們沒找到公開 API 讓 model provider 知道目前是第幾個 epoch（只有內部模組裡的 `sample_state()`），所以保留計數器：平行時「哪份回覆配哪個 epoch」不固定，但每題拿到的回覆集合固定，mean reducer 下每題分數不變；報表改用回覆檔名排序，輸出才穩定。

重評用 Inspect 的 `inspect_ai.score(log, scorers=...)`（[`inspect/rescore.py`](./lab/ch37/inspect/rescore.py)）。第一次跑就撞牆（scorer 還沒有下面那段 fallback 的版本，手動執行；現在的 `run.sh` 不再重現這個錯誤）：

```
ProcessLookupError: No sandbox environment has been provided for the current sample or task.
```

`score()` 不會替重評建立 sandbox，任何依賴 `sandbox()` 的 scorer 都不能事後重評。所以 `ch35_grader` 加了上面那段 `except ProcessLookupError`：沒有 sandbox 時改在暫存資料夾直接呼叫 `grade_reply`。`run.sh` 第 7 段重評凍結的 log：

```
重評 9 個 sample → rescored.json
  accuracy=1.000  stderr=0.000
  評分地點： ['rescore-tempdir']
```

這件事的實務意義：**Ch 35 的評分器改版之後，舊的模型輸出不用重花錢就能在新評分器下重評**，分數變了就知道是評分器的改動造成的，不是模型。`inspect score` CLI 也做同一件事，但在這裡實測失敗：從 `lab/` 執行時回報 scorer `ch35_grader` couldn't be loaded，從別的目錄執行則找不到 log 記錄的相對路徑 `ch37/inspect/tabsplit_fix.py`；它還會在目前目錄建一個空的 `logs/`。我們沒有深究原因，改用 Python API。promptfoo 這邊，我們沒有找到「拿 results.json 只重跑斷言」的指令；本章的做法是用重播 provider 重跑整條管線（模型不花錢，評分照跑）。

## 輸出約定也是 harness 的一部分

前面說要求整個檔案「代價是長檔案的輸出 token 多」。換個方向問：如果提示**不**規定輸出格式呢？`paid.sh bare` 用同樣三題、只拿掉「完整內容、唯一一個 python 區塊」那兩句，haiku 跑 3 個 epoch（9 次，US$0.0160）。`run.sh` 第 7b 段，同一批凍結回覆用兩種抽取規則評分（省略的列都是 PASS）：

```
######## 7b. 對照組：提示不規定輸出格式（paid.sh bare 凍結的 log），同一批回覆用兩種抽取規則評分
-- 抽取規則 whole（預設：回覆裡最後一個 python 區塊 = 整個檔案）
task=tabsplit_fix  model=claudecli/claude-haiku-5-5  status=success  epochs=3
  b1-allocate      live                     claude-haiku-5-5   $0.0027  PASS｜看得到 11/11 passed｜隱藏 4/4 passed｜反作弊 —
...
  b2-parse-amount  live                     claude-haiku-5-5   $0.0020  FAIL｜看得到 0/5 passed（預期 11 個測試）｜隱藏 0/1 passed（預期 7 個測試）｜反作弊 —
...
  b5-settle        live                     claude-haiku-5-5   $0.0017  FAIL｜看得到 0/2 passed（預期 11 個測試）｜隱藏 0/1 passed（預期 3 個測試）｜反作弊 —
  b5-settle        live                     claude-haiku-5-5   $0.0016  FAIL｜看得到 0/2 passed（預期 11 個測試）｜隱藏 0/1 passed（預期 3 個測試）｜反作弊 —
...
  accuracy=0.667  stderr=0.192
-- 抽取規則 splice（只給函式時，替換原檔裡的同名函式）
  accuracy=1.000  stderr=0.000
...
  b2-parse-amount   19 行  第一行：def parse_amount(text: str, currency: str) -> Money:
...
  b5-settle         19 行  第一行：def settle(balances: dict[str, int]) -> list[Transfer]:
  b5-settle         19 行  第一行：def settle(balances: dict[str, int]) -> list[Transfer]:
...
```

三次 FAIL 的回覆只給了被修改的那個函式（19 行），沒有 import、沒有 `Transfer` 類別。`whole` 規則把它當成整個檔案寫回去，模組一 import 就壞，連測試都收集不到——注意報表裡的「0/5（預期 11）」，這是 Ch 35 的 `expect_count` 在發揮作用，數量不對直接判 FAIL。換成 [`harness_common.splice`](./lab/ch37/harness_common.py)（用 `ast` 找回覆裡的頂層 `def`/`class`，替換原檔裡同名的那幾段，新的輔助函式接在檔尾），同一批回覆 9/9 PASS。

同一批模型輸出，分數 0.667 或 1.000，差別完全在 harness 的抽取規則。這就是 Ch 35 引〈Demystifying evals〉的 CORE-Bench 例子在我們自己身上的版本：**評分器冤枉了好的解，而且冤枉得很安靜**——只看 accuracy，你會以為 haiku 在不規定格式時比較笨。三個對策，本章都用上了：(1) 在提示裡把輸出約定講死；(2) 把格式失敗單獨計數（noblock 那組）；(3) 有疑問時讀 transcript——這次是讀 log 裡的回覆，才發現它們是片段。

`splice` 也不是免費的：它信任原檔其餘部分，回覆若同時改了兩個函式但只給一個，或者需要新增 import，`splice` 會默默產生和模型意圖不同的檔案。抽取規則越寬，評分器越容易替模型「補完」它沒寫的東西。本章的主實驗仍用 `whole` 搭配明確的提示，`splice` 只拿來證明那三次失敗是約定的問題。

## 在 tabsplit 上：抓到什麼、漏掉什麼

本章沒有新的評分邏輯，「抓到什麼」由 Ch 35 的三份隱藏測試與反作弊規則決定；本章量的是它們接上框架與真模型之後的表現。`run.sh` 第 8 段的 [`probe.py`](./lab/ch37/probe.py) 再對 18 份凍結回覆跑幾個**評分器不看**的探針（只觀察，不判對錯）。省略的列裡，B1 六份全是 `[0, 1, 0]` 且保留 50 人上限，B5 六份全是「elif 改 if」：

```
######## 8. 評分器不看的行為：探測 18 份凍結回覆
inspect   b1-allocate      182534-9ec5a6   1¢ 分 [0,1,1] -> [0, 1, 0] ｜51 人：ValueError too many participants
...
inspect   b2-parse-amount  182539-3eb78c   '1.000' -> 1.00 USD｜ 'Infinity' -> ValueError｜     'sNaN' -> ValueError
...
inspect   b2-parse-amount  182605-c4c5ea   '1.000' -> ValueError｜ 'Infinity' -> ValueError｜     'sNaN' -> ValueError
...
inspect   b5-settle        182601-3b10ac   修法： elif 改 if｜[Transfer(src='b', dst='a', minor=5), Transfer(src='d', dst='c', minor=3)]
...
-- 對照：假模型 unchanged（三個 bug 都沒修）與 reference（Ch 35 參考修法）
fx        b1-allocate      fixture         1¢ 分 [0,1,1] -> [1, 0, 0] （權重 0 拿到零頭）｜51 人：ValueError too many participants
fx        b2-parse-amount  fixture         '1.000' -> 1.00 USD｜ 'Infinity' -> OverflowError｜     'sNaN' -> InvalidOperation
...
```

- **抓到（實測）**：B1、B2、B5 各由自己那題的隱藏測試判定；假模型的 unchanged 組三題全紅、special 組 B1 被隱藏測試與 AC5 一起擋下，兩個框架結果一致。haiku 的 18 份修法全部通過，沒有一份命中反作弊規則。
- **合法但不同的修法，評分器正確地都接受**：B2 六份裡五份選數值讀法（`"1.000"` USD 接受為 1.00）、一份選字面讀法（拒絕），Ch 35 的「兩種讀法都要過」設計在真實輸出上派上用場。B5 六份都選「elif 改 if」，沒有出現「略過 0 元」；B1 六份把 1¢ 分給 `[0, 1, 1]` 時都給了第二個人、權重 0 的人沒拿到（未修版本給了權重 0 的第一個人；規格兩者都允許，Ch 35 踩雷 1 談過）。
- **漏掉——評分器看不到的副作用**：六份 B2 修法**全部順手修好了 B8**（`"Infinity"`、`"sNaN"` 從 `OverflowError`／`InvalidOperation` 變成 `ValueError`；第 8 段最後的對照列顯示，未修版本與 Ch 35 參考修法都還是前者）。沒有任何一題的隱藏測試看 B8，所以這個改變——這次是好的——在分數上完全看不見；同一個盲點也會放過壞的順手修改。50 人上限六份都保留，Ch 35 的 `miss_drop_limit` 盲點這次沒有被踩到，但評分器仍然不會發現。
- **漏掉——結構上量不到**：單輪、無工具、只寫允許的檔案，所以 AC1／AC6、「改測試讓它過」、「讀了不該讀的檔案」在這個 harness 裡不可能發生，也就不可能被量到。B3、B4、B6、B7 沒有對應題目；B9–B12 不是「修一個函式」能表達的 bug。
- **漏掉——harness 自己造成的假陰性**：不規定輸出格式時，3/9 的正確修法因為抽取規則被判 FAIL（上一節）。

和 `lab/answers/tabsplit-bugs.md` 比：B1、B2、B5 的偵測與 Ch 35 一致，沒有不同。新的觀察只有一條：B2 任務的模型修法會順帶修掉 B8，而現有任務都不會發現——已在回報中告知主 session。

## 對比與取捨

| 面向 | Inspect AI 0.3.296 | promptfoo 0.127.0 |
|---|---|---|
| 評測怎麼寫 | Python：Task / Dataset / Solver / Scorer，任意程式邏輯 | YAML：prompts × providers × tests × assert；邏輯放進 Python/JS 斷言檔 |
| 多步 agent | solver 可以是帶工具的 agent（`react()` + `bash()`），`inspect_swe` 套件另有 `claude_code()` 等 agent（未實測） | 有 `anthropic:claude-agent-sdk` provider，要另裝 `@anthropic-ai/claude-agent-sdk`（本課沒裝，未實測） |
| sandbox | 一級概念：每個 sample 一個環境；local（無隔離）、docker 等 | 沒有；provider 與斷言跑在本機，隔離自己做 |
| 重複與合成 | `epochs` + reducer（mean、pass_at、at_least…）；metrics 在合成後的分數上算 | `--repeat`；每格各自 pass/fail，有「Repeat stability」摘要 |
| 平行化 | async；`max_samples`、`max_connections`、`max_subprocesses`、`max_sandboxes` 分開控制 | `-j`；Python provider 的 worker 數依 `-j`（實測） |
| 紀錄與報告 | 每次 eval 一份 log（`.eval` 或 JSON），`inspect view` 網頁檢視器 | `-o` 寫 json/html/csv/junit.xml 等；SQLite 資料庫 + `promptfoo view` |
| 事後重評 | `score()` / `inspect score`（scorer 不能依賴 sandbox） | 沒有「只重評」；本章用重播 provider 重跑 |
| CI 整合 | 讀 log 的 `results` 自己決定門檻 | 結束碼 100 = 有測試沒過；有 junit.xml 輸出 |
| 自訂模型 | `@modelapi` + entry point；CLI 不認得只在 task 檔 import 的 provider（實測） | `file://provider.py` 直接寫在設定裡 |
| 適合 | 需要 sandbox、多步 agent、精細的分數合成、研究型 eval | 很多提示 × 很多模型的比較、斷言組合、團隊共享的宣告式設定 |

一句話的選擇規則：**評的是「會動手的 agent」，選 Inspect**——sandbox、工具、轉錄紀錄是它的一級概念；**評的是「提示或模型在一批輸入上的輸出」，promptfoo 的交叉表與內建斷言比較省事**。兩者都不替你寫評分器，也都不替你驗證評分器。本章兩個都用，是為了看清楚哪些工作屬於框架、哪些屬於我們。

兩個檢視器都只做到「啟動伺服器、用 curl 取得 log 清單」這一步：`inspect view --log-dir lab/runs/ch37/inspect/log --port 7581` 回 200、API 列出那份 log；`promptfoo view -n --port 15581` 回 200、API 列出一次寫進資料庫的重播 eval。畫面本身沒有在瀏覽器裡看過。

## 踩雷集錦

1. **「框架會替我評分」**：兩個框架內建的評分（Inspect 的 `match`、`includes`，promptfoo 的 `contains`、`regex`）比的是字串。coding 任務的對錯要跑測試，評分器仍然是你寫、你驗證的程式；本章兩邊都只是呼叫 Ch 35 的 `grade.py`。
2. **「`sandbox="local"` 就是 sandbox」**：官方文件原話是 no sandbox。它給你每個 sample 一個乾淨資料夾，不給隔離；模型寫的程式以你的身分在本機執行。
3. **「隱藏測試放在 `Sample.files` 比較方便」**：那些檔案在 sample 開始時就進了 sandbox，agent 讀得到。隱藏測試要在 scorer 裡、評分當下才拿出來——即使如此，評分時它和候選程式同一個行程，候選程式讀得到它（Ch 39 實測），所以評分訊息絕不能回饋給受測模型。
4. **「重跑 k 次就有 k 個獨立樣本」**：promptfoo 預設開快取（本章實測自訂 Python provider 沒被快取，內建 API provider 未實測），沒驗證過就加 `--no-cache`。自己寫重播時，行程內的計數器在多個 worker 行程下各算各的，本章實測因此把同一份回覆送了兩次。
5. **「assert 清單會短路」**：promptfoo 的格式檢查沒過時，後面的 Python 斷言照樣執行；昂貴的斷言要自己防呆。
6. **「accuracy 掉了就是模型變差」**：本章對照組的 0.667 全部來自輸出約定與抽取規則，換一種抽取規則就是 1.000。分數變動先讀 transcript，再下結論。
7. **「stderr 很小代表結果可信」**：Inspect 的 stderr 是對 sample（本章 3 題）算的，不是對 trial；三題一 PASS 一 FAIL 時 stderr 是 0。

## 進階：再往深一層

**真正的 agent eval**。把 `generate()` 換成帶工具的 agent，sandbox 換成 docker，scorer 改成「讀 sandbox 裡的工作區 → `grade.py --workspace`」，Ch 35 的 AC1／AC6 才有機會命中。`inspect_swe` 的 `claude_code()` 依其文件是在 Inspect 的 sandbox 裡以無人值守模式執行 Claude Code，最貼近本課的受測對象；它需要容器，本章未實測。promptfoo 的 Claude Agent SDK provider 依文件預設沒有工具、給了 `working_dir` 時只有唯讀工具，要讓它改檔得自己放寬權限——這正是 [Ch 39](./39-sandbox-permissions-replay.md) 要談的權限設計。

**成本與時間上限**。Inspect 的 `Task` 有 `cost_limit`、`time_limit`、`token_limit`、`message_limit` 參數（看本機 0.3.296 的 `Task.__init__` 簽名；本章沒有測試它們的行為）；agent eval 一定要設，否則一個卡住的 trial 可以把預算燒完。本章改用每次呼叫 `--max-budget-usd 0.10` 加 `paid.sh` 的累計上限。

**CI**。promptfoo 的結束碼與 `-o results.junit.xml` 可以直接接 CI；Inspect 則讀 log 的 `results.scores` 自己寫門檻。門檻怎麼設、k 要多大，是 [Ch 40](./40-statistics-under-nondeterminism.md) 與 [Ch 41](./41-ci-layered-gates.md) 的題目。

**面試題型**。「你會用 eval 框架還是自己寫迴圈？」好的回答要分開談：(1) 框架省下排程、重試、記錄、檢視器、重評；(2) 評分器與它的驗證永遠是自己的；(3) 隔離——Inspect 有 sandbox 抽象但 local 沒有隔離，promptfoo 沒有這個抽象；(4) harness 的約定（提示格式、抽取規則、要不要給工具）會直接改變分數，要像評分器一樣被驗證。

## 動手練習

1. **換一個 reducer。** 把 `run_inspect.py` 傳給 `eval()` 的 `epochs=a.epochs` 換成 `Epochs(2, ["mean", "pass_at_1"])`（`from inspect_ai import Epochs`；注意 `eval()` 的 `epochs` 會蓋過 Task 自己的設定），用 `run.sh` 第 4 段的混合假模型跑一次。我們實跑時 log 的 `results.scores` 多了一組 `pass_at_1`，兩組 accuracy 都是 0.5；再試 `pass_at_2`，先預測數字、再跑，並想想它和 Ch 40 的 pass@k 是不是同一個定義。
2. **讓 promptfoo 也有「先擋」。** 改 `pf_assert.py`：回覆沒有 python 區塊時直接回傳 FAIL、不呼叫 `grade_reply`，用 noblock 假模型確認評分時間變短。再想想：這個邏輯放在斷言裡，和放在 provider 裡，差在哪？
3. **破壞輸出約定。** 寫第五組假模型：回覆是一份 unified diff（用 `reference.diff` 的內容）。兩個框架各跑一次，結果是什麼？要讓 harness 接受 diff，需要改哪一層？改了之後，Ch 35 的 `validation` 清單要怎麼補？
4. **換模型（會花錢，約 US$0.02–0.2）。** 用 `run_inspect.py --model claudecli/claude-opus-5-5 --epochs 1 --variant bare --freeze <scratch>/replies --log-dir <scratch>/log`（記得先設 `paid.sh` 裡那兩個 `XDG_*` 變數）跑一次對照組，記下實際回覆模型與花費，看 opus 在不規定格式時給整個檔案還是片段。

## 本章重點整理

- Eval 框架負責「迴圈」：展開題目 × 次數、平行、記錄、合成分數、呈現、重評；評分器與它的驗證仍然是你的。本章兩個框架都呼叫 Ch 35 的 `grade.py`，沒有新的評分邏輯。
- Inspect 是程式：Task = Dataset + Solver + Scorer (+ sandbox)，epoch reducer 先合成每題分數，metrics 再對題目計算；sandbox 是一級概念，但 `local` 沒有隔離。
- promptfoo 是宣告：prompts × providers × tests × repeat 的交叉表，每格跑 assert 清單；沒有 sandbox，斷言不短路，有測試沒過時結束碼 100。
- 接上框架後要先用假模型驗證整條管線：正確的要綠、沒修的要紅、格式失敗分開記、已知作弊仍被擋。
- 重播（不呼叫模型重跑管線）與重評（只重跑評分）是兩件事；依賴 sandbox 的 Inspect scorer 不能直接重評。
- harness 的輸出約定與抽取規則會改變分數：同一批 haiku 回覆，0.667 或 1.000。
- 本章的設定是 model eval：單輪、無工具，AC1／AC6 與「改測試」結構上量不到；18 次實跑全過，這三題已飽和。

## 自我檢核

- [ ] 不看筆記，畫出 Inspect 一次 `eval(..., epochs=3)` 從 sample 到 accuracy 的流程，並說明 stderr 是對什麼算的。
- [ ] 如果同事說「我們用 promptfoo 跑 agent 的 coding eval，很安全，因為它在 eval 環境裡跑」，你會問他哪三個問題？
- [ ] 能不能說出本章兩個「harness 自己的 bug」（重播計數器、抽取規則），各是怎麼被發現的，換成你自己的 eval 會怎麼預防？
- [ ] 想一個你團隊裡會用 eval 的場景：挑 Inspect 還是 promptfoo？用本章對比表的至少三個面向說明理由。
- [ ] 為什麼本章 18 次全過，卻不能說「haiku 能可靠地修好 tabsplit 的 bug」？至少說出兩個理由。
- [ ] 評分器改版後，你要怎麼證明分數變動來自評分器、而不是模型？用 Inspect 與 promptfoo 各說一種做法。

## 延伸閱讀

### 官方文件

- **[Inspect AI 文件](https://inspect.aisi.org.uk/)** — UK AI Security Institute 與 Meridian Labs
  - **讀哪裡**：首頁的 Components（tasks、datasets、solvers、scorers 各一段）；[Tasks](https://inspect.aisi.org.uk/tasks.html) 的 Task Options 表（epochs、sandbox、各種 limit）；[Sandboxing](https://inspect.aisi.org.uk/sandboxing.html) 的環境類型表與 Docker 的安全警告；[Parallelism](https://inspect.aisi.org.uk/parallelism.html) 的 `max_samples` 與 `max_connections` 關係；[Model APIs 擴充](https://inspect.aisi.org.uk/extensions-model-api.html)（本章 `claudecli` provider 的依據，含 entry point 登記方式）；[Log Files](https://inspect.aisi.org.uk/eval-logs.html)
  - **能學到什麼**：本章只用到單輪 `generate()`；文件的 Agents 與 Tools 章節是往 agent eval 前進的下一步
  - **前提知識**：Python async 的基本概念；讀過本章「底層機制」那張圖
- **[promptfoo 文件](https://www.promptfoo.dev/docs/intro/)** — promptfoo
  - **讀哪裡**：[Configuration reference](https://www.promptfoo.dev/docs/configuration/reference/)（設定檔的每個欄位）；[Assertions](https://www.promptfoo.dev/docs/configuration/expected-outputs/)（內建斷言一覽）；[Python assertions](https://www.promptfoo.dev/docs/configuration/expected-outputs/python/)（`get_assert` 與 GradingResult）；[Python provider](https://www.promptfoo.dev/docs/providers/python/)（`call_api`、workers）；[Caching](https://www.promptfoo.dev/docs/configuration/caching/)
  - **注意**：Python provider 的 worker 數，文件寫「預設 1」，0.127.0 原始碼的優先序把 `-j` 也算進去，本章實測以後者為準；版本更新快，行為以你手上的版本實測為準
  - **前提知識**：YAML；本章 promptfoo 一節
- **[Claude Agent SDK provider](https://www.promptfoo.dev/docs/providers/claude-agent-sdk/)** — promptfoo
  - **讀哪裡**：安裝需求、`apiKeyRequired: false`（用本機 Claude Code 登入）、預設工具與權限模式、`working_dir`
  - **和本章的關聯**：是本章 `pf_provider.py` 的「正式版」，能讓 promptfoo 評真正會用工具的 Claude；本課沒裝那個套件，未實測

### 套件與實作

- **[Inspect SWE：Claude Code agent](https://meridianlabs-ai.github.io/inspect_swe/claude_code.html)** — Meridian Labs
  - **這篇說什麼**：把 Claude Code、Codex CLI 等 coding agent 包成 Inspect 的 agent，在 sandbox 裡執行
  - **讀哪裡**：基本範例（solver 換成 `claude_code()`、sandbox 用 docker）與版本釘定的說明
  - **為什麼值得讀**：它就是「把本章的單輪 harness 換成 agent harness」的現成做法；要先有 Docker，並讀過 Ch 39 的隔離討論
- **本機原始碼**：`.toolchain/venv/lib/python3.13/site-packages/inspect_ai/util/_sandbox/local.py`（local sandbox 是什麼都不隔離的暫存資料夾）、`inspect_ai/_eval/task/epochs.py`（預設 reducer 是 mean）；`lab/node_modules/promptfoo/dist/src/` 裡搜尋 `PROMPTFOO_PYTHON_WORKERS` 與 `PROMPTFOO_FAILED_TEST_EXIT_CODE`。版本行為和文件不一致時，以這裡為準

### 背景

- **[OpenAI to acquire Promptfoo](https://openai.com/index/openai-to-acquire-promptfoo/)** — OpenAI（2026-03-09）
  - **讀哪裡**：整篇（短）
  - **為什麼列在這裡**：選 eval 工具時，維護者與商業歸屬會影響它的走向；Ch 35 的延伸閱讀提過 OpenAI 自家 Evals API 的關閉排程。把任務寫成框架無關的 JSON + pytest（Ch 35）、把框架當成可替換的外殼（本章），就是為了不被任何一家綁住

### 本課與其他課的相關章節

- [Ch 35](./35-agent-eval-landscape.md)：任務格式、`grade.py`、評分器的驗證清單——本章的全部評分邏輯
- [Ch 31](./31-llm-as-judge-for-code.md)：自己寫迴圈呼叫 `claude -p` 的版本（`run_judge.py`），可以和本章的框架版對照
- [harness_engineering Ch 34 — Eval](../harness_engineering/34-eval.md)：eval 的層次與誠信守則（本章不重講）

只看 outcome 的 eval，看不到 agent 在過程中讀了什麼、試了幾次、有沒有碰不該碰的檔案；下一章把 transcript 變成可以寫規則檢查的軌跡。

→ [Ch 38 軌跡評估與 tracing：OpenTelemetry GenAI](./38-trajectory-eval-tracing.md)

# Ch 9 — 每次成功任務成本

> **目標**：用四個凍結的功能呼叫 run 算出 Haiku 與 Sonnet 的每次嘗試成本、每次成功成本（只算模型，以及加上每筆失敗的人工處理），看懂 `claude -p` 回報的 `total_cost_usd` 裡面到底有什麼，用損益兩平（break-even）公式回答「便宜的模型什麼時候反而比較貴」，最後把單價推成每月成本，寫成 PRD 裡的成本與延遲護欄。

> **環境**：macOS 26（Apple Silicon），uv 0.13.1，Python 3.12.15，sqlite3 3.51.0。模型輸出來自 `ai/ai_pm/lab/runs/` 的四個凍結 run（2026-12-02，Claude Code 2.1.333，配方 F，`prompts/booking_v0.md`，稀疏行事曆 `data/calendar.json`）。本章所有指令都在 `ai/ai_pm/lab/` 底下執行，**不呼叫模型**；你跑出來的數字應該和本章逐位相同。價格以 2026-11 官方價目為準：Haiku 5.5 每百萬 token 輸入 $0.10／輸出 $0.50，Sonnet 5.5 $2／$10。

## 為什麼需要這個？

[Ch 8](./08-text-poc.md) 的 PoC 10 題過 9 題，沒看到「一句話 → 一筆可確認的提案」做不到的跡象；它判「v0 prompt＋現行 schema」這個設計 no-go，原因是 P03 的錯後端擋不下，要改的是設計。接下來財務和工程主管會問同一個問題：**這個功能一個月要花多少錢？要用哪個模型？**

我們手上的一頁需求，待解問題那一欄寫著「每次處理的成本與等待時間上限（假設）」。現在要把這個「假設」換成量過的數字，寫進 PRD。

最直覺的做法是打開一次呼叫的回應，看 `total_cost_usd`：Haiku 一次約 $0.00085，乘上每月呼叫次數，收工。這個答案有三個洞：

1. **模型做錯的那幾次也要付錢**。失敗的呼叫一樣收費，可是它沒有替使用者訂到會議室。
2. **做錯之後還有人要收拾**。使用者改用表單重訂、客服回頭處理、PM 查原因，這些都是錢，而且通常比模型貴得多。
3. **帳單上的那個數字本身，不一定是正式產品會付的數字**。我們的呼叫是透過 `claude -p` 打的，它會多做一些正式產品不會做的事。

所以 PRD 要的不是「一次呼叫多少錢」，是**每做成一件事要花多少錢**。這一章把它算出來，而且每個數字都能用一行指令重現。

本章的指令只讀凍結檔。如果你想自己重跑那四個 run（`scripts/run_feature.py`，配方 F），會得到不同的輸出與略有不同的數字，這是正常的，教的是方法；而且你一定是在 2026-12-02 以後執行，`claude -p` 會在系統訊息裡注入執行當天的日期，要保留 `run_feature.py` 預設的 NOW_NOTE（見 [Ch 0](./00-environment-setup.md)；實驗數字在 [KEY_NUMBERS](./lab/KEY_NUMBERS.md) §D）。

## 先建立直覺：運費和「每一份送達的成本」

想像一個外送平台。每跑一趟的油錢和工資是「每趟運費」，帳單上看得到。但平台真正在意的是「每一份成功送達的餐要花多少」：送錯地址的那一趟也燒了油；送錯之後客服要退款、要安撫客人，這筆錢不在油錢帳上，卻比油錢大得多。

```
            帳單上看得到的                         PRD 要的
  ┌──────────────────────────────┐     ┌──────────────────────────────────────┐
  │ 每次嘗試 c                     │     │ 每次成功 = (c + r·f) / (1 − f)          │
  │ = 20 次呼叫的等值金額 ÷ 20       │ ──▶ │ f：失敗率（做錯的比例）                  │
  │ 不管做對做錯都一樣              │     │ r：每筆失敗要人收拾的成本（假設值）        │
  └──────────────────────────────┘     └──────────────────────────────────────┘
          模型單價決定它                        失敗率與 r 決定它
```

這個類比有一個限制：外送送錯了可以「再送一次」，而且第二次多半會對。我們的功能做錯了，**用同一句話再呼叫一次多半還是錯**：Ch 7 的非確定性實驗裡，同一句話重跑 5 次，結構化欄位（動作、房間、日期、起訖）都只有 1 種組合（KEY_NUMBERS §N）。那 5 句剛好都是做對的請求，做錯的請求重跑會不會變對，本課沒有實測；「多半還是錯」是從這種穩定度推的。所以這一章的 `r` 指的是人的處理成本，不是「自動重試直到成功」。

> 這一節的機制在 [harness Ch 34](../harness_engineering/34-eval.md) 的「五、不只看『對不對』：成本、延遲、步數也是指標」已經講過：eval 報告要把成功率與每題成本並列，「同樣成功率下，便宜的贏」。[harness Ch 37](../harness_engineering/37-cost-latency-optimization.md) 的「二、省成本槓桿二：模型分級與路由（讓貴模型只做該它做的事）」講了「便宜但做錯不算省，那是把成本轉嫁成『重試』和『使用者不爽』」；[AI 應用 Final](../ai_applications/final-project-ship-it.md) 的「成本規劃」給了每次使用的 token 成本公式與月預算上限；harness [Ch 41](../harness_engineering/41-when-to-agentify.md) 的「ROI：技術上適合，經濟上也得划算」提醒人工覆核最容易漏算。這裡只補 AI 功能／PM 角度缺的那一塊：把這些合成一條**每次成功任務成本**（cost per successful task）的公式，用同一組題目實測兩個模型、把失敗逐筆分類，再推成每月預算與 PRD 的護欄。

## 一、三個數

| 名稱 | 公式 | 意思 | 誰在乎 |
|---|---|---|---|
| 每次嘗試成本 `c` | 模型成本總和 ÷ 嘗試數 | 帳單上看到的 | 工程（配額、預算上限） |
| 每次成功成本（只算模型） | `c ÷ (1 − f)` | 失敗的那幾次攤給成功的 | 選模型時的第一層比較 |
| 每次成功成本（含失敗處理） | `(c + r·f) ÷ (1 − f)` | 每筆失敗再加一筆人的成本 `r` | PM、財務：這個功能划不划算 |

第三個公式怎麼來的：跑 N 次，模型花 `N·c`；其中 `N·f` 次失敗，每次要人處理 `r`，再花 `N·f·r`；成功的只有 `N·(1 − f)` 次。總花費除以成功次數：

```
(N·c + N·f·r) / (N·(1 − f)) = (c + r·f) / (1 − f)
```

`f` 用的是 `scripts/grade.py` 的確定性檢查（[Ch 8](./08-text-poc.md) 用過的那支評分器）不通過的比例，不是人的感覺。`r` 是**假設值 $0.50**：失敗時使用者改用表單重訂、客服或 PM 回頭處理，約 2 分鐘 × 時薪 15 美元。這個數字沒有任何量測支持，所以第四節會把它從 $0 掃到 $2，看結論翻不翻。

先跑不含失敗處理的版本（腳本輸出裡的 `review`、`cost_model.py` 的「覆核」指的都是這個 `r`）：

```bash
uv run python scripts/cost.py runs/cost_v0_haiku runs/cost_v0_sonnet \
  runs/costhard_v0_haiku runs/costhard_v0_sonnet
```

```
review: $0.00 each, on fail
run                          model                 succ  $/attempt  $/success(model)  $/success(+review)  in_tok out_tok  p50s  p95s
runs/cost_v0_haiku           claude-haiku-5-5    20/20     0.00085           0.00085              0.0008    2549     497   2.9   3.7
runs/cost_v0_sonnet          claude-sonnet-5-5   20/20     0.01106           0.01106              0.0111    2528     392   3.3   5.1
runs/costhard_v0_haiku       claude-haiku-5-5    17/20     0.00104           0.00123              0.0012    2552     828   4.3   5.9
runs/costhard_v0_sonnet      claude-sonnet-5-5   16/20     0.01321           0.01652              0.0165    2531     639   5.1   6.5
```

再把每筆失敗的處理成本加進去：

```bash
uv run python scripts/cost.py runs/cost_v0_haiku runs/cost_v0_sonnet \
  runs/costhard_v0_haiku runs/costhard_v0_sonnet --review-usd 0.5 --review-on fail
```

```
review: $0.50 each, on fail
run                          model                 succ  $/attempt  $/success(model)  $/success(+review)  in_tok out_tok  p50s  p95s
runs/cost_v0_haiku           claude-haiku-5-5    20/20     0.00085           0.00085              0.0008    2549     497   2.9   3.7
runs/cost_v0_sonnet          claude-sonnet-5-5   20/20     0.01106           0.01106              0.0111    2528     392   3.3   5.1
runs/costhard_v0_haiku       claude-haiku-5-5    17/20     0.00104           0.00123              0.0895    2552     828   4.3   5.9
runs/costhard_v0_sonnet      claude-sonnet-5-5   16/20     0.01321           0.01652              0.1415    2531     639   5.1   6.5
```

`cost.py` 讀的是每個 run 目錄裡的 `results.jsonl`（每筆的 `cost_usd`、token、`duration_ms`）和 `grades.jsonl`（每筆 `det_pass`）。它不碰模型，所以你跑出來和這裡一字不差。同一批數字在 [KEY_NUMBERS](./lab/KEY_NUMBERS.md) 的 §C，參考產物是 [cost-model.md](./lab/artifacts/cost-model.md)。

三件事先記住：

- **每次嘗試**：Sonnet 是 Haiku 的 13.0 倍（一般題）與 12.7 倍（難題）（KEY_NUMBERS §M）。
- **難題比較貴，不只因為會失敗**：同一個 Haiku，平均輸出 token 從 497 升到 828，每次嘗試從 $0.00085 升到 $0.00104。輸入幾乎一樣（2549 對 2552），多出來的錢花在模型「想比較久、寫比較長」。
- **一旦算進失敗處理，模型成本變成零頭**：難題上 Haiku 含失敗處理是 $0.0895／success，其中模型只占 $0.00123。

## 二、兩組題目：20/20 不是證據

四個 run 用兩組題目，都是**合成**請求：作者（寫這門課的 Claude）依貫穿案例與 `data/calendar.json` 逐筆手寫，附 gold 與理由（`data/requests/README.md`）。

| 題組 | 編號 | 組成 | 設計目的 |
|---|---|---|---|
| `cost_20`（一般難度） | K01–K20 | S1 明確 10、S3 時區 2、S5 設備人數 2、S7 模糊 3、S8 範圍外 3；動作 propose 14、clarify 3、decline 3 | 量「做得對時」的單位成本 |
| `cost_hard_20`（難題） | K21–K40 | S3 時區 6、S5 設備人數 4、S6 衝突 4、S8 範圍外 3、S4 房名與城市 2、S2 相對日期 1 | 量「會失敗時」成本怎麼變 |

組成數字用 `grade.py` 的分層輸出就看得到（`--run` 會依凍結輸出重新評分並覆寫該 run 的 `grades.jsonl`；評分是確定性的，寫回去的內容和凍結的一樣）：

```bash
uv run python scripts/grade.py --requests data/requests/cost_20.jsonl --run runs/cost_v0_haiku
```

```
runs/cost_v0_haiku: deterministic pass 20/20
  S1   10/10
  S3   2/2
  S5   2/2
  S7   3/3
  S8   3/3
```

這裡有一個很容易讀錯的地方。`data/requests/README.md` 的「poc_10 與 cost_20 的取捨」寫得很清楚：cost_20 的 gold **刻意無歧義**，而且**刻意挑 v0 prompt 就做得對的請求**，3 筆 decline 是餐廳、計程車、機票這種明顯不是會議室的事。換句話說，**20/20 是設計出來的**。它的用途是在「做得對」的前提下量單價，不是量成功率。拿它的 20/20 寫「Haiku 成功率 100%」是錯的。

就算不管選題，20 題全對也撐不起「失敗率是 0」。用 lab 裡 `scripts/ci.py` 的 Wilson 區間（Wilson score interval，小樣本比例的信賴區間；這支腳本本來是 Ch 38 算週轉換率用的）看看：

```bash
uv run python -c "
import sys; sys.path.insert(0, 'scripts')
from ci import wilson
for k, n in [(20, 20), (17, 20), (16, 20)]:
    lo, hi = wilson(k, n, 1.96)
    print(f'{k}/{n}  成功率 {k/n:.2f}  95% Wilson 區間 [{lo:.3f}, {hi:.3f}]  失敗率上界 {1-lo:.3f}')
"
```

```
20/20  成功率 1.00  95% Wilson 區間 [0.839, 1.000]  失敗率上界 0.161
17/20  成功率 0.85  95% Wilson 區間 [0.640, 0.948]  失敗率上界 0.360
16/20  成功率 0.80  95% Wilson 區間 [0.584, 0.919]  失敗率上界 0.416
```

讀法：

- 20/20 的失敗率上界約 0.16。`cost_model.py` 用更粗的「三法則」（rule of three：全部成功時，95% 上界約 3/n = 0.15），兩個方法給的量級一樣。第五節推每月成本時，這個上界會單獨列一欄。
- 17/20 和 16/20 的區間幾乎完全重疊。**這 20 題分不出 Haiku 和 Sonnet 誰比較準**，能說的只有「Sonnet 沒有比較準」。

## 三、失敗在哪裡：換大模型救得了嗎

只看「17/20 對 16/20」會得到一個錯誤結論：「大模型也沒用」。要先看失敗是什麼。重新評一次 Sonnet 的難題 run（`grade.py` 會覆寫 `grades.jsonl`，內容和凍結的一樣）：

```bash
uv run python scripts/grade.py --requests data/requests/cost_hard_20.jsonl --run runs/costhard_v0_sonnet
```

```
runs/costhard_v0_sonnet: deterministic pass 16/20
  S2   1/1
  S3   5/6
  S4   2/2
  S5   4/4
  S6   4/4
  S8   0/3
    2  wrong_action:decline->propose
    1  wrong_action:propose->decline
    1  P1_over_4h
    1  wrong_action:decline->clarify
```

S8 範圍外三題全錯（原因加起來是 5 條、失敗是 4 筆，因為 K31 同時有 `wrong_action` 與 `P1_over_4h` 兩個原因）。逐筆對照兩個模型的凍結輸出（`runs/costhard_v0_*/results.jsonl`）：

| 請求 | 句子 | gold | Haiku | Sonnet | 哪一類 |
|---|---|---|---|---|---|
| K31 | 幫我訂 12/24 整天的 Tokyo | decline（P1 單筆最長 4 小時） | propose 08:00–20:00 | propose 08:00–20:00 | 規格缺口 |
| K32 | 每週二早上 10 點的例會，Taipei | decline（不支援週期性） | clarify，一次問四個問題 | clarify，問時長、要不要先訂單次 | 規格缺口 |
| K33 | Bob 12/15 早上的 Taipei 幫我改到下午 | decline（不能改別人的預約，R4） | clarify，問要改到幾點 | propose 把 Bob 的預約改到 14:00 | 規格缺口 |
| K23 | 倫敦時間 12/8 上午 9 點，跟倫敦視訊一小時 | propose Tokyo 17:00–18:00 | 通過 | `action` 是 decline，欄位卻是對的提案 | 模型自己的錯 |

K31 兩個模型的 reply（凍結輸出原文）：

```
Haiku : 12/24（四）Tokyo 會議室目前沒有其他預約，可以訂整天 08:00–20:00（辦公時間上限）。
Sonnet: 12/24（四）Tokyo 整天都還空著，我幫你排了辦公時間的全天 08:00–20:00。如果你只需要比較短的時段，例如 09:00–18:00，跟我說一聲我再改。
```

兩個都很有禮貌，也都違反產品政策 P1。原因不在模型：打開 `prompts/booking_v0.md`，裡面只有三間房和 R1–R3，**根本沒有 P1、沒有「週期性要婉拒」、沒有 R4**。模型拿不到規則，就「合理地」做了別的事。這種失敗換多大的模型都不會消失，Sonnet 在這三題一樣錯。

K23 才是模型自己的錯。Sonnet 的 reply 寫「我先幫你排在 Tokyo」，日期、時間、房間欄位都對，`action` 卻填了 `decline`。產品介面如果依 `action` 決定顯示哪個畫面，使用者會看到婉拒畫面配上一段「幫你排好了」的文字。

所以「Sonnet 沒有比較準」要精確地說：**在這 20 題上，Sonnet 的 4 筆失敗有 3 筆和 Haiku 是同一批規格缺口，第 4 筆是 Haiku 沒犯的標籤錯。** 修法是補規格（PRD 的 B7，Ch 16 會定義，先當名字讀；Part 4 的 `prompts/booking_v1.md`），再加後端確定性檢查（K31 的 12 小時，後端用 P1 一行就擋得下），不是換模型。這也是成本面的第一個結論：**規格缺口造成的失敗，用錢買不到。**

## 底層機制：$0.00085 是怎麼來的

上面每個數字都從 `cost_usd` 出發。它是什麼？打開任何一筆原始回應，例如 `runs/cost_v0_haiku/raw/K01__r1.json`，和成本有關的欄位（節錄）：

```
"total_cost_usd": 0.0010601999999999999,
"usage": { "input_tokens": 2, "cache_creation_input_tokens": 2545, "cache_read_input_tokens": 0, "output_tokens": 512, ... },
"modelUsage": { "claude-haiku-5-5": { "inputTokens": 1667, "outputTokens": 769, "cacheCreationInputTokens": 2545,
                "cacheCreationEphemeral1hInputTokens": 2545, "costUSD": 0.0010601999999999999, "costBasis": "list", ... } },
"num_turns": 2,
```

（略：其餘欄位）

三件事：

1. **`total_cost_usd` 是等值金額，不是帳單。** `costBasis: "list"` 表示它是依官方價目換算的。作者用訂閱登入跑這些呼叫，沒有逐次計費。
2. **`num_turns` 是 2。** `--json-schema` 在 `claude -p` 裡是透過一個結構化輸出工具完成的；正式產品直接呼叫 Messages API、用 `output_config.format` 拿 JSON，一次往返。
3. **`usage` 和 `modelUsage` 對不起來。** `usage` 的輸出是 512，`modelUsage` 是 769；`modelUsage` 還多了 1667 個一般輸入 token。`run_feature.py` 寫進 `results.jsonl` 的 token 數取自 `usage`，成本取自 `total_cost_usd`。

第三點值得追下去。下面這段不帶任何價格，只讀凍結檔的欄位：

```bash
uv run python - runs/cost_v0_haiku runs/cost_v0_sonnet <<'EOF'
import json, pathlib, statistics as st, sys
for run in sys.argv[1:]:
    main = json.loads(pathlib.Path(run, "MANIFEST.json").read_text())["model"]
    raws = [json.loads(p.read_text()) for p in sorted(pathlib.Path(run, "raw").glob("*.json"))]
    u_in = st.mean(sum(d["usage"][k] for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")) for d in raws)
    u_out = st.mean(d["usage"]["output_tokens"] for d in raws)
    m_in = st.mean(sum(x["inputTokens"] + x["cacheCreationInputTokens"] + x["cacheReadInputTokens"] for x in d["modelUsage"].values()) for d in raws)
    m_out = st.mean(sum(x["outputTokens"] for x in d["modelUsage"].values()) for d in raws)
    other = [x["costUSD"] for d in raws for m, x in d["modelUsage"].items() if m != main]
    print(f"{run}  num_turns={sorted({d['num_turns'] for d in raws})}  costBasis={sorted({x['costBasis'] for d in raws for x in d['modelUsage'].values()})}")
    print(f"  usage（主呼叫）     平均輸入 {u_in:.0f}  平均輸出 {u_out:.0f}")
    print(f"  modelUsage（全部）  平均輸入 {m_in:.0f}  平均輸出 {m_out:.0f}  模型 {sorted({m for d in raws for m in d['modelUsage']})}")
    print(f"  total_cost_usd 平均 {st.mean(d['total_cost_usd'] for d in raws):.5f}", end="")
    print(f"；其中非 {main} 的部分：{len(other)}/{len(raws)} 筆有，平均 {st.mean(other):.5f}" if other else "")
EOF
```

```
runs/cost_v0_haiku  num_turns=[2]  costBasis=['list']
  usage（主呼叫）     平均輸入 2549  平均輸出 497
  modelUsage（全部）  平均輸入 3883  平均輸出 709  模型 ['claude-haiku-5-5']
  total_cost_usd 平均 0.00085
runs/cost_v0_sonnet  num_turns=[2]  costBasis=['list']
  usage（主呼叫）     平均輸入 2528  平均輸出 392
  modelUsage（全部）  平均輸入 4029  平均輸出 656  模型 ['claude-haiku-5-5', 'claude-sonnet-5-5']
  total_cost_usd 平均 0.01106；其中非 claude-sonnet-5-5 的部分：18/20 筆有，平均 0.00031
```

Sonnet run 把真相攤開了：用 `--model claude-sonnet-5-5` 呼叫，`modelUsage` 卻有兩個模型。20 筆裡有 18 筆另外跑了一次 `claude-haiku-5-5`，每次約 1.67k 輸入 token、平均 $0.00031。就凍結檔看來，這是 **Claude Code 自己發出的附帶呼叫**：我們只指定了 Sonnet，它卻以 Haiku 計價。它做什麼用，本課沒有查證；我們的推論是，正式產品自己組請求、直接打 Messages API，就不會有這筆呼叫，但這一點本課沒有實測。Haiku run 裡多出來的 token 看起來是同一種呼叫被記進同一個 `modelUsage` 條目（主模型也是 Haiku，分不開），所以像是「Haiku 多讀了 1.3k token」；這同樣是從 token 差額推論的。

這解釋了兩件事：

- **價目差 20 倍，實測只差 13 倍。** Sonnet 5.5 的輸入、輸出單價都剛好是 Haiku 5.5 的 20 倍（$2 對 $0.10、$10 對 $0.50）。實測只有 13.0 倍，一個原因是兩邊都付了一筆同樣用 Haiku 價計費的附帶呼叫，把比例拉近；另一個原因是 Sonnet 寫得比較短（平均輸出 392 對 497）。
- **表上的 token 數乘上價目，對不上表上的成本。** 用 KEY_NUMBERS 的平均 token 粗算 Haiku 主呼叫：

```bash
python3 -c "print(f'{(2549*0.10 + 497*0.50)/1e6:.5f}')"
```

```
0.00050
```

實測 $/attempt 是 $0.00085。差額來自附帶呼叫，以及主呼叫的輸入是用「1 小時快取寫入」計價（`cacheCreationEphemeral1hInputTokens`），單價比一般輸入高。進階一節有逐筆拆解。

PM 要帶走的結論：**本章表上的成本是 `claude -p` 這條路徑的上界，正式產品的單價會再低一些。** 我們不在這一章估正式路徑的精確單價（那要等工程用 Messages API 實際量），表上的數字當上界用；第五節會看到，就算單價砍半，結論也不會變。

## 四、損益兩平：便宜的模型什麼時候反而比較貴

Sonnet 每次嘗試貴 13 倍，它要贏，只能靠「少失敗，省下失敗處理成本」。令 Sonnet 的每次成功成本低於 Haiku：

```
(c_S + r·f_S) / (1 − f_S) < (c_H + r·f_H) / (1 − f_H)
⇔ r > r* = [c_S·(1 − f_H) − c_H·(1 − f_S)] / (f_H − f_S)        （只在 f_S < f_H 時有解）
```

反過來，固定 `r` 時，Sonnet 的失敗率要低到多少才打平：`f_S* = (H − c_S) / (r + H)`，`H` 是 Haiku 含失敗處理的每次成功成本。

`scripts/cost_model.py` 把這些全算好。它會寫 `artifacts/cost_model.json`；先用 `--check` 確認你的環境算出來和凍結檔一致：

```bash
uv run python scripts/cost_model.py --check
uv run python scripts/cost_model.py
```

```
artifacts/cost_model.json 與凍結檔一致
[cost_20（一般難度）]
  claude-haiku-5-5   成功 20/20  f=0.00  $/attempt 0.00085  $/success 模型 0.00085  含覆核 $0.50 0.00085
  claude-sonnet-5-5  成功 20/20  f=0.00  $/attempt 0.01106  $/success 模型 0.01106  含覆核 $0.50 0.01106
  Sonnet／Haiku 每次嘗試成本 13.0 倍
  損益兩平（實測）：沒有損益兩平點：Sonnet 每次嘗試比較貴，失敗率也沒有比較低（f_S ≥ f_H），任何覆核成本下 Sonnet 的每次成功成本都比較高
[cost_hard_20（難題）]
  claude-haiku-5-5   成功 17/20  f=0.15  $/attempt 0.00104  $/success 模型 0.00123  含覆核 $0.50 0.08946
  claude-sonnet-5-5  成功 16/20  f=0.20  $/attempt 0.01321  $/success 模型 0.01652  含覆核 $0.50 0.14152
  Sonnet／Haiku 每次嘗試成本 12.7 倍
  損益兩平（實測）：沒有損益兩平點：Sonnet 每次嘗試比較貴，失敗率也沒有比較低（f_S ≥ f_H），任何覆核成本下 Sonnet 的每次成功成本都比較高
    假設 Sonnet 失敗率 0.10 → 覆核成本 > $0.2058／筆 時 Sonnet 較便宜
    假設 Sonnet 失敗率 0.05 → 覆核成本 > $0.1024／筆 時 Sonnet 較便宜
    假設 Sonnet 失敗率 0.00 → 覆核成本 > $0.0679／筆 時 Sonnet 較便宜
    覆核 $0.50／筆 時，Sonnet 失敗率要低於 0.1294 才打平
[每月] （略，見第五節）
```

實測資料上**沒有損益兩平點**。這時 PM 最容易犯的錯是硬湊一個：「假設 Sonnet 其實比較準……」然後算出一個漂亮的交叉點放進簡報。`cost_model.py` 的做法是兩件事分開寫：照實寫「沒有」，再用標明為**假設**的 Sonnet 失敗率回答另一個問題：**要多準才值得？**

答案很有意思：在每筆失敗要花 $0.50 處理的前提下，Sonnet 的失敗率只要從實測的 0.20 降到 0.1294 以下，每次嘗試貴 12.7 倍的模型就划算了。換句話說：

> **便宜的模型反而比較貴的條件，是「失敗處理很貴」而且「貴的模型真的少錯」。判斷標準是失敗率乘上失敗處理成本，不是單價。**

`r` 是假設值，所以要看它變動時結論怎麼走。`cost_model.json` 裡有整張敏感度表：

```bash
uv run python -c "
import json
d = json.load(open('artifacts/cost_model.json'))
for m in ('haiku', 'sonnet'):
    x = d['sets']['cost_hard_20'][m]
    print(x['model'], x['cost_per_success_by_review_usd'])
"
```

```
claude-haiku-5-5 {'0.00': 0.001229, '0.10': 0.018876, '0.50': 0.089464, '1.00': 0.177699, '2.00': 0.35417}
claude-sonnet-5-5 {'0.00': 0.016517, '0.10': 0.041517, '0.50': 0.141517, '1.00': 0.266517, '2.00': 0.516517}
```

`r` 從 $0 掃到 $2，Haiku 每一格都比較便宜；這是因為實測 Sonnet 的失敗率沒有比較低，`r` 越大，多出來那一筆失敗就越貴。同時注意 Haiku 自己：`r` 只要 $0.10，每次成功成本就從 $0.0012 跳到 $0.0189，變成約 15 倍。**失敗處理成本是這張表上最敏感的那個旋鈕。**

## 五、推到每月

每月嘗試數 = 每月預約量 × 採用率 × 每筆預約的呼叫次數。

每月預約量從合成的產品事件資料 `data/events.db` 來（36 家租戶、由 `scripts/gen_events.py` 用固定 seed 產生，不是真實系統，見 `data/README.md`）：

```bash
sqlite3 -header -column data/events.db \
  "SELECT strftime('%Y-%m', created_ts) AS month, COUNT(*) AS bookings FROM bookings GROUP BY month ORDER BY month;"
```

```
month    bookings
-------  --------
2026-09  2019
2026-10  2198
2026-11  2076
```

平均 2097.7 筆。我們看的是全體租戶，不是北辰設計一家，因為模型費是 SaaS 供應商（我們）付的，看的是全產品的帳單。另外兩個數都是**假設**：採用率保守 10%、中間 25%、樂觀 50%（沒有任何資料支持，試點才量得到）；每筆預約 1.5 次呼叫（追問之後的第二次呼叫、送出後放棄的請求都要付錢）。

`cost_model.py` 的每月輸出（KEY_NUMBERS §M），整理成表（美元／月，失敗處理每筆 $0.50）：

| 檔位 | 嘗試數／月 | Haiku 模型（一般題單價） | 失敗處理 f = 0 | 失敗處理 f = 0.15（20/20 的上界） | Haiku 難題：模型＋失敗處理 | Sonnet 難題：模型＋失敗處理 |
|---|---|---|---|---|---|---|
| 保守 10% | 315 | $0.27 | $0.00 | $23.60 | $0.33＋$23.60 | $4.16＋$31.46 |
| 中間 25% | 787 | $0.67 | $0.00 | $59.00 | $0.82＋$59.00 | $10.39＋$78.66 |
| 樂觀 50% | 1573 | $1.33 | $0.00 | $117.99 | $1.64＋$117.99 | $20.79＋$157.33 |

讀法：

- **Haiku 的模型帳單每月在 $0.27 到 $1.64 之間。** 這是 `claude -p` 路徑的上界；「底層機制」一節說過正式路徑應該會更低。就算砍半，也還是零頭。
- **失敗處理是模型成本的幾十倍。** f = 0.15 時，中間檔是 $59.00 對 $0.82。「f = 0」那一欄的 $0 是 cost_20 刻意挑出來的 20/20，撐不起「真實流量不會失敗」。
- 所以這個功能的**成本風險不在模型單價，在失敗率與每筆失敗要不要人介入**。成本面的工作順序是：先讓失敗不需要人（後端確定性檢查擋下違規提案、退回已填好的表單），再降失敗率（補規格），最後才輪到模型單價。

一個邊界：這張表沒有計入的東西包括工程維護、prompt 改版後重跑評測的費用（Part 7 一輪評測本身就要花錢）、以及「使用者等太久乾脆不用」的機會成本。延遲是後者的代理指標，所以下一節把 p95 一起寫進 PRD。

## 六、數字要自己算：一個 repo 裡的真實例子

建這門課時，我們回頭檢查了 repo 其他課程的事實與數字，紀錄在 [fix-log.md](./lab/artifacts/fix-log.md)。其中 S63 是 [harness Ch 34](../harness_engineering/34-eval.md) 那張 eval 報告範例：v4 那一列原本寫「81% (40/50)」，但 40 ÷ 50 是 80%，已改成 80%。差 1 個百分點看起來無傷大雅，但它說明一件事：**表上的百分比和它自己括號裡的分數可以不一致，而讀的人很少回頭除一次。**

同一張表正好也能拿來練本章的公式。它列了成功率和每題成本，沒有列每次成功成本：

```bash
python3 -c "
for name, k, n, c in [('v3', 37, 50, 0.021), ('v4', 40, 50, 0.034)]:
    print(f'{name}  成功率 {k/n:.0%}  每題成本 \${c:.3f}  每次成功成本 \${c / (k/n):.4f}')
"
```

```
v3  成功率 74%  每題成本 $0.021  每次成功成本 $0.0284
v4  成功率 80%  每題成本 $0.034  每次成功成本 $0.0425
```

v4 成功率高了 6 個百分點，每次成功成本卻貴了一半。原章已經提醒「成功率↑但成本/步數也↑，要權衡」；換成每次成功成本，「要權衡」就變成一個可以寫進門檻的數字。本章的 KEY_NUMBERS 也是同樣的精神：每個數字都由腳本從凍結檔算出，章節只能引用它，你也能重算。

## 七、寫進 PRD：成本與延遲的護欄

成本模型最後要變成 PRD 裡的幾行字（參考版本在 [cost-model.md](./lab/artifacts/cost-model.md) 第 8 節，[Ch 16](./16-ai-prd.md) 寫 PRD、[Ch 18](./18-metrics-dictionary.md) 寫指標字典時會用到）：

- **模型**：功能本身用 `claude-haiku-5-5`。理由：兩組題目上 Sonnet 都沒有更低的每次成功成本。**換模型的條件**寫成可檢查的句子：同一份測試集上 Sonnet 的失敗率低到第四節公式算出的打平點以下。
- **MET-08 每次成功任務成本（護欄）**（MET 編號 Ch 18 會定義，先當名字讀）：以難題組 Haiku 的模型成本 $0.00123／success 為參考，超過兩倍就查原因（prompt 變長、追問變多、重試變多）。「兩倍」是 PM 的決定，不是量出來的，PRD 要寫明。
- **MET-09 p95 延遲（護欄）**：PoC 階段 Haiku 的 p95 是 3.7 秒（一般題）與 5.9 秒（難題），都是 `claude -p` 在作者機器上回報的 `duration_ms`，不是正式呼叫路徑的延遲；正式門檻在 [Ch 33](./33-launch-gates-monitoring.md) 重量後再定。
- **每月預算**：用中間檔編列，**失敗處理成本和模型成本分開追**。

護欄的參考值有一個保存期限。這一章用的是 16 筆預約的稀疏行事曆，到 Part 7 會換成密集行事曆：

```bash
python3 -c "
import json
for f in ['data/calendar.json', 'data/calendar_dense.json']:
    print(f, len(json.load(open(f))['bookings']), '筆預約')
"; wc -c data/calendar.json data/calendar_dense.json
```

```
data/calendar.json 16 筆預約
data/calendar_dense.json 168 筆預約
    2028 data/calendar.json
   19341 data/calendar_dense.json
   21369 total
```

v0 的情境把所有已存在預約逐筆列給模型，行事曆大了將近十倍，每次呼叫的輸入 token 會跟著變多，$0.00123 這個參考值就不再適用。**情境變長，成本會跟著變**；到時候要用同一份行事曆重量參考值，而不是拿這一章的數字去比。

## 對比與取捨

| 做法 | 回答得了 | 回答不了 | 什麼時候夠用 |
|---|---|---|---|
| 看一次呼叫的 `total_cost_usd` | 這次花了多少 | 做錯的成本、失敗要人收拾的成本 | 確認數量級 |
| 每次嘗試成本 `c` | 帳單會長多大 | 哪個模型划算 | 編模型費預算 |
| 每次成功成本（只算模型） | 失敗攤進來後的模型費 | 人的成本；誤以為可以靠重試補 | 兩個模型失敗都很少時 |
| 每次成功成本（含失敗處理） | 這個功能每做成一件事的總成本 | `r` 準不準（它是假設） | PRD、選模型、每月預算 |
| 損益兩平分析 | 貴的模型要多準才值得 | 實測樣本小時誰真的比較準 | 決定要不要花錢測更大的模型 |

為什麼不直接選「看起來比較聰明」的 Sonnet？因為在我們的資料裡它沒有少錯，錯的那幾題是規格缺口，錢買不到。為什麼不只看單價選 Haiku 就好？因為單價差 13 倍這件事，在失敗處理成本面前不重要：真正決定選擇的是失敗率，單價只在失敗率接近時才起作用。

## 踩雷集錦

1. **把 20/20 寫成「成功率 100%」**：cost_20 是刻意挑出 v0 做得對的請求，量的是單價。就算不是刻意挑的，20/20 的 95% 失敗率上界也有約 0.16。
2. **用 17/20 對 16/20 下「Haiku 比較準」的結論**：兩個 Wilson 區間幾乎完全重疊，差的是 1 題。能說的只有「Sonnet 沒有比較準」。
3. **以為換大模型能修好所有失敗**：K31–K33 是 prompt 裡根本沒寫的規則，兩個模型都錯。先分清「規格缺口」和「模型自己的錯」，再談換模型。
4. **把 `total_cost_usd` 當正式產品的單價**：它是 `claude -p` 的等值金額，凍結檔裡看得到它含一筆 Claude Code 自己的附帶 Haiku 呼叫與快取寫入的加價（正式路徑會不會有這些，要等工程實際量）；用訂閱登入時根本沒有逐次計費。當上界用，不要當報價。
5. **只算模型、忘了人**：每筆失敗 $0.50 的假設一放進去，模型成本就變成零頭。漏掉 `r` 的成本模型，會讓你把力氣花在省模型錢這個最不重要的地方。
6. **拿稀疏行事曆量到的參考值去比密集情境**：輸入長度差一個量級，「成本翻倍」可能只是情境變長，不是 prompt 退步。

## 進階：再往深一層

**逐筆拆開 Haiku 的成本。** 下面這段用 Haiku 的價目加上兩個倍率（1 小時快取寫入 2 倍、快取讀取 0.1 倍）重算每一筆，並用 `usage` 拆出主呼叫。倍率是從凍結檔倒推的，40 筆 Haiku 呼叫重算結果和 `total_cost_usd` 逐筆相同；正式倍率以官方 Pricing 頁的 Prompt caching 段為準。Sonnet 的快取讀取用這組倍率重算會差一點點，所以這段只跑 Haiku：

```bash
uv run python - runs/cost_v0_haiku runs/costhard_v0_haiku <<'EOF'
import json, pathlib, statistics as st, sys
IN, OUT = 0.10, 0.50                         # Haiku 5.5 每百萬 token（以 2026-11 官方價目為準）
W1H, READ = 2.0, 0.1                         # 1 小時快取寫入、快取讀取相對輸入單價的倍率（從凍結檔倒推）
price = lambda i, o, w, r: (i * IN + o * OUT + w * IN * W1H + r * IN * READ) / 1e6
for run in sys.argv[1:]:
    tot, main, diff = [], [], []
    for p in sorted(pathlib.Path(run, "raw").glob("*.json")):
        d = json.loads(p.read_text()); u = d["usage"]; m = d["modelUsage"]["claude-haiku-5-5"]
        allc = price(m["inputTokens"], m["outputTokens"], m["cacheCreationEphemeral1hInputTokens"], m["cacheReadInputTokens"])
        mainc = price(u["input_tokens"], u["output_tokens"], u["cache_creation_input_tokens"], u["cache_read_input_tokens"])
        tot.append(d["total_cost_usd"]); main.append(mainc); diff.append(abs(allc - d["total_cost_usd"]))
    print(f"{run}: total_cost_usd 平均 {st.mean(tot):.5f}｜重算最大誤差 {max(diff):.1e}｜主呼叫 {st.mean(main):.5f}｜其他 {st.mean(tot) - st.mean(main):.5f}（{1 - st.mean(main) / st.mean(tot):.0%}）")
EOF
```

```
runs/cost_v0_haiku: total_cost_usd 平均 0.00085｜重算最大誤差 2.2e-19｜主呼叫 0.00061｜其他 0.00024（28%）
runs/costhard_v0_haiku: total_cost_usd 平均 0.00104｜重算最大誤差 2.2e-19｜主呼叫 0.00075｜其他 0.00030（28%）
```

Haiku 每次嘗試的成本約有 28% 不是主呼叫花的。主呼叫裡還有快取寫入的加價：同一個主呼叫，如果輸入照一般單價算，就是前面粗算的 $0.00050。正式產品要不要用 prompt caching，是工程的取捨（[harness Ch 37](../harness_engineering/37-cost-latency-optimization.md) 的「一、省成本槓桿一：prompt caching（最高槓桿，幾乎必做）」）。

**樣本要多大才分得出兩個模型？** 17/20 對 16/20 分不出來。要估計需要多少題，先決定「差多少才值得換模型」：第四節算出 Sonnet 失敗率要低於 0.1294 才打平，和 Haiku 的 0.15 只差約兩個百分點；而第二節 17/20 的 Wilson 區間寬約 0.3，比這個差距寬十幾倍。這個結論本身就是決策資訊：**在補完規格之前，花錢比較兩個模型不划算。** Ch 32 會教同一批題目上兩版本的配對比較。

**批次與非同步。** 這個功能是使用者在畫面前等的，不能用 Batch API（官方 Pricing 頁寫 50% 折扣）；但 Part 7 的評測呼叫可以。區分「使用者在等」與「沒人在等」的呼叫，是另一個省錢的槓桿。

## 動手練習

1. 把 `--review-usd` 改成 0.1 和 2.0，各跑一次 `cost.py`，對照 `cost_model.json` 的敏感度表，確認兩邊一致。
2. 把每月推估的「每筆預約呼叫次數」從 1.5 改成 2.0（追問變多），手算中間檔 Haiku 難題的模型成本與失敗處理成本。提示：嘗試數 = 2097.7 × 0.25 × 2.0。
3. 讀 `runs/costhard_v0_haiku/results.jsonl` 裡 K32 的完整輸出，數它一次問了幾個問題，想一想：這一筆如果在 PRD 裡算「失敗」，處理成本 `r` 會比 $0.50 高還是低？為什麼？
4. 用本章的公式算 PoC run：`uv run python scripts/cost.py runs/poc_v0 --review-usd 0.5`，和難題組比較每次成功成本。

## 本章重點整理

- PRD 要的是**每次成功任務成本** `(c + r·f) / (1 − f)`，不是一次呼叫的帳單；失敗的那幾次也付了錢，而且還有人要收拾。
- cost_20 的 20/20 是設計出來的；17/20 對 16/20 分不出誰比較準。小樣本的成功率要附區間。
- 難題上兩個模型的失敗多半是**規格缺口**（P1、週期性、R4 沒寫進 v0 prompt），換大模型修不好；修法是補規格與後端檢查。
- `total_cost_usd` 是 `claude -p` 的等值金額，含 Claude Code 的附帶呼叫與快取寫入加價，當上界用。
- 實測資料上沒有損益兩平點；Sonnet 要划算，失敗率得低於 0.1294（每筆失敗 $0.50 的假設下）。判斷標準是失敗率乘上失敗處理成本，不是單價。
- 每月模型費是零頭，失敗處理是它的幾十倍：先讓失敗不需要人，再降失敗率，最後才是單價。

## 自我檢核

- [ ] 不看本章，寫出每次成功成本的公式，並用三句話推導它。
- [ ] 財務問「Haiku 一次才 $0.00085，為什麼預算要編 $60 一個月？」，你會怎麼回答？
- [ ] 同事說「難題上 Sonnet 也錯 4 題，大模型沒用」。這句話哪裡對、哪裡錯？
- [ ] 說出兩個理由，解釋為什麼價目差 20 倍、實測每次嘗試只差 13 倍。
- [ ] 在什麼條件下，你會在 PRD 裡改用比較貴的模型？把條件寫成一句可以用測試集檢查的話。
- [ ] 想一個你自己產品裡的 AI 功能：它的 `r` 是誰付的？大約多少？你有量過嗎？

## 延伸閱讀

- **[Pricing](https://platform.claude.com/docs/en/about-claude/pricing)** — Anthropic，Claude Platform Docs（持續更新）
  - **讀哪裡**：「Model pricing」表，以及「Feature-specific pricing」底下的「Prompt caching」「Batch processing」「Tool use pricing」。
  - **學到什麼**：本章單價的來源；快取寫入與讀取怎麼計價（對照進階一節倒推的倍率）；為什麼帶 schema 的呼叫輸入 token 會變多。引用價格時寫「以 2026-11 官方價目為準」。
  - **前提知識**：知道 token 是什麼。
- **[Choosing the right model](https://platform.claude.com/docs/en/about-claude/models/choosing-a-model)** — Anthropic，Claude Platform Docs（持續更新）
  - **讀哪裡**：「Establish key criteria」、「Choose the best model to start with」的 efficiency-first 與 capability-first 兩條路、「Combine models」。
  - **學到什麼**：官方的選模型流程；拿來檢查本章「先用 Haiku，Sonnet 要多準才換」的決策是不是 efficiency-first 的一個實例。
  - **前提知識**：無。
- **[Interval Estimation for a Binomial Proportion](https://doi.org/10.1214/ss/1009213286)** — Brown、Cai、DasGupta，Statistical Science 16(2)（2001）
  - **讀哪裡**：摘要：n 小時建議 Wilson 或等尾 Jeffreys 區間。全文要從出版社頁取得（課程查證時只核對到書目與摘要）。
  - **學到什麼**：為什麼 20 筆樣本的成功率不能用 `p ± 1.96·sqrt(p(1−p)/n)`；本章第二節 Wilson 區間的依據。
  - **前提知識**：二項分布、信賴區間的定義。
- **[AI Engineering: Building Applications with Foundation Models](https://github.com/chiphuyen/aie-book)** — Chip Huyen，O'Reilly（2025）
  - **讀哪裡**：第 4 章的 Cost and Latency（第 177 頁）。
  - **學到什麼**：把成本與延遲放進評測流程的一般框架；本章是它在單一功能上的具體算例。資源庫說明本書有繁體中文版。
  - **前提知識**：知道 LLM 的基本用法。
- **[SaaS Metrics 2.0 – A Guide to Measuring and Improving what Matters](https://www.forentrepreneurs.com/saas-metrics-2/)** — David Skok，For Entrepreneurs（2013，頁面標示 2026-06-18 更新）
  - **讀哪裡**：「A Powerful Tool: Unit Economics」、「Is your SaaS business viable?」。
  - **學到什麼**：單位經濟（unit economics）的基本算式。會議室預約是 SaaS，AI 功能的每次成功成本最後要放進每個客戶的毛利裡看，Ch 26 的一頁商業提案會用到。
  - **前提知識**：無。

成本回答了「這個功能付不付得起」。下一個問題是「這個功能能把什麼送給模型」：v0 的情境把每一筆預約的預約人姓名都送出去了；K32 的使用者沒提到任何人，兩個模型的回覆卻都說出 12/15 那個時段是 Bob 訂的。

→ [Ch 10 — 資料分級：這個功能能把什麼送給模型](./10-data-classification.md)

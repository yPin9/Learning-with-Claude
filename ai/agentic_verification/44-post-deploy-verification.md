# Ch 44 — 上線後驗證：feature flag、canary、shadow traffic

> **目標**：知道「上線」本身也是一層驗證：會寫一個最小的 feature flag（依使用者黏著分桶、漸進放量、kill switch、設定壞掉時退回安全預設）；會用 shadow proxy 把同一批請求同時送給舊版與候選版，用**規格**而不是新版程式來分類差異（預期的修正、規格允許的不同答案、非預期回歸）；會寫一個 canary 判定器，從錯誤率、延遲與差異給出 promote / hold / rollback；說得出 canary 為什麼看不到「金額算錯」這種靜默錯誤，以及 agent 寫的變更該走哪條上線路徑。

> **環境**：Python 3.13.16（標準函式庫 `http.server`、`ast`、`hashlib`）、Hypothesis 6.170.35、pytest 9.2.0，macOS 26.6 arm64，2026-12-10 實跑。範例在 [`lab/ch44/`](./lab/ch44/)，`bash lab/ch44/run.sh` 自己啟動、自己關閉所有服務（三個 port 預設 18441–18443，啟動前用 `lsof` 檢查；可用 `OLD_PORT`/`NEW_PORT`/`PROXY_PORT` 覆寫），約 35 秒。下文「第 N 節」指 `run.sh` 的段落。請求集合、分類計數、分桶結果每次相同；毫秒數與延遲比值每次不同。**未實測**：真正的 canary 基礎設施（負載平衡器分流、多台機器、Kayenta/Spinnaker、真實流量）。本機的替代品是一支 proxy 加兩三個 `tabsplit` API 行程，差異在本章末段說明。本章沒有呼叫任何 agent，花費 US$0。

## 為什麼需要這個？

前面四十三章在合併前盡量把錯抓乾淨。但每一層都有共同的極限：**它只能驗它看得到的輸入、它寫得出來的規格。** Ch 14 把覆蓋率補到 100% 仍有 B1、B5；Ch 15 的 property 只在產生器碰得到的區域有效；Ch 20 的差分要有參考實作。真實流量的形狀——有人在表單裡多打一個空白、退款比你想的多、某個幣別突然熱門——在測試裡通常不存在。

所以上線不是「驗證結束」，而是**最後一個、也是最貴的實驗**。這個實驗可以設計：讓多少人暴露在新版下（曝光）、拿什麼當對照（比較）、看到壞訊號時多快退回（回滾）。這章的三個工具各管一塊：

- **feature flag**：控制曝光，以及一鍵關掉的 kill switch。
- **canary**：一小群人先用新版，和同時間的對照組比指標。
- **shadow traffic**：新版收到真實請求的副本、回應丟掉不給使用者，只拿來和舊版比對。它就是 [Ch 20](./20-differential-testing.md) 的差分測試搬到線上。

agent 讓這件事更急。agent 一天能產出的變更比人多，每個都通過了它自己跑的測試；如果上線策略只有「全量部署、出事再說」，每個漏網的錯都直接打到所有使用者。本章的實驗會給出一個具體例子：一個 10 個測試全綠、錯誤率 0、延遲正常的版本，在 10% canary 裡被判 PROMOTE，而它對退款算錯了錢。

> 「自主程度要靠證據一格一格放」在 [harness_engineering Ch 42 — 漸進式落地](../harness_engineering/42-gradual-rollout-trust.md) 講過：那裡的影子模式（L0）是讓 **agent 本身**跑但不生效。本章對象不同：被影子化的是 **agent 寫出來的程式碼**。feature flag 在 trunk-based 開發裡的角色見 [dev_tools/open_source Ch 22](../../dev_tools/open_source/22-branching-models.md)；把上線條件寫成門檻表的做法見 [ai_pm Ch 33](../ai_pm/33-launch-gates-monitoring.md)。

## 先建立直覺

三種做法其實在回答兩個獨立的問題：**誰看到新版的回應**（曝光），以及**拿什麼和新版比**（對照）。

```
                      誰看到新版的回應？
                 沒有人（0%）          一部分人           所有人
拿什麼比？     ┌──────────────────┬─────────────────┬─────────────────┐
同一個請求、   │ shadow traffic   │ canary + mirror │                 │
兩版各答一次   │ （成對：逐筆比答案）│ （本章沒做）      │                 │
               ├──────────────────┼─────────────────┼─────────────────┤
同時間、不同   │                  │ canary          │                 │
的人（分臂）   │                  │ （只能比統計量）  │                 │
               ├──────────────────┼─────────────────┼─────────────────┤
上線前 vs 後   │                  │                 │ 全量部署 / 藍綠   │
               │                  │                 │ （before/after）│
               └──────────────────┴─────────────────┴─────────────────┘
                  ▲ feature flag 控制「往右走多少」，kill switch 一鍵回到最左欄
```

越往右，使用者承擔的風險越大；越往下，比較越粗糙。shadow 在左上角：零曝光、比較最精細（同一個請求、兩個答案），代價是要多跑一份服務、而且只能用在可以重放的請求上。canary 在中間：真的有人用到新版，比較的是兩群人的錯誤率和延遲——**它看不到每一筆的答案對不對**，這是本章最重要的一點。

## 歷史：四個做法從哪裡來

- **藍綠部署（blue-green）**：Martin Fowler 的 bliki 描述為兩套「as identical as possible」的正式環境，一套上線、一套準備下一版；切換靠路由，「if anything goes wrong you switch the router back to your blue environment」。他把命名歸給 Daniel Terhorst-North 與 Jez Humble。藍綠解決的是**切換與回滾的速度**，不是驗證：切過去那一刻所有人同時暴露。
- **canary**：Google SRE Workbook 第 16 章（Alec Warner、Štěpán Davidovič 等）的定義是「a partial and time-limited deployment of a change in a service and its evaluation」。重點在 *evaluation*，而且要和**同時間的對照組**比：「Because time is one of the biggest sources of change in observed metrics, it is difficult to assess degradation of performance with before/after evaluation.」Netflix 的 Kayenta 文章記錄了從人工到自動的演進：早期工程師要「several hours spent staring at graphs」，一週只能部署一兩次；2018 年和 Google 開源的 Kayenta 把比較自動化，文章當時寫它處理了 Netflix 約 30% 的 canary 判定、平均每天 200 次。
- **shadow / teeing**：SRE Workbook 同一章把它叫 traffic teeing：正式系統服務使用者，canary「serves the copy and discards the responses. You might even compare the canary responses to the actual responses」。Twitter 的 Diffy（介紹文章發表於 2015 年）把它做成 proxy：同時送給候選版、舊版、**另一台舊版**，用兩台舊版之間的差異估計雜訊。GitHub 的 Scientist 是行程內的版本：`use` 區塊是 control、`try` 是 candidate，「`experiment.run` will always return whatever the `use` block returns」。
- **feature flag**：Pete Hodgson 在 martinfowler.com 的〈Feature Toggles〉（2016 年起連載，2017 年定稿）把開關分成四類，並把機制拆成 toggle point（程式裡分岔的地方）、toggle router（決定走哪邊）、toggle context（例如使用者是誰）、toggle configuration。

## 實驗設定：五個版本、三種流量

[`versions.py`](./lab/ch44/versions.py) 從凍結的 `lab/tabsplit` 複製出五份到 `/tmp/av-scratch/ch44/versions/`，每個修改都是錨定字串替換（錨點不唯一就中止）：

| 版本 | 內容 | 角色 |
|---|---|---|
| v1 | 原版副本，B1、B9 都在 | 線上舊版 |
| v2 | 修 B1（沿用 Ch 16 `fixes.py` 的最大餘數法）＋修 B9（`ast` 白名單取代 `eval`） | agent 送來的修正 |
| v2b | v2 再修一個 shadow 找到的回歸 | 修正的修正 |
| v3 | v2b，但 `allocate` 被改寫成 float + `int()` 版的最大餘數法 | 刻意引入的回歸 |
| v4 | v2b，每個請求多睡 20 ms | 刻意引入的效能回歸（模擬多打一次下游） |

B1 沿用 Ch 16 的修法是安全的：Ch 31 指出 `fixes.py` 的精度邊界在 B2（超過 28 位有效數字）與 B3（`prec=100`），B1 的修法全是整數運算，本章也沒有用它的 B2/B3 修法。B9 的修法要保留 `api.py` docstring 承諾的 `"1/2*2"` 這種算式，所以不能改成 `int()`：

> **語法速讀（Python）**：`ast.parse(text, mode="eval")` 把字串解析成一棵運算式語法樹，但**不執行**它。`isinstance(node, ast.Constant)` 判斷節點是不是常數，`ast.BinOp` 是二元運算（`left op right`），`ast.UnaryOp` 是一元運算（例如負號）。`_OPS[type(node.op)]` 用節點的運算子型別查表，`operator.truediv` 就是 `/`。巢狀的 `def ev` 是遞迴走訪這棵樹的內部函式；任何不在白名單裡的節點都 `raise ValueError`。

```python
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def safe_arith(text: str) -> float:
    """只允許數字常數與 + - * /（取代 eval，修 B9）。"""

    def ev(node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -ev(node.operand)
        raise ValueError(f"unsupported weight expression: {text!r}")

    return ev(ast.parse(text, mode="eval").body)
```

刻意用 `truediv`（浮點除法）而不是 `Fraction`：重寫的目標是「拿掉 `eval`、其他行為不變」。`eval("1/49*49")` 是 `0.9999999999999999`，`int()` 後權重變 0——這是原版的怪行為，`Fraction` 會把它改成 1。第 1 節：五個版本都通過 `tabsplit` 原本的 10 個測試（`v1 10 passed` … `v4 10 passed`）。**CI 綠燈分不出這五個版本。**

重放的請求由 [`corpus.py`](./lab/ch44/corpus.py) 用固定 seed 產生，第 2 節：

```
共 710 筆： {'normal': 400, 'pbt': 300, 'probe': 10}
normal：退款 30 筆；權重帶前後空白 45 筆；含算式 1/2*2 48 筆
超出權重文法（數字、空白、+-*/().）的請求： {'probe': 2}
```

- `normal` 是**合成的**正常流量：聚餐帳單的金額分布、2–6 人、多數權重是 `"1"`。兩個比例是我們的假設，不是量測：約 5% 是退款（負金額），約 3% 的權重字串前後帶空白（表單沒 trim）。你的真實流量會不一樣，這正是 shadow 要用真實流量的原因。
- `pbt` 沿用 Ch 15/16 產生器的值域（`minor` ∈ [-10^6, 10^6]、四種幣別、1–8 人、權重 0–5），但用 `random.Random(15)` 產生而不是 Hypothesis 本身：重放情境要一份固定的請求清單，用不到縮小。其中 1/6 的金額是 Ch 16 `DEC_TEXT` 形狀（最多 5 位小數），會碰到 B2。
- `probe` 是 10 筆手寫：B1、B2、B8 的重現輸入，權重 0、全 0，兩個 B9 探針（`len('abc')` 這類無害、結果固定的運算式），以及 `1/49*49`。

## Feature flag：最小的 toggle router

[`flags.py`](./lab/ch44/flags.py) 的核心是三個函式（`load`、`bucket`、`use_new`），合計不到三十行，做三件事：讀設定、分桶、決定走哪一版。設定檔每個請求都重讀，改檔就生效：

> **語法速讀（JSON）**：`{...}` 是物件（鍵值對），鍵一定是雙引號字串；`50` 是數字、`"50"` 是字串，兩者不同；`true`/`false` 是布林值。JSON 不允許結尾多一個逗號，也沒有註解。

```json
{"split_v2": {"percent": 10, "kill": false, "mirror": false}}
```

```python
def bucket(flag: str, user: str) -> int:
    """0–99，同一個 (flag, user) 永遠同一個值。"""
    return int.from_bytes(hashlib.sha256(f"{flag}:{user}".encode()).digest()[:8], "big") % 100


def use_new(cfg: dict, flag: str, user: str) -> bool:
    return not cfg["kill"] and bucket(flag, user) < cfg["percent"]
```

三個設計決定，第 3 節的輸出逐一驗證：

```
percent= 5:   9/200 人走新版
percent=25:  49/200 人走新版；前一階段的人全部還在：True
percent=50: 111/200 人走新版；前一階段的人全部還在：True
另一個 flag 的 25% 和 split_v2 的 25% 重疊：15 人（49 人中）
{"split_v2": {"percent": 50, "kill": true}}    -> percent=50 kill=True  (ok)
{"split_v2": {"percent": "50"}}                -> percent=0 kill=False  (invalid config for 'split_v2': {'percent': '50'})
{"split_v2": {"percent": 50,                   -> percent=0 kill=False  (JSONDecodeError: Expecting property name enclosed in double quotes: line 1 column 29 (char 28))
```

1. **黏著且單調**：同一個人永遠同一桶，放量從 5% 到 25% 時，原本那 9 人都還在新版。若每個請求擲骰子，同一個人一下新版一下舊版，錯誤無法歸因到人，使用者也會看到前後矛盾的結果。分桶用 `hashlib.sha256` 而不是內建 `hash()`：後者對字串每個行程隨機加鹽，重啟就換桶。（200 人的 5% 得到 9 人而不是 10 人：雜湊分桶只在大量使用者時逼近設定的比例。）
2. **flag 名稱一起雜湊**：否則每個 flag 的 25% 都是同一批人，他們會承擔所有實驗的風險。實測兩個 flag 的 25% 重疊 15/49 人；完全獨立時期望約 12 人，同一批人的話會是 49 人。
3. **壞設定退回安全預設**：型別錯（`"50"` 字串）或 JSON 壞掉，一律全走舊版、不鏡像，並回報原因。反過來的設計（解析失敗就沿用上一次的值、或預設全開）會讓一次手滑變成全量上線。

Hodgson 文中的團隊做的正是這件事：讓 Toggle Router 依 Toggle Context（通常代表發出請求的使用者）做 per-request 決定，用來做 Canary Release——「exposed to a randomly selected cohort of users」。歸到他的四類時，這個 flag 介於 **release toggle**（讓未驗證的路徑以「latent code which may never be turned on」上線，但他說 release toggle 的決定通常很靜態）與 **ops toggle** 之間，這是我們的歸類；他把長壽的 ops toggle 稱作「manually-managed Circuit Breaker」。本章的 flag 放在 proxy 裡決定路由，屬於他說的「Toggles at the edge」；放在程式碼裡（`if use_new(...): 新演算法 else: 舊演算法`）是同一套機制、不同的 toggle point。他也提醒：「Savvy teams view the Feature Toggles in their codebase as inventory which comes with a carrying cost」——每個 flag 都是一個要測兩種組合、遲早要拆掉的分岔。

## Shadow traffic：線上版的差分

[`proxy.py`](./lab/ch44/proxy.py) 是一支 `ThreadingHTTPServer`。每個請求：讀 flag → 依 `X-User` 決定服務的那一版 → `mirror` 開著就並行送兩邊、各自計時 → **只把服務那一版的回應給客戶端** → 兩邊的狀態、解析後的 body、毫秒數寫一行 JSONL：

```python
        cfg, why = flags.load(self.server.flags_path, FLAG)
        served = "new" if flags.use_new(cfg, FLAG, user) else "old"
        ports = {"old": self.server.old, "new": self.server.new}
        targets = ["old", "new"] if cfg["mirror"] else [served]
        futs = {side: POOL.submit(call, ports[side], self.path, raw) for side in targets}
        results = {side: f.result() for side, f in futs.items()}
```

「沒有回應」也要記成一種回應。`tabsplit` 的 `http.server` 在 handler 丟例外時直接關連線，`call()` 把 `RemoteDisconnected` 記成 `"drop"`；比對用解析後的 JSON，不比位元組（鍵的順序、空白不該算差異）。

起服務的那段 shell 要小心 PID：

> **語法速讀（shell）**：`cmd &` 把指令丟到背景，`$!` 是**最近一個背景程序**的 PID；`PIDS+=("$!")` 把它加進陣列。`VAR=值 cmd` 只對這一個指令設定環境變數。`trap cleanup EXIT` 讓腳本結束時執行 `cleanup`；`trap '...; exit 130' INT TERM` 讓 Ctrl-C 或被終止時清完就離開（只寫 `cleanup` 的話，清完會繼續往下跑）。`kill "$p"` 送 SIGTERM，`kill -0 "$p"` 不送訊號、只檢查程序還在不在，`wait "$p"` 等它真的結束。`lsof -iTCP:"$p" -sTCP:LISTEN` 列出在該 port 上聽的程序，有輸出就代表被占用。

```bash
cleanup() { for p in "${PIDS[@]:-}"; do [ -n "$p" ] && kill "$p" 2>/dev/null && wait "$p" 2>/dev/null; done; PIDS=(); }
trap cleanup EXIT
trap 'cleanup; exit 130' INT TERM
alive() { kill -0 "$1" 2>/dev/null || { echo "自己的程序 $1 沒活著，port $2 上的是別人：中止" >&2; exit 2; }; }
start_api() { TABSPLIT_PORT="$3" PYTHONPATH="$S/versions/$2/src" python -m tabsplit.api 2>>"$S/logs/$1.err" &
  PIDS+=("$!"); wait_port "$3"; alive "$!" "$3"; }
```

伺服器一定要直接用 `&` 啟動。寫成 `python -m tabsplit.api | tee log &` 的話，`$!` 是管線最後一個指令 `tee` 的 PID（實測 bash：`sleep 31 | cat &` 的 `$!` 是 `cat`，kill 它之後 `sleep` 還在跑），殺掉它伺服器還活著、port 一直被占著。也不要用 `pkill -f tabsplit.api` 收尾：同一台機器上別人的同名程序會一起被殺。`wait_port` 輪詢到 port 能連線為止，不用固定的 `sleep`；`alive` 是寫這章時補上的：第一次執行時，預設的 8745 在我們用 `lsof` 檢查過之後被另一個 Python 程序占走。這時自己的伺服器綁不上 port、立刻結束，`wait_port` 卻因為**別人**在聽而成功，接下來的 B9 探針就會送到別人的服務上。所以 port 通了之後還要確認自己的 PID 活著。

### 先跑 A/A：量雜訊

比新舊之前，先讓 v1 和另一個 v1 比（第 4 節）。這是 Diffy「primary vs secondary」的想法：兩邊程式相同，任何差異都是雜訊（時間戳、亂數、快取）。

```
replayed 710: old/200=707, old/502=3
類別                合計  normal     pbt   probe   預期？
same             710     400     300      10
一致、但兩邊都違反規格（shadow 看不見）： {'B2': 27, 'fairness': 252}
...
  延遲       pass      中位數 基準 0.61 ms  候選 0.58 ms  比值 0.95
...
判定：PROMOTE
```

0 差異，`tabsplit` 是確定性的。如果你的服務 A/A 就有 3% 不一致，那 A/B 的 3% 什麼都說明不了——先正規化掉雜訊欄位再談。延遲比值 0.95 是本機迴路在當時負載下的抖動幅度，判定器的延遲門檻要比它寬得多。`old/502=3` 是 3 個讓舊版當掉的探針（Infinity、sNaN、權重全 0），客戶端從 proxy 收到 502。

第二行要記住：**252 筆 B1 的不公平、27 筆 B2 的截斷，兩邊答案一模一樣，shadow 完全看不見。** 這和 Ch 20 的 `split_bigint` 是同一件事。

### v1 對 v2：修正版帶著回歸

flag 設成 `{"percent": 0, "mirror": true}`：所有人仍由 v1 服務，v2 收到副本（第 5 節）：

```
類別                合計  normal     pbt   probe   預期？
same             319     195     119       5
fix              236     147      87       2   預期
legal            115      37      77       1   預期
b9-reject          2       0       0       2   預期
regress-avail     21      21       0       0   非預期
both-bad          17       0      17       0   非預期
  例 regress-avail: {"amount": "21.35", "currency": "USD", "weights": {"dave": " 1", "bob": "1"}}
       old={'dave': '10.68 USD', 'bob': '10.67 USD'}  new=drop
...
  錯誤率      rollback  基準 3/710 [0.001,0.012]  候選 26/710 [0.025,0.053]
  差異       rollback  不一致 391/710；回歸 21；名單外待人看 17
判定：ROLLBACK
```

21 筆 `regress-avail` 全來自 normal 流量：權重寫成 `" 1"`，舊版的 `eval` 接受開頭空白，`ast.parse(" 1", mode="eval")` 丟 `IndentationError`（結尾空白 `"1 "` 沒事，所以 45 筆帶空白的請求裡只有開頭帶空白的 21 筆出事）（第 10 節：v2 的 stderr 有 21 個 `IndentationError`）。v2 的 10 個測試全過、Ch 15/16 的 property 也碰不到（產生器從不產生帶空白的權重）。這個回歸只有**長得像真實流量的輸入**才會觸發。修法是一行 `text.strip()`，就是 v2b。

注意差異總數：391/710 筆不一致，其中 236 筆是我們**想要**的修正。如果判定器用「不一致率 > 1% 就回滾」，正確的修正永遠上不了線。差異率本身沒有意義，要先分類。

## 底層機制：差異怎麼分類、誰當仲裁者

[`classify.py`](./lab/ch44/classify.py) 的仲裁者是**規格**：把 `allocate.py`、`money.py` docstring 的條款寫成判斷式，分別套在兩邊的回應上。不能拿新版當仲裁者——「新版和舊版不一樣，而新版是修正版，所以新版對」會把新版的每個回歸都吞成修正。

```
              一對回應 (old, new)
                     │
          狀態與 body 相同？ ──是──▶ same（但兩邊可能一起錯：A/A 的 252 筆）
                     │否
      ┌──────────────┼─────────────────────────┐
  兩邊都 200      舊 200、新失敗              其他
      │               │                         │
 nv = 新版違反的條款   權重字串超出宣告的文法？      新版 200 且違規 → regress-money
 ov = 舊版違反的條款   ├─是 → b9-reject（預期）     其餘 → other
      │               └─否 → regress-avail
 ├─ nv 空、ov 非空 → fix（預期：舊錯新對）
 ├─ nv 空、ov 空   → legal（規格允許多種答案）
 ├─ nv ⊄ ov       → regress-money（新版多了舊版沒有的違規）
 └─ nv ⊆ ov       → both-bad；全在 --known 名單 → known
```

```python
    if o["status"] == 200 and n["status"] == 200:
        ov, nv = violations(req, o["body"]), violations(req, n["body"])
        if not nv:
            return "fix" if ov else "legal"
        if not nv <= ov:
            return "regress-money"                      # 新版多出舊版沒有的違規
        return "known" if nv <= known else "both-bad"
```

`violations()` 檢查四件事：金額小數位數超過幣別仍回 200（B2）、總和不等於金額（規格 1）、權重字串相同的人差超過 1（規格 2、3）、參與者對不上。「權重字串相同」是保守的寫法：`"1"` 和 `"1/2*2"` 的權重其實相同，但分在不同組，寧可少抓也不誤報。

`nv ⊄ ov` 這條是寫第一版時沒有的。第一版是「新版違規、舊版沒違規 → 回歸；兩邊都違規 → both-bad」，v3 的 134 筆回歸裡有 71 筆會落進 both-bad：舊版在那些輸入上本來就錯（B1 不公平），新版錯得不一樣（總和不對）。結果會從 ROLLBACK 降成 HOLD。**回歸最容易藏在舊版本來就錯的地方**，比較違規的種類，不是只看「有沒有違規」。

`legal` 是 [Ch 27](./27-verus-lean-spec-hacking.md) 說的弱規格：`903249 JPY` 按 `[3, 5]` 分，舊版給 `[338719, 564530]`、新版給 `[338718, 564531]`，docstring 三條都滿足。B1 的修正本來就會移動零頭，所以這次變更的宣告裡把 `legal` 列為允許；換一個不該動到分配的變更（例如只改日誌格式），`legal` 就該是 HOLD。

## promote、hold、rollback

[`judge.py`](./lab/ch44/judge.py) 是本章自訂的政策，每個指標各給 pass / hold / rollback，取最嚴重的：

| 指標 | 怎麼算 | hold | rollback |
|---|---|---|---|
| 樣本量 | 每一臂的請求數 | 任一臂 < 30 | — |
| 錯誤率 | drop、timeout、5xx；兩臂各算 Wilson 95% 區間（[Ch 40](./40-statistics-under-nondeterminism.md) 的 `passk.py`） | 候選點估計 > 基準上界 | 候選下界 > 基準上界 |
| 延遲 | 兩臂中位數比值；差距 < 2 ms 一律 pass | 比值 > 1.5 | 比值 > 3.0 |
| 差異 | 只有 shadow 有：分類結果 | 名單外的差異 ≥ 1 | `regress-*` ≥ 1（金額零容忍） |

門檻是為這個 lab 挑的：2 ms 的地板來自 A/A 的抖動（中位數 0.5–1 ms），1.5/3.0 是刻意留寬的值，不是業界標準。

**v2b（第 6 節）**：`regress-avail` 消失，剩 17 筆 `both-bad`，判定 HOLD。人看那 17 筆：全是 pbt 產生的多位小數金額（例：`-541611.420` JPY），兩邊都違反 B2（應該拒絕卻回 200），v2b 只是把零頭給了不同的人。B2 是既有 bug、不是這次變更的責任，把它列入已知名單：

```
== 人看過 both-bad 那幾筆、確認是既有的 B2 之後：--known B2
  差異       pass      不一致 382/710；回歸 0；名單外待人看 0；已知 17
判定：PROMOTE
== 同上，但不允許 legal（規格允許的不同答案）自動通過
  差異       hold      不一致 382/710；回歸 0；名單外待人看 118；已知 17
判定：HOLD
```

HOLD 不是失敗，是判定器把「我判斷不了」的部分交回給人，人做的決定（`--known B2`）留在紀錄裡。另外注意 v2b 的錯誤率 5/710 比基準的 3/710 高：多出來的 2 筆是**刻意的** B9 拒絕（v2b 拒絕時沿用原版「丟例外、斷線」的行為，沒有回 400）。在攻擊流量多的服務上，正確的修正也可能因此踩到錯誤率門檻；拒絕要回 4xx，錯誤率只算 5xx 與斷線，兩者才分得開。

**v3（第 7 節）**：

```
regress-money    134      22     111       1   非預期
regress-money 裡，舊版本來就違反規格（新版錯得不一樣）的：71
  例 regress-money: {"amount": "-2203", "currency": "JPY", "weights": {"dave": "1", "bob": "1"}}
       old={'dave': '-1101 JPY', 'bob': '-1102 JPY'}  new={'dave': '-1100 JPY', 'bob': '-1101 JPY'}
  錯誤率      pass      基準 3/710 [0.001,0.012]  候選 5/710 [0.003,0.016]
  延遲       pass      中位數 基準 0.66 ms  候選 0.62 ms  比值 0.94
  差異       rollback  不一致 402/710；回歸 134；名單外待人看 0；已知 9
判定：ROLLBACK
```

134 筆全是負金額、全是總和違規：`int()` 向零截斷，退款時零頭 `remainder` 變負數，`order[:remainder]` 變成「除了最後幾個人都 +1」，`-2203` 円分完只剩 `-2201`，憑空多出 2 円。錯誤率和延遲都是 pass，只有差異這一欄看得到。v3 也是 10 個測試全過；第 1 節另外把 Ch 15 的總和 property 跑在 v3 上，seed 0 縮出 `minor=-1, ws=[1, 1]`、`assert 1 == -1`——如果 CI 有跑 PBT（[Ch 41](./41-ci-layered-gates.md) 的 T2 層），v3 根本到不了上線這一步。shadow 是最後一張網，不是第一張。

## Canary：分臂比較，看不到答案對不對

把 flag 改成 `{"percent": 10, "mirror": false}`，這就是 canary：10% 的使用者由 v3 服務，其他人由 v1 服務，沒有副本、沒有成對比較。只送 normal 流量（canary 看到的就是正式流量，第 8 節）：

```
replayed 400: new/200=39, old/200=361
模式：canary（分臂，各自只看到自己的請求）；基準 361 筆、候選 39 筆
  樣本量      pass      >= 30
  錯誤率      pass      基準 0/361 [0.000,0.011]  候選 0/39 [0.000,0.090]
  延遲       pass      中位數 基準 0.52 ms  候選 0.64 ms  比值 1.24
  差異       n/a       canary 沒有成對回應，看不到「答案對不對」
判定：PROMOTE
  事後：由 old 服務 361 筆，其中違反規格的 200 回應 141 筆
  事後：由 new 服務 39 筆，其中違反規格的 200 回應 1 筆
```

最後兩行是事後分析，判定器不知道。v3 被 PROMOTE，而 canary 那 39 個使用者裡唯一一筆退款（`-32.56` USD 分 5 人）拿到的總和是 `-32.51`（4 人各 `-6.50`、1 人 `-6.51`），少了 0.05。這不是判定器寫得不好：canary 的資料是每一臂的**統計量**，回 200、速度正常的錯誤答案在統計量裡和正確答案長得一樣。兩個數字還值得多看一眼：

- 退款只占 normal 的 30/400，10% 的 canary 只分到 1 筆。罕見路徑上的回歸，canary 要很大的樣本或很長的時間才會碰到；SRE Workbook 也說 canary 要「sizeable and last long enough to be representative」。
- 舊版那一臂 361 筆裡有 141 筆違反規格（B1）。canary 拿「現在線上的樣子」當基準，線上本來就錯的地方，候選版錯得一樣也是 pass。

換成 v4（每請求 +20 ms），曝光 25%、前 300 筆（第 9 節）：

```
replayed 300: new/200=71, old/200=229
  延遲       rollback  中位數 基準 0.68 ms  候選 26.09 ms  比值 38.48
判定：ROLLBACK
```

延遲這種「每個請求都變慢」的回歸，canary 抓得又快又準。canary 擅長的是**大量、看得見**的退化（錯誤、延遲、資源），不擅長**少量、靜默**的錯誤答案。

### Kayenta 怎麼判，和我們差在哪

Spinnaker 文件描述的 Kayenta 預設 judge（NetflixACAJudge）：每個指標用 Mann-Whitney U 檢定比較 canary 與 baseline 兩組時間序列，要「98% confident」而且信賴區間整個落在容忍帶（±0.25 × Hodges-Lehmann 估計值）之外，才分類為 High 或 Low；分數是 Pass 的指標占比（Nodata 不計），依群組加權平均；標成 critical 的指標超出門檻會「immediately sets the canary score to 0」。最後照 pass/marginal 門檻決定繼續、找人、或回滾。Netflix 還會**另外新開一組 baseline**（和正式版同一份程式，通常 3 台），不直接拿長期運作的正式叢集當對照，因為「comparing a newly created canary cluster to a long-lived production cluster could produce unreliable results」。

我們的判定器只取了骨架：逐指標分類、critical（金額零容忍）直接否決、留一個 hold 的中間帶。沒做的：Mann-Whitney U（venv 沒有 scipy，而且我們每一臂只有一組延遲樣本、不是時間序列）、新開 baseline（本機的 v1 本來就是剛啟動的）、多輪判定。

## Kill switch 與藍綠

v4 被判 ROLLBACK 後，第 9 節只改設定檔、不重啟任何程序：

```
== kill switch：改設定檔（不重啟任何程序），再送 normal 後 100 筆
replayed 100: old/200=100
== 藍綠切換：percent 100（全部走 v4 所在的 green），再切回 0
replayed 20: new/200=20
replayed 20: old/200=20
```

`kill: true` 之後 100 筆全部回到舊版。藍綠是同一支 proxy 的另一種用法：`percent` 一次從 0 跳到 100 就是切換，切回 0 就是 Fowler 說的「switch the router back」，前提是舊環境還活著。兩個邊界：本章的 kill switch 把流量切回**另一個部署**；Hodgson 的 kill switch 通常是同一個程式裡**關掉某個功能**（例如高負載時關掉推薦面板），回滾不需要舊版還在。另外，回滾只停止新的傷害：canary 期間那筆算錯的退款已經發生，要另外補救。

## agent 變更的上線策略

把 [Ch 5](./05-trust-model.md) 的風險分級延伸到上線這一步：

| 變更的性質 | 上線路徑 | 理由 |
|---|---|---|
| 碰金額、權限、資料寫入的核心邏輯（Ch 5 的 `money-core`） | 先 shadow（零曝光、逐筆分類），通過再 canary 小比例，最後放量 | 錯誤答案是靜默的，canary 的統計量看不到 |
| 宣稱「純重構」「行為不變」 | shadow，`allow` 只放 `same`（任何差異都是 hold） | 規格就是「和舊版一樣」，`==` 是正確的 oracle（Ch 20） |
| 效能、依賴升級、設定 | canary（錯誤率、延遲、資源），小比例、可自動回滾 | 退化是大量、看得見的 |
| 新功能 | 預設關閉的 release toggle，先開給內部使用者 | 沒有舊版可比，shadow 無從比較 |
| 有副作用的請求（寫入、扣款、寄信） | 不能直接 shadow；要隔離的寫入目標或冪等設計 | 鏡像一次就是做兩次 |

agent 的變更還有一個特性：它的**宣告**（「只修了 B1、B9」）可以直接變成判定器的 `--allow` 名單。宣告之外的任何差異都是 hold，正好對到 agent 最常見的毛病——順手改了沒被要求改的東西（v2 的空白回歸就是這種）。

## 在 tabsplit 上：抓到什麼、漏掉什麼

實測對象：`/split` API 的五個副本，710 筆重放請求。

| 編號 | 結果 | 條件與說明 |
|---|---|---|
| **B1** | **抓到（確認修正）** | v1 對 v2b：245 筆 `fix`。前提是手上有修好的版本；A/A 時 252 筆不公平兩邊一致，shadow 看不見。canary 也看不見（舊版那一臂 141 筆違規照樣 pass） |
| **B9** | **抓到（確認修正），只靠探針** | 2 筆 `b9-reject` 全來自手寫 probe；normal 流量 0 筆超出文法。也就是說，正常流量的 shadow 只驗證了「合法算式行為不變」（48 筆 `1/2*2`），**沒有驗證 B9 的修正本身**。另一面：鏡像攻擊流量會讓 shadow 那一版也執行一次 payload；修正前的版本若在 shadow 位置，就是在第二個環境再被打一次 |
| B2 | 漏（兩邊一樣錯） | v1、v2b 都截斷 `12.345`；不一致的 17 筆只因零頭位置不同而浮現，分類器的規格判斷式才認出是 B2。修好前，「差異」這個訊號本身看不到它 |
| B8 | 漏（兩邊一樣錯） | Infinity、sNaN 兩邊都斷線，分類為 `same`；錯誤率兩臂相同，判定器不會報 |
| B3、B4、B5、B6、B7 | 碰不到 | `/split` 不呼叫 `fx`、`settle`、`parse_line` |
| B10、B11、B12 | 碰不到 | 架構、依賴、測試檔，不是執行期行為 |

不在 B1–B12 的發現：v2 的開頭空白回歸（21 筆，只有 normal 流量觸發）、v3 的退款總和回歸（134 筆）、v4 的延遲。另有一個未編號的原版怪行為：權重 `"1/49*49"` 經 `eval` 是 0.999…，`int()` 後權重為 0（v2 刻意保留）。

## 對比與取捨

| 做法 | 能看到 | 看不到 | 成本與前提 | 適用 |
|---|---|---|---|---|
| shadow（teeing） | 逐筆答案差異（要先分類） | 兩邊一樣錯；流量沒碰到的路徑 | 多一份容量；請求要能重放；有副作用的請求要隔離 | 核心邏輯、重構、遷移 |
| canary | 錯誤率、延遲、資源的退化 | 回 200 的錯誤答案；罕見路徑 | 真的有使用者受影響；要夠大的樣本與時間 | 效能、設定、依賴升級 |
| 藍綠 | 切換後的整體指標（before/after） | 同 canary，且沒有同時間對照 | 兩套環境；資料庫 schema 要相容 | 快速切換與回滾 |
| feature flag | 依人或比例控制曝光 | 本身不驗證任何東西 | 每個 flag 都是要測、要拆的分岔 | 所有上線策略的開關 |
| Ch 45 的線上 invariant | 每一筆回應是否違反規格 | 規格寫不出來的錯 | 規格要能寫成判斷式並在線上算 | 補 canary 看不到答案的洞 |

## 踩雷集錦

1. **用原始差異率當門檻**：v1 對 v2 有 391/710 筆不一致，其中 236 筆是想要的修正。不分類就設「不一致 > 1% 回滾」，修 bug 的版本永遠上不了線；設太寬，v3 的 134 筆回歸會混在裡面過關。先分類，再對每一類設政策。
2. **拿新版當仲裁者**：「新版是修正版，所以差異都是修正」會吞掉回歸。仲裁者要獨立於兩版，在本章是規格判斷式；而且要比較違規的種類（`nv ⊄ ov`），不然藏在「舊版本來就錯」輸入上的 71 筆回歸會從 ROLLBACK 降成 HOLD。
3. **以為 canary 綠燈代表答案對**：v3 在 10% canary 錯誤率 0、延遲正常，被 PROMOTE。canary 量的是統計量，不是正確性；碰金額的變更要有 shadow 或線上 invariant。
4. **跳過 A/A**：沒量過雜訊，第一次 shadow 的差異無法解讀。時間戳、UUID、亂數、快取命中都會讓同一版程式「不一致」。Diffy 用兩台舊版互比，就是為了這件事。
5. **shadow 有副作用的請求**：寫資料庫、扣款、寄信的請求鏡像一次就是做兩次。Diffy 預設忽略 `POST`、`PUT`、`DELETE`，要明確加 `-allowHttpSideEffects=true` 才轉發；SRE Workbook 也提醒共用快取會讓 teeing 的效能數字失真。（`tabsplit` 的 `/split` 是純函式，所以本章能鏡像 `POST`。）
6. **用 `$!` 抓錯程序、用 `pkill -f` 收尾**：背景指令接了管線，`$!` 是管線最後一個指令的 PID；`pkill -f` 會殺到別人的同名程序。直接 `&` 啟動、記下 PID、`trap` 收尾、只 kill 自己的 PID。
7. **flag 用內建 `hash()` 分桶**：Python 對字串的 `hash()` 每個行程加不同的鹽，重啟後同一個使用者換桶，放量不再單調。

## 進階：再往深一層

**canary + mirror。**本章的 canary 不鏡像，所以看不到答案。可以在 canary 那一臂另外把請求鏡像給舊版：使用者看到新版回應，旁邊仍有逐筆比對。代價是 canary 期間的錯誤答案已經交給使用者，比對只能事後通知；這是 shadow 與 canary 之間的折衷，[Ch 45](./45-observability-as-oracle.md) 會把「事後檢查每筆回應」做成線上 invariant。

**分類器本身要測。**`classify.py` 是金額判斷的最後一道關卡，它的錯會讓回歸過關。最低限度：用已知的修正版與已知的回歸版各跑一次，確認分類結果（本章的 v2b、v3 就是這組正負控制），之後每改一次分類規則都重跑。

**多輪判定與統計。**Kayenta 支援在 canary 期間跑多輪判定。要做嚴謹的延遲比較，把每一臂的延遲拆成時間窗口，對窗口的統計量做 Mann-Whitney U 或 bootstrap（Ch 40 有 bootstrap 的寫法），而不是比一次中位數。

**行程內實驗。**不想多跑一份服務時，GitHub Scientist 式的行程內實驗是另一條路：同一個請求裡跑舊路徑與新路徑，回傳舊路徑的結果、記錄差異。限制相同：新路徑不能有副作用，而且它會加到請求延遲上（Scientist 會隨機化兩者的執行順序、分別計時）。

## 動手練習

1. 把 `corpus.py` 的空白比例設成 0，重跑第 5 節。v2 的 `regress-avail` 還在嗎？判定變成什麼？這說明你的重放流量要怎麼取樣。
2. 把 `safe_arith` 改成用 `fractions.Fraction` 做除法，重跑第 6 節。`1/49*49` 那筆被分到哪一類？該算修正還是回歸？把你的決定寫成分類規則或 `--known` 名單。
3. 在 v3 的 canary（第 8 節）把 `percent` 調到 50，再只送 normal 流量。新版那一臂碰到幾筆退款？判定器的結論變了嗎？
4. `legal` 目前只用「總和」與「同權重差 ≤ 1」兩條判斷，118 筆就這樣自動放行。把 [Ch 27](./27-verus-lean-spec-hacking.md) 的 quota 條款（每人介於精確份額的 floor 與 ceil 之間）加進 `violations()`，重跑第 6、7 節：`legal` 剩幾筆？v1 原本的哪些回應會變成違規？
5. 加一條「同一個請求連送兩次，回應必須相同」的 A/A 檢查，然後在某個版本的 `allocate` 裡加 `random.shuffle` 決定零頭順序，看 A/A 能不能在 shadow 之前抓到它。

## 本章重點整理

- 上線是最後一層驗證：feature flag 控制曝光與 kill switch，shadow 做零曝光的逐筆比對，canary 讓一小群人先用新版、和同時間的對照組比統計量，藍綠負責快速切換與回滾。
- shadow 是線上版的差分：要先跑 A/A 量雜訊，差異要用獨立於新版的規格判斷式分類；原始差異率沒有意義（正確的 v2b 有 382/710 筆不一致）。
- 在 `tabsplit` 上：shadow 確認了 B1 的修正（245 筆 `fix`）、只有手寫探針才驗證到 B9 的修正，找到修正本身帶來的開頭空白回歸（21 筆，只有像真實流量的輸入會觸發）與 v3 的退款總和回歸（134 筆）；B2、B8 兩邊一樣錯，看不見。
- canary 擅長大量、看得見的退化（v4 延遲比值 38 倍 → ROLLBACK），看不到回 200 的錯誤答案（v3 在 10% canary 被 PROMOTE，那一臂唯一的退款金額是錯的）。
- agent 的變更：碰金額走 shadow 先，宣告的修正範圍就是允許差異的名單，名單外的差異交給人。

## 自我檢核

- [ ] 不看本章，畫出「曝光 × 對照」那張表，把 shadow、canary、藍綠放進去，說出每一格看不到什麼
- [ ] 同事說「canary 跑了一天，錯誤率和延遲都沒變，可以全量了」。用本章 v3 的數字說明他的結論缺了什麼，以及這個變更應該怎麼上線
- [ ] 解釋為什麼分類器要比較「違規的種類」（`nv ⊄ ov`），並舉一個只看「有沒有違規」會被降級成 HOLD 的 v3 例子
- [ ] 說出 feature flag 分桶的三個要求（黏著、單調、跨 flag 獨立），以及設定檔壞掉時應該退回哪裡、為什麼
- [ ] 想一個你工作中有副作用的 API（寫入或扣款）：要 shadow 它，你得先做什麼？哪些請求根本不該被鏡像？

## 延伸閱讀

### 官方文件與書

- **[Canarying Releases（The Site Reliability Workbook 第 16 章）](https://sre.google/workbook/canarying-releases/)** — Alec Warner、Štěpán Davidovič 等，Google（2018）
  - **讀哪裡**：「What Is Canarying?」的定義；「Selecting and Evaluating Metrics」的兩個小節（Metrics Should Indicate Problems、Representative and Attributable）；「Before/After Evaluation Is Risky」；「Related Concepts」裡的 Blue/Green 與 Traffic Teeing
  - **學到什麼**：canary 要和同時間的對照組比、指標要能歸因到這次變更，以及 teeing 在有狀態系統的限制；本章判定器的骨架對應這幾節
  - **前提知識**：知道 SLO 與 error budget（同書前幾章）
- **[How canary judgment works](https://spinnaker.io/docs/guides/user/canary/judge)** — Spinnaker 文件
  - **讀哪裡**：metric classification（Mann-Whitney U、98% 信賴區間、容忍帶）、critical metrics、score computation 三段
  - **學到什麼**：Kayenta 預設 judge 的實際規則，對照本章自訂政策少了什麼
  - **前提知識**：無母數檢定的概念；Ch 40 的信賴區間
- **[Diffy（GitHub，已封存）](https://github.com/twitter-archive/diffy)** — Twitter
  - **讀哪裡**：README 的「How does Diffy work?」（candidate / primary / secondary 三台與雜訊估計）與副作用的那段說明
  - **學到什麼**：A/A 雜訊估計的原始設計；Twitter 原本的介紹文章在 blog.twitter.com，目前對自動抓取回 403，README 有連結。作者另外維護的 fork 是 [opendiffy/diffy](https://github.com/opendiffy/diffy)
  - **前提知識**：無

### 文章

- **[Feature Toggles (aka Feature Flags)](https://martinfowler.com/articles/feature-toggles.html)** — Pete Hodgson（martinfowler.com，2016–2017）
  - **讀哪裡**：開頭「A Toggling Tale」（toggle point / router / context 的由來）、「Categories of toggles」四類、「Feature Toggles introduce validation complexity」（要測哪幾種組合）、「Managing the carrying cost of Feature Toggles」
  - **學到什麼**：本章 `flags.py` 是它的最小版；它補上本章沒展開的 flag 生命週期與測試組合
  - **前提知識**：無
- **[Automated Canary Analysis at Netflix with Kayenta](http://web.archive.org/web/20261124012405/https://netflixtechblog.com/automated-canary-analysis-at-netflix-with-kayenta-3260bc7acc69)** — Michael Graff、Chris Sanden（Netflix TechBlog，2018；原站對自動抓取回 403，連結是 Internet Archive 存檔）
  - **讀哪裡**：production / baseline / canary 三個叢集那段與「Note」（為什麼另開 baseline）；「Judgment」的四步驟；「History of Canary Analysis at Netflix」
  - **學到什麼**：從人工看圖到自動判定的演進，以及分數為什麼刻意選簡單的「Pass 占比」
  - **前提知識**：知道負載平衡器怎麼把實例加進池子
- **[BlueGreenDeployment](https://martinfowler.com/bliki/BlueGreenDeployment.html)** — Martin Fowler（bliki）
  - **讀哪裡**：整篇（很短），特別是資料庫 schema 那段
  - **學到什麼**：藍綠的切換與回滾，以及「先做相容兩版的 schema 變更、再部署應用」的拆法
  - **前提知識**：無
- **[Scientist](https://github.com/github/scientist)** — GitHub
  - **讀哪裡**：README 的「How do I science?」與「Ramping up experiments」
  - **學到什麼**：行程內的 shadow：control / candidate、只回傳 control 的結果、隨機化執行順序、逐步提高實驗比例
  - **前提知識**：讀得懂一點 Ruby 區塊語法

### 本 repo 的相關章節

- **[harness_engineering Ch 42 — 漸進式落地](../harness_engineering/42-gradual-rollout-trust.md)**：對象是 agent 本身的自主程度（影子模式 → 人在迴圈 → 全自主），升降級門檻用 eval 通過率；本章是同一個想法套在 agent 寫出來的程式碼上
- **[ai_pm Ch 33 — 上線門檻表與上線後觀測計畫](../ai_pm/33-launch-gates-monitoring.md)**：在數字出來之前先把門檻寫死、照表判；本章的判定器是它的自動化版本

shadow 與 canary 都有一個共同的洞：兩邊一樣錯、或錯誤答案回 200 時，它們都看不見。下一章把規格判斷式直接搬到線上，讓每一筆真實回應都被檢查一次。

→ [Ch 45 Observability 當最後一道 oracle](./45-observability-as-oracle.md)

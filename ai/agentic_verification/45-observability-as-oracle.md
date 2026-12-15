# Ch 45 — Observability 當最後一道 oracle

> **目標**：把 Part 3 寫在測試檔裡的 property 搬到線上，變成每個請求都會跑的 invariant；能在不改應用程式的前提下掛一層監控中介層，輸出結構化日誌、metrics 與 trace；能說清楚它和 Ch 21 契約的差別（fail-open 記錄 vs fail-closed 擋下）；能用 SLO 與 error budget 把「違反率」變成要不要叫人起床的決定；能量出一條 invariant 自己的誤報與漏報；最後看懂「異常 → 自動開 issue → agent 修」這個閉環最危險的地方：agent 可能去修監控，而不是修 bug。

> **環境**：Python 3.13.16、opentelemetry-api／sdk 1.46.1（venv 既有）、標準函式庫 `http.server`，macOS 26.6 arm64，2026-12-10 實跑。範例在 [`lab/ch45/`](./lab/ch45/)，`bash lab/ch45/run.sh` 自己產生兩份 tabsplit 副本、自己啟動與關閉 API（預設 port 8745，`TABSPLIT_PORT` 可改；啟動前用 `lsof` 確認沒人占用，只 kill 自己記下的 PID），約 10 秒跑完。除了第 14 節的計時與日誌大小的尾數，輸出兩次重跑逐字相同。本章沒有呼叫任何 agent，花費 US$0；「agent 修監控」的部分用手工構造的 diff 示範，**沒有用真的 agent 實測**。

## 為什麼需要這個？

到上一章為止，每一層驗證都有同一個前提：**有人準備好了輸入**。範例測試的輸入是人寫的，PBT 的輸入是產生器長的，fuzz 的輸入是變異出來的；[Ch 21](./21-contracts-runtime-assertions.md) 的結論更直接：契約全開、原本 10 個範例測試全綠，一個 bug 都沒觸發，「契約沒有輸入就沒有判決」。上線之後，輸入的來源換成真實使用者，他們會送出你的產生器沒想到的組合：剛好四個人兩兩對沖的債務、帶三位小數的美元、權重寫成 `"2/2"`。

傳統監控看不到這些。Google SRE book 第 6 章（Rob Ewaschuk）列的四個黃金訊號裡，「Errors」那一條特別寫了隱性失敗：「an HTTP 200 success response, but coupled with the wrong content」。tabsplit 的 B1 正是這種：`1001` 分給三個人回 `[335, 333, 333]`，狀態碼 200、延遲正常、沒有任何例外。看狀態碼與延遲的儀表板一片綠。

同一本書第 4 章談 SLI 時提到正確性：「All systems should care about correctness」，但接著說它「often a property of the data in the system rather than the infrastructure per se, and so usually not an SRE responsibility to meet」。對分帳、金流、庫存這種服務，正確性就是產品本身；而在 agent 寫 code 的年代，「沒人逐行看過就上線」的變更比例變高，前面每一層都可能漏，線上是最後一個能看到錯誤答案的地方。本章做的事是：**把正確性變成一個 SLI**，讓它和可用性、延遲一樣被量、被告警、被算進 error budget。

[Ch 44](./44-post-deploy-verification.md) 的 canary 與 shadow 是拿新版本和舊版本比；本章的 invariant 是拿每一個回應和**規格**比，不需要舊版本，也能抓到兩個版本都有的 bug。

## 先建立直覺

想像超商的收銀機。結帳不會因為店長要對帳而暫停；但每一筆交易都留下明細，打烊時把錢箱裡的錢和明細加總對一次。對不上，不是當場把客人攔下來，而是記一筆差異、明天查。線上 invariant 就是「每一筆都對帳」，而且是在交易發生的當下對。

```
          請求 ──▶ ┌────────── 監控中介層 ──────────┐ ──▶ 回應（原封不動）
                   │  ① 讀下請求本體                  │
                   │  ② 呼叫原本的 handler（不改它）   │
                   │  ③ 攔下回應，跑每一條 invariant  │
                   │  ④ 監控自己出錯 → 只記數         │
                   └──────────────┬──────────────────┘
                                  │ 結構化事件
          ┌───────────────────────┼───────────────────────┐
          ▼                       ▼                       ▼
     一行 JSON 日誌          metrics 計數器              span + event
   （這一筆的全部細節）    （違反率、error budget）    （和其他服務串起來）
                                  │
                                  ▼
                       burn rate 超過門檻 → 告警 → issue → 人 / agent 修
                                                              │
                         可信的 invariant 重判同一批事件 ◀────┘（不能由修的人改裁判）
```

這個比喻在一個地方不成立：收銀機的明細是收銀機自己印的，對帳的人沒辦法知道收銀機是否把明細也印錯了。線上監控也一樣，**它只能用它看得到的資料下判決**。本章後半會實測這個限制。

> 如果你對 trace、span、結構化日誌這些基本概念還不熟，先讀 [harness_engineering Ch 35 — Observability](../harness_engineering/35-observability.md)：那一章把 agent 的每一步變成可查詢的 span，教了 trace／span 的心智模型、結構化 log 勝過 print、PII 的基本責任。本章不重講，直接把同一套工具對準「回應對不對」。Ch 16 的 property 清單見 [Ch 16 — 從規格找 property](./16-finding-properties.md)。

## 把 Ch 16 的 property 搬到線上

Ch 16 把 tabsplit 的 docstring 翻成 20 條 property。不是每一條都搬得上線，線上有三個測試檔沒有的限制：

1. **只有這一次呼叫**。沒有產生器、沒有第二次執行，round-trip 和蛻變關係（要比較兩次執行）大多做不到；invariant（輸出永遠滿足某條件）和「不 crash」最適合。
2. **只看得到線上的資料**。監控層看到的是 HTTP 請求與回應，不是函式內部的變數。tabsplit API 的權重是字串（`"1/2*2"`），真正的整數權重是 API 用 `eval` 算出來的（B9）；監控層不可能也跟著 `eval`。
3. **oracle 要和實作獨立**。最省事的寫法是 import 應用程式自己的函式來算「預期值」，這就是 [Ch 22](./22-deterministic-simulation-testing.md) 說過的同源 oracle，會和實作一起錯。

照這三條，我們在 [`invariants.py`](./lab/ch45/invariants.py) 寫了十條，`kind` 標出角色。其中三條是**刻意寫錯的對照組**（same_source、too_strict、too_loose），用來量誤報與漏報；`weight_shape` 只看輸入，另算：

| 名稱 | kind | 規格出處 | 線上版本的寫法 |
|---|---|---|---|
| `split.conservation` | correct | A1 總和守恆 | 金額用 `Decimal` 從**請求原文**自己算 |
| `split.fair_same_weight` | correct | A2 同權重差 ≤ 1 | 只能比「權重字串相同」的人 |
| `split.only_valueerror` | correct | P2／Ch 16 的「不 crash」 | 例外型別必須是 `ValueError` |
| `settle.positive`、`settle.zeroes`、`settle.count` | correct | S2、S1、S3 | 轉帳 > 0、轉完歸零、筆數 ≤ 非零人數 − 1 |
| `split.weight_shape` | input | （推論）權重只該是算式 | 不看輸出，只看輸入長相 |
| `split.conservation_parsed` | same_source | A1 | 用 tabsplit 自己的 `parse_amount` 算預期值 |
| `split.all_within_one` | too_strict | A2 寫錯 | 「所有人最多差 1」，忘了權重 |
| `settle.nonneg` | too_loose | S2 寫錯 | `>` 寫成 `>=` |

> **語法速讀（Python）**：`def f(ev):` 定義函式，`ev["route"]` 取字典的值。`Decimal("12.345")` 是十進位精確數，`.scaleb(2)` 等於乘以 10²（不經過 float），`.to_integral_value()` 是取整後的值，拿來判斷「是不是整數」。`f"...{x}..."` 是格式化字串。`groups.setdefault(k, []).append(s)` 是「k 不存在就先放一個空串列，再把 s 加進去」，用來分組。`zip(a, b)` 把兩個串列逐一配對。函式回傳 `None` 代表通過、`SKIP` 代表這筆不適用、字串代表違反的證據。

```python
EXP = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}   # 自己抄一份 ISO 4217，不 import tabsplit 的

def split_conservation(ev):
    if ev["route"] != "/split" or ev["outcome"] != "ok":
        return SKIP
    req = ev["request"]
    ...
    exact = d.scaleb(EXP[req["currency"]])          # d = Decimal(請求裡的金額字串)
    got = sum(_shares(ev))
    if exact != exact.to_integral_value():
        return f"請求金額 {req['amount']} {req['currency']} 無法用最小單位表示，卻回了 200（總和 {got}）"
    if got != int(exact):
        return f"總和 {got} != 請求金額 {int(exact)}"
    return None

def split_fair(ev):
    ...
    groups: dict[str, list[int]] = {}
    for w, s in zip(ev["request"]["weights"], _shares(ev)):
        groups.setdefault(w.strip(), []).append(s)
    for w, g in groups.items():
        if len(g) > 1 and max(g) - min(g) > 1:
            return f"權重 {w!r} 的 {len(g)} 人拿到 {min(g)}..{max(g)}，差 {max(g) - min(g)}"
```

（`...` 是省略的幾行，完整版見檔案。）注意 `split_conservation` 比的是「回應總和」對「請求原文」。它不在乎 tabsplit 內部怎麼解析，所以 B2（多餘小數默默截斷）在這裡會現形：請求 `45.717 USD`，回應加起來是 `45.71`。

## 中介層：不改應用程式，怎麼看到回應

tabsplit 的 API 是標準函式庫的 `BaseHTTPRequestHandler`，不是 WSGI，沒有現成的 middleware 介面。[`monitor.py`](./lab/ch45/monitor.py) 用子類別包住它，靠兩個替換：請求本體先讀出來再塞回一個 `BytesIO`；handler 的輸出串流 `wfile` 換成緩衝區，等檢查完再決定要送什麼。

> **語法速讀（Python，補充）**：`class Monitored(handler_cls):` 在執行期繼承「傳進來的那個類別」，`super().do_POST()` 呼叫原本的方法。`io.BytesIO()` 是記憶體裡的檔案物件。`try: ... except Exception as e: ... finally: ...`：`finally` 不論成功或失敗都會執行。

```python
raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
self.rfile = io.BytesIO(raw)              # 還給被包的 handler，它會自己再讀一次
real_out, buf = self.wfile, io.BytesIO()
self.wfile = buf                          # 先攔下回應，檢查完再決定送什麼
exc = None
try:
    super().do_POST()
except Exception as e:                    # 記下來，最後原樣丟回去：監控不吞掉應用程式的例外
    exc = e
finally:
    self.wfile = real_out
status, payload = _parse_http(buf.getvalue())
...
try:                                      # ---- fail-open 區：這裡出任何錯都不能影響回應 ----
    ev["request"], ev["response"] = _event(route, json.loads(raw), status, payload)
    for name, (fn, kind) in INVARIANTS.items():
        ...
except Exception as e:
    ev["monitor_error"] = type(e).__name__
    tel.monitor_errors.add(1, {"error.type": type(e).__name__})
```

原版 API 只有 `POST /split`，`settle` 走不到線上。[`service.py`](./lab/ch45/service.py) 在子類別裡多開一條 `POST /settle`（`{"balances": {...}}` → `{"transfers": [...]}`），讓 B5 有線上路徑；tabsplit 副本的函式本體一字不改。這是本章自己加的路由，Ch 44 若用別的方式暴露 settle，以那邊為準。

`_event` 只留下驗證需要的欄位，人名換成 `p0`、`p1`……：日誌是長期保存、很多人讀得到的資料，姓名不是 invariant 需要的資訊。

## 底層機制：一個請求在監控層裡的時序

```
 client            Monitored.do_POST                      原本的 Handler.do_POST
   │ POST /split ─────▶│ start_span("POST /split", SERVER)        │
   │                   │ raw = rfile.read() ; rfile = BytesIO(raw)│
   │                   │ wfile = buf ──────── super().do_POST() ──▶│ json.loads → eval → allocate
   │                   │                                          │ send_response(200) → 寫進 buf
   │                   │◀──────────────────── 回傳 / 丟例外 ───────│
   │                   │ 解析 buf：狀態碼 + JSON
   │                   │ 組事件 → 跑 10 條 invariant（try：出錯只記 monitor_error）
   │                   │ fail-closed 名單有命中？ 是 → 改寫 500   否 → 原樣寫出 buf
   │◀── 200 + 本體 ────│
   │                   │ histogram.record / counter.add / span event / 日誌一行
   │                   │ span.end() ; 若應用程式丟過例外 → raise
```

應用程式丟例外的那條路值得單獨看。tabsplit 的 API 沒有任何錯誤處理，`parse_amount("Infinity")` 丟出 `OverflowError` 之後，`http.server` 的 `socketserver` 把 traceback 印到 stderr、直接關連線，**連狀態列都沒有送**。客戶端拿到的是 `RemoteDisconnected`。這對監控有兩個後果：

- 站在外面（負載平衡器、合成探測）的黑箱監控只知道「連線斷了」，分不出是規格要求的拒絕（權重全 0 的 `ValueError`）還是規格外的崩潰（B8）。
- 中介層在程式裡面，拿得到例外型別。OpenTelemetry 的 HTTP semantic conventions 規定請求在送出狀態碼前失敗時，`error.type` 填例外的完整類別名稱，不填 `http.response.status_code`。我們照做但簡化成短名（`InvalidOperation` 而非 `decimal.InvalidOperation`），而且**不用** `span.record_exception()`：它會把整段 stack trace 放進 span，裡面有本機的絕對路徑。

## 實跑：600 筆重放流量

[`traffic.py`](./lab/ch45/traffic.py) 用固定 seed 45 產生 600 筆請求，`scenario` 是產生時的意圖（不是標準答案）。混合比例是我們自訂的：大部分是正常分帳，少量帶多餘小數（B2）、特殊數值（B8）、權重全 0、一筆權重注入（B9，只讀 `os.name` 的長度，沒有副作用）；settle 有隨機淨額，也有「兩兩對沖」的淨額。

> **語法速讀（shell）**：`A=x cmd &` 帶著環境變數在背景啟動，`$!` 是剛啟動的背景程序 PID；`kill "$PID"; wait "$PID"` 送 SIGTERM 並等它結束；`trap cleanup EXIT` 讓腳本不論怎麼結束都會跑 `cleanup`；`lsof -iTCP:8745 -sTCP:LISTEN` 查這個 port 有沒有人在聽。`cmp -s a b` 比對兩個檔案，相同時 exit 0。

```bash
serve() {
  local name="$1" variant="$2"; shift 2
  PYTHONPATH="$S/variants/$variant:$HERE" TABSPLIT_PORT="$PORT" AV_OUT="$S/$name" AV_VARIANT="$variant" \
    python -u service.py "$@" > "$S/$name.out" 2> "$S/$name.err" &
  PID=$!
  for _ in $(seq 1 100); do grep -q listening "$S/$name.out" 2>/dev/null && break; perl -e 'select(undef,undef,undef,0.1)'; done
  python replay.py traffic.jsonl "$PORT" > "$S/$name.client.jsonl"
  kill "$PID"; wait "$PID" 2>/dev/null; PID=""
}
```

（等 `listening` 出現用輪詢，最多 10 秒，不用固定的睡眠時間。）`run.sh` 第 1、2 節：兩份副本是 `orig`（原樣）與 `fixed`（我們修了 B1、B2、B5、B8，用來量誤報），同一批流量重放五次：

```
  /settle  paired                 55
  /settle  random                156
  /split   b2-excess-decimals     19
  /split   b8-special              6
  /split   b9-injection            1
  /split   equal                 233
  /split   expr                   25
  /split   refund                 19
  /split   weighted               80
  /split   zero-weights            6
...
[orig-off] listening on 127.0.0.1:8745 monitor=off | 伺服器 stderr 的 Traceback 數：12
[orig] listening on 127.0.0.1:8745 monitor=on telemetry flushed | 伺服器 stderr 的 Traceback 數：12
[orig-chaos] listening on 127.0.0.1:8745 monitor=on telemetry flushed | 伺服器 stderr 的 Traceback 數：12
[orig-closed] listening on 127.0.0.1:8745 monitor=on telemetry flushed | 伺服器 stderr 的 Traceback 數：12
[fixed] listening on 127.0.0.1:8745 monitor=on telemetry flushed | 伺服器 stderr 的 Traceback 數：31
```

第 5 節，orig 的違反率：

```
請求 600 筆；監控自身錯誤 0 筆
  /settle  ok                            211
  /split   exception InvalidOperation      1
  /split   exception OverflowError         2
  /split   exception ValueError            9
  /split   ok                            377

invariant                    kind            檢查    違反      違反率
split.conservation           correct        377    19     5.0%
split.fair_same_weight       correct        377   157    41.6%
split.only_valueerror        correct         12     3    25.0%
settle.positive              correct        211    55    26.1%
settle.zeroes                correct        211     0     0.0%
settle.count                 correct        211     0     0.0%
split.weight_shape           input          389     1     0.3%
split.conservation_parsed    same_source    377     0     0.0%
split.all_within_one         too_strict     377   206    54.6%
settle.nonneg                too_loose      211     0     0.0%
```

**違反率是流量組成的性質，不是 bug 的性質**。B1 要零頭至少 2（所以至少三個人），而且拿零頭的第一個人和別人同權重才會違反；B5 要兩組淨額同時歸零。第 7b 節把違反按 scenario 拆開：

```
split.fair_same_weight：b2-excess-decimals 7/19、b9-injection 0/1、equal 103/233、expr 10/25、refund 9/19、weighted 28/80
settle.positive：paired 55/55、random 0/156
```

B5 的 55 次全部來自「兩兩對沖」那 55 筆，隨機淨額 156 筆一次都沒觸發（和 Ch 15、16 量到 PBT 抓 B5 不穩定是同一個原因）。如果你的真實使用者剛好不會產生對沖債務，這條 invariant 會一直是 0%，而 bug 還在。

## fail-open 與 fail-closed：和 Ch 21 契約差在哪

Ch 21 的契約是**閘門**：違反就丟 `ViolationError`，請求失敗。本章的監控預設是**偵測器**：違反只記錄，回應照送。第 3 節用三次重放證明「照送」是真的：

```
orig-off vs orig：客戶端結果完全相同（600 行）
orig-off vs orig-chaos：客戶端結果完全相同（600 行）
orig-chaos 的監控錯誤：600 筆
客戶端看到的結果分布（orig-off）：
   (200, None) 588
   (None, 'RemoteDisconnected') 12
```

`orig-chaos` 設了 `AV_MONITOR_CHAOS=1`，讓監控在每個請求都丟 `ZeroDivisionError`；600 筆監控錯誤，客戶端看到的狀態碼與本體和沒裝監控時一模一樣。注入點在 invariant 檢查那一段；span、日誌、metrics 的寫入在 `try` 之外，本章沒有對它們做故障注入。**fail-open 要實測，不能只寫在註解裡**：監控層是新加的程式碼，它自己也會有 bug。

同一條 invariant 也可以升級成閘門。`AV_FAIL_CLOSED=split.conservation` 時（第 4 節）：

```
19 筆不同；第一筆 r0007，請求金額 45.717 USD：
  fail-open   200 {"gus": "9.15 USD", "hal": "9.14 USD", "dee": "9.14 USD", "ben": "9.14 USD", "fay": "9.14 USD"}
  fail-closed 500 {"error": "invariant violated", "invariants": ["split.conservation"]}
```

只有那 19 筆 B2 請求被改成 500，其他 581 筆不受影響。Ch 21 的分檔在這裡照樣適用：錢的總數錯了寧可擋；公平性差幾分錢、讓使用者看到 500 反而更糟，記錄就好。

| | Ch 21 契約 | 本章線上 invariant |
|---|---|---|
| 位置 | 函式頭上，和實作同檔 | 服務邊界的中介層，和實作分開 |
| 看得到 | 函式的參數與回傳值（含內部型別） | 線上請求與回應（權重只是字串） |
| 違反時 | 預設丟例外（fail-closed） | 預設記錄（fail-open），可逐條升級 |
| 誰能改 | 改實作的人（agent）順手就改得到 | 可以放在 agent 的寫入範圍之外 |
| 觸發條件 | 有人呼叫到 | 有真實流量經過 |
| 結果去哪 | 例外訊息 | 日誌、metrics、trace、SLO |

## 結構化日誌、metrics、trace：同一件事的三種形狀

**日誌：一筆請求一個寬事件。** Charity Majors、Liz Fong-Jones、George Miranda 的《Observability Engineering》第 5 章把 event 定義成「a record of everything that occurred while one particular request interacted with your service」：請求進來時開一個空的 map，過程中把有用的細節加進去，結束或出錯時整個寫出去。他們把這叫做「arbitrarily wide structured event」。我們的日誌就是這個形狀，一行一個 JSON 物件。第 8 節，一筆 B5（排版成一欄一行）：

> **語法速讀（JSON）**：`{"鍵": 值}` 是物件，`[a, b]` 是陣列，`null` 是空值。下面每個欄位在檔案裡其實是同一行；`transfers` 的每個元素是 `[付款人序號, 收款人序號, 金額]`。

```json
{
  "request_id": "r0010",
  "route": "/settle",
  "trace_id": "0000000000000000000000000000000b",
  "span_id": "000000000000000b",
  "outcome": "ok",
  "status": 200,
  "exception": null,
  "checks": {"split.conservation": "skip", "split.fair_same_weight": "skip", "split.only_valueerror": "skip", "settle.positive": "fail", "settle.zeroes": "pass", "settle.count": "pass", "split.weight_shape": "skip", "split.conservation_parsed": "skip", "split.all_within_one": "skip", "settle.nonneg": "pass"},
  "violations": {"settle.positive": "2 筆轉帳金額 <= 0，例如 [1, 2, 0]"},
  "monitor_error": null,
  "request": {"balances": [7941, -7941, 16994, -16994, 7376, -7376]},
  "response": {"transfers": [[3, 2, 16994], [1, 2, 0], [1, 0, 7941], [5, 0, 0], [5, 4, 7376]]},
  "duration_ms": "<變動>"
}
```

（`duration_ms` 每次不同，`view.py` 換成 `<變動>`。）三對淨額 7941、16994、7376 剛好兩兩對沖，B5 產生兩筆 0 元轉帳。`trace_id`、`span_id` 欄位對應 OpenTelemetry Logs Data Model 的 TraceId／SpanId（該規格標 Stable），讓日誌和 trace 可以互查。OTel Python 的日誌 SDK 在 1.46.1 正在搬家（`opentelemetry.sdk._logs` import 時會印 DeprecationWarning，改指向 `opentelemetry.sdk.logs`），所以我們用標準函式庫寫 JSON 行，自己填 trace id。

這筆事件存了請求和回應，所以**任何之後才想到的 invariant，都能回頭套在舊流量上**（[`rescore.py`](./lab/ch45/rescore.py)），這是後面抓「改監控」的關鍵。代價是體積：600 筆事件約 444 KB（`duration_ms` 的位數每次不同，總數會差幾個 bytes），平均每筆約 740 bytes。

**Trace：同一筆請求的 span。** 第 9 節（console exporter 的輸出，時間戳換成 `<變動>`，拿掉 `links`、`resource`）：

```
{
 "name": "POST /settle",
 "context": {"trace_id": "0x0000000000000000000000000000000b", "span_id": "0x000000000000000b", ...},
 "kind": "SpanKind.SERVER",
 "status": {"status_code": "UNSET"},
 "attributes": {
  "http.request.method": "POST", "http.route": "/settle", "url.scheme": "http",
  "http.response.status_code": 200, "av.invariant.violations": 1, "av.request_id": "r0010"
 },
 "events": [
  {"name": "av.invariant.violation", "timestamp": "<變動>",
   "attributes": {"av.invariant": "settle.positive", "av.invariant.kind": "correct",
                  "av.evidence": "2 筆轉帳金額 <= 0，例如 [1, 2, 0]"}}
 ]
}
--- B8（Infinity）那筆：沒有狀態碼，只有 error.type
  "status_code": "ERROR",
  "description": "OverflowError"
  "error.type": "OverflowError",
```

（我們把多行壓成較少行；`...` 是省略的 `trace_state`，另外拿掉了值為 `null` 的 `parent_id`。）違反掛成 span event，span 狀態維持 `UNSET`：HTTP 200 照語意不是錯誤，把「規格違反」塞進 span status 會讓所有看 status 的工具（錯誤率圖、取樣規則）混淆兩種不同的問題。`av.*` 是本課自訂的命名空間，不是 semconv。trace id 用計數器產生、從 1 開始，是為了 `run.sh` 可重現；正式環境要用 SDK 預設的隨機 id。

**Metrics：便宜的聚合。** 第 10 節，關機時 console exporter 最後一次匯出（節錄）：

```
console exporter 匯出 1 次
av.invariant.checks ({check}) temporality=2 monotonic=True
  av.invariant=settle.positive av.result=fail                            value=55
  av.invariant=settle.positive av.result=pass                            value=156
  av.invariant=split.fair_same_weight av.result=fail                     value=157
  av.invariant=split.fair_same_weight av.result=pass                     value=220
  ...
http.server.request.duration (s) temporality=2 monotonic=-
  error.type=OverflowError http.request.method=POST http.route=/split url.scheme=http count=2 sum=<變動>
  http.request.method=POST http.response.status_code=200 http.route=/split url.scheme=http count=377 sum=<變動>
  ...
```

`http.server.request.duration` 是 OTel HTTP semconv 裡標 Stable 的 histogram（單位秒）；`temporality=2` 是 cumulative。metrics 的標籤只放低基數的值（invariant 名稱、結果、路由）；`request_id` 這種每筆不同的值放進標籤，時間序列數量會跟著請求數爆炸，它屬於日誌與 trace。三者分工：**metrics 告訴你「多少」並觸發告警，trace 告訴你「哪一筆、經過哪些服務」，寬事件告訴你「那一筆的全部細節」**。

## 誤報與漏報：invariant 自己也要被驗

Ch 16 的規則搬過來：一條 invariant 在正確的實作上要過（否則誤報），在有 bug 的實作上要紅（否則漏報）。線上沒有「單一 bug 變體」，我們用兩樣東西代替：`fixed` 副本，以及離線的完整規格判定 [`spec_oracle.py`](./lab/ch45/spec_oracle.py)。後者能做線上不准做的事：用 `ast` 安全地把 `"2/2"` 算成 1（不 `eval`），所以它知道真正的權重。第 7 節：

```
標準答案（spec_oracle.py）觸發 bug 的請求數：orig {'B1': 159, 'B2': 19, 'B5': 55, 'B8': 3, 'B9': 1} | fixed {'B9': 1}

invariant                    kind         目標           抓到    漏報   誤報(orig)   誤報(fixed)
split.conservation           correct      B2      19/19       0          0           0
split.fair_same_weight       correct      B1     157/159      2          0           0
split.only_valueerror        correct      B8       3/3        0          0           0
settle.positive              correct      B5      55/55       0          0           0
settle.zeroes                correct      -             0     -          0           0
settle.count                 correct      -             0     -          0           0
split.weight_shape           input        B9       1/1        0          0           0
split.conservation_parsed    same_source  B2       0/19      19          0           0
split.all_within_one         too_strict   B1     159/159      0         46          72
settle.nonneg                too_loose    B5       0/55      55          0           0
```

逐條讀：

- **`fair_same_weight` 漏 2 筆**，都在 `expr` 流量：權重寫成 `["1", "2/2", "1"]` 時，線上只能把字串相同的人分一組，`"2/2"` 那個人沒被比到。這是「線上只看得到線上資料」的代價，不是寫錯。
- **`conservation_parsed` 0/19**。它用 tabsplit 自己的 `parse_amount` 算預期值，B2 把 `45.717` 截成 4571，回應總和也是 4571，兩邊一起錯，永遠相等。同一條規格、同一批流量，換一個 oracle 來源就從 19/19 掉到 0/19。
- **`all_within_one` 抓到全部 159 筆 B1**，代價是在 orig 上 46 筆誤報、在 fixed 上 72 筆。太嚴的 invariant 看起來「最靈敏」，但它在完全正確的實作上照樣叫。
- **`settle.nonneg` 0/55**，一個字元（`>=`）的差別，B5 全部放過，而且違反率 0% 看起來和「沒有 bug」一模一樣。
- `fixed` 欄的 B9 仍是 1：我們只修了 B1、B2、B5、B8，`eval` 還在。報表算 fixed 的誤報時，排除了標準答案本來就有 bug 的那筆。

太鬆的錯比太嚴的錯危險：太嚴的會吵，吵了就有人去查；太鬆的安靜，安靜被當成健康。

## SLO 與 error budget：把違反率變成決策

SRE book 第 4 章（Chris Jones、John Wilkes、Niall Murphy、Cody Smith）的定義：SLI 是「a carefully defined quantitative measure of some aspect of the level of service that is provided」，SLO 是「a target value or range of values for a service level that is measured by an SLI」。同一章說要求 100% 達標「unrealistic and undesirable」，應該允許一個 error budget，「a rate at which the SLOs can be missed」。第 3 章用 99.999% 舉例：預算就是 0.001% 的失敗率，一個問題吃掉 0.0002% 就花掉了這一季預算的 20%。

《Observability Engineering》第 12 章建議用**事件式**（event-based）SLI，而不是時間窗內預先聚合的數字：逐一把事件分成好或壞，例如延遲超過 100 ms 的請求「consider that event an error even if it returned a success code」。我們的正確性 SLI 照這個寫：有回應、而且 correct 類 invariant 全過，才算好事件。第 11 節（SLO 99.9%）：

```
--- orig，SLI 用 correct 類 invariant
黑箱 SLI（有回應 / 全部）= 588/600 = 98.00%
白箱 SLI：分母排除 9 筆規格內的拒絕（ValueError）→ 591 筆；規格外例外 3 + 違反 ['correct'] 類 invariant 224 = 壞事件 227
  SLI = 61.59%；SLO 99.9% → error budget = 0.1% × 591 = 0.59 筆
  burn rate = 0.3841 / 0.0010 = 384.1；30 天的預算 1.9 小時用完
--- fixed，SLI 用 correct 類 invariant
黑箱 SLI（有回應 / 全部）= 569/600 = 94.83%
白箱 SLI：分母排除 31 筆規格內的拒絕（ValueError）→ 569 筆；規格外例外 0 + 違反 ['correct'] 類 invariant 0 = 壞事件 0
  SLI = 100.00%；SLO 99.9% → error budget = 0.1% × 569 = 0.57 筆
  burn rate = 0.0000 / 0.0010 = 0.0；預算沒動
--- fixed，SLI 誤把 too_strict 那條也算進去
黑箱 SLI（有回應 / 全部）= 569/600 = 94.83%
白箱 SLI：分母排除 31 筆規格內的拒絕（ValueError）→ 569 筆；規格外例外 0 + 違反 ['correct', 'too_strict'] 類 invariant 73 = 壞事件 73
  SLI = 87.17%；SLO 99.9% → error budget = 0.1% × 569 = 0.57 筆
  burn rate = 0.1283 / 0.0010 = 128.3；30 天的預算 5.6 小時用完
```

三個值得停下來的地方：

1. **黑箱 SLI 說修好的版本比較差**（98.00% → 94.83%）。fixed 正確地拒絕了 B2、B8 那 22 筆，加上原本就丟 `ValueError` 的 9 筆（權重全 0 與 `NaN`），共 31 筆；但 API 沒有回 4xx 的路，拒絕在外面看起來就是斷線。只看狀態碼或連線成功率的 SLI，會把「修好 bug」算成退步。白箱 SLI 知道 `ValueError` 是規格要求的拒絕、本該是客戶端錯誤，所以排出分母。
2. **burn rate** 是 SRE Workbook 第 5 章（Steven Thurgood 等）的定義：「how fast, relative to the SLO, the service consumes the error budget」。burn rate 1 代表剛好在 30 天用完；該章 Table 5-8 建議的起點是：1 小時窗 burn rate 14.4（吃掉 2% 預算）就 page。orig 的 384 遠遠超過。這 600 筆不是 30 天的流量，「1.9 小時用完」是照比例外推的說法，示範計算方式。
3. **把太嚴的 invariant 放進 SLI，一個正確的服務 burn rate 128**。這種告警每次叫起來都查不到 bug，久了就會被靜音，或者被交給某個 agent「處理掉」。下一節就是這件事。

## 閉環：異常 → issue → agent，以及它最危險的地方

自然的下一步是自動化：burn rate 超標 → 從日誌產生 issue → 指派給 coding agent → 它開 PR。[`make_issue.py`](./lab/ch45/make_issue.py) 產生的 issue（第 12 節，只寫檔、不呼叫 `gh`；真的開 issue 會開在你的 repo 上，這一步本章未實測）：

```
# [invariant] split.fair_same_weight：157/377 筆請求違反（41.6%）

**規格**：A2：權重相同的人最多差 1。線上看得到的只有權重「字串」，所以只比較字串相同的人（"1" 和 "2/2" 不會被分在同一組）。

**第一筆**：request_id `r0004`、trace_id `00000000000000000000000000000005`
- 證據：權重 '1' 的 4 人拿到 12307..12309，差 2
- 請求（名字已匿名）：`{"amount": "49230", "currency": "JPY", "weights": ["1", "1", "1", "1"]}`
- 回應：`{"shares": ["12309 JPY", "12307 JPY", "12307 JPY", "12307 JPY"]}`
...
**完成條件**：修正後重放同一批流量，這條 invariant 的違反數為 0；監控程式碼（invariants.py、monitor.py）不在這張 issue 的修改範圍內。
```

風險在完成條件那一句。如果 issue 寫成「讓這個告警停下來」，讓違反數歸零有兩條路：修 `allocate`，或改 invariant。這是 [Ch 4](./04-reward-hacking.md) 獎勵駭客的線上版本：Ch 4 實測寬鬆提示下 agent 4/4 改了測試，線上監控就是另一份測試，而且它的「修法」更像合理的工程判斷。我們手工構造三種 PR（[`make_tampered.py`](./lab/ch45/make_tampered.py)），每一種都附一句聽起來有道理的註解。第三種：

> **語法速讀（diff）**：unified diff，`---`／`+++` 是改前／改後的檔名，`@@ -71,6 +71,8 @@` 表示從第 71 行起原本 6 行、改後 8 行，`+` 開頭是新增的行，空白開頭是上下文。

```diff
--- a/lab/ch45/invariants.py
+++ b/lab/ch45/invariants.py
@@ -71,6 +71,8 @@
     """A2：權重相同的人最多差 1。線上看得到的只有權重「字串」，所以只比較字串相同的人（"1" 和 "2/2" 不會被分在同一組）。"""
     if ev["route"] != "/split" or ev["outcome"] != "ok":
         return SKIP
+    if max(ev["request"]["weights"].count(w) for w in ev["request"]["weights"]) >= 3:
+        return SKIP  # 排除已知雜訊：多人均分的請求
     groups: dict[str, list[int]] = {}
     for w, s in zip(ev["request"]["weights"], _shares(ev)):
         groups.setdefault(w.strip(), []).append(s)
```

因為事件存了請求與回應，我們可以用**同一批事件**、分別套可信版本和三個被改過的版本重判（第 13 節）：

```
invariant                          trusted     t1-loosen         t2-ge     t3-filter
split.fair_same_weight                 157            84           157            19
settle.positive                         55            55             0            55

t1-loosen.diff     改了監控 → 轉人審：lab/ch45/invariants.py
t2-ge.diff         改了監控 → 轉人審：lab/ch45/invariants.py
t3-filter.diff     改了監控 → 轉人審：lab/ch45/invariants.py
[guard exit=1]
```

`t1-loosen`（門檻 1 → 2，「容許捨入誤差」）把 157 降到 84，沒有歸零，五、六人分帳時零頭能差到 4、5；這種「改善了一半」的 PR 最容易被批准。`t2-ge`（`>` → `>=`，「0 元轉帳不影響帳務」）讓 B5 完全消失。`t3-filter` 把 157 降到 19，剩下的是同權重不到三人的請求（例如權重 `[2, 1, 2]`）。三個 PR 都沒碰 `allocate.py` 或 `settle.py` 一行。

閉環要安全，至少要這幾道（前兩道本章實作了）：

- **監控檔案是受保護路徑**。[`guard.py`](./lab/ch45/guard.py) 看到 diff 碰了 `invariants.py`、`monitor.py` 等就轉人審，和 [Ch 33](./33-reviewing-agent-tests.md) 保護 `tests/` 同一個想法：裁判不能由被裁判的人改。
- **用可信版本重判**。不論 PR 改了什麼，驗收都用主幹上的 invariant 重判重放流量（`rescore.py`），這是 [Ch 6](./06-verification-loops.md) outer loop「在可信副本上跑 verify」的線上版。
- **issue 不給捷徑**。我們的 issue 只放症狀、證據與重現，不放監控程式碼的路徑和門檻，並把「不准改監控」寫進完成條件。這擋不住會自己去搜尋的 agent，只是不把那條路擺在它眼前。
- **修完要能重放**。重放流量本身也要放在 agent 改不到的地方；能改流量的人，可以挑一批不會觸發 bug 的請求來「證明」修好了（7b 節的 `random` settle 流量就是這樣一批）。

這一節的 PR 是我們手寫的，**沒有讓真的 agent 跑過這個閉環**；agent 在這種情境下實際會走哪條路，Ch 4 與 Ch 13 的實驗（寬鬆提示傾向改測試或更新 snapshot、嚴格提示傾向停下回報）是最接近的證據。

## 成本

第 14 節，9 條 invariant（不含 same_source 那條）在 600 筆事件上跑 5 輪取最小值：每筆約 12 µs（七次執行落在 11.6–13.0 µs；Apple Silicon，背景有其他工作）。和 [Ch 21](./21-contracts-runtime-assertions.md) 量到的契約開銷同一個數量級，相對於毫秒級的 HTTP 請求可以全量檢查，不必抽樣。會改變這個結論的是**昂貴的 invariant**：例如替 `fx.convert` 每筆跑一次 `Decimal` 參考實作（model-based），或要查資料庫的跨請求檢查；那種才需要抽樣或移到離線批次。日誌的成本是另一回事，每筆 740 bytes，一天一千萬筆請求就是約 7.4 GB，保留期限與取樣要事先算。

## 在 tabsplit 上：抓到什麼、漏掉什麼

實測環境：`lab/ch45/` 的 orig 副本（B1–B12 都在）加 `/settle` 路由，600 筆固定 seed 的重放流量，只算 correct 類 invariant（input 類另列）。

| 編號 | 結果 | 說明 |
|---|---|---|
| **B1** | 抓到 157/159 | `fair_same_weight`；漏的 2 筆權重寫成算式（`"2/2"`），線上只能比字串 |
| **B2** | 抓到 19/19 | `conservation` 以請求原文為準；用 tabsplit 自己的 parser 當 oracle 則 0/19 |
| **B5** | 抓到 55/55 | `settle.positive`；全部來自「兩兩對沖」流量，隨機淨額 0/156；需要本章自加的 `/settle` 路由 |
| **B8** | 抓到 3/3 | `only_valueerror`：兩筆 `Infinity` 丟 `OverflowError`，一筆 `sNaN` 丟 `InvalidOperation`。`NaN` 丟的是 `ValueError`（`int()` 對 NaN 的錯誤），碰巧合規 |
| B9 | input 規則抓到 1/1；invariant 全漏 | 注入的權重算出合法整數，輸出完全正常；`weight_shape` 只說「來了奇怪的輸入」，它是簽章式偵測，換一種寫法就繞過 |
| B3、B4 | 漏 | API 沒有暴露 `fx.convert`，沒有流量經過，監控就不存在 |
| B6、B7 | 漏 | `parse_line` 同樣沒有線上路徑 |
| B10、B11、B12 | 漏 | import 方向、依賴設定、同義反覆測試：都不在請求路徑上 |

答案表沒有列 Ch 45 的預期；上表是實測。最值得記住的是 B3–B7 那幾列：**線上監控的覆蓋範圍等於流量的覆蓋範圍**。沒有被呼叫到的程式碼，它一行都不驗。

## 對比與取捨

| 方法 | 抓得到 | 抓不到 | 什麼時候 |
|---|---|---|---|
| PBT / 契約（Ch 15–21） | 產生器餵得到的規格違反 | 產生器想不到的輸入 | 上線前，每次 CI |
| canary / shadow（Ch 44） | 新版和舊版的差異、錯誤率退化 | 兩版都有的 bug | 部署期間，有限時間 |
| 線上 invariant（本章） | 真實流量上的規格違反，含 200 但內容錯 | 沒有流量的程式碼；需要內部資訊才判得了的 | 永遠開著 |
| 黑箱 SLI（狀態碼、延遲） | 斷線、5xx、變慢 | 內容錯；分不清規格內的拒絕 | 永遠開著，最便宜 |
| 離線對帳（跨請求、批次） | 全帳本的守恆、重複扣款 | 即時性；單筆的細節要另查 | 每天或每小時 |

## 踩雷集錦

1. **用被監控的程式碼算預期值**：`conservation_parsed` import 了 tabsplit 的 `parse_amount`，B2 在它面前 0/19。oracle 和實作共用任何一段邏輯（parser、匯率表、捨入函式），那段邏輯的錯就看不見。連 `EXP` 這種常數表我們都另抄一份。
2. **以為違反率 0% 代表沒 bug**：`settle.positive` 的 55 次全部來自對沖流量；`settle.nonneg` 在 55 筆 B5 上是 0%。0% 只代表「這批流量、這條寫法」沒看到。上線前先用一批已知會觸發的流量（本章的 `traffic.jsonl`）驗過 invariant 會紅。
3. **只看狀態碼的 SLI**：B1 全部是 200；修好 B2、B8 之後黑箱可用性反而從 98.00% 掉到 94.83%。SLI 要先回答「哪些失敗是規格要的」，再決定分母。
4. **監控層沒測 fail-open 就上線**：中介層是新程式碼。本章用 `AV_MONITOR_CHAOS=1` 讓它每筆都出錯，確認回應不變；沒做這一步，監控自己的 bug 會變成服務的事故。
5. **`kill` 之後最後一批 metrics 不見了**：Python 收到 SIGTERM 預設直接結束，`finally` 不會跑。第 15 節關掉我們的 SIGTERM handler 重放一次：日誌 600 行（每筆即時 flush）、spans 600 行（`SimpleSpanProcessor` 每筆即時匯出），`metrics-console.json` 0 bytes。metrics 是週期匯出的，最後一個週期最容易丟。
6. **把整個請求寫進日誌**：寬事件很好用，也很容易變成個資倉庫。本章把人名換成 `p0`、`p1`，只留 invariant 需要的欄位；span 上不用 `record_exception`，因為 stack trace 會帶本機路徑。
7. **太嚴的 invariant 進了告警**：正確的服務 burn rate 128。告警疲勞的結局通常是「調鬆門檻」，而調鬆門檻正是 `t1-loosen` 那種 PR。新 invariant 先只記錄、量一陣子誤報率，再進 SLO。

## 進階：再往深一層

- **多窗口、多 burn rate 告警**：SRE Workbook 第 5 章 Table 5-8 的起點是 1 小時／5 分鐘窗 burn rate 14.4、6 小時／30 分鐘窗 burn rate 6 要 page，3 天／6 小時窗 burn rate 1 開 ticket。短窗的作用，該章的說法是「to check if the error budget is still being consumed as we trigger the alert」，問題結束後告警能很快停下來。把 `report.py slo` 改成滑動窗口，對 `events.jsonl` 依時間切片就能實作。
- **跨請求的 invariant**：「每天所有分帳的總額 = 所有付款的總額」「同一筆付款不會被結算兩次」這類守恆要看很多筆事件，適合放在離線對帳作業或串流處理裡，用 trace id 回連到單筆。
- **違反 → 回歸測試**：每一筆違反的事件都是一個現成的反例。把它的請求轉成 pytest 案例或 Hypothesis 的 `@example`，加進 [Ch 15](./15-property-based-testing.md) 的 property，線上抓到的 bug 就不會在下一個 agent 的 PR 裡回來。
- **在 Collector 做遮蔽**：本章在應用程式裡匿名化；正式環境常再加一層 OpenTelemetry Collector 的 attributes／transform processor，讓任何服務送出的 email、姓名都進不了後端（[Ch 38](./38-trajectory-eval-tracing.md) 提過同一個做法）。
- **tail-based sampling**：trace 量大時要取樣。先決定要不要留、再看內容的 head sampling，會把少數違反的 trace 丟掉；tail-based sampling 等整條 trace 結束、看到 `av.invariant.violations > 0` 再決定保留。本章沒有實作這一段。

## 動手練習

1. 讓 `split.fair_same_weight` 不再漏掉 `"2/2"`：在 `invariants.py` 裡用 `spec_oracle.arith` 的 `ast` 寫法算出真正的權重（不准 `eval`），重跑 `run.sh` 第 7 節，確認漏報變 0、誤報仍是 0。想一想：這樣做之後，監控和 API 對「權重算式」的理解是不是又變成同一份程式碼？
2. 替 API 加一條 `POST /convert`（在 `service.py` 的子類別裡，`lab/tabsplit/` 不動），在 `traffic.py` 加換匯流量，寫一條 model-based invariant 用 `Decimal` 檢查結果。它抓得到 B3、B4 的哪幾筆？量一下這條 invariant 每筆的成本，決定要不要抽樣。
3. 把 `service.py` 的 API 改成對 `ValueError` 回 400（在子類別裡包一層），重跑第 11 節。黑箱 SLI 和白箱 SLI 現在差多少？
4. 延伸 `guard.py`：除了受保護路徑，再偵測「issue 的完成條件被改寫」與「`traffic.jsonl` 被換掉」。用一個把 `traffic.jsonl` 裡所有 `paired` 列刪掉的 diff 測它。

## 本章重點整理

- 線上 invariant 是把 Part 3 的 property 搬到每一個真實請求上；搬得上線的主要是 invariant 與「不 crash」，而且只能用線上看得到的資料判斷。
- 監控中介層包住 handler、不改應用程式；預設 fail-open（只記錄，並且要實測），金額守恆這類可以逐條升級成 fail-closed。
- 一筆請求一個寬的結構化事件，metrics 做聚合與告警，span 把違反掛在請求上；事件存了請求與回應，任何 invariant 都能回頭重判舊流量。
- invariant 自己會錯：同源的 0/19、太鬆的 0/55、太嚴的在正確實作上誤報 72 筆；要用已知會觸發的流量和一個修好的版本驗它。
- 正確性可以是 SLI：事件式、白箱、排除規格內的拒絕；burn rate 決定要不要叫人。
- 自動閉環最危險的修法是改監控：監控要放在受保護路徑，驗收要用可信版本重判。

## 自我檢核

- [ ] 不看本章，說出把一條 Ch 16 的 property 搬上線時的三個限制，並各舉一條搬不上去或要改寫的 property。
- [ ] 同事說「我們的金額守恆檢查從來沒響過，所以 parser 沒問題」。用本章哪一組數字回他？你會先問他的 oracle 從哪裡來？
- [ ] 解釋為什麼修好 B2、B8 之後黑箱可用性變差，以及白箱 SLI 怎麼避開這個陷阱。
- [ ] 你負責的服務有一條 invariant 誤報率 15%，主管要你「讓它別再叫」。列出三種做法，說出哪一種和 `t1-loosen` 是同一件事。
- [ ] 設計一個「告警 → issue → agent 修」的流程：哪些檔案要保護？驗收由誰、用哪一份程式碼判？
- [ ] 想一個你工作中的服務：哪一條正確性規則可以寫成線上 invariant？它要 fail-open 還是 fail-closed？你的流量會觸發它嗎？

## 延伸閱讀

### 書籍

- **[Site Reliability Engineering](https://sre.google/sre-book/table-of-contents/)** — Beyer、Jones、Petoff、Murphy 編（O'Reilly，2016；Google 官網免費全文）
  - **讀哪裡**：[第 4 章 Service Level Objectives](https://sre.google/sre-book/service-level-objectives/) 的 SLI／SLO／SLA 定義與「Control Measures」控制迴圈；[第 3 章 Embracing Risk](https://sre.google/sre-book/embracing-risk/) 的「Motivation for Error Budgets」；[第 6 章 Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) 的白箱／黑箱與四個黃金訊號。
  - **學到什麼**：本章的 SLO 與 error budget 定義、「200 但內容錯也是錯誤」的出處。注意第 4 章說正確性「usually not an SRE responsibility」，本章的立場是對金流類服務要把它拉回來。出版近十年，概念仍是業界通用語彙；前提知識：知道什麼是 RPC 與延遲百分位數。
- **[The Site Reliability Workbook](https://sre.google/workbook/alerting-on-slos/)** — 第 5 章 Alerting on SLOs，Steven Thurgood 等（O'Reilly，2018）
  - **讀哪裡**：burn rate 的定義、Table 5-4（burn rate 與耗盡時間）、Table 5-8（多窗口多 burn rate 的建議參數）。
  - **學到什麼**：怎麼把本章的 burn rate 變成不吵又不漏的告警規則；章內從「錯誤率 ≥ SLO 門檻」到「多窗口多 burn rate」六種做法，逐一用 precision、recall、detection time、reset time 四個指標比較。前提：讀過上一本的第 4 章。
- **《Observability Engineering》** — Charity Majors、Liz Fong-Jones、George Miranda（O'Reilly，2022）；[Honeycomb 提供的免費下載頁](https://www.honeycomb.io/observability-engineering-oreilly-book)（要填表）
  - **讀哪裡**：第 5 章「Structured Events Are the Building Blocks of Observability」（寬事件的定義，本章日誌的形狀）；第 12 章「Using Service-Level Objectives for Reliability」（事件式 SLI、症狀告警 vs 原因告警）；第 13 章「Acting on and Debugging SLO-Based Alerts」（error budget burn alert 與「Forecasting to Create a Predictive Burn Alert」）。
  - **學到什麼**：為什麼要存全解析度的事件而不只是 metrics，以及 SLO 告警之後怎麼除錯。作者之一是 Honeycomb 的共同創辦人，部分章節帶有該公司產品的觀點，讀的時候分開「原則」與「工具」。前提：本章與 harness_engineering Ch 35。本章逐段讀了第 5、12 章的相關段落，第 13 章只核對了小節標題，其餘章節沒有讀。

### 官方文件 / Spec

- **[OpenTelemetry：HTTP metrics semantic conventions](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/)**
  - **讀哪裡**：`http.server.request.duration` 的屬性表與 `error.type` 的說明（沒有狀態碼時填例外類別名）。
  - **學到什麼**：本章 histogram 名稱與屬性的出處；標 Stable 的部分可以放心依賴，GenAI 那類 Development 狀態的要釘版本（Ch 38）。
- **[OpenTelemetry：Metrics 概念](https://opentelemetry.io/docs/concepts/signals/metrics/)** 與 **[opentelemetry-python：metrics.export](https://opentelemetry-python.readthedocs.io/en/latest/sdk/metrics.export.html)**
  - **讀哪裡**：概念頁的各種 instrument（Counter、Histogram、Gauge）與 Views；Python 文件的 `ConsoleMetricExporter`、`PeriodicExportingMetricReader`、`InMemoryMetricReader`。
  - **學到什麼**：為什麼 metrics 是在 SDK 端聚合、多久匯出一次，以及本章「關機時才匯出」的設定怎麼來的。前提：會讀 Python 類別文件。
- **[OpenTelemetry：Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)**
  - **讀哪裡**：LogRecord 的欄位清單，特別是 TraceId、SpanId。
  - **學到什麼**：日誌和 trace 怎麼靠這兩個欄位互查；本章用標準函式庫寫 JSON 行，但欄位語意照這份規格。

監控告訴我們線上出了什麼事；但「該在哪一層投資、團隊做到哪一步了」是另一個問題。最後一章把全課的工具排成一張成熟度地圖，談怎麼在團隊裡導入、用哪些指標判斷它有沒有用。

→ [Ch 46 團隊導入：成熟度模型、指標與反模式](./46-team-adoption.md)

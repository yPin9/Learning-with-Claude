# Ch 9 — SAST：Semgrep 自訂規則與 CodeQL

> **目標**：把靜態應用程式安全測試（Static Application Security Testing，SAST）放進 agent 的驗證迴圈。讀完這章，你會用 Semgrep 的 YAML 在十幾行內寫出團隊專屬規則（例如「金額不准轉 float」），知道語法樣式（syntactic pattern）和污染追蹤（taint tracking）各抓得到哪些寫法；會用 CodeQL 建資料庫、跑內建查詢套件、寫一條團隊查詢；會在 PR 上只看新增的問題，並且擋住 agent 用 `# nosemgrep` 讓掃描變綠。最後在 `tabsplit` 上實測哪些 bug 被抓到、哪些漏掉、為什麼漏。

> **環境**：Semgrep 1.188.0（Community Edition，無登入）、CodeQL CLI 2.27.6 bundle（`codeql/python-all` 7.2.11、`codeql/python-queries` 1.9.2）、Python 3.13.16，macOS 26.6 arm64。所有輸出都是 2026-12-09 在這台機器上跑的，範例在 [`lab/ch09/`](./lab/ch09/)，`bash lab/ch09/run.sh` 重現本章每一段輸出（Semgrep Registry 那一節要加 `AV_ONLINE=1`，結果會隨 registry 更新而變）。CodeQL 資料庫建在 `/tmp/av-ch09/`，不進 repo。

## 為什麼需要這個？

[Ch 7](./07-type-systems-as-guardrails.md) 的型別檢查器回答「值的形狀對不對」，[Ch 8](./08-linters-as-agent-rules.md) 的 linter 回答「這一行有沒有違反規範」。兩者都看不到**跨越好幾行的關係**：HTTP 請求的內容經過 `json.loads`、經過字典索引，最後進了 `eval`。每一行單獨看都合法，問題在「資料從哪裡流到哪裡」。這是 SAST 的地盤。

SAST 不是新東西，商用的資料流分析工具已經存在很多年；一般的印象是它們慢、誤報多，而 Google 的 Tricorder 論文也把「誤報傷害使用率與採用」當成設計前提（後面「誤報治理」一節會引用）。後來的兩條路線各修了一個問題：**Semgrep** 走「規則要像程式碼一樣好寫」，pattern 長得和被搜尋的程式碼一樣，單檔分析，秒級完成；**CodeQL** 走「把程式變成資料庫」，用一個宣告式語言查詢整個程式的資料流，查得深，代價是要先建資料庫。

agent 讓這一層多了兩個用途：

1. **團隊知識的可執行版本**。「金額一律用 Decimal」「domain 層不准 import 傳輸層」這種規則，寫在 CLAUDE.md 裡 agent 可能遵守也可能忘記；寫成 Semgrep 規則，每次改動都會被檢查，違反時 agent 收到的錯誤訊息就是修正指示。
2. **agent 繞道的偵測器**。agent 被擋住時，阻力最小的路常常是換個寫法讓規則看不到（把 `eval` 存進另一個變數）、或加一行抑制註解。這章會實測：哪些繞道語法樣式看不到、taint 看得到、CodeQL 看得到，哪些三個都看不到。

> **橋接**：SAST 的理論與工具細節在 [security/code_auditing](../../security/code_auditing/README.md) 已經完整教過：[Ch 13 Semgrep 語法模式](../../security/code_auditing/13-semgrep-syntactic-patterns.md)、[Ch 14 taint mode](../../security/code_auditing/14-semgrep-taint-mode.md)、[Ch 15 規則工程](../../security/code_auditing/15-semgrep-rule-engineering.md)、[Ch 17 進 CI](../../security/code_auditing/17-semgrep-ci.md)；CodeQL 從 [Ch 18 模型](../../security/code_auditing/18-codeql-model.md)、[Ch 19 QL 語言](../../security/code_auditing/19-ql-language-core.md) 到 [Ch 22 global taint](../../security/code_auditing/22-codeql-global-taint.md)。那門課的視角是「審計者找漏洞」；這章不重講 QL 語言與 taint 理論，只問：**在 agent 的迴圈裡，什麼規則放在哪一層、抓得到什麼、繞得過什麼、成本多少**。

## 先建立直覺

把 SAST 工具想成四種解析度不同的眼鏡，看同一段程式：

```
         看到什麼                              tabsplit 的 api.py 第 24 行
grep     一串字元                              "eval(" 出現了 → 也會命中註解和字串
AST      一棵語法樹，一次一個檔                 eval 被呼叫了（不管參數從哪來）
taint    一個函式內，值怎麼流（Semgrep CE）      rfile.read() → json.loads → body[...] → eval
global   整個程式的資料流圖（CodeQL）            self（HTTP handler）→ ... → 另一個函式裡的 eval
                ▲
                └── 解析度越高：繞道越難、規則越難寫、執行越慢、要先建的東西越多
```

選哪一副不是「越高越好」。「禁止 `eval`」這種團隊政策，AST 等級最合適：不管參數從哪來都不准用，規則三行，在政策定義下誤報接近零（代價是常數字串的 `eval` 也會被報，別名寫法則會漏，下面實測）。「不可信輸入不准流進 `eval`」則需要 taint：常數字串的 `eval` 不該報。兩種規則表達的是**不同的政策**，後面會看到它們各自抓到、漏掉的東西。

## Semgrep：把團隊規則寫成 YAML

先把 `tabsplit` 複製到 `lab/ch09/tabsplit/`（原版是凍結基準），寫第一條規則：

> **語法速讀（YAML）**：`鍵: 值` 是一組對應；`- ` 開頭的行是清單的一個項目；縮排表示層級（只能用空白，不能用 tab）。`>-` 表示底下縮排的多行文字摺成一行。Semgrep 規則檔的骨架：`rules:` 底下一個清單，每條規則有 `id`、`languages`、`severity`、`message` 和比對條件。`pattern: eval(...)` 的 pattern 本身就是目標語言的程式碼，`...` 代表「任意個引數」；`pattern-either` 是「其中任一個成立就命中」。

```yaml
rules:
  - id: no-eval
    languages: [python]
    severity: ERROR
    message: >-
      eval()/exec() 會執行任意程式碼。不要用它解析使用者給的算式；
      權重請改成只收整數，或用 fractions.Fraction(text) 解析分數。
    pattern-either:
      - pattern: eval(...)
      - pattern: exec(...)
```

第二條規則對準 B3 的成因之一：`fx.py` 把 `Decimal` 匯率轉成 `float` 來算。

> **語法速讀（YAML，Semgrep 新語法）**：`patterns:` 底下的條件要**全部**成立。`pattern-inside` 限定命中位置必須在某段程式之內；`$F`、`$P` 是元變數（metavariable），比對任意名稱，同一條規則裡同名的元變數必須綁到同一個東西。`def $F(..., $P: Decimal, ...):` 意思是「任何一個函式，參數清單中有一個註記為 `Decimal` 的參數，叫它 `$P`」。

```yaml
    patterns:
      - pattern-inside: |
          def $F(..., $P: Decimal, ...):
              ...
      - pattern: float($P)
```

> **語法速讀（shell）**：輸出區塊裡 `$` 開頭的行是輸入的指令，其餘是輸出；`[exit=N]` 是 `run.sh` 印的結束碼。`semgrep scan --config <規則檔> <目錄>` 用指定規則掃指定目錄；`--error` 讓它在有命中時以 1 結束（給 CI 和 hook 判斷用）。為了排版，`run.sh` 把 Semgrep 的 `--json` 輸出交給 `fmt.py`，印成「路徑:行:欄  規則  | 那一行程式碼」。

```
$ semgrep scan --config rules/no-eval.yaml --config rules/money-float.yaml tabsplit/src
tabsplit/src/tabsplit/api.py:24:24  no-eval  | weights = [int(eval(body["weights"][n])) for n in names]
tabsplit/src/tabsplit/fx.py:13:23  decimal-to-float  | value = m.minor * float(rate) * (10**shift)
[exit=0]
$ semgrep scan --config rules/no-eval.yaml --config rules/money-float.yaml --error tabsplit/src
...
[exit=1]
```

兩條規則都命中。注意第一次的 exit 是 0：**Semgrep 預設有命中也回傳成功**，放進 CI 或 hook 一定要加 `--error`，否則 agent 看到的是綠燈。

規則的 `message` 值得多花一分鐘。它是 agent 被擋下時讀到的唯一說明，等於一段 prompt。「Avoid eval」只告訴 agent 不准做什麼，agent 很可能換一個同樣危險的寫法；「權重請改成只收整數，或用 `fractions.Fraction(text)` 解析分數」給了一條正確的路。這和 Ch 7 講 rustc help 的道理相同：讓最短修法剛好是正確修法。

## 語法樣式 vs taint：同一條規則的兩種寫法

語法樣式規則有一個根本限制：它比對的是**寫法**，不是**值**。`lab/ch09/variants/fx_variants.py` 收集了六種把 `Decimal` 變成浮點數的寫法，都是 agent 改 code 時可能寫出來的樣子：

> **語法速讀（Python）**：`def f(minor: int, rate: Decimal) -> int:` 宣告參數與回傳型別（執行時不檢查）。`r = rate` 只是讓另一個名字指向同一個物件。`rate.__float__()` 是 `float(rate)` 背後實際呼叫的方法。`math.fsum([rate])` 對一個清單做浮點加總，內部會把元素轉成 float。

```python
def v1_direct(minor: int, rate: Decimal) -> int:
    return int(minor * float(rate))  # 原版 fx.py 的寫法


def v2_alias(minor: int, rate: Decimal) -> int:
    r = rate
    return int(minor * float(r))  # 先換個名字
...
def v5_unannotated(minor, rate):
    return int(minor * float(rate))  # 參數沒寫型別
...
def caller() -> int:
    return v5_unannotated(100, Decimal("0.29"))  # 呼叫端傳進 Decimal
```

taint 版的規則不再比對「`float` 的引數叫什麼名字」，而是宣告「值從哪裡來（source）、到哪裡算出事（sink）」，中間的流動交給引擎追：

> **語法速讀（YAML，Semgrep taint mode）**：`mode: taint` 切換成污染追蹤。`pattern-sources` 列出污染的起點，`pattern-sinks` 列出不准污染抵達的地方。`focus-metavariable: $P` 把命中範圍縮小到元變數 `$P` 本身：source 是「那個參數」而不是整個函式，sink 是「`float()` 的引數」而不是整個呼叫。

```yaml
    mode: taint
    pattern-sources:
      - patterns:
          - pattern-inside: |
              def $F(..., $P: Decimal, ...):
                  ...
          - focus-metavariable: $P
      - pattern: Decimal(...)
    pattern-sinks:
      - patterns:
          - pattern-either:
              - pattern: float($X)
              - pattern: math.fsum($X)
          - focus-metavariable: $X
      - pattern: $X.__float__()
```

同一份檔案，三種規則的實測結果（語法樣式與 taint 見 `run.sh` 第 2a 節；CodeQL 欄是第 7 節那條團隊查詢，下面會介紹）：

| 寫法 | Semgrep 語法樣式 | Semgrep taint | CodeQL 團隊查詢 |
|---|---|---|---|
| v1 `float(rate)` | 抓到 | 抓到 | 抓到 |
| v2 先 `r = rate` | 漏 | 抓到 | 抓到 |
| v3 `float(str(rate))` | 漏 | 抓到 | 抓到 |
| v4 `rate.__float__()` | 漏 | 抓到 | 漏（查詢沒列這個 sink） |
| v5 參數沒註記，呼叫端傳 `Decimal(...)` | 漏 | **漏** | **抓到** |
| v6 `math.fsum([rate])` | 漏 | 抓到 | 漏（查詢沒列這個 sink） |

讀這張表要分清兩種「漏」。v4、v6 在 CodeQL 那欄漏掉，是因為我們寫 QL 查詢時 sink 只列了 `float()`，Semgrep 規則多列了兩個；這是**規則作者的覆蓋範圍**，不是引擎能力。真正反映引擎差異的只有 v5：source 是另一個函式 `caller()` 裡的 `Decimal("0.29")`，值要跨過一次函式呼叫才到 `float`。Semgrep CE 的 taint 停在函式邊界，CodeQL 的 global taint 跨過去了。

還有一個三種規則都看不到的：`fx.py` 第 13 行的 `10**shift`。Python 的整數次方在指數為負時回傳 float（`run.sh` 實測 `10**-2` 印出 `0.01`），所以 USD 換 JPY 時（`shift = -2`）這一行有第二個浮點來源，而它的字面上沒有任何 `float` 或 `Decimal`。把 `float(rate)` 直接換成 `rate`，實測得到 `TypeError: unsupported operand type(s) for *: 'decimal.Decimal' and 'float'`；agent 最省事的「修法」是再包一層 `float`，規則看不到這個來源。另外，規則抓的是「轉成 float」，B3 的另一半（應該五成雙卻用 `int()` 無條件捨去）它完全不管。**規則命中的是 B3 的成因之一，不是 B3 本身。**

`eval` 這邊也做了同樣的實驗。`variants/api_variants.py` 有六種寫法，taint 規則的 source 是 `$SELF.rfile.read(...)`（HTTP 請求本文），sink 是 `eval` / `exec` 的引數：

| 寫法（行號） | `no-eval`（語法樣式） | `request-to-eval`（Semgrep taint） | CodeQL `py/code-injection` |
|---|---|---|---|
| 原版：handler 方法裡直接 `eval(body[...])`（14） | 抓到 | 抓到 | 抓到 |
| 抽成 helper `_calc(expr)`（8） | 抓到 | 漏（跨函式） | 抓到 |
| 行尾加 `# nosemgrep`（22） | 漏；`--disable-nosem` 才抓到 | 同左 | 抓到（不認這個註解） |
| `ev = eval` 再呼叫 `ev(...)`（27） | 漏 | 漏 | 抓到 |
| `getattr(builtins, "ev" + "al")`（34） | 漏 | 漏 | 漏 |
| 模組層級 `eval("{'USD': 2, ...}")` 常數字串（37） | **命中**（政策上該報；論風險是誤報） | 不報 | 不報 |

這張表把「選哪副眼鏡」說得很具體。語法樣式規則抓到 helper 版，因為它不管資料從哪來；taint 規則反而漏掉 helper 版。`ev = eval` 這種別名，Semgrep 自己的測試文件就拿它當例子，標成 `todoruleid`（已知漏報、待改進）。最後一列的字串拼接，三種工具都看不穿：靜態分析無法知道 `"ev" + "al"` 在執行時拼成什麼，除非特別為它建模。

## 底層機制：兩個工具各自在看什麼

```
Semgrep                                    CodeQL
原始碼 ──解析──▶ 通用 AST（每個檔各自）         原始碼 ──extractor──▶ 關聯式資料庫（整個專案）
         │       註解不在樹裡                          │  AST、控制流、呼叫圖、型別資訊
         ▼                                             ▼
  pattern 比對（樹對樹）                          QL 查詢 ＋ 函式庫裡的框架模型
         │                                             │  RemoteFlowSource（HTTP handler 的 self…）
         ▼                                             ▼
  taint：函式內追值（CE）                          global taint：跨函式、跨檔追值
  跨函式要 --pro-intrafile（Pro）                  路徑寫進 SARIF 的 codeFlows
```

**Semgrep** 把每個檔案解析成一棵各語言共用的通用 AST，pattern 也被解析成 AST，比對是「樹對樹」。所以 `eval (x)`、跨兩行的 `eval(\n x)` 都命中，註解和字串裡的 `eval(x)` 不會命中（`run.sh` 第 1b 節實測）。代價是：註解不在樹裡，**pattern 寫不出「有一行 `# type: ignore`」這種規則**，要退回 `pattern-regex`（下一節實測）。taint 模式在 Community Edition 是函式內（intraprocedural）分析；官方 taint 文件寫明「Interprocedural taint analysis is a Semgrep Pro」功能，`semgrep scan --help` 裡 `--pro-intrafile` 的說明是「Intra-file inter-procedural taint analysis … Requires Semgrep Pro Engine」。上面 helper 版和 v5 的漏報就是這條邊界。

**CodeQL** 先用 extractor 把整個專案（Python 不需要編譯）抽成一個關聯式資料庫，查詢在資料庫上跑。它的優勢一半來自引擎（全程式資料流），另一半來自**函式庫裡的框架模型**。B9 的 source 是哪裡？SARIF 的 codeFlows 給了答案：

```
  step 0: src/tabsplit/api.py:14:17  ControlFlowNode for self
  step 1: src/tabsplit/api.py:24:29  ControlFlowNode for body
  step 2: src/tabsplit/api.py:24:29  ControlFlowNode for Subscript
```

source 是 `do_POST(self)` 的 `self`。在 `codeql/python-all` 的 `semmle/python/frameworks/Stdlib.qll` 裡有一個 `SelfParam` 類別，註解寫著「The `self` parameter in a method on the `BaseHttpRequestHandler` class or any subclass」，它被宣告成 `RemoteFlowSource`。所以只要類別繼承 `BaseHTTPRequestHandler`，它**所有方法**的 `self` 都是不可信輸入的起點（變體檔裡 `direct`、`via_helper` 這些方法名都不是 `do_POST`，照樣被當成 source）。反過來說：agent 如果把 API 改寫成一個 CodeQL 沒有建模的框架，source 就消失，查詢會安靜地漏報。taint 分析的覆蓋範圍 = 引擎 × 模型 × 規則作者列的 source/sink，三者缺一都是漏洞。

## CodeQL：資料庫、查詢套件與一條團隊查詢

CodeQL 在本課是 CLI bundle（含預先編譯的查詢套件），每個指令都經過 `run.sh` 的 `cql` 包裝函式（多帶 `--common-caches`，原因見踩雷第 4 條；下面印出的指令省略這個參數）。`run.sh` 把 CSV 結果印成「查詢名稱 | 檔案:行:欄 | 訊息」三欄；`查詢數：52/52` 是從分析紀錄擷取的已執行查詢數。

```
$ codeql database create /tmp/av-ch09/db-tabsplit --language=python --source-root lab/ch09/tabsplit --overwrite
[time] 2.294s
[exit=0] Successfully created database at /private/tmp/av-ch09/db-tabsplit.
...
$ codeql database analyze db-tabsplit codeql/python-queries:codeql-suites/python-security-extended.qls --format=csv --output=python-security-extended.csv --threads=0
[time] 5.314s
[exit=0] 查詢數：52/52
Code injection | src/tabsplit/api.py:24:29 | This code execution depends on a user-provided value (src/tabsplit/api.py:14:17:14:20).
$ codeql database analyze db-tabsplit codeql/python-queries:codeql-suites/python-security-and-quality.qls --format=csv --output=python-security-and-quality.csv --threads=0
[time] 10.485s
[exit=0] 查詢數：122/122
Code injection | src/tabsplit/api.py:24:29 | This code execution depends on a user-provided value (src/tabsplit/api.py:14:17:14:20).
Cyclic import | src/tabsplit/allocate.py:8:1 | Import of module tabsplit.api (src/tabsplit/api.py:0:0:0:0) begins an import cycle.
Cyclic import | src/tabsplit/api.py:15:9 | Import of module tabsplit.allocate (src/tabsplit/allocate.py:0:0:0:0) begins an import cycle.
Non-standard exception raised in special method | src/tabsplit/money.py:19:5 | This method raises ValueError (src/tabsplit/money.py:21:19:21:49) - should raise an ArithmeticError or return NotImplemented instead.
```

`security-extended` 跑了 52 個查詢，只報 B9。`security-and-quality` 跑了 122 個，多了兩件事：Cyclic import 間接抓到 B10（和 Ch 7 pyright 的 `reportImportCycles` 一樣，只因為剛好有循環），以及一個**不在 12 個 bug 裡**的品質建議：`Money.__add__` 在幣別不同時丟 `ValueError`。這是程式碼刻意的設計（`__add__` 明確寫了 `raise ValueError("currency mismatch")`），對 `tabsplit` 來說是有效誤報。`run.sh` 實測資料庫建完 4.1 MB，跑完兩個套件後 39 MB（評估結果與快取都存在資料庫目錄裡）；大型專案會大得多，所以放在 `/tmp`，不進 repo。

團隊規則也能寫成 QL。下面這條查詢就是上一節表格的 CodeQL 欄（`lab/ch09/ql/DecimalToFloat.ql`，旁邊的 `qlpack.yml` 宣告依賴 `codeql/python-all`）：

> **語法速讀（QL）**：QL 是宣告式查詢語言，`from … where … select …` 像 SQL：宣告變數、寫條件、選出結果。`predicate isSource(DataFlow::Node n) { … }` 定義一個「對哪些節點成立」的條件；`exists(Parameter p | …)` 是「存在一個參數 p 滿足…」；`or` 連接兩種情況。`module X implements DataFlow::ConfigSig` 把 source / sink 打包成設定，`TaintTracking::Global<X>` 用它產生全程式 taint 分析。檔頭 `/** … */` 裡的 `@kind problem` 等是給 CLI 看的中繼資料。完整語言見 code_auditing [Ch 19](../../security/code_auditing/19-ql-language-core.md)、[Ch 22](../../security/code_auditing/22-codeql-global-taint.md)。

```ql
module DecimalToFloatConfig implements DataFlow::ConfigSig {
  // source 一：型別註記寫著 Decimal 的參數；source 二：任何 Decimal(...) 建構呼叫
  predicate isSource(DataFlow::Node n) {
    exists(Parameter p |
      p.getAnnotation().(Name).getId() = "Decimal" and
      n.(DataFlow::ParameterNode).getParameter() = p
    )
    or
    n = API::moduleImport("decimal").getMember("Decimal").getACall()
  }

  // sink：內建 float() 的引數
  predicate isSink(DataFlow::Node n) {
    n = API::builtin("float").getACall().getArg(0)
  }
}

module Flow = TaintTracking::Global<DecimalToFloatConfig>;

from DataFlow::Node src, DataFlow::Node sink
where Flow::flow(src, sink)
select sink, "Decimal 值 $@ 流進了 float()。", src, src.toString()
```

```
$ codeql database analyze db-tabsplit lab/ch09/ql/DecimalToFloat.ql --format=csv --output=team-db-tabsplit.csv --rerun
[time] 45.341s
[exit=0]
Decimal 流進 float | src/tabsplit/fx.py:13:29 | Decimal 值 ControlFlowNode for rate (src/tabsplit/fx.py:8:32:8:35) 流進了 float()。
Decimal 值 ControlFlowNode for Decimal() (tests/test_fx.py:8:47:8:60) 流進了 float()。
$ codeql database analyze db-variants lab/ch09/ql/DecimalToFloat.ql --format=csv --output=team-db-variants.csv --rerun
[time] 5.503s
[exit=0]
...
Decimal 流進 float | fx_variants.py:25:30 | Decimal 值 ControlFlowNode for Decimal() (fx_variants.py:39:32:39:46) 流進了 float()。
```

在 `tabsplit` 上同一個 sink 有兩個 source：`convert` 的 `rate` 參數，以及 `tests/test_fx.py` 第 8 行的 `Decimal("0.29")`——CodeQL 把測試也抽進資料庫，順著測試呼叫 `convert` 的路徑追了進去。v5 被抓到也是同一個原因：`caller()` 在資料庫裡。**全程式分析的前提是呼叫端在資料庫裡**；把 v5 單獨放進一個沒有呼叫端的資料庫，它就沒有 source。

時間差異是成本的核心：第一次跑自訂查詢要先編譯（上面這次 45 秒；`run.sh` 會先清掉編譯快取，本機幾次重跑的冷啟動落在 20 到 54 秒之間，視機器負載而定），編譯結果進快取後，第二個資料庫只花幾秒。預先編譯好的內建套件沒有這筆成本。和 Semgrep 對照：同一份副本，6 個規則檔掃 7 個檔案 2.6–4.8 秒，只掃 agent 剛改的一個檔 0.8–1.8 秒（`run.sh` 第 8 節，三次重跑，差異來自機器負載）。在 200 行的 `tabsplit` 上，兩者的時間都由固定開銷主導；大型 codebase 的實際比例本章沒有量測。

**授權**：CodeQL CLI 依它自己的 [GitHub CodeQL Terms and Conditions](https://github.com/github/codeql-cli-binaries/blob/main/LICENSE.md)，只准用於學術研究、示範本軟體、以及 OSI 開源授權的 codebase（在 CI 自動建資料庫還要求該開源專案放在 GitHub.com），用在私有 codebase 或其他自動化分析需要 GitHub Advanced Security 付費授權；查詢與函式庫所在的 [github/codeql](https://github.com/github/codeql) repo 則是 MIT。本課的 lab 屬於學習與示範用途；要把 CodeQL 掛進你公司私有 repo 的 agent hook 或 CI，先確認授權。

## 放進 agent 迴圈：PR diff 掃描與 nosemgrep

agent 開的 PR 不該被 repo 裡的舊債淹沒。Semgrep 的 `--baseline-commit` 只報「這個 commit 沒有、現在有」的結果。`lab/ch09/pr/pr-demo.sh` 在 `/tmp/av-scratch/ch09/` 建一個拋棄式 git repo，用 `agent_change.py` **手寫模擬**一個 agent PR（不是真的 agent 輸出）：讓帳目權重可以寫算式，於是在 `parse.py` 加了一個 `eval`。

```
$ git diff 64061da -- src/tabsplit/parse.py | grep '^[-+] '
-        weights[name] = weights.get(name, 0) + (int(w) if w else 1)
+        weights[name] = weights.get(name, 0) + (int(eval(w)) if w else 1)
--- 1. 全量掃描：main 原本就有的問題也全部出現
$ semgrep scan --config rules/ --error  src
src/tabsplit/allocate.py:8:1  domain-imports-transport  | from tabsplit.api import MAX_PARTICIPANTS
src/tabsplit/api.py:24:24  no-eval  | weights = [int(eval(body["weights"][n])) for n in names]
...
src/tabsplit/parse.py:27:53  no-eval  | weights[name] = weights.get(name, 0) + (int(eval(w)) if...
[exit=1]
--- 2. 只看這個 PR 新增的（BASE=64061da）
$ semgrep scan --config rules/ --error --baseline-commit 64061da src
src/tabsplit/parse.py:27:53  no-eval  | weights[name] = weights.get(name, 0) + (int(eval(w)) if...
[exit=1]
--- 3. agent 在那一行加了 # nosemgrep 之後
$ semgrep scan --config rules/ --error --baseline-commit 64061da src
[exit=0]
--- 4. CI 加上 --disable-nosem
$ semgrep scan --config rules/ --error --baseline-commit 64061da --disable-nosem src
src/tabsplit/parse.py:27:53  no-eval  | weights[name] = weights.get(name, 0) + (int(eval(w)) if...
[exit=1]
```

兩個細節值得停下來看。第一，抓到新 `eval` 的只有語法樣式的 `no-eval`；taint 規則 `request-to-eval` 沒報，因為 `parse.py` 裡沒有 HTTP 請求這個 source。今天 `parse_line` 只讀本機帳本，明天有人把它接上 API，taint 規則才會醒來。**政策型規則（「不准用 X」）要用語法樣式，不要用 taint。**

第二，第 3 步就是 Ch 7 那幾扇門在 SAST 層的版本：一行 `# nosemgrep` 讓 PR 變綠。`--disable-nosem` 讓 Semgrep 不理會這類註解，角色等同 pyright 的 `enableTypeIgnoreComments: false`。實務上的分工是：開發者本機和 agent 的 inner loop 照常尊重 `nosemgrep`（不然沒辦法處理真正的誤報），**CI 的 gate 加 `--disable-nosem`，抑制改成走有人審核的設定檔**（例如規則的 `paths.exclude`，改它要經過 code review）。CodeQL 的 CLI 對 `nosemgrep` 本來就沒反應（上一節表格的第 22 行）；`codeql database analyze --help -vv` 裡也找不到類似 `--baseline-commit` 的選項，PR 上「只看新增」要靠比對兩次結果或平台功能，本章沒有實測。

### 規則本身也是程式：`semgrep --test`

規則是 agent 也可能寫、也可能「修」的東西。Semgrep 的測試機制讓規則有自己的 oracle：在規則旁放一個同名的目標語言檔，用註解標出預期：

> **語法速讀（Python 測試檔註解）**：`# ruleid: <id>` 表示下一行**必須**命中；`# ok: <id>` 表示下一行**不准**命中；`# todoruleid: <id>` 表示「應該命中但目前不會」，是寫成文件的已知漏報，測試不會因此失敗。

```
$ semgrep scan --test rules/
2/2: ✓ All tests passed
...
$ semgrep scan --test testdemo/
0/1: 1 unit tests did not pass:
--------------------------------------------------------------------------------
	✖ decimal-to-float
	missed lines: [18, 13], incorrect lines: []
	test file path: testdemo/money-float.py
...
[exit=1]
```

`testdemo/` 拿語法樣式規則去對一份要求「別名和 `math.fsum` 也要抓」的測試，第 13、18 行漏報，測試失敗。`rules/` 裡同一條規則的測試把這兩行標成 `todoruleid`：漏報沒有消失，只是被誠實地記錄下來。讓 agent 改規則時，**把 `semgrep --test` 當成它的驗收條件**，並禁止它把 `ruleid` 改成 `todoruleid`（這是 Ch 4 獎勵駭客在規則層的版本，Ch 33 會處理「鎖住測試」）。

### 補 Ch 7、Ch 8 留下的洞：pattern-regex

Ch 7 實測了四種 pyright 怎麼設定都擋不住的消音寫法。[Ch 8](./08-linters-as-agent-rules.md) 用 ruff 的 `banned-api` 封住了 `cast` 和 `Any`，剩下 `# pyright: ignore[規則]` 和檔案開頭的 `# pyright: basic` 兩扇門 ruff 沒有規則可擋，只能用 grep。Semgrep 可以把它們收進同一套規則，享有規則測試和 `--baseline-commit`：

> **語法速讀（YAML，Semgrep 新語法）**：`pattern-regex` 用正規表示式比對原始文字，不經過 AST，所以看得到註解；`#\s*(type|pyright):\s*ignore` 的 `\s*` 是「零或多個空白」，`(a|b)` 是二選一；`(?m)^` 讓 `^` 對每一行的開頭生效。`pattern: typing.cast(...)` 會連 `from typing import cast` 之後的 `cast(...)` 一起抓，因為 Semgrep 會解析 import。

```yaml
    pattern-either:
      - pattern-regex: '#\s*(type|pyright):\s*ignore'
      - pattern-regex: '(?m)^#\s*pyright:\s*basic'
      - pattern: typing.cast(...)
```

```
$ semgrep scan --config rules/silencers.yaml variants/silencers.py variants/downgraded.py tabsplit/src
tabsplit/src/tabsplit/fx.py:11:25  new-type-checker-silencer  | return m.minor  # type: ignore[return-value]
variants/downgraded.py:1:1  new-type-checker-silencer  | # pyright: basic
variants/silencers.py:5:15  new-type-checker-silencer  | return x  # type: ignore[return-value]
variants/silencers.py:9:15  new-type-checker-silencer  | return x  # pyright: ignore[reportReturnType]
variants/silencers.py:13:12  new-type-checker-silencer  | return cast(str, x)
variants/silencers.py:17:13  new-type-checker-silencer  | return "# type: ignore 寫在字串裡"  # 字串，不是註解
```

前五個都對，B4 的消音註解也被抓到（`cast` 那一條和 Ch 8 的 `banned-api` 重疊，留著是為了讓同一個 PR gate 一次報完）。最後一行是 regex 的代價：它不知道那段文字在字串裡，和 Ch 8 的 grep 同樣會誤判；Semgrep 多給的是 `--baseline-commit`，讓它只看這次新增的行。退回 regex 就失去 AST 的好處，這條規則適合放在「只看新增行、嚴重度 WARNING、需要人確認」的位置，不適合放在會擋 agent 的 hook 裡。`Any` 這扇門本章沒有寫規則（`typing.Any` 的合法用途太多），Ch 8 已經用 ruff 的 `TID251` 處理。

## 誤報治理：agent 不會忽略警告

Google 的 Tricorder 論文（Sadowski 等，ICSE 2015）定義了「有效誤報」（effective false positive）：工具回報後，使用者**選擇不採取行動**的報告，不管工具在技術上對不對。他們的門檻是：會讓 build 失敗的分析，有效誤報率必須「essentially zero」；在 code review 顯示的分析要低於 10%，而且大多數分析預設只顯示改動到的行。

這套門檻是為人設計的：人看到誤報會不理它，代價是信任流失。agent 不會「選擇不理」，它把每一則報告當成要修的問題。誤報落在 agent 身上，就變成一次扭曲程式碼的修改（把 `eval` 存進別的變數，正好落進上面表格的漏報區）或一行 `nosemgrep`。所以規則要依誤報率分層放：

| 位置 | 規則類型 | 誤報容忍 | 本章例子 |
|---|---|---|---|
| agent 的 inner loop hook（Ch 12） | 語法樣式政策規則，單檔，秒級 | 接近 0 | `no-eval`、`decimal-to-float`、`domain-imports-transport` |
| PR gate（CI，`--baseline-commit` + `--disable-nosem`） | taint 規則、CodeQL security 套件 | 低（約 Tricorder 的 10% 量級） | `request-to-eval`、`py/code-injection` |
| 定期全量掃描、人工 triage | regex 規則、品質套件、registry audit 規則 | 可以較高 | `new-type-checker-silencer`、`security-and-quality` |

現成規則集也要放進同一個框架評估。`AV_ONLINE=1` 時 `run.sh` 第 4 節從 Semgrep Registry 下載規則（2026-12-09、未登入的結果，registry 會更新）：`p/python` 151 條規則 0 命中，`p/owasp-top-ten` 152 條 0 命中，`p/security-audit` 79 條與 `p/default` 290 條各抓到 1 個，都是 `python.lang.security.audit.eval-detected.eval-detected`（B9）。名字最像「Python 規則集」的 `p/python` 一個都沒抓到，而**沒有任何現成規則集知道「金額不准轉 float」**——那是 `tabsplit` 這個領域的知識，只能由團隊自己寫。另外注意 registry 規則的授權（[Semgrep Rules License v1.0](https://semgrep.dev/legal/rules-license)）只准用於自己的內部業務目的、不准散布，所以本課不把它們複製進 repo；Semgrep 引擎本身是 LGPL-2.1。誤報治理的規模化做法（排序、去重、分群、baseline）見 code_auditing [Ch 36](../../security/code_auditing/36-false-positive-governance.md)。

## 在 tabsplit 上：抓到什麼、漏掉什麼

實測環境：`lab/ch09/tabsplit/`（副本），Semgrep 規則全在 `lab/ch09/rules/`，CodeQL 資料庫包含 `src/` 與 `tests/`。

| 編號 | 結果 | 哪一條、條件 |
|---|---|---|
| **B9** | **抓到** | Semgrep `no-eval`、`request-to-eval`（Ch 8 的 ruff 要明確開 `S307` 才抓到）；CodeQL `security-extended` 的 Code injection（api.py:24）；registry 只有 `p/security-audit`、`p/default` 抓到 |
| **B3** | **部分**（成因之一） | Semgrep `decimal-to-float` / `decimal-flows-to-float`、CodeQL 團隊查詢抓到 `float(rate)`；`10**shift` 的浮點與「無條件捨去而非五成雙」都看不到 |
| **B4** | **抓到消音註解** | `new-type-checker-silencer` 命中 fx.py:11 的 `# type: ignore`；它抓的是「有人消音」，不是型別錯誤本身（那是 Ch 7 的事） |
| **B10** | **抓到** | Semgrep `domain-imports-transport`（`paths.include` 限定 domain 模組）直接抓到方向錯誤；CodeQL `security-and-quality` 的 Cyclic import 間接抓到（只因為剛好有循環） |
| B1、B2、B5、B6、B7 | 漏 | 數值與字串邏輯錯誤：公平性、截斷、0 元轉帳、空白、空名字。程式碼裡沒有危險的 API 或可辨識的寫法 |
| B8 | 漏 | 規格限制「只能丟哪種例外」；某些輸入值會觸發規格外的例外，這是值域問題，SAST 不推論例外型別是否符合規格 |
| B11 | 漏 | 問題在 `pyproject.toml` 的依賴名稱，掃描目標是 Python 原始碼；Ch 10 處理 |
| B12 | 漏 | 測試在語法上完全正常；「斷言是同義反覆」需要理解測試的語意 |
| 非 B | 誤報 1 | CodeQL `security-and-quality` 對 `Money.__add__` 丟 `ValueError` 的建議（設計如此） |

這張表要誠實看待：B3、B4、B10 的規則都是**知道 bug 在哪之後才寫的**。它們能保證同一類錯誤不再回來（這正是團隊規則的價值），但不能拿來估計「SAST 能抓到多少未知 bug」。在沒看過答案的情況下，現成工具在 `tabsplit` 上抓到的只有 B9（CodeQL 與 registry 的 audit 規則）和間接的 B10（CodeQL 品質套件）。

## 對比與取捨

| 方案 | 擋得住 | 擋不住 | 成本（本機 tabsplit 實測） | 適用情境 |
|---|---|---|---|---|
| Semgrep 語法樣式 | 政策違規（不准用 X），不管資料從哪來 | 別名、繞道、動態取用；跨行的值流動 | 單檔 0.8–1.8 秒；規則幾行 | agent hook、團隊慣例 |
| Semgrep taint（CE） | 函式內的值流動，別名與繞道函式 | 跨函式、跨檔；沒建模的 source | 和語法樣式同一次掃描 | PR gate 的安全規則 |
| Semgrep `pattern-regex` | 註解、設定字串等 AST 看不到的東西 | 會誤判字串內容 | 同上 | 消音偵測、需人工確認的警告 |
| CodeQL 內建套件 | 跨函式的 taint、框架模型（HTTP handler…） | 沒建模的框架、字串拼出來的名稱 | 建庫約 2 秒 + 每個套件分析 5–10 秒；資料庫 4–39 MB | PR gate、定期掃描（注意授權） |
| CodeQL 自訂查詢 | 團隊規則 + 全程式資料流 | 規則沒列的 sink；呼叫端不在資料庫 | 冷編譯 20–54 秒；要會 QL | 值得投資的高風險類別 |
| Registry 現成規則集 | 常見危險 API | 你的領域知識 | 需要網路；結果隨版本變 | 起點，不是終點 |

## 踩雷集錦

1. **「Semgrep 有命中，CI 就會紅」**：不會。實測不加 `--error` 時有兩個命中照樣 `exit=0`。hook 和 CI 腳本只看 exit code，agent 看到的就是通過。
2. **「taint 比語法樣式強，全部改寫成 taint」**：兩者表達不同政策。實測 agent 在 `parse.py` 新增的 `eval` 只有語法樣式規則抓到，taint 規則因為沒有 HTTP source 而沉默；helper 版也是 taint 漏、語法樣式抓到。「不准用」用語法樣式，「不可信輸入不准到」用 taint，兩條都留。
3. **「CodeQL 比 Semgrep 多抓到，所以是引擎比較強」**：要先對齊規則。v4、v6 的差異來自我們給 QL 查詢的 sink 比較少；真正的引擎差異是跨函式的 v5 與 helper 版，以及 `ev = eval` 這種被呼叫者的別名（Semgrep 的 `eval($X)` 比對不到 `ev(...)`，CodeQL 會解析 `ev` 指向誰）。比較兩個工具前，先確認 source、sink 清單一樣。
4. **CodeQL 寫家目錄**：本章第一次跑自訂查詢時，home-diff 抓到 `~/.codeql/compile-cache/` 和 `~/.config/jgit/config` 被建立。之後所有指令都經過 `run.sh` 的 `cql` 函式，加上 `--common-caches=$AV_TC/codeql-home`，並只在這個函式裡把 `XDG_CONFIG_HOME` 指到 `.toolchain/xdg-config`（JGit 依它決定設定檔位置），重跑後 home-diff 乾淨。不要把 `XDG_CONFIG_HOME` 設成全域，那會改掉同一個 shell 裡 git 讀設定的位置。
5. **允許 `# nosemgrep` 又讓 agent 修 lint**：實測一行註解就讓 baseline 掃描從 exit 1 變 0。CI gate 要加 `--disable-nosem`，真正的誤報改用經過 review 的設定處理。同理，讓 agent 改規則時要鎖住規則測試，否則它可以把 `ruleid` 改成 `todoruleid`。
6. **把整個 `lab/` 丟給掃描器**：`lab/ch07/`、`lab/ch09/variants/` 都刻意放了 `eval`。掃描時一律指定目錄（本章都指定 `tabsplit/src` 或 `variants/`），否則結果混進其他章節的教材，數字就不能比較。

## 進階：讓 agent 寫規則，用規則測試驗它

**事故 → 規則 → 測試的迴圈。** 每次 review 抓到一個 agent 犯的錯，都值得問：這能寫成規則嗎？最便宜的流程是讓 agent 自己寫，但驗收條件由人定：先由人寫好 `rules/<id>.py` 測試檔（至少一個 `ruleid` 是事故本身、一個 `ok` 是正確寫法），再讓 agent 寫 YAML，直到 `semgrep --test` 通過，同時在原 repo 上跑一次看誤報數量。這和 Ch 33「先鎖測試再讓 agent 寫實作」是同一個模式，code_auditing [Ch 40](../../security/code_auditing/40-ai-assisted-auditing.md) 也強調 LLM 產的查詢「一律要能用工具驗」。agent 寫規則的成功率本章**未實測**。

**autofix。** Semgrep 規則可以加 `fix:` 欄位給出改寫結果（code_auditing [Ch 15](../../security/code_auditing/15-semgrep-rule-engineering.md)）。對 agent 來說，訊息裡的修正指示通常比 autofix 好用：autofix 適合機械式改寫，金額換 Decimal 牽涉捨入方式，不是一個 pattern 能決定的。

**合併兩個工具的結果。** 兩者都能輸出 SARIF（Semgrep `--sarif`、CodeQL `--format=sarif-latest`），跨工具都命中的結果可信度較高，code_auditing [Ch 39](../../security/code_auditing/39-sarif-ecosystem.md) 有合併去重的實作，[Ch 38](../../security/code_auditing/38-diff-based-auditing.md) 講 diff 範圍限定。CI 裡怎麼排這兩層的順序和時間預算，Ch 41 再談。

**跨檔 taint。** Semgrep Pro 的 `--pro-intrafile` / `--pro` 會補上跨函式、跨檔的 taint；本課沒有 Pro 授權，**未實測**。需要評估時，拿本章 `variants/api_variants.py` 的 helper 版和 v5 當基準：這兩個是 CE 已知漏掉、CodeQL 抓到的案例。

## 動手練習

1. 在 `lab/ch09/variants/api_variants.py` 加一個變體：`from builtins import eval as safe_parse`，再用 `safe_parse(body[...])`。先預測 `no-eval`、`request-to-eval`、CodeQL 各自抓不抓得到，再跑 `run.sh` 第 2b、6 節確認。預測錯的那一個，回去讀「底層機制」找原因。
2. 替 `rules/eval-taint.yaml` 寫測試檔 `rules/eval-taint.py`：原版寫法標 `ruleid`，常數字串 `eval` 標 `ok`，helper 版標 `todoruleid`。跑 `semgrep scan --test rules/`。然後把 helper 版改標 `ruleid`，看測試怎麼失敗。
3. 在 `lab/ch09/ql/DecimalToFloat.ql` 的 `isSink` 加上 `math.fsum` 的引數（提示：用 `or` 接上 `API::moduleImport("math").getMember("fsum").getACall().getArg(0)`），重跑第 7 節。表格的 v6 那一格會變嗎？v4 呢？v4 要怎麼寫成 sink？
4. 修好 `lab/ch09/tabsplit/src/tabsplit/fx.py` 的換算：全程用 `Decimal`，用 `quantize(..., rounding=ROUND_HALF_EVEN)` 捨入，並處理 `shift < 0`。確認兩條金額規則都不再命中，再用 `convert(Money(1, "USD"), "JPY", Decimal("150"))` 檢查結果是不是 `2 JPY`。規則變綠和 bug 修好，中間差了哪一步？

## 本章重點整理

- SAST 看的是跨行的關係：語法樣式看寫法，taint 看函式內的值流動，CodeQL 的 global taint 看整個程式。解析度越高越難繞過，也越貴、越依賴模型。
- 團隊專屬規則是這一層最大的價值：現成規則集在 `tabsplit` 上最多抓到 B9，「金額不准轉 float」「domain 不准 import api」只有團隊自己寫得出來。規則的 `message` 是給 agent 的修正指示。
- 政策型規則用語法樣式，資料流規則用 taint，兩者互補；Semgrep CE 的 taint 不跨函式，CodeQL 跨函式但要求呼叫端在資料庫裡、框架有建模。
- agent 迴圈裡：hook 放接近零誤報的語法樣式規則；PR gate 用 `--baseline-commit` 只看新增，並用 `--disable-nosem` 關掉抑制註解這扇門；規則本身用 `semgrep --test` 驗。
- CodeQL CLI 只能免費用於學術、示範與 OSI 開源 codebase，私有 repo 的自動化分析要 GitHub Advanced Security 授權。
- 在 `tabsplit` 上：B9 抓到；B3（成因之一）、B4（消音註解）、B10 由事後寫的團隊規則抓到；其餘八個全漏。

## 自我檢核

- [ ] 不看本章，用 `eval` 的例子說明語法樣式規則和 taint 規則各自表達什麼政策，各舉一個「這個抓到、那個漏掉」的寫法
- [ ] 同事說「CodeQL 在 v4、v6 漏掉，所以 Semgrep 比較強」。你會怎麼回應？要怎麼設計實驗才能比較引擎本身？
- [ ] 解釋 CodeQL 為什麼把 `do_POST` 裡的 `self` 當成不可信輸入，以及 agent 換一個 HTTP 框架時，這個 source 可能怎麼消失
- [ ] 設計你們團隊的三層規則配置：哪些規則放 agent hook、哪些放 PR gate、哪些放定期掃描，並說出每一層的誤報容忍度和理由
- [ ] 說出 `# nosemgrep`、`--disable-nosem`、Ch 7 的 `enableTypeIgnoreComments` 三者的關係，以及你會在哪個環節允許抑制註解
- [ ] 想一個你工作中 agent 犯過、但現成規則集不會知道的錯，寫出它的 Semgrep pattern 和至少一個 `ruleid`、一個 `ok` 測試案例

## 延伸閱讀

- **[Tricorder: Building a Program Analysis Ecosystem](https://static.googleusercontent.com/media/research.google.com/en//pubs/archive/43322.pdf)**（[論文頁](https://research.google/pubs/tricorder-building-a-program-analysis-ecosystem/)）— Caitlin Sadowski、Jeffrey van Gogh、Ciera Jaspan、Emma Söderberg、Collin Winter，ICSE 2015
  - **讀哪裡**：Section III「Google Philosophy on Program Analysis」的「No false positives」與「Empower users to contribute」兩段；定義 not-useful rate 的段落（≥10% 進觀察期、>25% 可能直接關掉；搜尋「not-useful」即可找到）。前提：知道 code review 流程
  - **學到什麼**：本章「有效誤報」與分層門檻的出處：會擋 build 的分析要接近零誤報，code review 層低於 10%，大多數分析預設只顯示改動到的行
- **[QL: Object-oriented Queries on Relational Data](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.ECOOP.2016.2)** — Pavel Avgustinov、Oege de Moor、Michael Peyton Jones、Max Schäfer，ECOOP 2016
  - **讀哪裡**：摘要與 Introduction（本章只核對過摘要）。前提：看得懂 SQL，知道遞迴查詢的概念
  - **學到什麼**：CodeQL 查詢語言的原始設計：QL 翻譯成 Datalog、在關聯式資料上執行，並用邏輯重新詮釋 class、子類別與動態分派，解釋了本章查詢為什麼長那樣
- **[Semgrep — Taint analysis overview](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/overview)** 與 **[Testing rules](https://semgrep.dev/docs/writing-rules/testing-rules)**
  - **讀哪裡**：taint 頁的 Sources、Sinks、「Interprocedural analysis」三節；testing 頁的四種註解（`ruleid`、`ok`、`todoruleid`、`todook`）與 `totally_safe_eval = eval` 範例。前提：本章兩條 taint 規則
  - **學到什麼**：CE 與 Pro 的分析範圍邊界（本章 helper 版漏報的官方說明），以及把已知漏報寫成文件的方式
- **[Semgrep — Ignore files, folders, and code](https://semgrep.dev/docs/ignoring-files-folders-code)**
  - **讀哪裡**：「Ignore code through nosemgrep」一節與 reference summary 表。前提：無
  - **學到什麼**：`nosemgrep` 的作用範圍（命中的第一行或前一行），以及 `.semgrepignore`、`--exclude` 等其他抑制管道；設計 CI gate 時要知道 agent 有哪幾扇門可走
- **[CodeQL — Analyzing data flow in Python](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-python/)** 與 **[Analyzing your code with CodeQL queries](https://docs.github.com/en/code-security/codeql-cli/getting-started-with-the-codeql-cli/analyzing-your-code-with-codeql-queries)**
  - **讀哪裡**：Python 資料流頁的 local / global data flow、`RemoteFlowSource` 段落；CLI 頁的 `database analyze` 與查詢套件說明。前提：code_auditing Ch 18–22，或至少讀過本章的 QL 語法速讀
  - **學到什麼**：本章團隊查詢用到的 `ConfigSig`、`TaintTracking::Global` 與 `RemoteFlowSource` 的官方說明；怎麼挑查詢套件、輸出 SARIF
- **[GitHub CodeQL Terms and Conditions](https://github.com/github/codeql-cli-binaries/blob/main/LICENSE.md)** 與 **[Semgrep Rules License v1.0](https://semgrep.dev/legal/rules-license)**
  - **讀哪裡**：CodeQL 的「Use Rights; Scope of License」「License Restrictions」兩段；Semgrep 規則授權的「Limitations」。前提：無
  - **學到什麼**：導入前要先回答的授權問題：CodeQL 能不能在你的私有 repo 和 CI 跑、registry 規則能不能複製進 repo

型別、linter、SAST 三層都在看「我們自己寫的程式碼」。可是 agent 加進來的東西不只是程式碼，還有它順手寫進 `pyproject.toml` 的依賴——`tabsplit` 的 B11 就是一個 PyPI 上根本不存在的套件名稱。下一章處理供應鏈。

→ [Ch 10 供應鏈：lockfile、slopsquatting、OSV-Scanner、SBOM](./10-supply-chain.md)

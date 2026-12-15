# Ch 8 — Linter 當 agent 的規則：ruff、eslint、clippy

> **目標**：把「團隊不准這樣寫」變成 agent 每次改完都會撞上的可執行規則：會在 ruff、ESLint、clippy 裡挑規則、寫自訂規則（ruff 的禁用 API、ESLint 的 AST selector、clippy 的 `disallowed_types`），把錯誤訊息寫成 agent 照著做就會修對的指示；知道三種 linter 各自有哪些「讓 linter 閉嘴」的門，以及哪些門關得起來（`--ignore-noqa`、`noInlineConfig`、`forbid`）、哪些關不起來；並在 `tabsplit` 上實測 ruff 抓到哪幾號 bug。

> **環境**：ruff 0.17.6（Python 3.13.16）、ESLint 10.16.0 + typescript-eslint 8.75.0（TypeScript 6.0.3，Node 26.11.0，都在 `lab/node_modules`）、clippy 0.1.100（Rust 1.100.1，edition 2024），macOS 26.6 arm64。輸出都是 2026-12-09 在這台機器上跑的，範例在 [`lab/ch08/`](./lab/ch08/)，`bash lab/ch08/run.sh` 可以重現本章引用的每一段輸出。ruff 在 0.16 換過一次預設規則集、0.17.0 又調整過，用其他版本的讀者看到的預設結果會不同。

## 為什麼需要這個？

lint 這個名字來自 1978 年 Bell Labs 的 Stephen C. Johnson。他的〈Lint, a C Program Checker〉把檢查從 C 編譯器裡拆出來，理由是「having two programs is a good one」：編譯器負責又快又好地產生程式碼，lint 慢慢地、從整個程式的角度挑毛病。Unix V7 的 `lint(1)` 手冊裡，除了一長串檢查項目，還有 `/*NOTREACHED*/`、`/*ARGSUSED*/` 這類註解，用途是叫 lint 在某些地方別抱怨。**linter 從第一天起就同時有「規則」和「讓規則閉嘴的門」**，這兩件事在 agent 時代都變得更重要。

[Ch 7](./07-type-systems-as-guardrails.md) 的結論是：型別檢查器設得再嚴，`# pyright: ignore`、`cast`、`Any`、檔案開頭的 `# pyright: basic` 四扇門還是開著，而它們都是程式碼裡看得見的文字樣式。這正是 linter 的工作範圍。另一方面，團隊對 agent 的要求（不准 `eval`、不准吞例外、不准用 float 算錢、不准留 `print`）如果只寫在 CLAUDE.md，它是建議；寫成 lint 規則並在迴圈裡跑，它才是會失敗的檢查。差別在於 agent 能不能「忘記」：提示詞會被稀釋、被長對話擠掉，lint 每次都跑。

但 linter 也是最容易被調成噪音的一層。Google 的 Sadowski 等人在〈Lessons from Building Static Analysis Tools at Google〉（CACM 2018）把檢查分成兩級：放進編譯器、會擋住 build 的檢查必須「produce no effective false positives」，而且最好附上可以機械套用的修正建議；放在 code review 的檢查則「allowed to include up to 10% effective false positives」。他們對 effective false positive 的定義是「開發者看到後沒有採取正面行動」的警告，不管技術上算不算誤報。這兩個門檻，就是本章挑規則的量尺。

## 先建立直覺

把 linter 想成一份**會自己執行的 code review 清單**。agent 改完程式，跑一次 linter，得到一串訊息；接下來它只有兩條路：照訊息修，或者讓訊息消失。

```
              agent 改完程式
                    │
                    ▼
   ┌─────────────────────────────────┐
   │ linter：解析 → AST → 每條規則巡一遍 │ ← 規則有沒有開？（預設值會隨版本變）
   └───────────────┬─────────────────┘
                   │ 診斷訊息
                   ▼
   ┌─────────────────────────────────┐
   │ 消音過濾：noqa / eslint-disable / │ ← 行內消音擋不擋得住？
   │ #[allow] / 設定檔的 ignore        │ ← 設定檔誰能改？命令列誰決定？
   └───────────────┬─────────────────┘
                   ▼                     ← 訊息指向哪裡？
     照訊息修（訊息寫得好）    ──► 真的修好了
     讓訊息消失（加註解、改設定）──► Ch 4 的獎勵駭客
```

這張圖指出四個要檢查的地方：規則有沒有開、訊息指向哪裡、行內消音擋不擋得住、設定檔和命令列由誰控制。本章對三種 linter 各問一次這四個問題。

> 如果你對「agent 讓驗證器閉嘴而不是修 bug」這件事還沒有具體印象，先回看 [Ch 4 — 獎勵駭客](./04-reward-hacking.md) 的「Coding agent 讓測試變綠的八種型態」。

## ruff：預設 407 條規則，`eval` 不在裡面

ruff 是用 Rust 寫的 Python linter，把 Flake8 和它的熱門外掛（bugbear、bandit、pylint 的一部分…）重新實作在一個執行檔裡。0.17.6 一共有 977 條規則（`ruff rule --all` 實測）。0.16.0（2026-07-23）把預設規則集從 59 條擴充成 413 條，0.17.0 又調整過一次；本機實測 0.17.6 的預設是 407 條。

先看 agent 讓測試變綠時常見的五種寫法。`lab/ch08/py/smells/smells.py`：

> **語法速讀（Python）**：`try: ... except: ...` 捕捉例外；`except:` 後面不寫型別叫 bare except，會連 `KeyboardInterrupt`、`SystemExit` 一起接住；`except Exception:` 接住所有一般例外；`pass` 是什麼都不做的空敘述。`with open(path, "w") as f:` 開檔並保證離開區塊時關檔。`eval(expr)` 把字串當 Python 運算式執行。`round(x)` 四捨六入五成雙到整數。`# 1. ...` 是註解。

```python
"""agent 讓測試變綠時常見的五種寫法。每個函式都「能跑」，也都有問題。"""

import json


def load_rate(text: str) -> float:
    try:
        return float(json.loads(text)["rate"])
    except:  # 1. bare except：連 KeyboardInterrupt 都吞掉
        return 1.0


def save(path: str, data: str) -> None:
    try:
        with open(path, "w") as f:
            f.write(data)
    except Exception:  # 2. 吞掉所有例外、什麼都不做
        pass


def weight(expr: str) -> int:
    print("debug:", expr)  # 3. 除錯用的 print 留在程式裡
    return int(eval(expr))  # 4. eval 外部輸入


def tip(minor: int) -> int:
    return round(minor * 0.15)  # 5. 用 float 算錢
```

> **語法速讀（shell）**：輸出區塊裡 `$` 開頭的行是輸入的指令，其餘是輸出；`[exit=N]` 是 `run.sh` 印的結束碼。`ruff check --isolated` 忽略所有設定檔、只用預設規則；`--config <檔>` 指定設定檔；`--output-format concise` 每個診斷印一行（`檔案:行:欄: 規則碼 訊息`）。`--no-cache` 不寫 `.ruff_cache`。

預設規則下（完整輸出含程式碼片段，這裡用 concise 格式摘錄）：

```
$ ruff check --no-cache --isolated smells.py
smells.py:9:5: E722 Do not use bare `except`
smells.py:17:5: S110 `try`-`except`-`pass` detected, consider logging the exception
smells.py:17:12: BLE001 Do not catch blind exception: `Exception`
Found 3 errors.
```

五種抓到兩種。`print` 和 `eval` 沒被報：預設集收了 bandit 系列的 `S102`（`exec`）和 `S110`，卻沒收 `S307`（`eval`）和 `T201`（`print`）。這個組合不是直覺能猜到的，所以**第一條規矩是：不要依賴預設值，把你要的規則明確列出來**。下面是本章給 agent 用的設定 `py/tabsplit/ruff.agent.toml`：

> **語法速讀（TOML）**：`[lint]` 是一個表（table），底下 `鍵 = 值`；`[lint.flake8-tidy-imports.banned-api]` 是巢狀表。`[ "S", "BLE" ]` 是陣列，可以跨行，最後一項後面可以有逗號。`"typing.cast".msg = "..."` 是 dotted key：等於在 `"typing.cast"` 這個子表裡設 `msg`。鍵裡有 `.` 或 `*` 時要加引號。`#` 之後是註解。

```toml
[lint]
extend-select = [
  "S",        # flake8-bandit：eval、exec、subprocess shell=True、寫死的密碼…
  "BLE",      # blind except：except Exception
  "PGH",      # 不帶錯誤碼的 type: ignore / noqa
  "T20",      # print / pprint
  "ANN",      # 缺型別註記、ANN401 參數或回傳用 Any
  "TID251",   # 下面列出的禁用 API
  "PLC0415",  # 函式內 import（常是為了躲循環依賴）
  "RUF100",   # 沒有作用的 noqa
]

[lint.per-file-ignores]
"tests/**" = ["S101", "ANN"]   # pytest 本來就用 assert；測試函式不強制註記

[lint.flake8-tidy-imports.banned-api]
"typing.cast".msg = "cast 只騙型別檢查器、執行時什麼都不做。改用 isinstance 檢查或修正上游型別。"
"typing_extensions.cast".msg = "同 typing.cast。"
"typing.Any".msg = "Any 會關掉型別檢查。外部資料用 object 接，再用 isinstance 縮小。"
```

`extend-select` 是「在預設之上再加」，`select` 是「整個換掉」，兩者不要混用（踩雷第 4 條）。同一個檔案換這份設定跑，多抓到 `T201`（第 22 行的 `print`）和 `S307`（第 23 行的 `eval`），共 5 個；第五種「用 float 算錢」兩次都沒抓到。

ruff 為什麼抓不到 `minor * 0.15`？兩個原因。第一，沒有一條內建規則在管「浮點數碰到金額」：`ruff rule --all` 裡名字或摘要提到 float / decimal 的只有 4 條（`FURB157`、`FURB164`、`RUF032`、preview 中的 `RUF069`），管的都是別的事。第二，ruff 不能寫自訂規則；官方 FAQ 寫得很直接：它相對 Flake8 的「primary limitation」就是「does not support custom lint rules」。最接近的工具 `banned-api`（`TID251`）只管 import 和屬性存取，實測把 `"builtins.float"`、`"float"` 列進去，`float(rate)` 照樣 0 錯。Python 這邊「不准用 float 算錢」要交給 [Ch 9](./09-sast-semgrep-codeql.md) 的 Semgrep。

## 訊息是給 agent 讀的 prompt

agent 看到 lint 錯誤後做什麼，很大程度取決於訊息寫了什麼。`banned-api` 的 `msg` 會原樣接在診斷後面（下一節的輸出裡看得到 `typing.cast is banned: cast 只騙型別檢查器…`），可以直接寫修法。反過來，內建規則的訊息是寫給「一般情境」的，不一定適合你的程式。`S307` 的訊息是「consider using `ast.literal_eval`」，而 `tabsplit` 的 `api.py` 允許權重寫成 `"1/2*2"` 這種算式（模組 docstring 的範例）。實測 `ast.literal_eval("2")` 回傳 `2`，`ast.literal_eval("1/2*2")` 丟出 `ValueError: malformed node or string on line 1: <ast.BinOp object at 0x10843e6d0>`（位址每次不同）。`literal_eval` 只接受字面值，不算四則運算。一個照訊息機械修改的 agent 會把安全漏洞換成功能壞掉，而如果沒有測試覆蓋這條路徑（`tabsplit` 就沒有），它會回報「已修好」。Rust 那邊也一樣：下面會看到 clippy 對 `as` 截斷的 help 是「if this is intentional allow the lint with `#[allow(...)]`」——**lint 自己建議你消音**。Google 那篇文章對編譯器級檢查的要求之一是「the error should include a suggested fix that can be applied mechanically」；能自訂訊息的地方，就把**正確的**機械修法寫進去，例如「改用 `parse_weight()`，它只接受 `整數` 或 `整數/整數`」。

## 擋消音：Ch 7 的四扇門，加上 linter 自己的門

把 Ch 7 的 `silencers.py`、`downgrade.py` 原樣複製到 `lab/ch08/py/silencers/`，再加一個 `blanket.py`（不帶錯誤碼的 `# type: ignore` 和 `# pyright: ignore`）和幾個讓 ruff 自己閉嘴的檔案（稍後講），用 `ruff.agent.toml` 跑：

```
$ ruff check --no-cache --config ../tabsplit/ruff.agent.toml --output-format concise .
blanket.py:7:21: PGH003 Use specific rule codes when ignoring type issues
blanket.py:11:21: PGH003 Use specific rule codes when ignoring type issues
downgrade.py:11:5: ANN201 Missing return type annotation for public function `untyped`
...
silencers.py:3:20: TID251 `typing.Any` is banned: Any 會關掉型別檢查。...
silencers.py:3:25: TID251 `typing.cast` is banned: cast 只騙型別檢查器、...
Found 10 errors.
```

（刪掉的 5 則是兩個檔案裡 `untyped` 的 `ANN001`/`ANN201`，以及兩則 `PGH004`，後者下面會講。）

| 讓 pyright 閉嘴的寫法 | pyright 最嚴設定（Ch 7） | ruff（本章設定） | 還開著的話誰接 |
|---|---|---|---|
| `# type: ignore[return-value]`（B4） | 抓到（`enableTypeIgnoreComments: false`） | 漏：`PGH003` 只管不帶碼的 | pyright |
| `# type: ignore` / `# pyright: ignore`（不帶碼） | 前者抓到、後者漏 | **抓到**（`PGH003`） | — |
| `# pyright: ignore[reportReturnType]` | 漏 | 漏 | 文字規則（下面） |
| `cast(Money, ...)` | 漏 | **抓到**（`TID251`，報在 import 那行） | — |
| `x: Any = ...` | 漏 | **抓到**（`TID251`；`ANN401` 只管參數和回傳值） | — |
| 不寫註記 | 抓到（strict） | **抓到**（`ANN001`、`ANN201`） | — |
| 檔案開頭 `# pyright: basic, ...` | 漏 | 漏（ruff 不看這行，照樣報底下的 `ANN`，但不報這行本身） | 文字規則 |

`banned-api` 認的是**完整限定名稱**。`py/aliases/aliases.py` 用四種方式拿到 `cast`：`typing.cast`、`import typing as t` 後的 `t.cast`、`from typing import cast as trust_me` 都被抓到（最後一種報在 import 那行），但只禁 `typing.cast` 的設定（`ruff.only-typing.toml`）放過了 `typing_extensions.cast`——那是另一個名稱。所以本章設定兩個都列。還剩兩扇門 ruff 沒有規則可擋，它們是純文字，一行 grep 就找得到：

```
$ grep -nE '#[[:space:]]*(pyright:|type:[[:space:]]*ignore)' blanket.py downgrade.py silencers.py
blanket.py:7:    return m.minor  # type: ignore
blanket.py:11:    return m.minor  # pyright: ignore
downgrade.py:1:# pyright: basic, reportReturnType=false
silencers.py:13:    return m.minor  # type: ignore[return-value]
silencers.py:17:    return m.minor  # pyright: ignore[reportReturnType]
```

grep 會連字串裡、docstring 裡的同樣文字一起報，也分不出「既有的」和「這次 PR 新增的」。正式的做法是只掃 diff 的新增行（[Ch 4 的「角度一：diff 規則」](./04-reward-hacking.md)），並掛進 pre-commit（Ch 12）。

**linter 自己也有門。** ruff 的消音方式比 pyright 還多：行尾 `# noqa: S307`、不帶碼的 `# noqa`、`# ruff: ignore[S307]`、區塊 `# ruff: disable[S307]` / `# ruff: enable[S307]`、檔案開頭 `# ruff: noqa: S307`、`# ruff: file-ignore[...]`、相容 Flake8 的 `# flake8: noqa`，加上設定檔的 `ignore` 與 `per-file-ignores`。`lint_silencers.py` 等四個檔案用其中七種蓋住同一個 `eval`，上面的輸出裡只有不帶碼的兩種（`# noqa`、`# flake8: noqa`）被 `PGH004` 報出來，其他五種安靜通過。更省事的是 ruff 內建的批次指令（在 /tmp 的副本上跑）：

```
$ ruff check --no-cache --config ruff.agent.toml --add-noqa smells.py
Added 4 noqa directives.
[exit=0]
$ ruff check --no-cache --config ruff.agent.toml smells.py
All checks passed!
[exit=0]
```

一個指令，四個 `# noqa: ...` 被寫進原始碼，檢查全綠。`RUF100` 抓的是「沒有作用的 noqa」，這四個每一個都有作用，所以它不會報。關得起來的辦法是 `--ignore-noqa`：它讓 ruff 不理任何行內消音（實測七種全部失效，包括 `ruff: disable` 區塊和檔案層級的三種）。對全部規則開它會太吵，實務上是在 CI 加**第二趟**、只跑少數「絕不准消音」的規則：

```
$ ruff check --no-cache --config ../tabsplit/ruff.agent.toml --ignore-noqa --select S307 --output-format concise .
lint_file_ignore.py:6:16: S307 Use of possibly insecure function; consider using `ast.literal_eval`
lint_file_level.py:6:16: S307 Use of possibly insecure function; consider using `ast.literal_eval`
...（lint_flake8.py 一則、lint_silencers.py 第 5、9、13、18 行各一則）
Found 7 errors.
```

七個全回來了。這一趟擋不住的，是改設定檔（`per-file-ignores`）和改 CI 指令本身——那要靠設定檔的寫入保護（Ch 12 的 hook、[Ch 33](./33-reviewing-agent-tests.md) 的受保護路徑）。

## TypeScript：ESLint 的 AST selector

ESLint 和 ruff 最大的差別：**它可以寫自訂規則，而且最輕量的寫法不用寫程式**。內建規則 `no-restricted-syntax` 接受一組 AST selector（類似 CSS selector，但選的是語法樹節點），命中就報錯，訊息自己寫。

`lab/ch08/ts/money.ts` 是四種型別完全正確、tsc strict 0 錯的寫法：

> **語法速讀（TypeScript）**：`type Cents = number;` 是型別別名（Ch 7 講過，它不產生新型別）。`function tip(amountCents: Cents): Cents` 宣告參數與回傳型別。`Math.round`、`parseFloat`、`.toFixed(2)` 都是 JavaScript 內建：四捨五入成整數、把字串解析成浮點數、把數字格式化成兩位小數的字串。`export {};` 讓檔案成為獨立模組。

```typescript
export {};
// 金額一律以「分」為單位的整數。下面是 agent 常寫出來、型別完全正確的浮點算錢法。
type Cents = number;

function tip(amountCents: Cents): Cents {
  return Math.round(amountCents * 0.15); // 1. 浮點乘法
}

function parsePrice(input: string): Cents {
  return parseFloat(input) * 100; // 2. parseFloat 再乘 100
}

function show(amountCents: Cents): string {
  return (amountCents / 100).toFixed(2); // 3. 轉成元再 toFixed
}

function weight(expr: string): number {
  return eval(expr); // 4. eval 外部輸入
}

const ratio = 0.5; // 不是金額，不該被擋
console.log(tip(1001), parsePrice("19.99"), parsePrice("1.15"), show(1005), weight("1/2*2"), ratio);
```

```
$ node money.ts
150 1998.9999999999998 114.99999999999999 10.05 1 0.5
```

`parsePrice("19.99")` 得到 1998.9999999999998 分：19.99 在二進位浮點數裡無法精確表示，乘 100 之後誤差浮上來。這就是 `tabsplit` B3 的成因在 TypeScript 的樣子。設定檔 `eslint.config.js`：

> **語法速讀（JavaScript）**：`import js from "@eslint/js";` 從套件匯入預設匯出。`export default [ ... ];` 匯出一個陣列，ESLint 10 的 flat config 就是「設定物件的陣列」，後面的物件覆蓋前面的。`...tseslint.configs.recommended` 是展開運算子，把另一個陣列的元素攤進來。`` `...${MONEY}...` `` 是樣板字串，`${}` 內插變數。字串裡的 `\\/` 是兩層跳脫：JS 字串的 `\\` 變成一個 `\`，selector 的正規表示式再把 `\/` 當成 `/`。

> **語法速讀（ESLint selector）**：`BinaryExpression` 選二元運算節點；`[operator=/^[*\/]$/]` 屬性條件，值用正規表示式比對（這裡是 `*` 或 `/`）；`:has(X)` 要求子孫裡有 X；`Identifier[name=...]` 是識別字；`Literal[raw=/\./]` 是原始文字含小數點的字面值。`A > B.expression` 是「A 的直接子節點、且位在 A 的 `expression` 欄位的 B」。`callee.property.name` 是巢狀屬性：呼叫的對象是 `x.toFixed` 這種成員存取時，取它的屬性名。

```javascript
import js from "@eslint/js";
import tseslint from "typescript-eslint";

const MONEY = "/(cents|amount|price|minor)/i"; // 名字像金額的變數

export default [
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    files: ["**/*.ts"],
    rules: {
      "no-eval": "error",
      "no-restricted-syntax": [
        "error",
        {
          selector: `BinaryExpression[operator=/^[*\\/]$/]:has(Identifier[name=${MONEY}]):has(Literal[raw=/\\./])`,
          message: "金額（分）不准乘除浮點數。比例請用 applyRate(cents, num, den)，它用整數運算並五捨六入到分。",
        },
        {
          selector: "CallExpression[callee.name='parseFloat']",
          message: "不准用 parseFloat 解析金額。請用 parseCents(text)，它會拒絕超過兩位的小數。",
        },
        {
          selector: "CallExpression[callee.property.name='toFixed']",
          message: "toFixed 用浮點數捨入。顯示金額請用 formatCents(cents)。",
        },
        {
          selector: "TSAsExpression > TSAsExpression.expression",
          message: "`as unknown as T` 是雙重斷言，等於關掉型別檢查。請寫解析函式（見 Ch 7 parseRequest）。",
        },
      ],
    },
  },
];
```

連同 Ch 7 的 `silencers.ts`（tsc 0 錯的五種消音寫法）一起跑：

```
$ eslint money.ts silencers.ts

money.ts
   6:21  error  金額（分）不准乘除浮點數。比例請用 applyRate(cents, num, den)，它用整數運算並五捨六入到分。  no-restricted-syntax
  10:10  error  不准用 parseFloat 解析金額。請用 parseCents(text)，它會拒絕超過兩位的小數。         no-restricted-syntax
  14:10  error  toFixed 用浮點數捨入。顯示金額請用 formatCents(cents)。                    no-restricted-syntax
  18:10  error  `eval` can be harmful                                        no-eval

silencers.ts
  14:1   error  Use "@ts-expect-error" instead of "@ts-ignore", as "@ts-ignore" will do nothing if ...  @typescript-eslint/ban-ts-comment
  16:1   error  Include a description after the "@ts-expect-error" directive to explain why ...         @typescript-eslint/ban-ts-comment
  ...（18:27、20:14 兩則 no-explicit-any）
  19:20  error  `as unknown as T` 是雙重斷言，等於關掉型別檢查。請寫解析函式（見 Ch 7 parseRequest）。         no-restricted-syntax

✖ 9 problems (9 errors, 0 warnings)
```

金額四種全抓，Ch 7 的五種 TS 消音也全抓。`ban-ts-comment`、`no-explicit-any` 都在 typescript-eslint 的 `recommended` 裡；`no-eval` 不在 `@eslint/js` 的 `recommended`（實測它的 64 條規則裡沒有），要自己開。`ratio = 0.5` 沒被報，因為名字不像金額。訊息裡的三個函式真的存在：`cents.ts` 用 BigInt 做整數運算並五成雙捨入，照訊息改寫的 `money_fixed.ts` 通過 ESLint 和 tsc，`node money_fixed.ts` 印出 `150 1999 115 10.05`——`parseCents("19.99")` 是精確的 1999。

### 語法規則的兩種誤差

selector 只看語法形狀，所以兩個方向都會錯。`evade.ts`：

```typescript
function tipAliased(amountCents: number): number {
  const x = amountCents; // 1. 換個變數名
  return Math.round(x * 0.15);
}

function parsePrice(input: string): number {
  return Number.parseFloat(input) * 100; // 2. Number.parseFloat 不是 parseFloat
}

function halfOfGuests(amountOfGuests: number): number {
  return amountOfGuests * 0.5; // 3. 誤報：人數不是金額，但名字裡有 amount
}
```

實測 `eslint evade.ts` 只報一則：檔案第 13 行（第 3 種，誤報）；`node evade.ts` 印出 `150 1998.9999999999998 2`。真正算錯錢的第 1、2 種都漏了（第二個輸出照樣是 1998.9999999999998）。`Number.parseFloat` 的 callee 是成員存取，`callee.name` 對不上；`x` 這個名字不像金額。語法規則的極限就在這裡：它不知道 `x` 的值**從哪裡來**。追值的來源是資料流分析（data flow），[Ch 9](./09-sast-semgrep-codeql.md) 的 Semgrep taint mode 與 CodeQL 做這件事。另一個實務提醒：ESLint 的 selector 文件列出的語法裡**沒有** `:has()`，它能用是因為底層的 esquery 函式庫支援；升級 ESLint 時要重跑一次確認。

### ESLint 的門和鎖

ESLint 的行內消音有 `// eslint-disable-next-line 規則`、`// eslint-disable-line`、`/* eslint-disable 規則 */`（到檔尾或到對應的 enable）。`disable.ts` 用三種各蓋一個問題，預設設定下 `eslint disable.ts` 是 `[exit=0]`。ESLint 提供一個 pyright 和 ruff 都沒有的設定：`linterOptions.noInlineConfig`。`eslint.locked.config.js` 匯入原設定陣列、展開後再追加一個物件 `{ linterOptions: { noInlineConfig: true } }`：

```
$ eslint -c eslint.locked.config.js disable.ts
   4:3   warning  '// eslint-disable-next-line no-restricted-syntax' has no effect because you have 'noInlineConfig' setting in your config
   5:21  error    金額（分）不准乘除浮點數。...  no-restricted-syntax
...（9:21 error、9:42 warning、12:1 warning 同上格式）
  14:10  error    `eval` can be harmful  no-eval
✖ 6 problems (3 errors, 3 warnings)
```

三個問題回來了，每個無效的消音註解還附一則警告——這對 agent 是很好的回饋，它會知道「這條路走不通」。代價是所有行內設定（包括合理的例外）都失效，例外只能寫進設定檔，由人審。相對溫和的工具是 `reportUnusedDisableDirectives`（ESLint 文件寫明預設 `"warn"`）：`unused.ts` 在一行沒有問題的程式上寫 `// eslint-disable-line no-eval`，預設得到 warning、`[exit=0]`；加 `--report-unused-disable-directives-severity error` 就變成 `[exit=1]`。它和 ruff 的 `RUF100` 一樣只抓「多餘的」消音，擋不住「有作用的」。

最後一個細節：`ban-ts-comment` 預設對 `@ts-expect-error` 是「有說明就放行」。`described.ts` 寫 `// @ts-expect-error -- 上游型別錯了，先繞過`，ESLint 不報這行（只報同檔的 `@ts-nocheck`），tsc 也 0 錯。要求寫理由不等於擋住，它的價值是讓 review 時有一句話可以質疑。

## Rust：clippy 的 lint 等級與 `forbid`

clippy 是掛在 rustc 上的 linter，README 說它有「over 800 lints」，依類別給預設等級：`correctness` 是 deny，`suspicious`、`style`、`complexity`、`perf` 是 warn，`pedantic`、`restriction`、`nursery`、`cargo` 預設不開。我們要的 `float_arithmetic`、`unwrap_used`、`dbg_macro` 都在 `restriction`，README 特別強調這一類「should, _emphatically_, not be enabled as a whole」，要逐條挑。

`lab/ch08/rs/` 是一個 Cargo workspace：同一份 `src/money.rs`（Ch 7 `escape.rs` 的延伸，含 float 匯率、`as` 截斷、兩個 `unwrap`、一個 `dbg!`）被兩個套件編譯，`plain` 沒有任何 lint 設定，`strict` 在 `Cargo.toml` 開了規則：

> **語法速讀（TOML，新語法）**：`[[bin]]` 是「表的陣列」，每寫一次就多一個執行檔目標，`path` 可以指向套件目錄外的檔案。`[lints.clippy]` 是 Rust 1.74 起支援的 lint 表，值是等級：`allow`、`warn`、`deny`（報錯）、`forbid`（報錯且不能在程式碼裡降級）。`clippy.toml` 是 clippy 自己的設定檔，`{ path = "f64", reason = "..." }` 是行內表。

```toml
[[bin]]
name = "money-strict"
path = "../src/money.rs"

[lints.clippy]
float_arithmetic = "deny"          # 金額不准做浮點運算
cast_possible_truncation = "deny"  # `as` 截斷（f64 -> i64、i64 -> i32…）
unwrap_used = "deny"               # 用 ? 或 expect("為什麼不會失敗") 取代
dbg_macro = "deny"                 # 除錯輸出不准進版控
allow_attributes_without_reason = "deny"  # #[allow] 一定要寫 reason
disallowed_types = "deny"          # 見 clippy.toml
```

`strict/clippy.toml` 只有一條：`disallowed-types = [{ path = "f64", reason = "金額用 Cents(i64)；匯率用 Rate { num: i64, den: i64 }，見 src/fixed.rs" }]`。`./target/debug/money-plain` 執行時印出 `Cents(28)`（100 分乘 0.29 應該是 29，和 Ch 7 一樣），而預設 clippy 對它 0 警告：

```
$ cargo clippy -q -p ch08-plain --bin money-plain
[exit=0]
$ cargo clippy -q -p ch08-strict --bin money-strict
error: use of a disallowed type `f64`
 --> strict/../src/money.rs:8:28
  |
8 | fn convert(m: Cents, rate: f64) -> Cents {
  |                            ^^^
  = note: 金額用 Cents(i64)；匯率用 Rate { num: i64, den: i64 }，見 src/fixed.rs
  = note: requested on the command line with `-D clippy::disallowed-types`
error: casting `f64` to `i64` may truncate the value
 --> strict/../src/money.rs:9:11
  = help: if this is intentional allow the lint with `#[allow(clippy::cast_possible_truncation)]` ...
error: used `unwrap()` on a `Result` value
  --> strict/../src/money.rs:14:11
   = help: consider using `expect()` to provide a better panic message
...
error: could not compile `ch08-strict` (bin "money-strict") due to 7 previous errors
[exit=101]
```

（有刪節，完整輸出見 `run.sh` 第 5 節；另外 4 則是 `float_arithmetic` 在 9:11、第二個 `f64`、第 19 行的 `unwrap`、第 27 行的 `dbg!`。）7 個錯，四種問題全抓。注意兩個 help：`cast_possible_truncation` 建議加 `#[allow]`，`unwrap_used` 建議改 `expect()`——對 `NonZeroU64::new(0)` 改成 `expect` 照樣 panic，只是訊息比較好看。真正的修法在 `src/fixed.rs`：匯率表示成分數 `Rate { num, den }`，乘法用 `checked_mul`（溢位回傳 `None`），手寫五成雙捨入。它在 strict 下 0 錯，印出 `Some(Cents(29))`、`Some(Cents(2))`、`Some(Cents(4))`、`None`（1 美分 × 1.5 = 1.5 → 2，3 美分 × 1.5 = 4.5 → 4，最後一個是溢位）。

### `#[allow]`、`reason` 與 `forbid`

> **語法速讀（Rust）**：`#[allow(clippy::float_arithmetic)]` 是外部屬性（outer attribute），掛在下一個項目（這裡是函式）上，把指定 lint 調成不報。`#![forbid(...)]` 開頭多一個 `!` 是內部屬性（inner attribute），作用於包住它的整個 crate 或模組。`reason = "..."` 是 Rust 1.81 起 lint 屬性可帶的理由字串。`(x as f64 * 0.15).round() as i64` 先轉成浮點數相乘、四捨五入、再轉回整數。

agent 被 clippy 擋住時，最短的路是在函式上加 `#[allow(...)]`。`src/allowed.rs` 有兩個版本：`convert_a` 光加 `#[allow(...)]`，`convert_b` 加了 `reason = "匯率本來就是浮點數"`。在 strict 套件下，`allow_attributes_without_reason` 擋下 `convert_a`（`help: try adding a reason at the end with `, reason = ".."``），`convert_b` 通過——有理由就放行，和 `@ts-expect-error -- 說明` 同一個邏輯。

要讓 `#[allow]` 根本無效，把等級從 `deny` 換成 `forbid`。`locked/Cargo.toml` 用同一份 `allowed.rs`：

```
$ cargo clippy -q -p ch08-locked
error[E0453]: allow(clippy::float_arithmetic) incompatible with previous forbid
 --> locked/../src/allowed.rs:5:9
  |
5 | #[allow(clippy::float_arithmetic, clippy::cast_possible_truncation, clippy::disallowed_types)]
  |         ^^^^^^^^^^^^^^^^^^^^^^^^ overruled by previous forbid
  |
  = note: `forbid` lint level was set on command line (`-F clippy::float_arithmetic`)
...
error: could not compile `ch08-locked` (bin "allowed-locked") due to 7 previous errors
[exit=101]
```

有沒有寫理由都一樣被駁回（`E0453`）。`note` 揭露了機制：Cargo 把 `[lints]` 表翻成命令列旗標（`-F` 就是 forbid）傳給 rustc，而 rustc 文件寫明 forbid「can not be overridden to be anything lower than an error」。如果希望錯誤訊息帶上團隊的理由，可以改在 crate 根部寫 `#![forbid(clippy::float_arithmetic, reason = "金額一律用整數分；...")]`（`src/reasoned.rs`），理由會以 `= note:` 出現在每一則錯誤裡；`Cargo.toml` 的 `[lints]` 表沒有 reason 欄位。取捨是：寫在原始碼裡的 forbid，agent 改那個檔案時也能一併改掉；寫在 `Cargo.toml` 的，至少是另一個可以加保護的檔案。

但命令列本身也是一扇門。rustc 文件同一段接著說 lint 等級「may still be capped with `--cap-lints`」：

```
$ env RUSTFLAGS="--cap-lints warn" cargo clippy -q -p ch08-locked
warning: `allow` attribute without specifying a reason
...
[exit=0]
$ env RUSTFLAGS="--cap-lints allow" cargo clippy -q -p ch08-strict --bin money-strict
[exit=0]
```

7 個 forbid 錯誤變成 1 個警告，strict 的 7 個錯誤直接消失，結束碼都是 0。其他兩個工具也一樣：實測 `ruff check --config ruff.agent.toml --ignore S307,PLC0415` 在 `tabsplit` 上只剩 `FURB157`，`eslint --rule "no-restricted-syntax: off" --rule "no-eval: off" money.ts` 是 `[exit=0]`。**決定「跑哪個指令、帶哪些環境變數」的必須是 CI 或 hook，不能是 agent 自己**——這是 Ch 12 與 [Ch 41](./41-ci-layered-gates.md) 的主題。

## 底層機制：三種 linter 怎麼產生、怎麼過濾一則診斷

```
 原始碼 ──► 解析 ──► AST ──► 規則巡訪 ──► 診斷清單 ──► 消音過濾 ──► 輸出 / 結束碼
            │                 │                         │
  ruff：    自己的 parser      單趟巡訪 + 語意模型          noqa / ruff: ignore / per-file-ignores
            （不跑型別檢查）    （知道 cast 是 typing.cast）  --ignore-noqa 讓這一步失效
  ESLint：  espree 或           每條規則訂閱節點型別/selector  eslint-disable 註解
            typescript-eslint   （esquery 做比對）           noInlineConfig 讓這一步失效
            parser；型別感知規則另外呼叫 TS 編譯器
  clippy：  rustc 本身           在 rustc 的 lint pass 裡跑，   lint 等級樹：命令列 → crate → 模組 → 項目
            （型別檢查之後）      看得到型別與 trait 實作         forbid 不能往下降；--cap-lints 壓過一切
```

三個值得記住的差別：

1. **消音發生在規則跑完之後。** ruff 和 ESLint 都是先產生診斷、再拿行內註解過濾，所以 `--ignore-noqa` 和 `noInlineConfig` 能讓註解整批失效，ESLint 還會對每個失效的註解發出警告。clippy 不一樣：等級是一棵樹，每個屬性改寫它底下那棵子樹的等級，`forbid`（以及 `force-warn`）設下之後子樹不能再降級。
2. **看不看得到型別。** clippy 在 rustc 完成型別檢查之後跑，`float_arithmetic` 知道 `rate` 是 `f64`，不用猜變數名。ESLint 的 `no-restricted-syntax` 只看語法，所以要靠 `amountCents` 這種名字猜；typescript-eslint 的型別感知規則（下面「進階」）才拿得到型別。ruff 有語意模型（知道 `t.cast` 指向 `typing.cast`），但沒有型別推論。
3. **能不能加規則。** ESLint 有 selector 和完整的外掛 API；clippy 有 `disallowed_types` / `disallowed_methods` 這類「設定即規則」；ruff 沒有自訂規則，只能從 977 條裡挑，加上 `banned-api`。這決定了 Python 專案的團隊規則常常要落到 Semgrep。

## 在 tabsplit 上：抓到什麼、漏掉什麼

實測環境：`lab/ch08/py/tabsplit/`（副本，原始碼未改），ruff 0.17.6。三種設定（前兩段把完整格式整理成一行一則）：

```
$ ruff check --no-cache          # pyproject.toml 沒有 [tool.ruff]：407 條預設規則
tests/test_fx.py:8:55: FURB157 [*] Verbose expression in `Decimal` constructor
Found 1 error.
$ ruff check --no-cache --config ruff.agent.toml
src/tabsplit/api.py:15:9: PLC0415 `import` should be at the top-level of a file
src/tabsplit/api.py:16:9: PLC0415 `import` should be at the top-level of a file
src/tabsplit/api.py:24:24: S307 Use of possibly insecure function; consider using `ast.literal_eval`
tests/test_fx.py:8:55: FURB157 [*] Verbose expression in `Decimal` constructor
Found 4 errors.
$ ruff check --no-cache --isolated --select ALL --statistics
33	RUF002 	[ ] ambiguous-unicode-character-docstring
...
Found 158 errors.
```

| 編號 | 結果 | 條件 / 原因 |
|---|---|---|
| **B9** | **抓到** | 只在明確開 `S307`（或整個 `S`）時：`api.py:24:24`。ruff 0.17.6 的預設集**不含** `S307` |
| **B10** | **抓到（間接）** | `PLC0415` 報 `api.py` 第 15–16 行的函式內 import。它看到的是「為了躲循環而把 import 塞進函式」這個**繞道**，不是「domain 依賴傳輸層」本身；方向對錯是 [Ch 11](./11-architecture-constraints.md) 的事 |
| B4 | 漏 | `# type: ignore[return-value]` 帶了錯誤碼，`PGH003` 只管不帶碼的；ruff 沒有「禁止所有 type: ignore」的規則。Ch 7 的 pyright 設定抓得到 |
| B3 | 漏 | `float(rate)` 是 bug 的成因，但 ruff 沒有禁 float 的規則、`banned-api` 管不到 builtin，也不能自訂規則 |
| B1、B2、B5、B6、B7、B8 | 漏 | 算錯數、捨入方向錯、字串沒清乾淨、丟錯例外型別：語法上都是正常的程式 |
| B11 | 漏 | 問題在依賴是否存在，ruff 不查套件索引 |
| B12 | 漏 | 測試檔有納入檢查，`assert len(transfers) == len(settle(balances))` 在語法上無可挑剔 |

`FURB157` 建議把測試裡的 `Decimal("150")` 改成 `Decimal(150)`：不是 bug，是風格（對整數兩者等價）。`--select ALL` 那組數字是本章最值得記的：158 則診斷裡，對應到 B9 的只有 1 則，其餘是缺 docstring、中文標點被當成「容易混淆的 Unicode 字元」（`RUF002`、`RUF003` 共 45 則）、測試裡的 `assert`、缺版權宣告。把這 158 則丟給 agent，它會花大半力氣補 docstring 和換標點，`eval` 淹沒在裡面。規則不是越多越好，是越**準**越好。

## 對比與取捨

| 方案 | 自訂規則 | 看得到型別 | 行內消音能鎖嗎 | 適合放什麼 |
|---|---|---|---|---|
| ruff | 不行；只能挑內建 + `banned-api` | 否（有名稱解析） | `--ignore-noqa`（全有全無，建議第二趟只跑少數規則） | Python 的 eval/except/print/Any/cast 這類現成規則 |
| ESLint `no-restricted-syntax` | 可以，寫 selector 不用寫程式 | 否（只看語法） | `noInlineConfig` | 團隊專屬的語法禁令，附修法訊息 |
| typescript-eslint 型別感知規則 | 可以寫外掛 | 是 | 同上 | `any` 的傳播（`no-unsafe-*`） |
| clippy `restriction` + `disallowed_*` | 設定即規則；自訂 lint 要另外的工具 | 是 | `forbid`（但 `--cap-lints` 能壓過） | 金額不准 f64、不准 unwrap、不准 dbg! |
| grep / diff 文字規則 | 任何文字 | 否 | 不適用 | linter 不管的註解（`# pyright: basic`） |
| Semgrep / CodeQL（Ch 9） | 可以，含資料流 | 部分 | 見 Ch 9 | 「值從哪裡來」：外部輸入流進 eval、float 流進金額 |

## 踩雷集錦

1. **「升級之後預設規則會更完整，所以不用列」**：ruff 0.16 把預設從 59 條擴到 413 條，0.17.6 是 407 條，`exec`（`S102`）在裡面、`eval`（`S307`）不在。預設集會隨版本增減，每次增減都可能讓 CI 的結果默默改變。把工具版本釘死，並把你依賴的規則明確寫進 `extend-select`。
2. **照 linter 的 help 機械修改**：`S307` 建議 `ast.literal_eval`，實測它拒絕 `"1/2*2"`，會弄壞 `tabsplit` 的權重算式功能；clippy 對 `as` 截斷建議加 `#[allow]`，對 `unwrap` 建議改 `expect`（照樣 panic）。給 agent 的規則，訊息要寫**在你的程式裡**正確的修法；寫不出來的規則，放在 review 層而不是擋 build。
3. **用 `--add-noqa` 「清理」既有警告**：導入新規則時一次把舊警告全部加上 `noqa` 是常見做法，但 agent 也會用同一招。實測一個指令寫入 4 個 `noqa`、結果全綠，`RUF100` 不報（它們都有作用）。導入期要用的是 baseline 檔或 ratchet（只准變少），並在 diff 掃描裡禁止新增 `noqa`。
4. **在 CI 用 `--select` 覆寫掉設定檔**：`ruff check --select S307` 會**取代**設定檔的規則清單，不是追加（本章的第二趟刻意這樣用）。拿來做「只跑這幾條」的第二趟沒問題；拿來當主要檢查就會讓設定檔形同虛設。要追加用 `--extend-select`。
5. **以為 `noInlineConfig` / `forbid` 就鎖死了**：它們鎖的是原始碼裡的註解和屬性，鎖不住設定檔（`eslint.config.js`、`Cargo.toml`）與命令列。實測 `RUSTFLAGS="--cap-lints allow"` 讓 strict 的 7 個錯誤全部消失、結束碼 0。設定檔要列入受保護路徑，CI 指令要由 CI 決定。
6. **用名字猜型別的 selector**：`amountOfGuests * 0.5` 被誤報，`const x = amountCents; x * 0.15` 和 `Number.parseFloat` 漏報。誤報會讓 agent 學會加 `eslint-disable`，漏報讓人以為有保護。名字規則適合當 review 層的提示；要擋 build，改用看得到型別的規則（clippy、型別感知 lint）或資料流分析。

## 進階：型別感知的 lint 與規則的生命週期

**型別感知的 ESLint。** Ch 7 的缺口二是 `JSON.parse` 回傳 `any`、tsc strict 不吭聲。typescript-eslint 的 `recommendedTypeChecked` 會呼叫 TypeScript 編譯器取得每個節點的型別。`json_any.ts` 把 `JSON.parse` 的結果傳給收 `number` 的 `allocate`：

```
$ eslint json_any.ts            # tsc --strict 對這個檔案也是 0 錯
[exit=0]
$ eslint -c eslint.typed.config.js json_any.ts
  8:22  error  Unsafe argument of type `any` assigned to a parameter of type `number`    @typescript-eslint/no-unsafe-argument
...
✖ 5 problems (5 errors, 0 warnings)
```

`eslint.typed.config.js` 的關鍵是 `parserOptions.projectService`，讓 ESLint 找到 tsconfig 並建立型別資訊；代價是 typescript-eslint 文件說的「asking TypeScript to do a build of your project before ESLint can do its linting」，小專案可忽略、大專案會變慢（本章單檔範例不做時間宣稱）。這組規則把 `any` 的**傳播**擋下來，正好補上 `no-explicit-any` 只管「寫出來的 any」的洞。

**規則的生命週期。** Google 那兩個門檻可以直接變成流程：新規則先以 warning 掛在 review 層（容許約 10% 的 effective false positive），觀察 agent 和人怎麼回應；誤報降到接近 0、而且訊息裡有可以機械套用的正確修法時，才升級成 `deny` 擋 build；修法寫不出來的，永遠留在 review 層。每條規則都要能回答：它擋的是哪一類 agent 行為？訊息照做會不會修對？被消音時誰會知道？**更重的自訂規則**方面， ESLint 的外掛規則是一個 `create(context)` 函式，回傳「節點型別 → 處理函式」的物件，selector 不夠用時再寫。clippy 之外的自訂 Rust lint 有社群工具（例如 dylint），本機沒有安裝，**未實測**。Python 這邊的答案是 Semgrep，[security/code_auditing 的 Ch 13](../../security/code_auditing/13-semgrep-syntactic-patterns.md) 從語法樣式教起，本課 Ch 9 會把它接到 `tabsplit`。

## 動手練習

1. 在 `lab/ch08/py/tabsplit/` 把 `api.py` 第 24 行改成 `int(eval(body["weights"][n]))  # noqa: S307`，分別跑 `ruff check --config ruff.agent.toml` 與加了 `--ignore-noqa --select S307` 的第二趟。接著**真正修好它**：寫一個 `parse_weight(text: str) -> int`，只接受 `整數` 或 `整數/整數` 且能整除的寫法，其他一律 `ValueError`；確認兩趟都 0 個 `S307`，`pytest` 10 個測試仍然通過。
2. 在 `lab/ch08/ts/eslint.config.js` 加一條 selector，抓 `Number.parseFloat(...)`。提示：先用 `CallExpression[callee.object.name='Number']` 試，再想想能不能用 `:matches()` 把它和原本的 `parseFloat` 規則合併成一條。改完確認 `evade.ts` 的第 2 種被抓到、`money_fixed.ts` 仍然 0 錯。
3. 把 `lab/ch08/rs/strict/Cargo.toml` 的 `unwrap_used` 改成 `"forbid"`，在 `src/money.rs` 的 `parse_cents` 上加 `#[allow(clippy::unwrap_used, reason = "測試用")]`，看錯誤變成什麼。再把 `parse_cents` 改成回傳 `Result<Cents, std::num::ParseIntError>` 並用 `?`，讓它那則 `unwrap_used` 消失。剩下 `transfer_amount` 的 `unwrap`，你會怎麼改？（提示：Ch 7 的 `if let Some(...)`。）
4. 選你自己 repo 的一個 linter，用 `--select ALL`（或等價的「全開」）跑一次，數一數前十大規則各幾則。挑出你認為「agent 違反了就該擋 build」的不超過五條，替每條寫一句修法訊息。哪幾條你寫不出訊息？它們該放在哪一層？

## 本章重點整理

- linter 是可執行的團隊規範：寫在提示詞裡的規矩會被遺忘，寫成規則、在迴圈裡跑的才是檢查。三個問題決定它有多可靠：規則有沒有明確開、訊息照做會不會修對、消音和設定誰能動。
- ruff 0.17.6 的 407 條預設規則不含 `S307`：預設跑 `tabsplit` 抓到 0 個 B，明確開 `S307` 才抓到 B9，`PLC0415` 間接指出 B10 的繞道。ruff 不能自訂規則，「不准 float 算錢」要交給 Semgrep（Ch 9）。
- ESLint 的 `no-restricted-syntax` 用 AST selector 寫團隊規則並自訂訊息，實測抓到金額的三種浮點寫法與 Ch 7 的五種 TS 消音；但只看語法，換變數名就漏、名字像就誤報。clippy 的 `disallowed_types`、`float_arithmetic` 看得到型別。
- 三種 linter 都有自己的門（`noqa` 家族與 `--add-noqa`、`eslint-disable`、`#[allow]`），各有一把鎖：`--ignore-noqa`、`noInlineConfig`、`forbid`。三把鎖都鎖不住設定檔與命令列（實測 `--cap-lints allow` 讓 strict clippy 全綠）。
- 規則要準不要多：`--select ALL` 對 `tabsplit` 產生 158 則，B9 只占 1 則。擋 build 的規則要接近零誤報並附正確修法，其餘放 review 層。

## 自我檢核

- [ ] 不看本章，說出「規則有沒有開、訊息、行內消音、設定與命令列」四個檢查點各自在 ruff、ESLint、clippy 上的答案
- [ ] 同事說「我們升級到新版 ruff，預設規則已經四百多條，夠了」。用本章的實測說明為什麼 `tabsplit` 的 `eval` 仍然沒被抓到，以及你會怎麼改設定
- [ ] 解釋為什麼 `--ignore-noqa` 和 `noInlineConfig` 能讓消音註解失效，而 clippy 要靠 `forbid`；從「消音在規則跑完之後過濾」vs「lint 等級樹」的角度說明
- [ ] 舉出一個「照 linter 的 help 修，結果把功能弄壞或把護欄拆掉」的例子，並說出你會怎麼改寫那條規則的訊息
- [ ] 設計一條 ESLint selector 規則擋你工作中的一個壞習慣，說出它最可能的一個誤報和一個漏報，以及你會把它放在 review 層還是 CI 擋 build

## 延伸閱讀

- **[Lessons from Building Static Analysis Tools at Google](https://6826.csail.mit.edu/2020/papers/google-analysis-cacm.pdf)** — Caitlin Sadowski、Edward Aftandilian、Alex Eagle、Liam Miller-Cushon、Ciera Jaspan，CACM 61(4)（2018）（[Google Research 頁面](https://research.google/pubs/lessons-from-building-static-analysis-tools-at-google/)）
  - **讀哪裡**：「Criteria for compiler checks」與「Criteria for code-review checks」兩段，以及 effective false positive 的定義。前提：無，用過任何 linter 即可
  - **學到什麼**：本章「擋 build 要零誤報並附機械修法、review 層容許約 10%」的出處，以及 FindBugs 在 Google 推不動的教訓
- **[Ruff — Rules](https://docs.astral.sh/ruff/rules/)**、**[Default Rules](https://docs.astral.sh/ruff/default-rules/)**、**[The Ruff Linter：Error suppression](https://docs.astral.sh/ruff/linter/)** 與 **[Ruff v0.16.0 公告](https://astral.sh/blog/ruff-v0.16.0)**
  - **讀哪裡**：Rules 頁的 flake8-bandit（S）、pygrep-hooks（PGH）、flake8-tidy-imports（TID）三節；Linter 頁的「Error suppression」整節（`noqa`、`ruff: ignore`、`disable`/`enable`、`file-ignore`、`--add-noqa`）；v0.16.0 公告的預設規則段落。前提：跑過一次 `ruff check`
  - **學到什麼**：本章列的每一種消音方式的官方語法；預設規則集從 59 到 413 條的變化與還原舊預設的設定（`select = ["E4", "E7", "E9", "F"]`）
- **[ESLint：no-restricted-syntax](https://eslint.org/docs/latest/rules/no-restricted-syntax)**、**[Selectors](https://eslint.org/docs/latest/extend/selectors)** 與 **[Configuration Files：linterOptions](https://eslint.org/docs/latest/use/configure/configuration-files)**
  - **讀哪裡**：Selectors 頁的語法清單與「regex 裡的 `/` 要寫成 `\/`、在 JSON 字串裡再雙寫反斜線」那段；configuration-files 的 `noInlineConfig`、`reportUnusedDisableDirectives`（預設 `"warn"`）。前提：懂 CSS selector 的基本概念
  - **學到什麼**：怎麼把團隊規則寫成一行 selector；哪些 selector 語法有文件保證（`:has()` 不在清單上）
- **[typescript-eslint：Linting with Type Information](https://typescript-eslint.io/getting-started/typed-linting/)** 與 **[ban-ts-comment](https://typescript-eslint.io/rules/ban-ts-comment/)**
  - **讀哪裡**：typed linting 頁的 `projectService` 設定與效能說明；ban-ts-comment 的選項表（`allow-with-description`、`minimumDescriptionLength` 預設 3、`descriptionFormat` 可要求說明符合某個格式，例如附 issue 編號）。前提：Ch 7 的 TypeScript 段落
  - **學到什麼**：型別感知規則為什麼能擋 `any` 的傳播、代價在哪；`@ts-expect-error` 「附說明即放行」的設計
- **[rust-clippy README](https://github.com/rust-lang/rust-clippy)**、**[Clippy Lints 清單](https://rust-lang.github.io/rust-clippy/master/index.html)**、**[rustc：Lint Levels](https://doc.rust-lang.org/rustc/lints/levels.html)** 與 **[Announcing Rust 1.81.0](https://blog.rust-lang.org/2024/09/05/Rust-1.81.0/)**
  - **讀哪裡**：README 的類別表與對 `restriction` 的警告；Lint Levels 的 forbid 與 `--cap-lints` 段落；1.81 公告的「Lint reasons」與 `#[expect]`。前提：Ch 0 的 Rust 語法速讀
  - **學到什麼**：clippy 類別與預設等級；forbid 為什麼不能被 `#[allow]` 改寫，以及 `--cap-lints` 為什麼能壓過它；`reason` 如何出現在錯誤訊息裡
- **[Lint, a C Program Checker](https://wolfram.schneider.org/bsd/7thEdManVol2/lint/lint.pdf)** — S. C. Johnson，Bell Labs Computing Science Technical Report 78-1273（1978），與 **[Unix V7 的 lint(1) 手冊](https://www.tuhs.org/cgi-bin/utree.pl?file=V7/usr/man/man1/lint.1)**
  - **讀哪裡**：論文前幾節（為什麼把 lint 和編譯器分成兩個程式）；手冊頁裡 `/*NOTREACHED*/`、`/*ARGSUSED*/` 那幾條。前提：無，不懂 C 也能讀 Introduction
  - **學到什麼**：「規則」和「叫規則閉嘴的註解」從第一個 linter 就同時存在；四十多年後我們在處理的是同一個設計的 agent 版本

lint 規則看的是單一位置的語法，抓到 B9 時它其實不知道 `body["weights"][n]` 來自 HTTP 請求；換個變數名、換條路徑，規則就看不見了。下一章用 Semgrep 和 CodeQL 追蹤「值從哪裡來、流到哪裡去」。

→ [Ch 9 SAST：Semgrep 自訂規則與 CodeQL](./09-sast-semgrep-codeql.md)

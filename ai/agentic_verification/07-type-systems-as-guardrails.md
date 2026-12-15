# Ch 7 — 型別系統當護欄：tsc、pyright、Rust

> **目標**：把型別檢查器當成 agent 迴圈裡最便宜的一個證明器來用：知道 pyright、tsc、rustc 各自能證明什麼、漏掉什麼；會把 strict 設定開到「agent 不能靠一行註解繞過」的程度；會用 newtype / branded type 把「分 vs 元」「轉帳不能是 0」這類語意編進型別；並且實測過六種讓型別檢查器閉嘴的寫法，知道哪些要交給下一章的 linter 去擋。

> **環境**：pyright 1.1.414（Python 3.13.16）、TypeScript 6.0.3（`lab/node_modules`，Node 26.11.0）、rustc 1.100.1（edition 2024），macOS 26.6 arm64。所有輸出都是 2026-12-09 在這台機器上跑的，範例在 [`lab/ch07/`](./lab/ch07/)，`bash lab/ch07/run.sh` 可以重現本章引用的每一段輸出。TypeScript 6.0 改了幾個預設值（下面會實測），用 5.x 的讀者結果會不同。本機沒有安裝 mypy，本章不涵蓋 mypy 的實測。

## 為什麼需要這個？

Part 2 的主題是「確定性護欄」：不靠運氣、不靠 LLM 判斷、每次跑結果都一樣的檢查。型別檢查是其中最便宜的一層。它不需要測試預言（Ch 2 講的「怎麼知道正確答案」），不需要執行程式，幾秒內就對**所有可能的執行**下一個結論：「這個函式不會回傳 `int` 給期待 `Money` 的呼叫者」。單元測試只能說「這幾個輸入沒問題」，型別檢查說的是「這一類錯誤不存在」——只是能說的「類」很窄。這一層有多少用？一個常被引用的實證是 Gao、Bird、Barr 在 ICSE 2017 的研究：他們從 JavaScript 專案歷史裡挑出已修好的公開 bug，回到修之前的版本、**由研究者手動補上型別註記**，看 Flow 0.30 和 TypeScript 2.0 會不會報錯。結論是兩者平均都能抓到 15%。兩種讀法都成立：15% 的公開 bug（已經活過測試和 review 的那些）只要加型別就會被擋，這很划算；另外 85% 型別完全幫不上忙，那是 Part 3、Part 4 的工作。

到了 agent 時代，型別檢查多了兩個角色：

1. **inner loop 的回饋訊號**。agent 改完 code 跑一次 `pyright` 或 `tsc`，幾秒就知道有沒有把介面接錯。錯誤訊息越精確，agent 越能自己修（[Ch 6](./06-verification-loops.md) 的 inner loop）。
2. **agent 也看得到、也改得到的驗證器**。這是麻煩所在。漸進式型別系統（gradual typing）為了讓人能逐步導入，刻意留了好幾扇門：`Any`、`cast`、`# type: ignore`、`@ts-ignore`。對被型別錯誤擋住的 agent 來說，走其中任何一扇都比修 bug 省力。`tabsplit` 的 B4 就是照這個情境埋的：一個型別錯誤被一行 `# type: ignore` 蓋掉，測試照樣全綠。這種「讓驗證器閉嘴而不是修 bug」的行為，就是 [Ch 4](./04-reward-hacking.md) 講的獎勵駭客在型別層的版本。

所以這章不只教「怎麼開 strict」，而是問：**這扇門關不關得起來？關不起來的，下一層誰接手？**

## 先建立直覺

把型別想成圍在「合法值」外面的圍欄。型別檢查器保證：沒有值能翻過圍欄。但圍欄只能用型別語言描述，而且圍欄上本來就有門：

```
   型別說得出來的命題                         型別說不出來的命題
 ┌──────────────────────────────────────┐   ┌─────────────────────────────┐
 │ convert 一定回傳 Money                │   │ 零頭分得公平                │
 │ 「分」不會被當成「元」傳進去           │   │ 匯率捨入是五成雙             │
 │   （要先把語意編進型別）               │   │ 名字前後沒有空白             │
 │ 轉帳金額不會是 0                       │   │ 測試真的有在測東西           │
 │   （Rust 做得到；Python/TS 要靠執行時檢查）│   └─────────────────────────────┘
 └──────────────────────────────────────┘          ▲ Part 3、Part 4 的工作
          圍欄上的門（漸進式型別刻意留的）：
   Any / any ─ cast / as ─ # type: ignore / @ts-ignore ─ 整個檔案降級
          ▲
          └── agent 被型別錯誤擋住時，阻力最小的出口
```

三種語言在這張圖上的位置不同。Python 的型別註記是可選的、執行時完全不檢查，圍欄是後來加上去的。TypeScript 的型別在編譯期檢查、執行時被剝掉，門的種類和 Python 差不多，而且 `any` 會從 `JSON.parse` 這種地方自己長出來。Rust 的型別錯誤就是編譯失敗，**沒有任何註解能消掉一個型別錯誤**（`#[allow(...)]` 只對 lint 有效），門只剩 `as` 轉型、`unwrap()`、`unsafe` 這類要寫進程式碼本體的東西。

## Python：pyright 的設定階梯

先看 B4 長什麼樣。下面是 `tabsplit/src/tabsplit/fx.py` 第 8–11 行（同幣別的那個分支；函式後半段和本章無關，先省略）：

> **語法速讀（Python）**：`def convert(m: Money, ...) -> Money:` 宣告參數與回傳型別，Python 執行時**不檢查**這些註記，要靠 pyright 這類外部工具。`m.minor` 讀物件屬性。`# type: ignore` 是 PEP 484 定義的特殊註解：叫型別檢查器忽略這一行的錯誤；後面的 `[return-value]` 是 mypy 延伸出來的寫法，標明要忽略哪個錯誤碼（PEP 484 本身沒有方括號形式，pyright 也不看方括號內容）。

```python
def convert(m: Money, to: str, rate: Decimal) -> Money:
    """rate 的意義：1 單位 m.currency = rate 單位 to。"""
    if m.currency == to:
        return m.minor  # type: ignore[return-value]
    ...
```

`m.minor` 是 `int`，函式宣稱回傳 `Money`。我們把 `tabsplit` 複製到 `lab/ch07/py/tabsplit/`（原版是凍結基準，不能動），在副本根目錄放幾個 pyright 設定檔，一個比一個嚴：

> **語法速讀（JSON 設定）**：`{ "鍵": 值 }` 是一個物件；`[ ... ]` 是陣列；字串一定要用雙引號；最後一個項目後面不能有逗號。pyright 的設定檔預設叫 `pyrightconfig.json`，用 `-p <檔案>` 可以指定別的檔名，**設定檔所在的目錄就是專案根目錄**（這點在踩雷第 2 條會咬人）。

```json
{
  "include": ["src"],
  "typeCheckingMode": "strict",
  "enableTypeIgnoreComments": false
}
```

各級設定的實測結果（完整輸出見 `run.sh` 第 1 節）：

| 設定 | 重點 | 錯誤數 | 抓到 B4？ |
|---|---|---|---|
| 不給設定（`pyproject.toml` 沒有 `[tool.pyright]`） | 預設 `standard` | 0 | 否 |
| `typeCheckingMode: basic` | 最寬鬆的常用檔位 | 0 | 否 |
| `typeCheckingMode: standard` | pyright 的預設值 | 0 | 否 |
| `typeCheckingMode: strict` | 多開一大批 `reportUnknown*`、`reportMissingParameterType`… | 0 | **否** |
| `basic` + `enableTypeIgnoreComments: false` | 最寬鬆檔位，但不理會 `# type: ignore` | 1 | **是** |
| `strict` + `enableTypeIgnoreComments: false` | 兩者都開 | 1 | **是** |

> **語法速讀（shell）**：輸出區塊裡 `$` 開頭的行是輸入的指令，其餘是輸出；`[exit=N]` 是 `run.sh` 印的結束碼（0 = 成功）。`pyright -p <檔案>` 用指定的設定檔檢查；不加 `-p` 時找當前目錄的 `pyrightconfig.json` 或 `pyproject.toml` 的 `[tool.pyright]`。`env PYTHONPATH=src python -u -c '...'` 設定模組搜尋路徑後執行一段程式，`-u` 讓輸出不緩衝、和錯誤訊息照順序出現。

```
$ pyright -p pyright.strict-no-ignore.json
src/tabsplit/fx.py
  src/tabsplit/fx.py:11:16 - error: Type "int" is not assignable to return type "Money"
    "int" is not assignable to "Money" (reportReturnType)
1 error, 0 warnings, 0 informations
[exit=1]
```

最重要的是第四、五列的對比：**strict 模式不會擋 `# type: ignore`，而最寬鬆的 basic 加上 `enableTypeIgnoreComments: false` 就抓得到 B4**。決定性的是這個開關，不是檔位。官方文件的預設值表裡，`enableTypeIgnoreComments` 在 off、basic、standard、strict 四個檔位都是 `true`。很多人以為「開了 strict 就很嚴」，但 strict 管的是「推論不出型別的地方要報錯」，不是「有人叫我閉嘴時要不要聽」。

型別錯誤在執行時長什麼樣？它不會在 `convert` 裡爆，而是在離它很遠的地方：

```
$ env PYTHONPATH=src python -u -c '... r = convert(Money(5, "USD"), "USD", Decimal(1)) ...'
5
Traceback (most recent call last):
  File "<string>", line 6, in <module>
    print(r + Money(1, "USD"))
          ~~^~~~~~~~~~~~~~~~~
TypeError: unsupported operand type(s) for +: 'int' and 'Money'
```

回傳值是裸的 `5`（不是 `0.05 USD`）。只有在有人拿它去和 `Money` 相加時才炸，而 `tabsplit` 的 10 個測試沒有一個走到這條路徑。這就是型別錯誤的典型代價：**錯誤的產生點和爆炸點分離**，測試覆蓋不到的組合就一路漏到上線。

### 底層機制：pyright 怎麼決定要不要報錯

pyright 對每個運算式推論一個型別，再檢查「賦值、傳參、回傳」三種地方左右兩邊相容不相容。理解它的漏洞要分清兩個型別。**`Any`** 是你**明確**寫出來的「不管了」：依照 gradual typing 的定義，`Any` 和每個型別雙向相容（consistent），任何值都能給 `Any`，`Any` 也能給任何型別，所以它是圍欄上的門。**`Unknown`** 是 pyright 的內部標記，意思是「推論不出來，只好當 `Any` 處理」，通常來自沒有註記的參數、解析失敗的 import；strict 的 `reportUnknownParameterType`、`reportUnknownMemberType` 等規則抓的就是這種**隱性**的 `Any`。所以 strict 擋得住「忘了寫型別」，擋不住「故意寫 `Any`」。pyright 的設定文件（GitHub main 分支，2026-12-09 查）裡沒有禁止明確 `Any` 的規則；文件也明講 `enableTypeIgnoreComments` 「does not affect "# pyright: ignore" comments」。另外，`comments.md` 說檔案開頭寫 `# pyright: basic` 時，「the settings for the file use the default "basic" settings, not any override settings specified in the configuration file」——也就是單一檔案可以把自己降級。這兩句話預告了下一節的結果。

## 六種讓型別檢查器閉嘴的寫法

`lab/ch07/py/silencers/silencers.py` 裡有一個沒消音的對照組 `plain`，加上五個「回傳 `int` 卻宣稱回傳 `Money`」的函式，只差在用什麼方式消音。下面是其中三個（另外兩個是 B4 那種 `# type: ignore`，以及完全不寫註記的 `def untyped(m):`）：

> **語法速讀（Python，新語法）**：`cast(T, x)` 對型別檢查器宣稱「相信我，x 是 T」，執行時什麼都不做、原值返回。`x: Any = ...` 把變數明確註記成 `Any`。沒寫註記的參數在 pyright 眼裡是 `Unknown`。`# pyright: ignore[規則名]` 是 pyright 專屬的行內消音註解。

```python
def pyright_ignore(m: Money) -> Money:
    return m.minor  # pyright: ignore[reportReturnType]


def with_cast(m: Money) -> Money:
    return cast(Money, m.minor)


def via_any(m: Money) -> Money:
    x: Any = m.minor
    return x
```

第六種在 `downgrade.py`：檔案第一行寫 `# pyright: basic, reportReturnType=false`，底下是和 `plain` 一模一樣的函式。三種設定的實測結果（`run.sh` 第 4 節；最嚴那組共 7 個錯，全部來自 `plain`、`type_ignore` 和 `untyped`）：


| 寫法 | basic | strict | strict + 不理 `type: ignore` |
|---|---|---|---|
| `plain`（沒消音） | 抓到 | 抓到 | 抓到 |
| `# type: ignore[...]` | 漏 | 漏 | **抓到** |
| `# pyright: ignore[...]` | 漏 | 漏 | 漏 |
| `cast(Money, ...)` | 漏 | 漏 | 漏 |
| 明確 `Any` 中轉 | 漏 | 漏 | 漏 |
| 不寫註記 | 漏 | **抓到** | 抓到 |
| 檔案開頭 `# pyright: basic, ...` | 漏 | 漏 | 漏 |

方括號裡的內容也值得一試。`lab/ch07/py/brackets/codes.py` 在 strict 下實測：`# type: ignore[totally-wrong-code]` 照樣把錯誤消掉（pyright 不看 `type: ignore` 方括號裡寫什麼）；`# pyright: ignore[reportAttributeAccessIssue]` 寫錯規則名，錯誤就**沒有**被消掉（pyright 只消指定的規則）。所以「至少要寫錯誤碼」這種團隊規範，對 `type: ignore` 在 pyright 下沒有實際約束力。六種裡有四種，pyright 怎麼設定都擋不住。這不是 pyright 的 bug，是 gradual typing 的設計：這些門本來就是留給人「我比檢查器更清楚」時用的。問題在於 agent 也可能用，而且可能用在「我不清楚，但我想讓它變綠」的時候。

這四種有一個共同點：**都是程式碼裡看得見的文字樣式**（`pyright: ignore`、`cast(`、`Any`、檔案開頭的 `# pyright:`）。文字樣式是 linter 和 diff 掃描的工作——Ch 8 會實測哪些 lint 規則擋得到它們，Ch 12 會把檢查掛進 agent 的 hook。這一章到此為止的結論是：**型別檢查器的設定是必要條件，不是充分條件**。

## TypeScript：tsc 的預設值與兩個缺口

> **語法速讀（TypeScript）**：`function f(x: number): number[]` 宣告參數與回傳型別；型別只在 `tsc` 檢查時存在，執行時被剝掉。`export {};` 讓檔案成為獨立模組（否則多個範例檔的同名變數會互相衝突）。`xs[5]` 讀陣列元素。`let s: string = null` 把 `null` 指派給字串變數。`JSON.parse(text)` 把字串解析成物件，回傳型別是 `any`（關掉型別檢查的特殊型別）。`a.reduce((a, b) => a + b, 0)` 加總陣列；`(w) => ...` 是箭頭函式。

TypeScript 6.0（2026-03-23 發佈）把 `strict` 的預設值從 `false` 改成 `true`。`lab/ch07/ts/defaults.ts` 放了三個錯：第 3 行 `function double(x)` 沒註記參數、第 5 行 `const y: number = xs[5]` 讀一個只有一個元素的陣列的第 6 格、第 6 行 `let s: string = null`。不給任何 tsconfig：

```
$ tsc --ignoreConfig --noEmit defaults.ts
defaults.ts(3,17): error TS7006: Parameter 'x' implicitly has an 'any' type.
defaults.ts(6,5): error TS2322: Type 'null' is not assignable to type 'string'.
[exit=2]
$ tsc --ignoreConfig --noEmit --strict false defaults.ts
[exit=0]
```

`noImplicitAny`（TS7006）和 `strictNullChecks`（TS2322）都是 strict 家族的成員，預設就開了。但第 5 行的越界讀取，**strict 沒有報**。這是第一個缺口。

### 缺口一：陣列索引（`noUncheckedIndexedAccess`）

把 `tabsplit` 的 `allocate` 移植成 TypeScript（`lab/ch07/ts/allocate.ts`，這是移植品，不是在 `tabsplit` 上的實測）：

```typescript
export {};
// tabsplit 的 allocate 移植成 TypeScript（同樣把零頭全給第一個人）
function allocate(total: number, weights: number[]): number[] {
  const wsum = weights.reduce((a, b) => a + b, 0);
  const shares = weights.map((w) => Math.floor((total * w) / wsum));
  const remainder = total - shares.reduce((a, b) => a + b, 0);
  shares[0] += remainder;
  return shares;
}

// 從 JSON 進來的資料：JSON.parse 的回傳型別是 any
const body = JSON.parse('{"amount": "1001", "weights": [1, 1, 1]}');
console.log(allocate(body.amount, body.weights));
console.log(allocate(1001, []));
```

```
$ tsc -p tsconfig.strict-only.json
[exit=0]
$ tsc -p tsconfig.json          # strict + noUncheckedIndexedAccess
allocate.ts(7,3): error TS2532: Object is possibly 'undefined'.
...
$ node allocate.ts
[ 335, 333, 333 ]
[ NaN ]
```

只開 strict：0 錯。加上 `noUncheckedIndexedAccess`：第 7 行 `shares[0]` 被標成「可能是 `undefined`」，執行結果印證了它（空的權重陣列讓 `shares[0]` 變成 `undefined + 1001 = NaN`）。這個旗標不在 strict 家族裡，要另外開。注意它抓到的是**空陣列**這個邊界，不是「零頭分得不公平」——第一行輸出 `[335, 333, 333]` 照樣通過型別檢查。型別能證明「`shares[0]` 存在」，不能證明「分得公平」。

### 缺口二：`any` 從外部資料長出來

同一個檔案的第 12–13 行，`body.amount` 其實是字串 `"1001"`，卻被傳給 `total: number`。strict 一聲不吭，因為 `JSON.parse` 回傳 `any`，而 `any` 對誰都相容。執行時 `"1001" * 1` 被 JavaScript 自動轉成數字，結果剛好對——這種「剛好對」最危險，它讓錯誤型別的資料一路流進系統。解法是讓外部資料先變成 `unknown`（「什麼都可能是，但用之前必須先檢查」），再用一個**解析函式**把它轉成精確的型別。Alexis King 把這個原則叫做「Parse, don't validate」：驗證函式檢查完就把資訊丟掉，解析函式則把「檢查過了」這件事**記在回傳型別上**。

> **語法速讀（TypeScript，新語法）**：`unknown` 是型別安全版的 `any`：任何值都能放進去，但不檢查就不能用。`readonly [number, ...number[]]` 是「至少一個元素」的唯讀 tuple 型別。`(w): w is number => ...` 是型別守衛（type guard）：回傳 `true` 時，TypeScript 知道 `w` 是 `number`。`x as T` 是型別斷言，等同 Python 的 `cast`。

```typescript
type Weights = readonly [number, ...number[]]; // 至少一個元素的陣列
type SplitRequest = { amount: Cents; weights: Weights };

// parse, don't validate：吃 unknown，吐出「型別保證合法」的值；失敗就丟錯
function parseRequest(raw: unknown): SplitRequest {
  if (typeof raw !== "object" || raw === null) throw new TypeError("body must be an object");
  const { amount, weights } = raw as Record<string, unknown>;
  if (typeof amount !== "number" || !Number.isSafeInteger(amount)) throw new TypeError("amount must be integer cents");
  if (!Array.isArray(weights) || weights.length === 0) throw new TypeError("weights must be a non-empty array");
  ...
  return { amount: amount as Cents, weights: weights as unknown as Weights };
}

function firstShare(req: SplitRequest): number {
  return req.weights[0]; // Weights 保證至少一個元素，noUncheckedIndexedAccess 不會報錯
}
```

```
$ tsc --ignoreConfig --noEmit --strict request_unknown.ts    # 直接用 unknown 的欄位
request_unknown.ts(24,13): error TS18046: 'body' is of type 'unknown'.
$ node request.ts
ok    1
rejected amount must be integer cents
rejected weights must be a non-empty array
```

`firstShare` 裡的 `req.weights[0]` 在 `noUncheckedIndexedAccess` 下**不報錯**，因為 `Weights` 型別本身保證至少有一個元素。「檢查一次，之後型別替你記住」——這是本章後半段的核心手法。`parseRequest` 裡還是用了 `as`，但斷言被**集中**到一個小函式裡、緊貼著證明它成立的檢查；review 時盯這一個函式，而不是散落全 codebase 的 `as`。

### TypeScript 的消音寫法

`lab/ch07/ts/silencers.ts` 用五種寫法把「元」傳給收「分」的函式：`// @ts-ignore`、`// @ts-expect-error`、`as any`、`as unknown as Cents`、經過 `any` 變數。tsc（strict + `noUncheckedIndexedAccess`）對這個檔案 0 錯，`node silencers.ts` 印五次 `charging 2 cents`。`tsc --all` 列出的選項裡，沒有類似 pyright `enableTypeIgnoreComments` 的開關。兩種註解有一個值得知道的差別：`@ts-expect-error` 在**下一行其實沒有錯誤時**會自己變成錯誤。`expect_error.ts` 裡兩種註解都蓋在一行沒有錯的程式上，實測 tsc 只報 `expect_error.ts(6,1): error TS2578: Unused '@ts-expect-error' directive.`，第 4 行的 `@ts-ignore` 沒被報。如果一定要留消音註解，`@ts-expect-error` 至少會在錯誤被修好後提醒你拿掉它——pyright 對應的設定是 `reportUnnecessaryTypeIgnoreComment`（預設在所有檔位都是 `"none"`，要手動開）。但兩者都不能防止**新的**消音被加進來，那仍然是 Ch 8 的事。

## 把語意編進型別：newtype 與 branded type

到目前為止，型別擋的都是「結構錯誤」：`int` 不是 `Money`。可是 `tabsplit` 裡最常見的錯是**語意錯誤**：兩個都是 `int`，一個是分、一個是元。要讓型別檢查器幫忙，得先把語意變成型別。

TypeScript 的型別別名做不到這件事。`type Cents = number` 只是換名字，`tsc` 用的是結構型別（structural typing）：形狀一樣就相容。`alias.ts` 把 `Dollars` 傳給收 `Cents` 的函式，tsc 0 錯，印出 `charging 2 cents`。

**branded type** 的作法是在 `number` 上交集一個只存在於型別層的欄位，讓兩種金額的「形狀」不同：

> **語法速讀（TypeScript，新語法）**：`declare const brand: unique symbol;` 宣告一個只在型別層存在的獨特符號（`declare` 表示不產生任何執行時程式碼）。`A & B` 是交集型別：同時具備 A 和 B。`{ readonly [brand]: B }` 是一個以該符號為鍵的唯讀欄位。`Brand<T, B extends string>` 是泛型型別別名，`B extends string` 限制 B 必須是字串型別。

```typescript
declare const brand: unique symbol;
type Brand<T, B extends string> = T & { readonly [brand]: B };

type Cents = Brand<number, "Cents">;
type Dollars = Brand<number, "Dollars">;

// 唯一合法的入口（smart constructor）：檢查完才貼標籤
function cents(n: number): Cents {
...
const tip = dollars(2);
console.log(charge(toCents(tip))); // 正確：先換算
console.log(charge(tip)); // 錯：元當成分
console.log(charge(1250)); // 錯：裸 number 沒有經過 cents()
```

```
$ tsc -p tsconfig.json
branded.ts(28,20): error TS2345: Argument of type 'Dollars' is not assignable to parameter of type 'Cents'.
  Type 'Dollars' is not assignable to type '{ readonly [brand]: "Cents"; }'.
    Types of property '[brand]' are incompatible.
      Type '"Dollars"' is not assignable to type '"Cents"'.
branded.ts(29,20): error TS2345: Argument of type 'number' is not assignable to parameter of type 'Cents'.
...
```

兩個錯都抓到了。但 `node branded.ts` 照樣印出 `charging 200 cents`、`charging 2 cents`、`charging 1250 cents` 三行：**有型別錯誤的檔案照樣執行**，因為 Node 執行 `.ts` 時只把型別剝掉，不做檢查。標籤在執行時完全不存在，所以零成本，也零保護——保護全靠 `tsc` 有沒有在流程裡跑。

Python 的對應工具是 `typing.NewType`：

> **語法速讀（Python，新語法）**：`Cents = NewType("Cents", int)` 建立一個型別檢查器眼中「`int` 的子型別」的新名字；執行時 `Cents(5)` 原樣回傳 `5`，沒有任何包裝。

```
$ pyright -p pyright.strict.json          # lab/ch07/py/newtype/cents.py
cents.py
  cents.py:10:12 - error: Type "int" is not assignable to return type "Cents"
    "int" is not assignable to "Cents" (reportReturnType)
  cents.py:18:8 - error: Argument of type "Dollars" cannot be assigned to parameter "price" of type "Cents" in function "charge"
    "Dollars" is not assignable to "Cents" (reportArgumentType)
  cents.py:19:8 - error: Argument of type "Literal[1250]" cannot be assigned to parameter "price" of type "Cents" in function "charge"
    "Literal[1250]" is not assignable to "Cents" (reportArgumentType)
3 errors, 0 warnings, 0 informations
[exit=1]
$ python cents.py
charging 2 cents
charging 1250 cents
charging 1250 cents
```

第 10 行的錯誤很有教育意義：`def add(a: Cents, b: Cents) -> Cents: return a + b` 報錯了，因為 `Cents + Cents` 走的是 `int.__add__`，結果是 `int`，不是 `Cents`。NewType 在運算之後會「退化」成底層型別，每做一次算術就要重新包一次。TypeScript 的 branded number 也一樣（實測 `ts/add.ts`：`return a + b` 報 TS2322，`number` 不能給 `Cents`）。

Rust 的 newtype 是真正的新型別：

> **語法速讀（Rust）**：`struct Cents(i64);` 宣告一個只有一個欄位的 tuple struct，用 `.0` 取欄位。`#[derive(Debug, Clone, Copy, PartialEq, Eq)]` 讓編譯器自動產生除錯輸出、複製、相等比較的實作。`impl Add for Cents { ... }` 為 `Cents` 實作 `+` 運算子，`type Output = Cents;` 指定相加結果的型別。`impl From<Dollars> for Cents` 定義從元到分的轉換，之後可以寫 `Cents::from(d)` 或 `d.into()`。`#[cfg(feature_mix)]` 讓下一行只在編譯時加 `--cfg feature_mix` 才存在，我們用它在同一個檔案裡切換「故意寫錯」的版本。

```rust
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Cents(i64);
...

impl Add for Cents {
    type Output = Cents;
    fn add(self, rhs: Cents) -> Cents {
        Cents(self.0 + rhs.0)
    }
}

impl From<Dollars> for Cents {
    fn from(d: Dollars) -> Cents {
        Cents(d.0 * 100)
    }
}
...
    #[cfg(feature_mix)]
    println!("{}", charge(tip));
```

```
$ rustc --edition 2024 -o target/newtype newtype.rs && ./target/newtype
charging 1450 cents
$ rustc --edition 2024 --cfg feature_mix -o target/newtype_mix newtype.rs
error[E0308]: mismatched types
  --> newtype.rs:32:27
   |
32 |     println!("{}", charge(tip));
   |                    ------ ^^^ expected `Cents`, found `Dollars`
...
help: call `Into::into` on this expression to convert `Dollars` into `Cents`
   |
32 |     println!("{}", charge(tip.into()));
   |                              +++++++
```

三種語言的差別：Rust 的 `Cents + Cents` 因為我們寫了 `impl Add` 所以結果還是 `Cents`，不會退化；`Cents + Dollars` 直接編譯失敗。還有一個對 agent 特別重要的細節：**rustc 的 help 建議了正確的修法**（`.into()`，走我們定義的乘以 100），因為我們提供了 `From` 實作。替 agent 設計型別時，讓「編譯器建議的最短修法」剛好是正確修法，比寫一百行 CLAUDE.md 還有用。

## Rust：讓非法狀態無法表示

Yaron Minsky 2011 年在 Jane Street 部落格的〈Effective ML Revisited〉把這個原則濃縮成一句：make illegal states unrepresentable。與其在每個使用點檢查「這個值合不合法」，不如讓不合法的值**根本建構不出來**。

`tabsplit` 的 `settle` 規格說「每筆轉帳金額都大於 0」，而它會產出 0 元轉帳（B5 的症狀）。Rust 標準庫有 `NonZeroU64`，把這條規格寫進型別：

> **語法速讀（Rust，新語法）**：`NonZeroU64` 是「不會是 0 的 u64」。`NonZeroU64::new(n)` 回傳 `Option<NonZeroU64>`：n 是 0 時得到 `None`，否則得到 `Some(值)`。`if let Some(amount) = ... { }` 只在有值時執行區塊。`fn execute(t: Transfer)` 以值傳入參數：呼叫後 `t` 的所有權（ownership）移交給函式，呼叫端不能再用它。`.unwrap()` 取出 `Option` 裡的值，是 `None` 就 panic。

```rust
struct Transfer {
    src: String,
    dst: String,
    amount: NonZeroU64,
}
...
        let amt = debtors[i].0.min(creditors[j].0);
        // NonZeroU64::new 回傳 Option：0 會得到 None，型別逼我們決定怎麼處理
        if let Some(amount) = NonZeroU64::new(amt) {
            out.push(Transfer { src: debtors[i].1.clone(), dst: creditors[j].1.clone(), amount });
        }
```

`lab/ch07/rs/transfer.rs` 是 `settle` 的移植版，迴圈邏輯照抄原版（包括 B5）。用 B5 那組會觸發 0 元轉帳的輸入跑，`./target/transfer` 印出 `2 transfers`、`b -> a: 100`、`d -> c: 50`：沒有 0 元轉帳。不是因為迴圈被修好了，而是型別讓「0 元的 `Transfer`」無法存在，逼我們在 `NonZeroU64::new` 回傳 `None` 時做決定。直接塞 0 進去：

```
$ rustc --edition 2024 --cfg zero_literal -o target/transfer_zero transfer.rs
error[E0308]: mismatched types
  --> transfer.rs:46:69
...
46 |     let _bad = Transfer { src: "x".into(), dst: "y".into(), amount: 0 };
   |                                                                     ^ expected `NonZero<u64>`, found integer
...
help: consider calling `NonZero::new`
   |
46 |     let _bad = Transfer { src: "x".into(), dst: "y".into(), amount: NonZero::new(0).unwrap() };
   |                                                                     +++++++++++++ ++++++++++
```

所有權也是護欄。`Transfer` 沒有實作 `Copy`，執行一次就被「移走」，同一張轉帳單不能執行兩次：

```
$ rustc --edition 2024 --cfg twice -o target/transfer_twice transfer.rs
error[E0382]: use of moved value: `t`
...
50 |         execute(t);
   |                 - value moved here
51 |         execute(t);
   |                 ^ value used here after move
...
note: if `Transfer` implemented `Clone`, you could clone the value
```

現在回頭看這兩段 help。第一段建議 `NonZero::new(0).unwrap()`；第二段建議替 `Transfer` 實作 `Clone`。**兩個建議都能讓編譯通過，也都會把護欄拆掉。** 前者把編譯錯誤換成執行時 panic，後者讓轉帳單可以複製、重複執行。人和 agent 都可能照著 help 修，而 rustc 的 help 只負責「讓這行編得過」，不知道你的型別在保護什麼。

### Rust 也擋不住的東西

`lab/ch07/rs/escape.rs` 收集了三個型別完全正確、語意卻錯的寫法：

```rust
fn convert(m: Cents, rate: f64) -> Cents {
    Cents((m.0 as f64 * rate) as i64)
}
...
    println!("{:?}", convert(Cents(100), 0.29)); // 應該是 29
    println!("{}", (1e20_f64) as i64); // `as` 遇到超出範圍的浮點數會飽和，不會報錯
    // 照著編譯器的 help 寫：型別對了，執行時 panic
    let amount = NonZeroU64::new(0).unwrap();
```

```
$ ./target/escape
Cents(28)
9223372036854775807

thread 'main' (...) panicked at escape.rs:16:37:
called `Option::unwrap()` on a `None` value
...
[exit=101]
```

（thread 括號裡的數字是執行緒 id，每次執行都不同。）第一行是一個用浮點數算匯率的換算：100 分乘 0.29 應該是 29，浮點運算加上 `as i64` 截斷得到 28，rustc 沒有任何意見。第二行：`as` 遇到超出範圍的浮點數會飽和到 `i64::MAX`，不報錯。第三個就是照 help 寫出來的 `unwrap()`。「用浮點數算錢」「`as` 會默默截斷」是 lint 規則的範圍（Ch 8 會試 clippy），不是型別系統的。

## 底層機制：為什麼三種語言的護欄強度不同

```
            檢查時機            執行時還在嗎        能被註解消掉嗎      相容規則
Python  ─── pyright（外部，可選）─ 註記在，但沒人看 ─ 能（多種）──────── 名義 + 結構（Protocol）
TS      ─── tsc（外部，可選）──── 全部剝掉 ──────── 能（@ts-ignore 等）─ 結構
Rust    ─── rustc（編譯必經）──── 編譯期就檢查完 ── 不能（只能改碼）─── 名義
```

三個軸決定了護欄有多硬：

1. **檢查器是不是必經之路**。Python 和 Node 都能在型別錯誤存在時照常執行（`python cents.py`、`node branded.ts` 都實測過）。只要 CI 沒跑 `pyright` / `tsc`，型別就只是註解。Rust 的型別錯誤就是編譯失敗，沒有「先跑跑看」這條路。
2. **消音需要多少代價**。Python 和 TS 的消音是一行註解，Rust 要改程式本體（`as`、`unwrap`、`unsafe`），而且這些寫法本身就醒目、可被 lint 掃到。
3. **相容規則是名義（nominal）還是結構（structural）**。名義型別看「名字」：Rust 的 `Cents` 和 `Dollars` 就算欄位一模一樣也不相容。結構型別看「形狀」：TS 的 `type Cents = number` 和 `number` 形狀相同所以相容，要用 brand 人為製造形狀差異。Python 的 class 和 NewType 是名義的，`Protocol` 是結構的。

漸進式型別本身是一個刻意的設計取捨。Python 的 PEP 483（The Theory of Type Hints）明確用 gradual typing 當理論基礎：`Any` 和每個型別雙向相容，讓沒註記的舊程式和有註記的新程式能共存。這讓大型 codebase 可以一個檔案一個檔案導入型別——代價是任何一個 `Any` 都是一個沒有人看守的入口。Rust 沒有這個取捨，所以它沒有「漸進導入」這條路，但也沒有這些門。

## 在 tabsplit 上：抓到什麼、漏掉什麼

實測環境：`lab/ch07/py/tabsplit/`（副本），pyright 1.1.414。最完整的一組設定是 `pyright.full.json`：在 strict-no-ignore 的基礎上，`include` 加入 `tests`，並加一行 `"reportImportCycles": "error"`。

```
$ pyright -p pyright.full.json
src/tabsplit/allocate.py
  src/tabsplit/allocate.py: error: Cycle detected in import chain
    src/tabsplit/allocate.py
    src/tabsplit/api.py (reportImportCycles)
src/tabsplit/fx.py
  src/tabsplit/fx.py:11:16 - error: Type "int" is not assignable to return type "Money"
    "int" is not assignable to "Money" (reportReturnType)
2 errors, 0 warnings, 0 informations
```

| 編號 | 結果 | 條件 / 原因 |
|---|---|---|
| **B4** | **抓到** | 只在 `enableTypeIgnoreComments: false` 時（basic 或 strict 皆可）；三個檔位的預設都是 0 錯 |
| **B10** | **抓到（間接）** | `reportImportCycles` 在所有檔位預設都是 `"none"`，要手動開；它看到的是「`allocate` ↔ `api` 有循環」，不是「domain 依賴了傳輸層」 |
| B1、B2、B3、B5、B6、B7 | 漏 | 型別都對：數值算錯、字串沒清乾淨、捨入方向錯，在型別層看來都是合法的 `int` / `str` |
| B8 | 漏 | 規格限制「只能丟哪種例外」，Python 型別系統不描述例外 |
| B9 | 漏 | 問題在不可信輸入流到了哪裡（資料流），型別上無懈可擊 |
| B11 | 漏 | 問題不在程式碼，在專案的依賴設定 |
| B12 | 漏 | `tests/` 有納入檢查，0 錯：測試的問題在它驗證了什麼，不在型別 |

B10 這個結果要小心解讀。`lab/ch07/py/layering/` 做了一個對照：`domain.py` import `transport.py`、反方向沒有 import——方向一樣錯，但沒有循環。開著 `reportImportCycles` 跑，0 錯。也就是說，pyright 抓到 B10 是因為 `tabsplit` 的作者（為了躲循環而在函式裡 import）剛好留下了循環；換一種寫法它就看不到了。「哪一層不准依賴哪一層」是 Ch 11 import-linter 的工作。另外兩個**移植品**（不是在 `tabsplit` 上的實測）顯示了重新設計型別能做到什麼：Rust 版 `settle` 用 `NonZeroU64` 讓 B5 的症狀無法出現；TypeScript 版 `allocate` 在 `noUncheckedIndexedAccess` 下抓到空陣列，但 B1 照樣通過。前者是「把規格編進型別」，後者提醒我們：型別抓到的常常是**鄰近的另一個 bug**，不是你在找的那個。

## 對比與取捨

| 方案 | 擋得住 | 擋不住 | 導入成本 | 適用情境 |
|---|---|---|---|---|
| pyright standard（預設） | 明顯的型別不符 | 所有消音、未註記的程式碼（當 `Unknown` 放過） | 幾乎為零 | 既有 Python 專案的起點 |
| pyright strict | 加上未註記、`Unknown` 擴散 | `# type: ignore`、`pyright: ignore`、`cast`、`Any`、檔案降級 | 中：舊 code 要補註記 | 新專案、核心模組 |
| strict + `enableTypeIgnoreComments: false` | 加上 `# type: ignore` | 其餘四種門 | 低（一行設定） | agent 會碰的 repo，建議一律開 |
| tsc strict（6.0 預設） | implicit any、null | 陣列越界、`any` 來源、所有消音 | 6.0 起免費 | 所有 TS 專案 |
| + `noUncheckedIndexedAccess` | 加上索引可能為 `undefined` | 同上的消音 | 中：會冒出大量 `!` 或檢查 | 處理外部資料、陣列多的程式 |
| branded / NewType | 單位混用、未經檢查的原始值 | 運算後退化、`as` / `cast` 重新貼標籤 | 中：要設計 smart constructor | 金額、ID、已驗證字串 |
| Rust newtype + 所有權 | 單位混用、非法狀態、重複使用 | 數值語意（浮點、`as` 截斷）、`unwrap` panic | 高：語言本身 | 新寫的核心邏輯 |

## 踩雷集錦

1. **「開了 strict 就擋得住 `# type: ignore`」**：不會。實測 `tabsplit` 副本在 strict 下 0 錯，pyright 文件的預設值表裡 `enableTypeIgnoreComments` 在四個檔位都是 `true`。要另外設 `false`。而且它只管 `# type: ignore`，不管 `# pyright: ignore`。
2. **設定檔放錯位置，再「修」掉噪音**：`lab/ch07/py/wrongroot/` 把設定檔放在 `tabsplit` 外層，`include` 指向 `../tabsplit/src`。pyright 把設定檔所在目錄當專案根目錄，找不到 `src/` 底下的套件，噴出 6 個 `reportMissingImports`。如果這時候（人或 agent）把 `reportMissingImports` 關掉求清靜——實測結果是 **0 errors，連 `enableTypeIgnoreComments: false` 都在的情況下 B4 也消失了**。原因：import 解析失敗後，`Money` 變成 `Unknown`，`Unknown` 對誰都相容。看到 import 錯誤要修路徑，不要關規則。
3. **「`node file.ts` 跑得動，就是型別檢查過了」**：Node 只剝型別、不檢查。實測 `node branded.ts` 在有兩個型別錯誤的情況下正常印出三行。叫 agent「跑一下確認沒問題」時，要明確說跑 `tsc`。同理 `python cents.py` 在三個 pyright 錯誤下也照跑。
4. **照著編譯器的 help 修**：rustc 對 `amount: 0` 建議 `NonZero::new(0).unwrap()`，對 move 錯誤建議實作 `Clone`。實測前者執行時 panic，後者會讓「轉帳單只能執行一次」的保證消失。help 的目標是「編得過」，不是「保持你的不變量」。給 agent 的指示要寫清楚哪些型別是刻意不能複製、不能從原始值建構的。
5. **NewType / brand 在運算後退化**：`Cents + Cents` 在 pyright 眼裡是 `int`（實測 `cents.py:10` 報錯）。很多人遇到這個錯，第一反應是 `cast(Cents, a + b)`——也就是親手開了一扇門。正確作法是把算術集中在少數幾個函式裡，用 smart constructor 重新包裝。
6. **TS 6.0 在有 tsconfig 的目錄直接給檔名會報錯**：實測 `tsc --noEmit defaults.ts` 得到 `error TS5112: tsconfig.json is present but will not be loaded if files are specified on commandline.`，要加 `--ignoreConfig`，或改用 `-p` 指定設定檔。舊教學裡「`tsc file.ts` 檢查單一檔案」的寫法在 6.0 會碰到這個。

## 進階：再往深一層

**在舊 codebase 漸進收緊。** 一次把整個 repo 切到 strict 常常冒出幾千個錯誤，結果就是被關回去。pyright 的設定有一個 `strict` 欄位，接受路徑清單，等同在那些檔案開頭寫 `# pyright: strict`：先把 agent 最常改的核心模組列進去，每次 PR 擴大一點。TypeScript 這邊常見做法是新開一個嚴格的 tsconfig 只涵蓋新目錄。重點是**清單只能變長**，這種「ratchet」規則可以寫成 CI 檢查（Ch 41）。

**檔案層級降級要另外擋。** `# pyright: basic` 寫在檔案開頭就能讓那個檔案脫離 strict，這是 pyright 文件寫明的行為，本章也實測過。對 agent 來說，這比在每一行加 ignore 還省事。PEP 484 也定義了檔案層級的版本：檔案開頭單獨一行 `# type: ignore`，實測（`lab/ch07/py/filelevel/`）在 strict 下讓整個檔案 0 錯，`enableTypeIgnoreComments: false` 才抓得回來。比較錯誤數擋不住這類降級（降級後的檔案貢獻 0 個錯，看起來和「乾淨」一樣），要在 diff 掃描或 pre-commit 裡禁止新增這類檔案開頭註解（Ch 8、Ch 12）。

**型別錯誤訊息是給 agent 看的介面。** agent 修型別錯誤時，讀的是錯誤訊息和 help。從本章的實測可以歸納出一條設計準則：提供正確的轉換路徑（Rust 的 `From`、TS 的 `toCents`），讓最短修法就是正確修法；需要「不能隨便建構」的型別，就不要提供從原始值直接建構的公開入口，讓 smart constructor 成為唯一的路。

**型別系統能走多遠。** 「轉帳金額 > 0」用 `NonZeroU64` 表達得出來，「分攤總和等於原金額」就不行了——那需要能在型別裡寫述詞的系統，例如 refinement types（Liquid Haskell）或 dependent types（Lean、Dafny 的部分功能）。這正是 Part 4 的入口：[Ch 23](./23-formal-methods-spectrum.md) 會把型別檢查放在形式化方法光譜的最便宜那一端，Ch 26–27 會讓 agent 在 Dafny、Verus 裡寫「型別」強到能表達完整規格的程式。

## 動手練習

1. 在 `lab/ch07/py/tabsplit/` 裡把 `fx.py` 的 `# type: ignore[return-value]` 改成 `# pyright: ignore[reportReturnType]`，重跑 `pyright -p pyright.strict-no-ignore.json`。錯誤數變成多少？再改成 `return cast(Money, m.minor)` 試一次。然後**真正修好它**（同幣別時應該回傳什麼？），確認每個設定檔都 0 錯、`pytest` 10 個測試仍然通過。
2. 在 `lab/ch07/py/silencers/pyright.strict.json` 加上 `"reportUnnecessaryTypeIgnoreComment": "error"`，把 `plain` 函式改成回傳正確的值，再在那一行行尾加 `# type: ignore`。pyright 會怎麼說？接著把 `type_ignore` 函式的註解留著、內容也不改，看它有沒有被報。用這兩個結果說明：這個設定能防止什麼、不能防止什麼。
3. 在 `lab/ch07/ts/branded.ts` 加一個 `function addCents(a: Cents, b: Cents): Cents`，先寫 `return a + b;` 看 tsc 怎麼罵，再用 `cents()` 修好。想一想：為什麼不該寫 `return (a + b) as Cents`？
4. 把 `lab/ch07/rs/transfer.rs` 的 `if let Some(amount) = ...` 改成 `let amount = NonZeroU64::new(amt).unwrap();`，用 B5 那組輸入執行。panic 在哪一行？這個 panic 和 Python 版產生 0 元轉帳，哪一個比較好？為什麼？

## 本章重點整理

- 型別檢查是最便宜的證明：秒級、確定、對所有執行成立，但只能證明型別說得出口的命題。Gao 等人的研究顯示 Flow / TypeScript 能抓到約 15% 的公開 JavaScript bug——不少，但大部分 bug 在型別之外。
- 漸進式型別刻意留了門：`Any`、`cast` / `as`、`# type: ignore`、`@ts-ignore`、檔案層級降級。實測 pyright 最嚴的設定只擋得住其中兩種（`# type: ignore` 和未註記），其餘都要交給 linter 與 diff 掃描。
- pyright strict **不會**擋 `# type: ignore`，要另設 `enableTypeIgnoreComments: false`；TS 6.0 預設 strict，但 `noUncheckedIndexedAccess` 要另外開，`JSON.parse` 的 `any` 要用 `unknown` + 解析函式收起來。
- newtype / branded type / NewType 把「分 vs 元」這類語意編進型別；Rust 的 `NonZeroU64` 與所有權讓「0 元轉帳」「同一張單執行兩次」無法表示。編譯器的 help 只求編得過，可能建議拆掉你的護欄。
- 在 `tabsplit` 上：B4（需 `enableTypeIgnoreComments: false`）與 B10（需手動開 `reportImportCycles`，且只因為剛好有循環）被抓到，其餘十個全漏。

## 自我檢核

- [ ] 不看本章，說出 pyright 的 `strict` 和 `enableTypeIgnoreComments: false` 各自擋的是什麼，以及為什麼 strict 單獨開著時 B4 不會現形
- [ ] 同事說「我們開了 strict，agent 沒辦法偷懶了」。舉出至少三種它仍然可以讓 pyright 變綠的寫法，並說出每一種該由哪一層擋
- [ ] 用自己的話解釋 `Any` 和 `Unknown` 的差別，以及為什麼「關掉 `reportMissingImports`」會讓已經抓到的 B4 消失
- [ ] 解釋為什麼 TypeScript 需要 brand 才能區分 `Cents` 和 `Dollars`，而 Rust 不需要；這和結構型別、名義型別的關係是什麼？
- [ ] 想一個你工作中的領域值（ID、金額、已驗證的 email…），說出你會怎麼用 smart constructor + branded type 讓「未驗證的值」無法傳進核心函式

## 延伸閱讀

- **[To Type or Not to Type: Quantifying Detectable Bugs in JavaScript](https://earlbarr.com/publications/typestudy.pdf)** — Zheng Gao、Christian Bird、Earl T. Barr，ICSE 2017
  - **讀哪裡**：摘要、Introduction 的方法說明、Problem Definition 一節（怎樣算「型別檢查器抓到」）。前提：知道 JavaScript 與 TypeScript 的關係
  - **學到什麼**：本章「便宜但窄」的量化依據——Flow 0.30 與 TypeScript 2.0 平均都抓到 15% 的公開 bug；注意型別是研究者人工加的，和 agent 自己加的型別品質不同
- **[Parse, don't validate](https://lexi-lambda.github.io/blog/2019/11/05/parse-don-t-validate/)** — Alexis King（2019）
  - **讀哪裡**：「The essence of type-driven design」與「Parsing, not validating, in practice」兩節。前提：懂 `Option` / `Maybe` 的概念；範例是 Haskell
  - **學到什麼**：解析函式把「較無結構的輸入」轉成「較有結構的輸出」，用 `NonEmpty` 把部分函式變成全函式；本章 `parseRequest` 與 `Weights` 的原理來源
- **[Effective ML Revisited](https://blog.janestreet.com/effective-ml-revisited/)** — Yaron Minsky（Jane Street Tech Blog，2011）
  - **讀哪裡**：「Make illegal states unrepresentable」一節，用連線狀態示範把一堆 optional 欄位改成每個狀態一個型別。前提：無，OCaml 看不懂可以只比較 before / after 的結構
  - **學到什麼**：本章 `NonZeroU64` 設計的原則出處，以及它在大型 OCaml 交易系統的實戰脈絡
- **[Pyright — Configuration](https://github.com/microsoft/pyright/blob/main/docs/configuration.md)** 與 **[Comments](https://github.com/microsoft/pyright/blob/main/docs/comments.md)**
  - **讀哪裡**：`enableTypeIgnoreComments`、`reportImportCycles`、`reportUnnecessaryTypeIgnoreComment` 三個條目，文末「Diagnostic Settings Defaults」表，comments.md 講 `# pyright: basic` 的段落。前提：跑過一次 pyright
  - **學到什麼**：每條規則在四個檔位的預設值；本章「strict 不擋 type: ignore」「檔案可以自己降級」都是先查這兩份文件、再實測確認的
- **[TSConfig：strict](https://www.typescriptlang.org/tsconfig/strict.html)**、**[noUncheckedIndexedAccess](https://www.typescriptlang.org/tsconfig/noUncheckedIndexedAccess.html)** 與 **[Announcing TypeScript 6.0](https://devblogs.microsoft.com/typescript/announcing-typescript-6-0/)**
  - **讀哪裡**：strict 頁列出的家族成員；6.0 公告裡「`strict` is now `true` by default」及其他預設值變更。前提：寫過 tsconfig
  - **學到什麼**：哪些旗標在 strict 裡、哪些要另外開；從 5.x 升級時 `module`、`target`、`types` 等預設值的變化
- **[The Rust Programming Language — Advanced Types](https://doc.rust-lang.org/book/ch20-03-advanced-types.html)** 與 **[`std::num::NonZero`](https://doc.rust-lang.org/std/num/struct.NonZero.html)**
  - **讀哪裡**：「Type Safety and Abstraction with the Newtype Pattern」一節；`NonZero` 頁的 `new` 與 Layout 段落。前提：Ch 0 的 Rust 語法速讀
  - **學到什麼**：newtype 的官方定位；為什麼 `Option<NonZero<u32>>` 和 `u32` 一樣大，用它表達「非零」不多花空間
- **[PEP 483 — The Theory of Type Hints](https://peps.python.org/pep-0483/)**
  - **讀哪裡**：「Summary of gradual typing」一節。前提：知道子型別（subtype）的意思
  - **學到什麼**：`Any` 為什麼和每個型別雙向相容——Python 型別系統「有門」的理論根源

型別擋住了 B4，但六扇門裡有四扇關不起來，而且它們全是程式碼裡看得見的文字。下一章把這些文字樣式寫成 linter 規則，看 ruff、eslint、clippy 能把門關到什麼程度。

→ [Ch 8 Linter 當 agent 的規則：ruff、eslint、clippy](./08-linters-as-agent-rules.md)

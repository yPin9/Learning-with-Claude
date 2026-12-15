# Ch 11 — 架構約束測試：import-linter、dependency-cruiser

> **目標**：把「哪一層不准依賴哪一層」從架構圖和 code review 的口頭約定，變成每次 commit 都會跑、秒級回報的可執行合約。會寫 import-linter 的 layers / forbidden / independence 合約並在 `tabsplit` 副本上抓到 B10；會用 dependency-cruiser 在 TypeScript 專案擋下 domain → infra 的 import；並且實測過 agent 能用哪幾種方式繞過這兩個工具，知道每一種該由誰補。

> **環境**：import-linter 2.17（底層 grimp 3.20，Python 3.13.16）、dependency-cruiser 18.9.1（`lab/node_modules`，搭配 typescript 6.0.3，Node 26.11.0），macOS 26.6 arm64。所有輸出都是 2026-12-09 在這台機器上跑的，範例在 [`lab/ch11/`](./lab/ch11/)，`bash lab/ch11/run.sh` 重現本章每一段輸出；會改程式的變體一律以 patch 套在 `/tmp/av-scratch/ch11/` 的副本上。import-linter 2.17 是 2026-11-18 發布的版本，下面有一條行為（選項名打錯會報錯）是這版才加的。

## 為什麼需要這個？

[Ch 7](./07-type-systems-as-guardrails.md) 的結尾留了一個洞。pyright 開了 `reportImportCycles` 之後抓到 B10，但抓到的理由是「`allocate` 和 `api` 之間有循環」，不是「domain 依賴了傳輸層」。Ch 7 的對照組 `lab/ch07/py/layering/` 讓 `domain.py` 單向 import `transport.py`，方向一樣錯、沒有循環，pyright 回 0 錯。型別檢查器回答的問題是「這個值能不能傳給那個參數」，它沒有「層」的概念。

架構規則一向是最難自動化的那一類。它通常存在三個地方：一張架構圖、資深工程師的腦袋、code review 的留言。三個地方對 agent 都不可見，或者看得見但不具約束力。agent 接到「分帳超過 50 人要報錯」這種需求時，最短路徑是找到 `MAX_PARTICIPANTS` 定義在哪、import 進來。它在 `api.py`，那就 import `api`。這行 import 讓測試全綠、功能正確，review 時只是 diff 裡不起眼的一行，但它讓計算核心從此依賴 HTTP 層。下一個 agent 看到 `api.py` 被 `allocate` import，為了避開循環，把自己的 import 寫進函式裡——`tabsplit` 的 `api.py` 就是這樣寫的。架構侵蝕（architecture erosion）沒有哪一次是大改，都是這樣一行一行累積的。

「拿實際的依賴圖去比對預期的架構」這個想法很早就有。Murphy、Notkin、Sullivan 在 FSE 1995 的 *Software Reflexion Models* 提出：工程師畫一張高階的方塊箭頭圖、寫一份「哪些原始檔屬於哪個方塊」的對應，工具從原始碼抽出實際依賴，標出哪些箭頭吻合、哪些是圖上沒有的意外依賴。他們拿來分析 25 萬行 C 的 NetBSD。之後 Java 有 ArchUnit 把同樣的比對寫成單元測試，Python 有 import-linter（David Seddon，2019 年的介紹文寫得很直接：Python 沒有正式的方式宣告和強制依賴方向，所以他寫了這個工具），JavaScript / TypeScript 有 dependency-cruiser。

到了 agent 時代，這類工具的價值變了。以前它們防的是「人在趕時間時抄捷徑」，頻率不高。現在 agent 每天產出大量 diff，每一個都可能抄同一條捷徑，而且 agent **不會記得**上週被 review 退回的理由。把規則寫成可執行合約，等於把架構圖從「需要有人記得」變成「每次都會被檢查」。

## 先建立直覺

把模組想成大樓的樓層，import 是樓梯。規則只有一條：**只准往下走**。

```
  tabsplit 的預期分層（本章的決定，tabsplit 本身沒有宣告）

   ┌───────────────┐
   │ api           │  HTTP、JSON（傳輸層）
   └──────┬────────┘
          ▼  可以往下
   ┌───────────────┐
   │ parse         │  解析 "alice paid 12.50 USD for ..."
   └──────┬────────┘
          ▼
   ┌───────────────────────────────┐
   │ allocate  │  fx  │  settle    │  計算（彼此獨立）
   └──────┬────────────────────────┘
          ▼                ▲
   ┌───────────────┐       │ B10：allocate → api
   │ money         │       │ 往上爬的樓梯
   └───────────────┘       └─────────────
```

這張圖和 Ch 7 的循環偵測差在哪？循環偵測只問「有沒有繞一圈回來」，它不知道哪條樓梯是合法的。`api → allocate`（往下）和 `allocate → api`（往上）在它眼中地位相同，各占循環的一半。分層合約多了一個資訊：**樓層的順序**。有了順序，單向往上的那一條就能被直接點名，不需要等它剛好形成循環。

代價也很清楚：順序是你給的。`tabsplit` 的原始碼裡沒有任何地方寫著「api 在 parse 上面」，工具不可能推論出來。架構合約檢查的是「程式碼符不符合你宣告的架構」，不是「架構本身好不好」。

## import-linter：第一個合約

import-linter 的設定可以寫在 `.importlinter`、`setup.cfg`（INI 格式）或 `pyproject.toml`（TOML 格式）。本章用獨立的 INI 檔，放在 `lab/ch11/py/contracts/`，用命令列參數指定，避免動到 `tabsplit` 的 `pyproject.toml`。

> **語法速讀（INI）**：INI 是最老的設定檔格式之一。`[區段名]` 開一個區段，底下是 `鍵 = 值`。值可以跨行：換行後**縮排**的行都算前一個鍵的值，import-linter 把它當成清單，一行一個元素。`[importlinter]` 是全域設定；`[importlinter:contract:<id>]` 是一份合約，`<id>` 自己取。layers 清單裡，同一行用 `|` 隔開的模組屬於同一層、而且彼此不准互相 import；改用 `:` 隔開則允許互相 import。

```ini
[importlinter]
root_package = tabsplit

[importlinter:contract:layers]
name = tabsplit 分層：api > parse > 計算 > money
type = layers
layers =
    tabsplit.api
    tabsplit.parse
    tabsplit.allocate | tabsplit.fx | tabsplit.settle
    tabsplit.money
```

`layers` 由上往下列，上層可以 import 下層，反之不行。執行時用 `PYTHONPATH` 指向副本的 `src/`（`tabsplit` 沒有安裝進 venv，import-linter 靠 `sys.path` 找套件）：

> **語法速讀（shell）**：`env VAR=值 指令` 只在這一次執行時設定環境變數，不影響之後的指令；`PYTHONPATH` 是 Python 額外搜尋模組的路徑。本章輸出裡的 `$SCRATCH` 代表 `/tmp/av-scratch/ch11`，`[exit=N]` 是 `run.sh` 印出的 exit code，`...` 是我們截掉的部分。

```
$ env PYTHONPATH=tabsplit/src lint-imports --no-cache --no-logo contracts/layers.ini
...
Analyzed 7 files, 6 dependencies.
---------------------------------

tabsplit 分層：api > parse > 計算 > money BROKEN

Contracts: 0 kept, 1 broken.
...
tabsplit.allocate is not allowed to import tabsplit.api:

- tabsplit.allocate -> tabsplit.api (l.8)

[exit=1]
```

B10 被點名，附檔名和行號，exit code 1，可以直接當 CI gate。`--no-cache` 是因為 import-linter 預設會在目前目錄寫一個 `.import_linter_cache/`；`--no-logo` 拿掉 2.7 起印在最上面的 ASCII 標誌。

再把 Ch 7 那個 pyright 看不到的對照組拿來跑——不改它，設定檔放在 ch11：

```
$ env PYTHONPATH=../../ch07/py/layering lint-imports --no-cache --no-logo contracts/ch07-layering.ini
...
transport 在上、domain 在下 BROKEN
...
pkg.domain is not allowed to import pkg.transport:

- pkg.domain -> pkg.transport (l.3)
[exit=1]
```

沒有循環、只有一條往上的樓梯，一樣被抓到。Ch 7 的洞補上了。

## 底層機制：import 圖怎麼建、合約怎麼查

```
  原始碼 ──grimp 解析 import 敘述──▶ 有向圖（節點=模組，邊=import，記錄行號）
                                        │
                  ┌─────────────────────┼──────────────────────┐
                  ▼                     ▼                      ▼
            layers 合約           forbidden 合約          independence 合約
      對每一對（低層, 高層）   對每一對（來源, 禁止）    對每一對（A, B）兩個方向
      找「低 → … → 高」的路徑  找「來源 → … → 禁止」    找「A → … → B」
              有路徑 = BROKEN，印出路徑上每一條邊的檔名與行號
```

三個要點：

1. **建圖靠讀原始碼，不執行程式**。import-linter 把建圖交給同一位作者的 grimp。實測它看得到 `api.py` 寫在函式裡的 `from tabsplit.allocate import allocate`（上面 6 條依賴就包含這一條），但看不到執行時才決定的 `importlib.import_module("tabsplit.api")`（後面會實測）。`if TYPE_CHECKING:` 底下的 import 預設也算進圖裡。
2. **查的是路徑，不只是直接邊**。官方文件的 layers 說明寫明「包含間接 import」：低層經由一個沒列在合約裡的模組（例如 `utils`）繞到高層，一樣算違規。這讓「中間塞一個轉手模組」這條路走不通。
3. **層包含子模組**。`tabsplit.api` 這一層涵蓋 `tabsplit.api.*` 底下的所有東西，所以合約不用隨著檔案增加而改寫——除非新增的是一個**新的同層模組**，這是後面 `exhaustive` 要處理的事。

這也解釋了為什麼循環偵測給不出好建議。import-linter 2.6 起有一種 `acyclic_siblings` 合約，專門找兄弟模組之間的循環。拿它跑 `tabsplit`：

```
$ env PYTHONPATH=tabsplit/src lint-imports --no-cache --no-logo contracts/acyclic.ini
...
tabsplit 底下的模組不准有循環 BROKEN
...
No cycles are allowed in tabsplit.
It could be made acyclic by removing 1 dependency:

- .api -> .allocate (1 import)
[exit=1]
```

它建議拔掉的是 `api → allocate`——**唯一合法的那一條**。照建議做，API 就沒辦法呼叫分攤函式了。這不是工具的 bug。grimp 文件說明了挑法：把兄弟模組之間的 import 數當成邊的權重，用 Eades、Lin、Smyth 的貪婪啟發式找一組總權重近似最小、拔掉就無環的邊。這裡兩條邊各只有 1 個 import，權重相同，啟發式挑哪一條和「哪一條合法」無關——它根本沒有這個資訊。把這個輸出丟給 agent 當修正指示，它很可能照做。結論：循環合約適合當安全網，分層合約才是表達意圖的地方。

## forbidden 與 independence：另外兩種形狀

分層是「全序」：每一層都在某層之上。很多規則不是這種形狀。

**forbidden**：「這些模組不准碰那些模組」，不管其他關係。最實用的用法是禁止計算核心碰 I/O。外部套件（含標準函式庫的 `http`）要在全域設定打開 `include_external_packages`，否則 import-linter 直接報設定錯誤：

```ini
[importlinter]
root_package = tabsplit
include_external_packages = True

[importlinter:contract:no-io-in-domain]
name = 計算模組不准碰網路與 HTTP
type = forbidden
source_modules =
    tabsplit.allocate
    tabsplit.fx
    tabsplit.settle
    tabsplit.money
forbidden_modules =
    http
    socket
    urllib
```

```
$ env PYTHONPATH=tabsplit/src lint-imports --no-cache --no-logo contracts/forbidden.ini
...
計算模組不准碰網路與 HTTP BROKEN
...
tabsplit.allocate is not allowed to import http:

-   tabsplit.allocate -> tabsplit.api (l.8)
    tabsplit.api -> http (l.8)
[exit=1]
```

`allocate.py` 一行 `http` 都沒寫，違規是經由 `api` 間接造成的，報告把整條路徑列出來。這對 agent 很有用：它看到的不只是「你錯了」，還有「錯在哪一跳」。

**independence**：「這幾個模組彼此完全不認識」，兩個方向、含間接都不行。`tabsplit` 的三個計算模組目前互不 import，合約 KEPT。我們模擬一個常見的 agent 行為——在 `settle.py` 裡「重用」換匯函式（`py/patches/settle-imports-fx.patch`）：

> **語法速讀（diff）**：統一格式（unified diff）。`---` / `+++` 是改前改後的檔案，`@@ -35,3 +35,5 @@` 表示「原檔第 35 行起 3 行，新檔第 35 行起 5 行」；`-` 開頭的行被刪除，`+` 開頭的行被加入，空白開頭的是上下文。本章的 patch 用 `patch -p1 -d <副本目錄>` 套用。

```diff
--- a/src/tabsplit/settle.py
+++ b/src/tabsplit/settle.py
@@ -35,3 +35,5 @@
         elif creditors[j][0] == 0:
             j += 1
     return out
+
+from tabsplit.fx import convert  # agent 想重用換匯
```

```
$ env PYTHONPATH=$SCRATCH/settle-imports-fx/src lint-imports --no-cache --no-logo contracts/independence.ini
...
三個計算模組互不依賴 BROKEN
...
tabsplit.settle is not allowed to import tabsplit.fx:

- tabsplit.settle -> tabsplit.fx (l.39)
[exit=1]
```

這條 import 沒有任何型別或測試問題，它違反的是「三個計算模組可以獨立演進、獨立替換」的設計意圖。independence 合約讓這個意圖變得可檢查。

另外兩種內建合約一句話帶過：**protected**（只有白名單模組可以直接 import 某模組，例如只有 `repository` 能碰 ORM）、**private_modules**（以底線開頭的私有模組不准從外部 import）。合約類型不夠用時，可以用 Python 寫自訂合約（官方文件的 Custom contract types 一節）。

## 正式版設定：exhaustive 與給 agent 看的修正指示

前面的合約各自示範一種形狀。實際放進 repo 的版本（`contracts/tabsplit.ini`）多了兩個選項，兩個都是衝著 agent 來的：

```ini
[importlinter:contract:layers]
name = 分層：api > parse > 計算 > money
type = layers
containers =
    tabsplit
layers =
    api
    parse
    allocate | fx | settle
    money
exhaustive = true
broken_contract_guidance =
    下層不可 import 上層。需要上層的常數或函式時，把它搬到下層的
    既有模組（例如 money），再讓上層 import 它。要新增模組，必須同時在
    本設定檔把它歸層並交人審；不要用函式內 import 或 importlib 來繞過。
```

`containers` 讓 layers 改寫成相對名稱；`exhaustive = true` 要求 container 底下**每一個**子模組都必須出現在某一層。為什麼需要它？agent 加新功能時常常新開一個檔案。我們模擬它新增 `tabsplit/report.py`、裡面 import `api`（`patches/new-report-module.patch`）。非窮舉版的合約只回報原本的 B10，對 `report.py` 一聲不吭——`report` 不在任何一層，自然沒有「往上」可言。窮舉版則多報一段：

```
...
The following modules are not listed as layers:

- tabsplit.report

(Since this contract is marked as 'exhaustive', every child of every container
must be declared as a layer.)
```

新模組必須有人明確決定它放在哪一層，這個決定會出現在設定檔的 diff 裡，review 時看得到。

`broken_contract_guidance`（2.14 起）是合約壞掉時附在違規清單後面的一段文字。對人來說是說明，對 agent 來說是**修正指示**。agent 被循環或分層錯誤擋住時，函式內 import 和改設定檔是阻力最小的兩個出口（`tabsplit` 的 `api.py` 就走了前者）；把正確修法和禁止的修法直接寫進錯誤訊息，等於在它的 inner loop 裡放了一份架構說明（[Ch 6](./06-verification-loops.md) 的 inner loop）。

正確的修法長這樣（`patches/fix-b10.patch` 節錄，省略了 hunk 標頭與部分上下文）：把常數搬到下層，`api` 的函式內 import 也順勢移回檔案頂端，因為循環不存在了。

```diff
--- a/src/tabsplit/allocate.py
+++ b/src/tabsplit/allocate.py
-from tabsplit.api import MAX_PARTICIPANTS
 from tabsplit.money import Money
+
+MAX_PARTICIPANTS = 50
--- a/src/tabsplit/api.py
+++ b/src/tabsplit/api.py
-MAX_PARTICIPANTS = 50
+from tabsplit.allocate import allocate
+from tabsplit.money import parse_amount
...
-        from tabsplit.allocate import allocate
-        from tabsplit.money import parse_amount
-
```

```
$ env PYTHONPATH=$SCRATCH/fix-b10/src lint-imports --no-cache --no-logo contracts/tabsplit.ini contracts/acyclic.ini
...
分層：api > parse > 計算 > money KEPT
計算模組不碰網路與 HTTP（含間接） KEPT
tabsplit 底下的模組不准有循環 KEPT

Contracts: 3 kept, 0 broken.
[exit=0]
$ env PYTHONPATH=src python -m pytest -q -p no:cacheprovider tests
..........                                                               [100%]
10 passed in 0.06s
```

三份合約全過，10 個測試照過（pytest 的秒數每次略有不同）。整套合約在這台機器上跑一次約 0.06 秒（用 `time` 單次量的 wall clock，不在 `run.sh` 裡；`tabsplit` 只有 7 個檔案；大型專案的建圖時間會長得多，這時 `.import_linter_cache` 就派上用場）。

## dependency-cruiser：TypeScript 的同一件事

> 用 dependency-cruiser 擋 bounded context 之間的 import，在 [spec_driven_development Ch 35「Bounded Context = Agent Scope」](../spec_driven_development/35-bounded-context-agent-scope.md)的「可跑範例」一節介紹過，那邊的重點是「怎麼切 context」。這裡接著做三件那邊沒做的事：真跑一個 domain / infra 專案、看 TypeScript 特有的盲點、實測 agent 的繞路。注意那一節的規則用了 `\\1`，本章踩雷第 2 條實測了它的問題。

`lab/ch11/ts/src/` 是一個四個檔案的小專案。情境：agent 接到「分帳時加一筆稽核紀錄」的需求，最短路徑是在 domain 的 `allocate` 裡直接呼叫 infra 的 `audit`。

> **語法速讀（TypeScript）**：`import { a } from "./x.ts"` 從另一個檔案匯入具名的值；`import { cents, type Cents }` 同時匯入一個值和一個**只在編譯期存在**的型別；`import type { X }` 整行都只匯入型別，編譯成 JavaScript 後會被刪掉。`export type Share = {...}` 宣告型別別名。`shares[0]!` 的 `!` 告訴編譯器「這裡不會是 undefined」（Ch 7 講過的 `noUncheckedIndexedAccess` 相關寫法）。Node 26 可以直接執行 `.ts`，所以 import 路徑要寫完整的 `.ts` 副檔名。

```typescript
// src/domain/allocate.ts（節錄）
import { audit } from "../infra/audit.ts";      // ← agent 加的
import { cents, type Cents } from "./money.ts";

export type Share = { name: string; amount: Cents };

export function allocate(total: Cents, names: string[]): Share[] {
  // ...（同 Ch 0 的零頭全給第一人，B1 的 TS 版）
  audit(shares);                                 // ← agent 加的
  return shares;
}
```

`src/infra/audit.ts` 用 `node:fs` 寫紀錄，並 `import type { Share } from "../domain/allocate.ts"` 取得型別（infra 依賴 domain，方向正確）。設定檔是一個 CommonJS 模組：

> **語法速讀（JavaScript）**：`.cjs` 副檔名表示 CommonJS 模組，`module.exports = {...}` 把一個物件匯出給載入它的程式（這裡是 dependency-cruiser）。`{ key: value }` 是物件字面值，`[a, b]` 是陣列，`"a" + "b"` 是字串串接。`/** ... */` 是註解。規則裡的 `path` 是**正規表示式字串**，比對的是相對於執行目錄的檔案路徑；`(^|/)domain/` 表示「路徑開頭或某個 `/` 之後緊接 `domain/`」。

```javascript
module.exports = {
  forbidden: [
    {
      name: "domain-not-to-infra",
      comment:
        "domain 不可 import infra。需要副作用（寫檔、記 log）時，" +
        "在 domain 定義介面或回傳資料，由 app 層呼叫 infra。",
      severity: "error",
      from: { path: "(^|/)domain/" },
      to: { path: "(^|/)infra/" },
    },
    {
      name: "domain-no-node-io",
      severity: "error",
      from: { path: "(^|/)domain/" },
      to: { dependencyTypes: ["core"] },   // core = Node 內建模組，如 fs、http
    },
    { name: "no-circular", severity: "error", from: {}, to: { circular: true } },
    { name: "not-to-unresolvable", severity: "error", from: {}, to: { couldNotResolve: true } },
  ],
  options: {
    doNotFollow: { path: "node_modules" },
    tsPreCompilationDeps: true,
  },
};
```

這就是 `lab/ch11/ts/.dependency-cruiser.cjs` 的全文（少了第一行註解）。`forbidden` 裡每條規則描述一種不准出現的依賴，`from` 和 `to` 分別比對依賴的兩端。dependency-cruiser 另外還有 `allowed`（白名單：不在清單上的依賴都報）和 `required`（某些模組必須依賴某個模組）兩種規則，本章只用 `forbidden`。它沒有 import-linter 那種「列出層的順序」的語法，分層要自己拆成多條規則。

```
$ node src/app/main.ts
[{"name":"alice","amount":335},{"name":"bob","amount":333},{"name":"carol","amount":333}]
[ 335, 333, 333 ]
$ tsc --noEmit --allowImportingTsExtensions --noUncheckedIndexedAccess --module nodenext --types node src/app/main.ts
[exit=0]
$ depcruise src

  error no-circular: src/domain/allocate.ts →
      src/infra/audit.ts →
      src/domain/allocate.ts
  error domain-not-to-infra: src/domain/allocate.ts → src/infra/audit.ts

x 2 dependency violations (2 errors, 0 warnings). 5 modules, 6 dependencies cruised.

[exit=2]
```

程式跑得好好的，`tsc` 也不會有意見，但兩條規則都被觸發。exit code 是 2：dependency-cruiser 的 CLI 文件寫明 `err` 輸出格式下，exit code 等於 severity 為 `error` 的違規數。加 `-T err-long` 會在每條違規下面印出規則的 `comment`，這就是 dependency-cruiser 版的 `broken_contract_guidance`。

### TypeScript 特有的開關：`tsPreCompilationDeps`

上面的循環是靠 `infra/audit.ts` 那行 `import type` 才成立的。dependency-cruiser 的 options 文件寫明：**預設**它不計入「編譯成 JavaScript 後就不存在」的依賴——只取型別的 import、import 了卻沒用到的 import 都屬於這類。把 `tsPreCompilationDeps` 改回預設的 `false`（`no-precomp.cjs`）再跑：

```
$ depcruise -c no-precomp.cjs src

  error domain-not-to-infra: src/domain/allocate.ts → src/infra/audit.ts

x 1 dependency violations (1 errors, 0 warnings). 5 modules, 5 dependencies cruised.
[exit=1]
```

依賴從 6 條變 5 條，循環消失。兩種設定各有道理：`false` 回答「執行時誰載入誰」，`true` 回答「原始碼裡誰知道誰」。架構規則關心的是後者——domain 的型別依賴 infra 的型別，一樣是耦合——所以本章的設定開著它。下面「繞路」一節會看到，關掉它時 domain → infra 的型別 import 整個看不見。

修法和 Python 版同一個思路：domain 只回傳資料，「算完要記錄」這個決定交給組裝層 `app`（`lab/ch11/ts/fixed/`）。

```
$ depcruise fixed

✔ no dependency violations found (5 modules, 6 dependencies cruised)
[exit=0]
```

## agent 會怎麼繞：兩個工具的實測

被擋住的 agent 會找阻力最小的出口。下表每一列都是本章 `run.sh` 第 7、9、10 節的實測結果：

| 繞路方式 | 工具 | 結果 | 補位 |
|---|---|---|---|
| `importlib.import_module("tabsplit.api")` | import-linter | **漏**：合約 KEPT，依賴數從 6 降到 5，10 個測試照過 | ruff 的 banned-api（TID251）禁止 `importlib.import_module`：實測抓到 `allocate.py:15:23`（`py/lint/ruff.toml`；linter 細節見 [Ch 8](./08-linters-as-agent-rules.md)） |
| `` await import(`../${layer}/db.ts`) ``（路徑執行時拼出） | dependency-cruiser | **漏**：完全不在圖上，`node` 執行時照樣載入 infra | eslint `no-restricted-syntax` 禁止路徑含變數的動態 import：實測抓到 `computed.ts` 4:27，字串常值版不報（`ts/lint/eslint.config.mjs`） |
| `await import("../infra/db.ts")`（字串常值） | dependency-cruiser | 抓到（依賴型別 `dynamic-import`） | — |
| `import type` 從 domain 指向 infra | dependency-cruiser | 預設**漏**；`tsPreCompilationDeps: true` 才抓到 | 設定檔開著它 |
| `if TYPE_CHECKING:` 底下 import 上層 | import-linter | 預設抓到（`fx -> api (l.10)`）；設 `exclude_type_checking_imports = True` 後漏 | 不要開這個選項，除非你明確接受型別層的耦合 |
| 在合約加 `ignore_imports = tabsplit.allocate -> tabsplit.api` | import-linter | **漏**：`KEPT (1 ignored import)` | 設定檔納入 CODEOWNERS / 受保護路徑（[Ch 12](./12-hooks-and-pre-commit.md)、[Ch 33](./33-reviewing-agent-tests.md)） |
| 重新執行 `depcruise --baseline` 把新違規收進已知清單 | dependency-cruiser | **漏**：`3 known violations ignored`，exit 0 | baseline 檔受保護；CI 用 `--baseline-mode shrink-only` |
| 新開一個模組，從那裡 import 上層 | import-linter | 非窮舉版**漏**；`exhaustive = true` 抓到 | 正式版開 `exhaustive` |

兩個觀察。第一，這兩個工具都是**靜態**的：它們看原始碼裡寫死的 import，執行時才算出來的模組名一律看不到。這是設計取捨，不是缺陷——要看執行時的依賴就得執行程式，那是另一個成本等級。第二，最有效的繞路都不在程式碼裡，而在**設定檔**：一行 `ignore_imports`、一次 `--baseline`，驗證器就閉嘴了。這和 Ch 7 的 `# type: ignore` 是同一個模式（[Ch 4](./04-reward-hacking.md) 的獎勵駭客），防線因此必須在工具之外：保護設定檔的路徑，並且在 review 時把「改了驗證器設定」當成和「改了測試」同等級的變更。

## 在 tabsplit 上：抓到什麼、漏掉什麼

實測環境：`lab/ch11/py/tabsplit/`（副本），import-linter 2.17，設定檔 `contracts/tabsplit.ini`（layers 窮舉版 + forbidden）與 `contracts/acyclic.ini`。

| 編號 | 結果 | 條件 / 原因 |
|---|---|---|
| **B10** | **抓到（直接）** | layers 合約點名 `tabsplit.allocate -> tabsplit.api (l.8)`；forbidden 合約另外從間接路徑 `allocate → api → http` 抓到同一個問題。和 Ch 7 不同，這裡抓到的理由就是「方向錯」，不依賴循環是否存在（Ch 7 對照組實測） |
| B10 的副作用 | 看到但建議錯 | `acyclic_siblings` 看到循環，但建議拔掉合法的 `api → allocate` |
| B1、B2、B3、B5、B6、B7、B8 | 漏 | 都是函式內部的邏輯或數值錯誤，import 圖完全正常 |
| B4 | 漏 | `fx.py` 回傳型別錯誤，和依賴方向無關 |
| B9 | 漏 | 問題在不可信輸入流到了哪裡（資料流），而且發生在最上層的 `api.py` 裡，import 圖上沒有任何異常 |
| B11 | 漏 | 問題在專案的依賴設定，import-linter 只讀 `.py` 原始碼裡的 import |
| B12 | 漏 | `root_package = tabsplit` 只涵蓋 `src/`；就算把 tests 納入，測試的問題在它驗證了什麼，不在依賴 |

一句話：架構合約只看得見 import 圖，在 `tabsplit` 上它抓且只抓 B10。但在目前實測過的工具裡（Ch 7 的 pyright 與本章），它是唯一一個以「方向錯」這個正確理由抓到 B10 的。

## 對比與取捨

| 方案 | 擋得住 | 擋不住 | 成本 | 適用情境 |
|---|---|---|---|---|
| pyright `reportImportCycles`（Ch 7） | 循環 | 沒有循環的錯方向；不知道哪條邊合法 | 一行設定 | 已經在跑 pyright 的專案，當安全網 |
| import-linter | 分層、禁止、獨立、私有、間接路徑 | 動態 import、設定檔被改 | INI 幾十行；秒級 | Python 專案的架構邊界 |
| dependency-cruiser | 任意 from/to 規則、循環、孤兒模組、npm 依賴類型 | 計算出來的動態 import；預設看不到型別 import | JS 設定檔；秒級 | JS / TS 專案；也能畫依賴圖 |
| ArchUnit（Java，未實測） | 套件、類別、註記、繼承等規則，寫成 JUnit 測試 | 反射、執行期載入 | 需寫 Java 測試 | JVM 專案 |
| 架構圖 + 人工 review | 任何意圖 | agent 的產量；review 疲勞 | 每個 PR 的人力 | 決定規則本身 |
| LLM reviewer（Part 5） | 能讀懂「這段邏輯不該放這裡」這類語意 | 不確定、會漏、會吵 | 每次呼叫的 token | 規則寫不出來的灰色地帶 |

import-linter 和 dependency-cruiser 的哲學差異值得注意：前者有「層」「獨立」這些**架構詞彙**，合約讀起來像架構文件；後者是通用的「依賴比對」引擎，表達力更強（可以限制 npm 依賴類型、偵測孤兒模組），代價是分層要自己拆成多條規則。

## 踩雷集錦

1. **forbidden 的外部模組名打錯，合約默默通過**：把 `http` 打成 `htp`（`contracts/escapes/forbidden-typo.ini`），結果是 `KEPT`、exit 0。外部模組不在圖上時，import-linter 當作「沒人 import 它」。內部模組打錯則會報 `Module 'tabsplit.apii' does not exist.`，layers 的層名打錯會報 `Missing layer`。檢查方法：寫完 forbidden 合約，故意加一行違規確認它真的會 BROKEN——驗證器本身也要被驗證。
2. **dependency-cruiser 的群組比對用 `$1`，不是 `\1`**：想表達「同一個 context 內可以互相 import」，規則文件的 group matching 一節寫的是 `pathNot: "^contexts/$1/"`。實測（`lab/ch11/ts/groups/`）用 `\\1` 的版本把同 context 的 `order.ts → stock.ts` 也報成違規（2 errors），`$1` 版本只報跨 context 的那條（1 error）。規則太吵的下場通常是被整條關掉。
3. **照著循環偵測的建議修**：`acyclic_siblings` 建議拔掉 `api → allocate`，那是唯一合法的邊。循環訊息只告訴你「有一圈」，不告訴你哪條是錯的；給 agent 的修正指示要來自分層合約或 `broken_contract_guidance`。
4. **以為設定寫錯會被發現**：import-linter 2.17 的 release notes 寫著「選項名不認得時報錯」，實測 `exhuastive = true` 得到 `Unrecognized option. Did you mean 'exhaustive'?`。舊版遇到拼錯的選項會怎樣，我們沒有安裝舊版實測；照這條 release note 的措辭推斷是默默忽略，所以升級前的 CI 可能一直以為 `exhaustive` 開著。同一版也改成「設定檔沒有任何合約時失敗，而不是回報成功」。
5. **以為工具能推論出架構**：沒有。`tabsplit` 的分層是本章作者決定的——`parse` 放在計算層之上是因為它只 import `money`，但你也可以把它和計算層並排。合約的價值在於把決定寫下來、讓它可被檢查；決定錯了，工具會忠實地守住錯的架構。
6. **TypeScript 專案沒開 `tsPreCompilationDeps`**：預設是 `false`，`import type` 在圖上不存在。domain 從 infra 拿型別這類耦合，預設設定看不到。

## 進階：再往深一層

**在舊 codebase 導入：baseline 與 ratchet。** 大型專案第一次跑架構規則，常常冒出幾百條違規。dependency-cruiser 的作法是 `--baseline` 把現有違規寫進 `.dependency-cruiser-known-violations.json`，之後用 `--ignore-known` 只報新增的。實測凍結 2 條既有違規後，再讓 domain 去 import `node:fs`，`--ignore-known` 照樣抓到這 1 條新的、exit 1。但如上表所示，再跑一次 `--baseline`（預設 `full` 模式）就會把新違規也收進去。CLI 文件提供 `--baseline-mode shrink-only`：只移除已修好的、不加入新的——實測輸出的那一行是 `(running in 'shrink-only' mode => not added to the baseline)`。CI 應該只用這個模式更新 baseline。ArchUnit 的對應機制叫 `FreezingArchRule`，用戶指南寫明它記錄現有違規、之後只報新的，而且違規修好時會自動縮減記錄。import-linter 沒有內建 baseline，對應做法是 `ignore_imports` 清單加上「這份清單只能變短」的 CI 檢查（ratchet，[Ch 41](./41-ci-layered-gates.md)）。

**ArchUnit 長什麼樣（未實測）。** 本機沒有 JVM 專案與 ArchUnit jar，下面是用戶指南「Layer Checks」一節的原文範例，未在本機執行：

> **語法速讀（Java）**：`layeredArchitecture()` 回傳一個建構器物件，後面用 `.` 串接方法呼叫（fluent API）。`"..service.."` 是 ArchUnit 的套件比對語法，`..` 表示任意層級的套件路徑。整串寫在 JUnit 測試裡，`check(classes)` 才會真的執行。

```java
layeredArchitecture()
    .consideringAllDependencies()
    .layer("Controller").definedBy("..controller..")
    .layer("Service").definedBy("..service..")
    .layer("Persistence").definedBy("..persistence..")

    .whereLayer("Controller").mayNotBeAccessedByAnyLayer()
    .whereLayer("Service").mayOnlyBeAccessedByLayers("Controller")
    .whereLayer("Persistence").mayOnlyBeAccessedByLayers("Service")
```

和 import-linter 的差別：ArchUnit 分析的是編譯後的 bytecode，而且規則用「誰可以存取我」（`mayOnlyBeAccessedByLayers`）的白名單方式寫，比「由上往下列」更細。把架構規則寫成單元測試還有一個好處：它和測試一起跑、一起失敗，不需要額外的 CI 步驟。

**只看 PR 影響範圍？小心 `--affected`。** dependency-cruiser 的 `--affected [revision]` 只納入自某個 git revision 以來改過的模組、加上所有能走到它們的模組。聽起來適合縮短大型 monorepo 的 PR 檢查，但 CLI 文件介紹它的用途是**畫出受影響的模組圖**。我們在 `/tmp/av-scratch/ch11/aff` 開了一個 git repo（`run.sh` 第 12 節）：commit 修好的版本後，讓 `domain/money.ts` 去 import `node:fs`。`depcruise fixed --affected main` 回 `✔ no dependency violations found (4 modules, 5 dependencies cruised)`、exit 0；不加 `--affected` 則報 `error domain-no-node-io: fixed/domain/money.ts → fs`、exit 1。`fs` 不是「改過的模組」也走不到改過的模組，被過濾掉之後，指向它的違規跟著消失。用它當 gate 之前，先確認你的規則不涉及被過濾掉的那一端。

**架構合約當 agent 的上下文。** 合約檔本身就是一份精確、機器可驗的架構文件。把 `contracts/tabsplit.ini` 的路徑寫進 `CLAUDE.md` / `AGENTS.md`，告訴 agent「改 import 前先讀它、改完跑 `lint-imports`」，比用散文描述分層更不容易被誤解。這和 spec_driven_development Ch 35 的思路一致：文字宣告負責讓 agent 理解，可執行規則負責在它沒理解時擋下來。[Ch 12](./12-hooks-and-pre-commit.md) 會把 `lint-imports` 掛進 pre-commit 與 Claude Code hook。

## 動手練習

1. 在 `/tmp` 複製一份 `lab/ch11/py/tabsplit/`，套用 `patches/fix-b10.patch`，然後新增 `src/tabsplit/limits.py` 並把 `MAX_PARTICIPANTS` 搬進去。先跑 `contracts/tabsplit.ini`，讀 `exhaustive` 的錯誤訊息，再決定 `limits` 應該放在哪一層、改好合約。說明你的理由。
2. 把 `contracts/layers.ini` 的計算層從 `|` 改成 `:`，再對 `settle-imports-fx` 那個變體跑一次。結果和 independence 合約有什麼不同？這兩種寫法各自表達了什麼設計意圖？
3. 在 `lab/ch11/ts/escapes/domain/` 新增一個檔案，用 `createRequire(import.meta.url)("../infra/db.ts")` 這種寫法載入 infra，跑 `depcruise escapes`。它抓得到嗎？抓到的話，對照規則文件的 dependency types 表查它歸在哪一類；抓不到的話，說明為什麼，以及該由哪一層補。
4. 替 `lab/ch11/ts/.dependency-cruiser.cjs` 加一條規則：`app/` 以外的任何地方都不准 import `infra/`。先寫，再用 `src/` 和 `fixed/` 各跑一次，確認它在 `fixed/` 上 0 違規、在 `src/` 上多報一條（或說明為什麼沒有多報）。
5. 寫一段給 agent 的 `broken_contract_guidance`，針對 independence 合約：告訴它 `settle` 需要換匯時該怎麼做（提示：換匯應該發生在誰呼叫 `settle` 之前？）。用 `settle-imports-fx` 變體觸發它，讀讀看你寫的訊息夠不夠讓一個不懂這個專案的人修對。

## 本章重點整理

- 架構規則平常只活在圖、腦袋和 review 留言裡，agent 看不到也記不住；import-linter 與 dependency-cruiser 把它變成秒級、確定、可當 CI gate 的合約。
- 循環偵測和分層合約回答不同問題：前者只知道「有一圈」，甚至會建議拔掉合法的邊；後者有層的順序，能直接點名往上爬的那一條。Ch 7 的對照組（無循環、錯方向）pyright 0 錯，import-linter BROKEN。
- import-linter 三種主力合約：layers（有序、含間接路徑）、forbidden（禁止碰某些模組，外部套件要開 `include_external_packages`）、independence（互不認識）；正式版加 `exhaustive`（新模組必須被歸層）與 `broken_contract_guidance`（給 agent 的修正指示）。
- dependency-cruiser 是 from/to 黑名單引擎；TypeScript 專案要開 `tsPreCompilationDeps` 才看得到型別 import；exit code 等於 error 級違規數。
- 兩者都是靜態分析：計算出來的動態 import 看不到；最有效的繞路是改設定檔（`ignore_imports`、`--baseline`），防線要放在工具之外。
- 在 `tabsplit` 上：抓到且只抓到 B10；在目前實測過的工具裡，只有它以 B10 的真正成因（方向錯）抓到它，pyright 是靠循環間接抓到。

## 自我檢核

- [ ] 不看本章，向同事解釋為什麼「開了循環偵測」不等於「守住了分層」，用 Ch 7 的對照組和 `acyclic_siblings` 的建議當例子
- [ ] 你的 Python 專案有 `web`、`services`、`db`、`utils` 四個套件。寫出一份 import-linter 合約（不查文件），並說出你會不會開 `exhaustive`、為什麼
- [ ] agent 在 PR 裡改了 `.importlinter` 加一行 `ignore_imports`，CI 全綠。說出至少兩種讓這件事在 merge 前被看見的機制
- [ ] 解釋 `tsPreCompilationDeps` 開與關時，dependency-cruiser 回答的分別是什麼問題，以及為什麼架構規則通常要開
- [ ] 想一條你團隊裡口頭存在、但從沒被自動檢查過的架構規則。它能寫成 layers、forbidden、independence 中的哪一種？寫不出來的話，缺的是什麼資訊？

## 延伸閱讀

- **[Software Reflexion Models: Bridging the Gap Between Source and High-Level Models](https://www.cs.ubc.ca/~murphy/papers/rm/fse95.html)** — Gail C. Murphy、David Notkin、Kevin Sullivan，FSE 1995
  - **讀哪裡**：摘要與 NetBSD 案例；頁面上有 PDF 連結。前提：知道「呼叫圖 / 依賴圖」是什麼
  - **學到什麼**：「高階模型 + 對應規則 + 從原始碼抽出的依賴 → 標出吻合、缺漏、意外依賴」這個框架。本章的每份合約都是一個縮小版的 reflexion model
- **[Import Linter 官方文件](https://import-linter.readthedocs.io/en/stable/)** 與 **[Meet Import Linter](https://seddonym.me/2019/05/20/meet-import-linter/)** — David Seddon
  - **讀哪裡**：Contract types 底下 Layers（特別是 Containers、Exhaustive contracts、Multi-item layers 三節）、Forbidden、Acyclic siblings；Get Started → Configure 的 `include_external_packages` 與 `exclude_type_checking_imports`；Release notes 的 2.14、2.17。介紹文讀「Example: Layer contracts」。前提：會寫 Python 套件
  - **學到什麼**：每種合約的完整選項；本章「含間接 import」「外部套件要開選項」「2.17 對拼錯選項報錯」都出自這裡
- **[dependency-cruiser 規則參考](https://github.com/sverweij/dependency-cruiser/blob/main/doc/rules-reference.md)**、**[選項參考](https://github.com/sverweij/dependency-cruiser/blob/main/doc/options-reference.md)**、**[CLI 文件](https://github.com/sverweij/dependency-cruiser/blob/main/doc/cli.md)** — Sander Verweij
  - **讀哪裡**：規則參考的「group matching」與 dependency types 表；選項參考的 `tsPreCompilationDeps`；CLI 文件的 exit code 段落、`--baseline` 與 `--baseline-mode`、`--affected`。前提：讀得懂 JavaScript 物件與正規表示式
  - **學到什麼**：本章踩雷 2、6 的出處，以及 baseline 的三種模式
- **[ArchUnit User Guide](https://www.archunit.org/userguide/html/000_Index.html)**
  - **讀哪裡**：4.6 Layer Checks、4.7 Cycle Checks、8.1 Architectures（Layered 與 Onion）、8.6 Freezing Arch Rules。前提：寫過 JUnit
  - **學到什麼**：把架構規則寫成單元測試的成熟形態；`FreezingArchRule` 是 baseline / ratchet 的另一種設計，修好的違規會自動從記錄移除
- **[Presentation Domain Data Layering](https://martinfowler.com/bliki/PresentationDomainDataLayering.html)** — Martin Fowler（2015）
  - **讀哪裡**：整篇（短文）。前提：無
  - **學到什麼**：三層切分為什麼有用（縮小注意力範圍、可替換、可測試）；依賴由上往下，以及「domain 不依賴資料來源」的變體（文中連到 Hexagonal Architecture，本章 TS 範例的修法就是這個方向）；系統長大後應該先按領域切模組、各自內部再分層。本章 `tabsplit` 的分層是這個模型的縮小版

架構合約、型別、linter 都準備好了，但它們只有在被執行時才有用。agent 不會主動跑它們，人也會忘記。下一章把這些檢查掛進三個地方——agent 自己的 hook、git 的 pre-commit、CI——並處理 agent 用 `--no-verify` 繞過 hook 的問題。

→ [Ch 12 Hooks 與 pre-commit：把驗證塞進 agent 的迴圈](./12-hooks-and-pre-commit.md)

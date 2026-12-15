# Ch 0 — 環境搭建：多語言工具鏈、受測 agent 與 lab

> **目標**：在一個不污染系統的資料夾裡裝好整門課要用的驗證工具鏈（Python、TypeScript、Go、Rust、Dafny、Kani/CBMC、Semgrep、Z3），能讀懂四種主要語言的基本語法，並認識貫穿全課的受測對象：一個測試全綠、但埋了 12 個 bug 的分帳服務 `tabsplit`，以及當作「被驗證者」的 Claude Code。

> **環境**：macOS 26.6（Darwin 25.6）、Apple Silicon（arm64）。本章所有版本號與輸出都是 2026-12-09 在這台機器上實際跑出來的。Linux 讀者的差異會在各節標出；Windows 不在本課範圍內，建議用 WSL2 走 Linux 路線。

## 為什麼需要這個？

一般的課，環境搭建是「裝好就好」的雜事。這門課不一樣：**驗證工具本身的版本，就是驗證結果的一部分。**

同一份程式，pyright 1.1.300 和 1.1.414 回報的錯誤可能不一樣；Hypothesis 換版本，隨機產生的反例可能不一樣；Kani 換版本，背後的 CBMC 和 SAT solver 換了，驗證時間可能差一個數量級。當你在 Ch 34 比較兩個 AI reviewer、在 Ch 40 統計 agent 的成功率時，如果工具版本在中途漂移，你根本分不出差異是來自受測對象還是來自量尺。

所以本章做三件事：

1. **把工具鏈裝進課程資料夾**，用一支 `lab/env.sh` 切換，版本全部釘死、可以整包刪掉重來。
2. **建立跨語言的最低閱讀能力**：本課每個工具用它最典型的語言示範，你不需要四種語言都會寫，但要能讀。
3. **認識受測對象**：`tabsplit` 和 Claude Code。之後每一章都會問同一個問題——這層驗證抓到 `tabsplit` 的哪幾號 bug、漏掉哪幾號？

## 先建立直覺

把整門課想成一條產線的品管站。agent 是一台產能很高、但偶爾會偷工減料的機器；每一章介紹一個品管站，每個站只看得到某些種類的瑕疵：

```
 agent 產出的 PR
      │
      ▼
 ┌─────────────┐  Part 2：型別、linter、SAST、架構規則   ← 便宜、確定、秒級
 │ 確定性護欄  │
 └─────┬───────┘
       ▼
 ┌─────────────┐  Part 3：PBT、mutation、fuzz、differential ← 抓「看起來對」的錯
 │ 更強的預言  │
 └─────┬───────┘
       ▼
 ┌─────────────┐  Part 4：SMT、Kani、Dafny、TLA+           ← 貴，但能給「全部輸入」的保證
 │ 形式化驗證  │
 └─────┬───────┘
       ▼
 ┌─────────────┐  Part 5：AI reviewer、LLM judge            ← 看得懂意圖，但會漏、會吵
 │  AI 審 AI   │
 └─────┬───────┘
       ▼
 ┌─────────────┐  Part 7：CI gate、canary、observability   ← 最後一道：真實流量
 │  上線驗證   │
 └─────────────┘
 （Part 6 不在產線上：它驗證的是那台「機器」本身）
```

每一站需要的工具不同，用的語言也不同：本課的 PBT 主力選 Python 的 Hypothesis，mutation testing 會對照 Python 的 mutmut 和 TypeScript 的 Stryker，bounded model checking 用 Rust 的 Kani，fuzzing 用 Go 內建的 `go test -fuzz`（從 Go 1.18 起內建在工具鏈裡，不用另裝套件）。這就是本課要多語言的原因——**我們跟著工具走，不是跟著語言走**。

## 全部裝在課程資料夾裡

所有東西都放在 `ai/agentic_verification/.toolchain/`（已加進 `.gitignore`），由 `lab/env.sh` 統一指過去。這樣做的理由：

- **不污染系統**：你的 `~/.cargo`、`~/go`、系統 Python 都不會被動到。課上完，`rm -rf .toolchain` 就乾淨了。
- **版本可重現**：每個工具的版本記錄在本章和 `lab/uv.lock`，讀者照著裝會得到一樣的結果。
- **和 CI 的思路一致**：Ch 41 會把同樣的「工具版本釘死」原則搬到 CI 上。

先看 `env.sh` 的核心。它是一堆環境變數，每個都在告訴某個工具「你的家在這裡，不在 `~`」：

> **語法速讀（shell）**：`export X=...` 設定環境變數並讓之後啟動的程式看得到；`"$X"` 讀取變數，加雙引號避免路徑有空白時被拆開；`$(...)` 執行括號裡的指令並把輸出代入；`${A:-B}` 表示「A 沒設定就用 B」。`${BASH_SOURCE[0]}` 是 bash 取得「目前被 source 的檔案路徑」的寫法，`${(%):-%x}` 是 zsh 的同義寫法，兩個用 `:-` 串起來，讓這支檔案在兩種 shell 都能用。

```bash
AV_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]:-${(%):-%x}}")/.." && pwd)"
export AV_TC="$AV_ROOT/.toolchain"

export UV_PYTHON_INSTALL_DIR="$AV_TC/uv-python"   # uv 下載的 Python 直譯器
export UV_PROJECT_ENVIRONMENT="$AV_TC/venv"       # 課程共用的 venv
export RUSTUP_HOME="$AV_TC/rustup"                # Rust 工具鏈
export CARGO_HOME="$AV_TC/cargo"                  # cargo 安裝的執行檔
export KANI_HOME="$AV_TC/kani"                    # Kani 的工具包（內含 CBMC）
export GOROOT="$AV_TC/go"
export GOTOOLCHAIN=local                          # 禁止 go 自動下載其他版本
export SEMGREP_SETTINGS_FILE="$AV_TC/semgrep/settings.yml"
export SEMGREP_SEND_METRICS=off
```

完整版在 [`lab/env.sh`](./lab/env.sh)，每個區塊都有註解。之後本課所有指令都假設你已經執行過：

```bash
source ai/agentic_verification/lab/env.sh
```

### 逐項安裝

下面是實際執行過的安裝步驟與輸出。順序有意義：先 Python（最多章節用到），再 Rust（Kani 依賴它），最後是獨立的 Go 與 Dafny。

**Python 3.13**——系統內建的是 3.9.6，太舊：照各套件 metadata 的 `Requires-Python`，Hypothesis 和 import-linter 要 3.11 以上，pytest 和 mutmut 要 3.10 以上。用 uv 裝一個釘死版本的進課程資料夾（`UV_PYTHON_BIN_DIR` 已指進 `.toolchain/bin`，否則 uv 會在 `~/.local/bin` 放一個 `python3.13` 捷徑）：

```
$ uv python install 3.13.16
Installed Python 3.13.16 in 4.44s
 + cpython-3.13.16-macos-aarch64-none (python3.13)
```

接著用 `lab/pyproject.toml` 一次裝好 Python 這邊的驗證工具：

> **語法速讀（TOML）**：TOML 是設定檔格式。`[project]` 是一個區段（table），底下是 `鍵 = 值`；`[...]` 方括號包住的值是陣列；`[tool.uv]` 表示巢狀區段 `tool` 底下的 `uv`。Python 生態用 `pyproject.toml` 描述專案與它的依賴。

```toml
[project]
name = "agentic-verification-lab"
requires-python = ">=3.13,<3.14"
dependencies = [
  "pytest", "hypothesis", "mutmut", "crosshair-tool", "z3-solver",
  "icontract", "ruff", "pyright", "import-linter", "syrupy",
]

[tool.uv]
package = false   # 這不是要發佈的套件，只是一組工具
```

```
$ cd ai/agentic_verification/lab && uv sync --python 3.13
...
 + z3-solver==5.5.0.0
$ uv tool install semgrep==1.188.0
Installed 2 executables: pysemgrep, semgrep
```

Semgrep 用 `uv tool install` 裝在獨立環境，因為它的依賴很多，和其他工具放同一個 venv 容易版本衝突。

**Rust**——用官方的 rustup 安裝腳本，加 `--no-modify-path` 阻止它改你的 shell 設定檔，`--default-toolchain` 釘死版本：

```
$ curl -sSf https://sh.rustup.rs -o /tmp/rustup-init.sh
$ sh /tmp/rustup-init.sh -y --no-modify-path --profile minimal \
    --default-toolchain 1.100.1 -c clippy,rustfmt
$ rustc --version
rustc 1.100.1 (20ddd0171 2026-11-25)
```

**Kani**（Rust 的 bounded model checker，Ch 25 主角）——它的 setup 會另外下載一個 nightly Rust 和 CBMC。因為 `KANI_HOME` 指到課程資料夾，這些都不會進到 `~/.kani`：

```
$ cargo install --locked kani-verifier --version 0.68.0
   Installed package `kani-verifier v0.68.0` (executables `cargo-kani`, `kani`)
$ cargo kani setup
  nightly-2026-08-21-aarch64-apple-darwin installed - rustc 1.100.0-nightly (8925ea358 2026-08-20)
[5/5] Successfully completed Kani first-time setup.
$ cargo kani --version
Kani Rust Verifier 0.68.0 (cargo plugin)
$ cbmc --version
CBMC 6.11.0
```

`env.sh` 的 PATH 寫死了 `kani-0.68.0/bin`（CBMC 在這個資料夾裡），換 Kani 版本時要一起改。CBMC 官方的 GitHub release 只提供 Linux 和 Windows 的安裝檔，macOS 上要嘛用 Homebrew 全域裝，要嘛像這樣借用 Kani 工具包裡的那一份。我們選後者，所以 Ch 25 講 CBMC 時用的就是 Kani 附帶的 6.11.0。

**Go**——下載釘死版本的官方 tarball，核對 SHA256 之後解壓進 `.toolchain/go`。雜湊值來自 `https://go.dev/dl/?mode=json` 的官方清單：

```
$ cd ai/agentic_verification
$ curl -sSLO https://go.dev/dl/go1.27.5.darwin-arm64.tar.gz
$ echo "fc3e42ad253316ca380b8c79650e5949a2070035240bcba14020400eef19d2b0  go1.27.5.darwin-arm64.tar.gz" | shasum -a 256 -c
$ tar -xzf go1.27.5.darwin-arm64.tar.gz -C .toolchain && rm go1.27.5.darwin-arm64.tar.gz
$ go version
go version go1.27.5 darwin/arm64
```

實際安裝時我們是用管線（`curl | tar`）直接解壓、沒有核對雜湊；上面是建議的寫法，2026-12-10 另外下載一次實跑過核對那一行，輸出是 `go1.27.5.darwin-arm64.tar.gz: OK`。Linux 讀者把 `darwin-arm64` 換成 `linux-amd64` 或 `linux-arm64`，雜湊值從同一份 JSON 查。

**Dafny**——GitHub release 的 macOS arm64 壓縮檔是自帶 .NET runtime 和 Z3 的完整包，解壓就能用，不需要另外裝 .NET：

```
$ cd ai/agentic_verification/.toolchain
$ gh release download v4.11.0 --repo dafny-lang/dafny -p 'dafny-4.11.0-arm64-macos-13.zip' -O dafny.zip
$ unzip -q dafny.zip && rm dafny.zip          # 解壓出 dafny/ 資料夾
$ ls dafny | grep -E 'coreclr|hostfxr'         # .NET runtime 確實包在裡面
libcoreclr.dylib
libhostfxr.dylib
$ dafny --version
4.11.0+fcb2042d6d043a2634f0854338c08feeaaaf4ae2
```

**Node / TypeScript**——沿用系統的 Node 26.11.0，全課共用的 npm 套件（TypeScript、ESLint、fast-check、Vitest、Stryker、dependency-cruiser、promptfoo）裝在 `lab/node_modules`，各章範例資料夾往上層找得到；`npm_config_cache` 已指進課程資料夾。

**後續各章追加的工具**——CodeQL、OSV-Scanner、actionlint、cosign、cargo-mutants、cargo-fuzz（＋ nightly Rust）、Verus、Lean（elan）、JDK＋TLA+ tools、.NET SDK＋P，以及 Python 這邊的 CrossHair、deal、Inspect AI 等，也全部裝在 `.toolchain/`。安裝指令、版本與每一個「會偷寫家目錄」的工具怎麼導回來（.NET 首次執行會在 login 鑰匙圈加開發憑證、CodeQL 會寫 `~/.codeql`、cosign 3.x 預設上傳公開透明日誌……），整理在 [`lab/INSTALL-extra.md`](./lab/INSTALL-extra.md)。

### 版本總表

| 工具 | 版本 | 用在哪幾章 |
|---|---|---|
| Python（uv 管理）/ uv | 3.13.16 / 0.13.1 | 幾乎全課 |
| pytest / Hypothesis / coverage.py | 9.2.0 / 6.170.35 / 7.18.0 | Ch 14–16、多數練習 |
| mutmut / cargo-mutants / Stryker | 3.10.0 / 27.1.0 / 10.1.1 | Ch 17–18、練習 C |
| pyright / ruff / import-linter | 1.1.414 / 0.17.6 / 2.17 | Ch 7、8、11、練習 B |
| TypeScript / ESLint / dependency-cruiser | 6.0.3 / 10.16.0 / 18.9.1 | Ch 7、8、11 |
| Semgrep / CodeQL | 1.188.0 / 2.27.6 | Ch 9 |
| OSV-Scanner / pip-audit / cyclonedx-py | 2.7.1 / 2.10.1 / 9.0.2 | Ch 10 |
| syrupy / pre-commit / actionlint | 7.0.4 / 4.7.0 / 1.7.12 | Ch 12、13、41 |
| fast-check / Vitest | 4.11.0 / 5.1.2 | Ch 15、17 |
| Go / cargo-fuzz | 1.27.5 / 0.13.2 | Ch 19 |
| icontract / deal / CrossHair / Z3 | 2.7.3 / 4.24.6 / 0.0.117 / 5.5.0 | Ch 21、24 |
| Rust（stable）/ Kani / CBMC | 1.100.1 / 0.68.0 / 6.11.0 | Ch 7、15、17、25 |
| Dafny / Verus / Lean | 4.11.0 / 0.2026.12.06 / 4.36.0 | Ch 23、26、27、練習 D |
| JDK / TLA+ tools / .NET SDK / P | 21.0.13 / 2.0（2026-12-06 建置）/ 8.0.428 / 3.1.0 | Ch 28 |
| Inspect AI / promptfoo / OpenTelemetry SDK | 0.3.296 / 0.127.0 / 1.46.1 | Ch 37、38、45 |
| cosign | 3.1.6 | Ch 43 |
| Claude Code / Codex CLI | 2.1.336 / 0.170.0 | 受測 agent、Part 1、5–6、Final |

**釘版說明**：本章的 `uv python install 3.13.16`、`--default-toolchain 1.100.1`、`--version 0.68.0`、`semgrep==1.188.0` 是事後改寫成釘死版本的等價寫法；安裝當天執行的是不帶版本的指令，解析出的版本就是上表的版本。這些釘版指令沒有從空的 `.toolchain/` 完整重放過一遍。

全部裝完後 `.toolchain/` 約 12 GB，最大的是 CodeQL 與 Lean（elan）各約 3 GB、rustup 約 1.8 GB（stable、Kani 的 nightly、Verus 要的 1.100.1 三套工具鏈）；`lab/node_modules` 另外約 800 MB。只想跟到 Part 3 的讀者，裝本章前半那幾樣（約 2.8 GB）就夠。Docker 最後沒有安裝：Ch 22 改用自己寫的迷你 DST 框架，Ch 39 用 macOS 的 `sandbox-exec`，需要容器的段落（SWE-bench 官方 harness、bubblewrap／Docker 沙箱）都標了「未實測」。

## 四種語言的最低閱讀能力

本課的範例跟著工具走，所以你會在不同章節看到不同語言。規則是：**每章每種語言的第一個範例前，都有一段「語法速讀」**，只解釋那個範例用到的語法。這一節先用同一個小函式讓你看四種語言長什麼樣子——而且這個函式就是 `tabsplit` 的 B1 bug 的簡化版。

任務：把 `total` 分給 `n` 個人，先每人平分，零頭全塞給第一個人。

> **語法速讀（Python）**：`def f(x: int) -> list[int]:` 定義函式，冒號後是參數型別、`->` 後是回傳型別（Python 執行時不檢查這些註記，要靠 Ch 7 的 pyright）。`//` 是整數除法（向負無窮取整，floor），`%` 是取餘數。`[a] * n` 產生 n 個 a 的串列。縮排就是區塊，沒有大括號。

```python
def split(total: int, n: int) -> list[int]:
    shares = [total // n] * n
    shares[0] += total % n
    return shares


print(split(1001, 3), sum(split(1001, 3)))
print(split(-10, 3), sum(split(-10, 3)))
```

> **語法速讀（TypeScript）**：`function f(x: number): number[]` 定義函式並標型別；TypeScript 的型別只在編譯期檢查，執行時就是 JavaScript。`number` 是浮點數，沒有獨立的整數型別，所以整數除法要寫 `Math.trunc(a / b)`（向零取整）。`Array(n).fill(v)` 產生 n 個 v 的陣列；`const` 宣告不可重新指派的變數。Node 26 可以直接執行 `.ts` 檔（執行時把型別註記剝掉）；較舊的 Node 需要 `tsx` 之類的工具。

```typescript
function split(total: number, n: number): number[] {
  const shares: number[] = Array(n).fill(Math.trunc(total / n));
  shares[0] += total % n;
  return shares;
}

console.log(split(1001, 3), split(-10, 3));
```

> **語法速讀（Go）**：`func f(x int, n int) []int` 定義函式，型別寫在名字**後面**，`[]int` 是 int 的 slice（可變長度陣列）。`:=` 是「宣告並賦值」。`make([]int, n)` 配置長度 n 的 slice。`for i := range s` 走過每個索引。Go 的整數 `/` 向零取整。每個執行檔都是 `package main` 加一個 `func main()`。

```go
package main

import "fmt"

func split(total int, n int) []int {
	shares := make([]int, n)
	for i := range shares {
		shares[i] = total / n
	}
	shares[0] += total % n
	return shares
}

func main() {
	fmt.Println(split(1001, 3), split(-10, 3))
}
```

> **語法速讀（Rust）**：`fn f(total: i64, n: usize) -> Vec<i64>` 定義函式；`i64` 是 64 位元有號整數，`usize` 是無號的索引型別，兩者不能直接運算，所以要寫 `n as i64` 做轉型。`let mut` 宣告**可變**變數（Rust 預設不可變）。`vec![v; n]` 產生 n 個 v 的向量。函式最後一行沒有分號的運算式就是回傳值。`println!` 結尾的 `!` 表示它是巨集；`{:?}` 用除錯格式印出。

```rust
fn split(total: i64, n: usize) -> Vec<i64> {
    let mut shares = vec![total / n as i64; n];
    shares[0] += total % n as i64;
    shares
}

fn main() {
    let s = split(1001, 3);
    println!("{:?} sum={}", s, s.iter().sum::<i64>());
    println!("{:?}", split(-10, 3));
}
```

四個檔案都在 [`lab/ch00/`](./lab/ch00/)。實際輸出：

```
$ python split.py
[335, 333, 333] 1001
[-2, -4, -4] -10
$ node split.ts
[ 335, 333, 333 ] [ -4, -3, -3 ]
$ cd go_split && go run .
[335 333 333] [-4 -3 -3]
$ rustc -o split_rs split.rs && ./split_rs
[335, 333, 333] sum=1001
[-4, -3, -3]
```

先看正數：四種語言都給 `[335, 333, 333]`。總和對，但「權重相同的人最多差 1 分」這條規格被違反了——第一個人多拿了 2 分。

再看負數，這裡出現了一個你可能沒預期的差異：**Python 給 `[-2, -4, -4]`，其他三個給 `[-4, -3, -3]`。** 原因是 Python 的 `//` 向負無窮取整（`-10 // 3 == -4`、`-10 % 3 == 2`），而 TypeScript、Go、Rust 的整數除法向零取整（`-10 / 3 == -3`、`-10 % 3 == -1`）。同一個「演算法」翻譯成不同語言，對負數的行為就不同；Python 版本在負數時更不公平（差 2），另外三個剛好落在差 1 以內。

這正是 agent 時代驗證的縮影：agent 很擅長把程式從一種語言翻成另一種，而這種**語意層的細微差異**，靠肉眼 review 幾乎看不出來。Ch 20 的 differential testing 會專門處理它。

### 跨語言對照表

之後讀範例卡住時，回來查這張表：

| 概念 | Python | TypeScript | Go | Rust |
|---|---|---|---|---|
| 函式 | `def f(x: int) -> int:` | `function f(x: number): number` | `func f(x int) int` | `fn f(x: i64) -> i64` |
| 變數 | `x = 1` | `const x = 1` / `let x = 1` | `x := 1` | `let x = 1;`（可變：`let mut`） |
| 串列/陣列 | `list[int]`、`[1, 2]` | `number[]`、`[1, 2]` | `[]int{1, 2}` | `Vec<i64>`、`vec![1, 2]` |
| 字典/對映 | `dict[str, int]`、`{"a": 1}` | `Record<string, number>`、`{a: 1}` | `map[string]int{"a": 1}` | `HashMap<String, i64>` |
| 整數除法 | `a // b`（floor） | `Math.trunc(a / b)` | `a / b`（向零） | `a / b`（向零） |
| 錯誤處理 | `raise ValueError(...)` / `try/except` | `throw new Error(...)` / `try/catch` | 回傳 `(值, error)` | 回傳 `Result<T, E>`，`?` 往上傳 |
| 斷言 | `assert x > 0` | `assert(x > 0)`（`node:assert`） | 無內建，用 `if` + `t.Fatal` | `assert!(x > 0)` |
| 測試框架 | pytest | Vitest / `node:test` | `go test` | `cargo test` |
| 無值 | `None` | `null` / `undefined` | `nil` | `Option<T>` 的 `None` |

## 兩個驗證器的第一次接觸

為了讓你在 Part 4 之前就對「形式化驗證」有個手感，先跑兩個最小例子。看不懂細節沒關係，Ch 25–26 會從頭講。

### Dafny：讓驗證器證明「絕對值不會是負的」

> **語法速讀（Dafny）**：`method Abs(x: int) returns (y: int)` 宣告一個方法，`returns` 後面是具名的回傳變數。`ensures` 是**後置條件**：方法結束時必須成立的性質，由驗證器在編譯期證明，不是執行時檢查。`int` 是數學上的整數，不會溢位。`y := -x` 是賦值。

```dafny
method Abs(x: int) returns (y: int)
  ensures y >= 0
  ensures y == x || y == -x
{
  if x < 0 { y := -x; } else { y := x; }
}
```

```
$ dafny verify abs.dfy

Dafny program verifier finished with 1 verified, 0 errors
```

`1 verified` 的意思是：**對所有可能的整數 x**，兩條 `ensures` 都成立。不是測了一千個 x，是證明。

### Kani：同一個函式換成機器整數，就證不過了

> **語法速讀（Rust + Kani）**：`#[cfg(kani)]` 表示下面的程式只在 Kani 驗證時編譯；`#[kani::proof]` 標記一個「證明 harness」，相當於一個要被窮舉驗證的測試。`kani::any()` 代表「任意一個 i32 值」——Kani 不是隨機挑一個，而是把它當成符號，考慮所有 2³² 種可能。`assert!` 是要被證明的性質。

```rust
pub fn abs(x: i32) -> i32 { if x < 0 { -x } else { x } }

#[cfg(kani)]
#[kani::proof]
fn abs_nonneg() { let x: i32 = kani::any(); assert!(abs(x) >= 0); }
```

```
$ cd lab/ch00/kani_abs && cargo kani
Checking harness abs_nonneg...
Failed Checks: attempt to negate with overflow
VERIFICATION:- FAILED
Verification Time: 0.012493209s
Complete - 0 successfully verified harnesses, 1 failures, 1 total.
```

Kani 在 0.01 秒內找到了反例。預設輸出只說「哪個檢查失敗」，要看具體的 x，加上 concrete playback 旗標：

```
$ cargo kani -Z concrete-playback --concrete-playback=print
...
    let concrete_vals: Vec<Vec<u8>> = vec![
        // -2147483648
        vec![0, 0, 0, 128],
    ];
```

`x = i32::MIN`（−2147483648，四個位元組以 little-endian 排成 `0, 0, 0, 128`）時，`-x` 會溢位，因為 i32 的最大值只有 2147483647。Dafny 的 `int` 是數學整數所以沒這問題；Rust 的 `i32` 是機器整數所以有。**同一個演算法、同一條性質，換了整數模型，答案就變了。** 這是 Part 4 反覆出現的主題：形式化驗證證明的是「你寫下的規格，在你選的模型下」成立——規格和模型選錯，證明再嚴謹也沒用。

## 受測對象一：tabsplit

`lab/tabsplit/` 是一個多人分帳服務，大約 200 行 Python：

```
tabsplit/src/tabsplit/
├── money.py     金額（最小貨幣單位的整數）、解析 "12.50" 這類字串
├── allocate.py  依權重分攤金額（規格：總和不變、同權重最多差 1）
├── fx.py        幣別換算（規格：五成雙捨入）
├── settle.py    算出最少轉帳清單（規格：轉完歸零、每筆 > 0）
├── parse.py     解析 "alice paid 12.50 USD for alice,bob*2"
└── api.py       極簡 JSON HTTP API（Part 7 用）
```

每個模組開頭的 docstring 就是它的規格。它附了 10 個範例測試，風格就是 agent 常寫的那種：

```
$ cd lab && uv run pytest tabsplit -q
..........                                                               [100%]
10 passed in 0.24s
```

**全部通過。但這份程式裡有 12 個編號的 bug（B1–B12）**，橫跨邏輯錯誤、捨入錯誤、型別錯誤、安全漏洞、架構違規、供應鏈風險和同義反覆的測試。你剛才在四種語言的 `split` 裡已經見過 B1。其他的，會在各章用對應的工具一個一個抓出來；每章結尾都會列出「這章抓到哪幾號、漏掉哪幾號」。

完整對照表在 `lab/answers/tabsplit-bugs.md`。**讀到 Part 3 之前不要打開它**——自己用工具找出來，比看答案有用十倍。

API 也可以跑起來看看（port 用環境變數 `TABSPLIT_PORT` 設定，預設 8731）：

```
$ cd lab/tabsplit && PYTHONPATH=src python -m tabsplit.api &
$ curl -s -X POST localhost:8731/split \
    -d '{"amount":"10.00","currency":"USD","weights":{"alice":"1","bob":"1/2*2"}}'
{"alice": "5.00 USD", "bob": "5.00 USD"}
```

注意 `"1/2*2"` 這個權重被算成了 1。它怎麼算的？讀一下 `api.py`，你應該會覺得不太對勁——這是 Ch 9 的題目。

## 受測對象二：Claude Code

本課把 coding agent 當成**被驗證的對象**，而不只是幫手。Part 1 會讓它修 `tabsplit` 的 bug 然後看它怎麼「讓測試變綠」，Part 5 會讓它當 reviewer，Part 6 會量它的穩定度。主要用 Claude Code 的非互動模式（headless，`claude -p`）：

```
$ echo 'Reply with exactly: READY' | claude -p --tools "" --disable-slash-commands \
    --strict-mcp-config --setting-sources "" --no-session-persistence --output-format json
```

各個旗標的用意：

| 旗標 | 作用 | 為什麼本課要加 |
|---|---|---|
| `-p` | 非互動模式，讀 stdin 的 prompt，輸出後結束 | 可以寫進腳本、重複跑 |
| `--tools ""` | 不給任何工具 | 這個煙霧測試只要它回話；之後的章節會刻意開放特定工具 |
| `--setting-sources ""` | 不讀使用者與專案的設定檔 | 避免你個人的 CLAUDE.md、hooks 影響實驗結果 |
| `--strict-mcp-config` | 只用命令列指定的 MCP server | 同上，排除環境差異 |
| `--no-session-persistence` | 不存 session 紀錄 | 實驗不留垃圾 |
| `--output-format json` | 輸出結構化結果 | 方便腳本解析成本、輪數 |

這次實際跑出的結果（從 JSON 擷取）：`result = READY`、`num_turns = 1`、`total_cost_usd ≈ 0.0197`、模型 `claude-opus-5-5`。成本會隨模型、帳號方案和 prompt 長度變化，這個數字只代表這一次呼叫。

另一個 agent 是 OpenAI 的 Codex CLI（本機 0.170.0）。Part 5 會用它和 Claude Code 互審，因為「用不同模型家族交叉驗證」是 [ai/pstack](../pstack/README.md) 反覆強調的原則。

**agent 的輸出每次都不同**。教材裡引用的 agent 對話一律標「示意」，凍結的原始輸出放在 `lab/runs/`；工具（pytest、Kani、Dafny…）的輸出則一律是真跑出來的。這個區分本身就是本課的第一條紀律。

## 對比與取捨：工具鏈要怎麼裝

| 做法 | 優點 | 缺點 | 適用情境 |
|---|---|---|---|
| 全域安裝（Homebrew、系統套件） | 最省事，所有專案共用 | 版本漂移、專案間衝突、難以完整移除 | 個人日常工具 |
| **專案內安裝 + env 腳本（本課）** | 不污染系統、可整包刪除、版本釘死 | 每個 shell 要先 `source`；部分工具預設會偷寫家目錄，要逐一導回 | 教材、實驗、需要可重現的研究 |
| 版本管理器（mise、asdf） | 一個設定檔管多種語言版本 | 多一層工具；部分工具（Kani、Dafny）沒有外掛 | 多專案的團隊開發 |
| Dev Container / Docker | 最完整的隔離，連 OS 都一致 | 需要虛擬機；macOS 上檔案 I/O 慢；形式化工具吃記憶體 | 團隊統一環境、CI |
| Nix | 位元級可重現 | 學習曲線陡 | 對可重現性要求極高的組織 |

本課選第二種，理由是它在「可重現」和「學習摩擦」之間最平衡，而且 Ch 41 講 CI 時你會看到，同樣的思路搬到 CI 上就是「在 workflow 裡釘死每個工具的版本」。

## 踩雷集錦

1. **忘記 `source env.sh`，悄悄用到另一套工具**：在沒 source 的乾淨 shell 裡實測，`python3 --version` 是系統的 `Python 3.9.6`（裝不了 Hypothesis、pytest 這些要求 3.10+ 的套件），`uv python find 3.13` 回 `error: No interpreter found for Python 3.13`。更隱蔽的是 Rust：這台機器原本就在 `~/.cargo` 裝了一套 Rust，`.zshenv` 會把它加進 PATH，所以沒 source 時 `rustc --version` 回的是 `1.99.0`，不是本課的 `1.100.1`——**不會報錯，只是版本默默不同**。新開的每個 terminal 都要重新 source；檢查方法是 `which python cargo` 都應該指向 `.toolchain/` 底下。
2. **以為「裝在專案裡」就不會碰家目錄**：實測有兩個工具踩到。uv 安裝 Python 時，即使 `UV_PYTHON_INSTALL_DIR` 已經改了，還是會在 `~/.local/bin/python3.13` 放一個捷徑，要另外設 `UV_PYTHON_BIN_DIR`。Semgrep 第一次執行時會寫入 `~/.semgrep/settings.yml` 和 `~/.cache/semgrep_version`，這兩個路徑在官方的 CI 環境變數文件上沒有列出，是從它的原始碼 `semgrep/env.py` 找到 `SEMGREP_SETTINGS_FILE`、`SEMGREP_VERSION_CACHE_PATH`、`SEMGREP_LOG_FILE` 才導回來的。裝新工具後，用 `find ~ -maxdepth 2 -newer <某個參考檔>` 檢查它有沒有偷寫東西。
3. **rustup 預設會改你的 shell 設定檔**：不加 `--no-modify-path`，它會在 `.zshrc` / `.profile` 加一行 `source "$HOME/.cargo/env"`。對想保持乾淨的人來說，這是最常見的意外。
4. **Go 1.21 之後會自動下載其他版本的工具鏈**：如果某個 `go.mod` 寫了更新的 `go` 版本，`go` 指令預設會去下載對應的工具鏈。`GOTOOLCHAIN=local` 讓它只用你裝的這一版，不符合就直接報錯——在驗證課裡，報錯比默默換版本好。
5. **port 被占用**：`tabsplit` 一開始預設用 8765，實測這台機器上已經有別的服務占著（回應 `{"detail":"Not Found"}`，看起來是某個 FastAPI 服務），所以改成可用 `TABSPLIT_PORT` 設定、預設 8731。教訓：示範程式的 port 一律做成可設定。
6. **以為四種語言的 `/` 和 `%` 行為一樣**：見上面的 `split(-10, 3)`。Python 是 floor division，另外三個向零取整。這不是冷知識，是 agent 跨語言翻譯程式時最常引入的語意 bug 之一。

## 進階：再往深一層

**把可重現性推到 CI。** 本機版本釘死只是第一步。真正的團隊做法是讓 CI 用完全相同的版本：Python 依賴靠 `uv.lock`（`lab/uv.lock` 已經產生），Rust 靠 `rust-toolchain.toml`，Go 靠 `go.mod` 的 `toolchain` 指令，Node 靠 `package-lock.json`。Ch 41 會把這些組成一條 CI。

**為什麼 Kani 要一個 nightly Rust？** Kani 是 rustc 的一個後端（codegen backend），它把 Rust 的中間表示（MIR）翻成 CBMC 能吃的 goto-program。這需要用到 rustc 的內部 API，而這些 API 只在 nightly 開放、而且每個版本都可能變，所以每個 Kani 版本都綁定一個特定日期的 nightly。這也是為什麼 Kani 的 setup 要自己下載工具鏈，而不是用你裝的 stable。

**驗證工具的供應鏈。** 我們剛剛從網路下載了 rustup 腳本、Go tarball、Dafny 壓縮檔、一堆 PyPI 套件。在本課的脈絡下，這些都是「不可信輸入」——你怎麼知道下載的 Dafny 沒被竄改？Go 官網公布每個 tarball 的 SHA256；PyPI 套件由 `uv.lock` 記錄雜湊值；GitHub release 可以檢查 artifact attestation。Ch 10 和 Ch 43 會回來處理這個問題。

## 動手練習

1. 開一個新的 terminal，**不要** source `env.sh`，執行 `python3 --version` 和 `which cargo`。再 source 之後執行一次。說出差異從哪來。
2. 在 `lab/ch00/split.py` 裡把 `//` 改成 `int(total / n)`（先轉浮點再截斷），重跑。負數的結果變成什麼？和 TypeScript 一樣了嗎？再試 `split(10**17 + 1, 3)`，看浮點版本出什麼事。
3. 修改 `lab/ch00/kani_abs/src/lib.rs`，讓 `abs` 在 `x == i32::MIN` 時回傳 `i32::MAX`，重跑 `cargo kani`，確認它變成 `VERIFICATION:- SUCCESSFUL`。然後想想：這樣「修好」的 `abs` 還符合「絕對值」的定義嗎？你剛剛做的，是修 bug 還是改規格？
4. 跑 `cd lab && uv run pytest tabsplit -q` 確認 10 個測試全過。然後只看各模組的 docstring 規格（不要看答案檔），試著找出至少兩個 bug。記下你找到的，Part 3 結束時對答案。

## 本章重點整理

- 驗證工具的版本是驗證結果的一部分；本課把所有工具鏈裝在 `.toolchain/`，用 `lab/env.sh` 切換，不碰系統與家目錄。
- 本課跟著工具選語言：Python（Hypothesis、mutmut）、TypeScript（Stryker、fast-check）、Go（原生 fuzz）、Rust（Kani、proptest），外加 Dafny 等驗證語言；每章每種語言的第一個範例前都有「語法速讀」。
- 同一個演算法在不同語言、不同整數模型下會有不同行為（`//` vs 向零取整；數學整數 vs 機器整數），這是 agent 翻譯程式時最難用肉眼發現的錯。
- `tabsplit` 測試全綠但有 12 個 bug；Claude Code 用 headless 模式當受測 agent。工具輸出一律真跑，agent 輸出一律標示意並凍結在 `lab/runs/`。

## 自我檢核

- [ ] 不看本章，能說出為什麼「驗證工具的版本要釘死」，並舉一個版本漂移會讓實驗結論錯誤的例子
- [ ] 能解釋為什麼 `split(-10, 3)` 在 Python 和 Go 給出不同答案，以及哪一個違反了 `tabsplit` 的公平性規格
- [ ] 能用自己的話說明 Dafny 證過、Kani 證不過的那個 `abs`，差別在哪裡——是程式錯了，還是模型不同？
- [ ] 如果同事問「測試都過了，為什麼你說這份程式有問題？」，你能拿 `tabsplit` 當例子回答嗎？
- [ ] 能列出至少兩個「工具會偷寫家目錄」的情況，以及怎麼檢查

## 延伸閱讀

### 官方文件

- **[uv — Environment variables](https://docs.astral.sh/uv/reference/environment/)**
  - **讀哪裡**：`UV_PYTHON_INSTALL_DIR`、`UV_CACHE_DIR`、`UV_TOOL_DIR`、`UV_PROJECT_ENVIRONMENT` 四個條目
  - **學到什麼**：uv 每一種「會寫檔案的地方」都可以用環境變數改位置；本章的 `env.sh` 前半段就是照這份表寫的
  - **前提知識**：知道 venv 是什麼
- **[rustup — Installation: Choosing where to install](https://rust-lang.github.io/rustup/installation/index.html)**
  - **讀哪裡**：「Choosing where to install」一節，說明 `RUSTUP_HOME` 與 `CARGO_HOME`
  - **學到什麼**：rustup 與 cargo 為什麼是兩個家目錄、各自放什麼
  - **前提知識**：無
- **[Go — Go Toolchains](https://go.dev/doc/toolchain)**
  - **讀哪裡**：「GOTOOLCHAIN setting」整節
  - **學到什麼**：Go 1.21 起的自動切換工具鏈機制，以及 `local`、`auto`、`path` 三種設定的差別；解釋了踩雷第 4 條
  - **前提知識**：知道 `go.mod` 是什麼
- **[Kani — Installation](https://model-checking.github.io/kani/install-guide.html)**
  - **讀哪裡**：支援平台清單，以及提到 `KANI_HOME` 的那一段
  - **學到什麼**：Kani 支援哪些 OS/架構、setup 會下載什麼、怎麼改安裝位置
  - **前提知識**：會用 cargo
- **[Claude Code — Run Claude Code programmatically（headless）](https://code.claude.com/docs/en/headless)**
  - **讀哪裡**：非互動模式、輸出格式、工具權限的段落
  - **學到什麼**：本課所有「讓 agent 當受測者」的實驗都建立在這個模式上；Part 6 會大量用到 JSON 輸出裡的成本與輪數欄位
  - **前提知識**：用過互動模式的 Claude Code

### 書籍

- **《The Pragmatic Programmer》20 週年版** — David Thomas, Andrew Hunt（Addison-Wesley，2019）
  - **這本書的定位**：不是驗證專書，但「Topic 11 Reversibility」與「Topic 51 Pragmatic Starter Kit」講的就是本章的精神：環境要能重建、版本要能控制、自動化要從第一天開始
  - **讀哪幾章**：Topic 51 整節；其他按興趣

環境搭好了，受測對象也見過了。下一章退一步問一個更根本的問題：為什麼寫 code 變便宜之後，驗證反而成了整條產線最慢的一站？

→ [Ch 1 驗證瓶頸：code 變便宜了，證明沒有](./01-verification-bottleneck.md)

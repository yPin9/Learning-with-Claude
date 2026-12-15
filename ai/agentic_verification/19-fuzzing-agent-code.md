# Ch 19 — Fuzzing：go fuzz、cargo-fuzz 與 LLM 產 harness

> **目標**：能替 agent 寫的 parser 類程式寫 fuzz target，選對預言（不准 panic、只准丟允許的錯誤、輸出不變式、時間上限），用 Go 原生 fuzz 與 cargo-fuzz 真跑、讀懂輸出、把 crash 檔變成回歸測試；在沒有 Atheris 的 macOS 上用 Hypothesis 做 fuzz 式測試；並且會評估 LLM 產的 harness——它檢查了什麼、漏了什麼、會不會誤報。

> **環境**：Go 1.27.5 原生 fuzzing（`go test -fuzz`）；cargo-fuzz 0.13.2 + Rust nightly 1.102.0（libfuzzer-sys 0.4.13、rust_decimal 1.43.0）；Hypothesis 6.170.35 + Python 3.13.16；macOS 26.6 arm64。所有輸出是 2026-12-09 到 12-10 在這台機器上跑的（引用的段落以 `run.sh` 為準；少數早期試跑的數字會註明），範例在 [`lab/ch19/`](./lab/ch19/)，`bash lab/ch19/run.sh`（約 20 分鐘，可加 `go`、`rust`、`py` 只跑一段）重現。**fuzz 找到的輸入、花的秒數每次不同**；下文會標出哪些段落固定了 seed、哪些沒辦法固定。

## 為什麼需要這個？

[Ch 15](./15-property-based-testing.md) 和 [Ch 16](./16-finding-properties.md) 的 property-based testing（PBT）是「先想清楚一條性質，再產生符合形狀的輸入去打它」。property 越精確，抓得越準；代價是每條 property 都要有人從規格推出來。Fuzzing 走的是另一個方向：**預言（oracle）盡量便宜、盡量通用**——不准 crash、只准丟規格允許的錯誤、輸出滿足幾條任何合法結果都該滿足的不變式——然後把力氣花在「餵大量輸入」和「挑下一個輸入」上。

這個想法很老。1988 年秋天，Barton Miller 在 Wisconsin 的研究所作業系統課（CS736）出了一題：把隨機字元餵給 UNIX 工具，看誰會掛；1990 年整理成 CACM 論文〈An Empirical Study of the Reliability of UNIX Utilities〉。純隨機輸入的問題是進不了深處：大部分隨機位元組在第一個語法檢查就被擋掉。2013 年前後的 AFL 和之後 LLVM 的 libFuzzer 加上了**覆蓋率回饋**：哪個輸入走到了新的程式路徑，就把它留下來當下一輪突變的起點。Go 從 1.18 起把這套機制內建進 `go test`，Rust 社群用 cargo-fuzz 包裝 libFuzzer。fuzzer 本身的內部（edge bitmap、power schedule、forkserver）在 [afl_plus_plus 課程](../../security/afl_plus_plus/05-edge-coverage-bitmap.md) 和 [advanced_fuzzing 課程](../../security/advanced_fuzzing/README.md) 講得很深，本章不重講，只取我們需要的那一層。

為什麼這件事在 agent 時代特別重要？兩個原因。第一，agent 很常寫 parser 類的程式：解析使用者輸入、設定檔、API payload、CSV。這類程式的輸入空間大、規格常常沒寫完整，範例測試只會測作者想到的兩三行。第二，agent 很常**翻譯**程式：「把這個 Python 模組改寫成 Go」。翻譯會把原本的 bug 一起帶過去，還會因為目標語言的函式庫行為不同而長出新的 bug。本章的 Go 與 Rust 版 `parse_line` 就是照「逐行翻譯」的方式寫的，你會看到兩種情況都發生了。

## 先建立直覺

把 fuzzer 想成一個很勤勞、但完全不懂你的業務邏輯的實習生。他手上有一疊範例（種子語料），每次抽一張，隨手改幾個字，丟進你的函式，看兩件事：程式有沒有走到以前沒走過的分支？預言有沒有響？

```
  種子語料（testdata/fuzz、fuzz/seeds）
        │
        ▼
  ┌──────────┐   突變：改位元、插字、刪段、拼接、
  │ 挑一個輸入│   用比較指令學到的字串替換……
  └────┬─────┘
       ▼
  ┌──────────────┐      預言響了（panic / assert / 逾時）
  │ 執行 target   │ ───────────────────────────────▶ 縮小 → 寫出 crash 檔 → 停
  └────┬─────────┘
       │ 覆蓋率計數器
       ▼
  走到新路徑？ ──是──▶ 加進語料庫（$GOCACHE/fuzz、corpus/）
       │否
       └──────────▶ 丟掉，回到最上面
```

和 PBT 對照，差別在三個地方：

| | PBT（Ch 15–16） | 覆蓋率導引 fuzzing（本章） |
|---|---|---|
| 預言 | 精確、針對一條性質 | 便宜、通用（不 crash、錯誤型別、少數不變式） |
| 輸入怎麼來 | 依產生器的形狀隨機產生 | 從種子突變，**依覆蓋率挑**下一個 |
| 跑多久 | 每次幾百個例子，跟著測試套件跑 | 幾分鐘到幾天，通常另外排程 |

這張表是理想型，真實工具會混用：Hypothesis 可以被外部 fuzzer 驅動（本章後面會做），libFuzzer 也可以餵結構化輸入。判斷要用哪個，看你手上有沒有精確的性質：有，用 PBT；沒有，或者輸入空間大到你不知道從哪想起，先用 fuzz 把「無論如何都不該發生」的事情掃一遍。

## Go 原生 fuzz：移植版 parse_line

`lab/ch19/go/parse.go` 把 Python 的 `parse_line` 與 `parse_amount` 逐行翻成 Go。Python 用 `Decimal` 解析金額，Go 標準庫沒有十進位型別，翻譯時最自然的選擇是 `math/big.Float`。

> **語法速讀（Go）**：`func F(a, b string) (Money, error)` 定義函式，參數型別寫在名字後面，回傳值可以有兩個；Go 慣例是「失敗時回傳非 nil 的 `error`」，`panic` 留給程式設計錯誤。`x, ok := ...` 同時取兩個回傳值，`:=` 是宣告並賦值。`new(big.Float)` 配置一個零值物件並回傳指標；`big` 套件的方法大多寫成 `z.Mul(x, y)`：把 x×y 寫進 z。`strings.Cut(s, sep)` 在第一個 sep 切開，回傳前段、後段、有沒有找到，等於 Python 的 `str.partition`。測試檔裡，`func FuzzXxx(f *testing.F)` 是 fuzz test：`f.Add(...)` 加種子，`f.Fuzz(func(t *testing.T, ...))` 是每個輸入要跑的函式，`t.Fatalf` 讓這個輸入判定為失敗。

```go
// parse.go（節錄）
func ParseAmount(text, currency string) (Money, error) {
	...
	d, ok := new(big.Float).SetString(text)
	if !ok {
		return Money{}, fmt.Errorf("not a number: %q", text)
	}
	scale := new(big.Float).SetInt(new(big.Int).Exp(big.NewInt(10), big.NewInt(int64(exp)), nil))
	scaled := new(big.Float).Mul(d, scale)
	i, _ := scaled.Int(nil) // 向零截斷，對應 Python 的 int()
	return Money{i.Int64(), currency}, nil
}

// parse_test.go（節錄）：預言只有一條——不准 panic
func FuzzParseAmount(f *testing.F) {
	f.Add("12.50", "USD")
	f.Add("3000", "JPY")
	f.Fuzz(func(t *testing.T, text, currency string) {
		ParseAmount(text, currency) // panic 會被 fuzz 引擎當成失敗
	})
}
```

範例測試（對應 Python 的兩個 `test_parse_*`）全過。開 fuzz，上限 90 秒：

> **語法速讀（shell）**：`go test -run '^$' -fuzz '^FuzzParseAmount$' -fuzztime 90s .`：`-run '^$'` 用一個比對不到任何名字的 regex，跳過一般測試；`-fuzz` 指定**一個** fuzz test；`-fuzztime` 是總時間上限（不給就一直跑到找到失敗或被 Ctrl-C）。`go clean -fuzzcache` 清掉之前累積的語料庫，讓每次從種子重新開始。

```
$ go clean -fuzzcache; go test -run '^$' -fuzz '^FuzzParseAmount$' -fuzztime 90s .
...
fuzz: elapsed: 21s, minimizing
fuzz: elapsed: 22s, minimizing
        testing.go:2078: panic: runtime error: invalid memory address or nil pointer dereference
    Failing input written to testdata/fuzz/FuzzParseAmount/ec8f1148187be9c2
FAIL	example.com/tabsplit	22.326s
$ cat testdata/fuzz/FuzzParseAmount/ec8f1148187be9c2
go test fuzz v1
string("1E1000000000")
string("USD")
$ go test -run=FuzzParseAmount/ec8f1148187be9c2 .     （重播；只留關鍵堆疊行）
...
panic: runtime error: invalid memory address or nil pointer dereference [recovered, repanicked]
math/big.(*Int).Int64(...)
	$AV_ROOT/.toolchain/go/src/math/big/int.go:513
example.com/tabsplit.ParseAmount({0x303ee3594291, 0xc}, {0x303ee35942a7, 0x3})
	$S/go/parse.go:40 +0x158
...
```

22 秒找到一個會讓 `ParseAmount` panic 的金額：`1E1000000000`。讀 `math/big` 文件就知道為什麼：`Float` 的指數上限是 `MaxExp`（定義為 `math.MaxInt32`），十的十億次方換算成二進位指數約 33 億，超過它，`SetString` 得到無限大（實測門檻在 `1E640000000` 與 `1E650000000` 之間，和 2³¹ ÷ log₂10 ≈ 6.46 億吻合）；`Float.Int` 的文件寫著「若 x 是無限大，回傳 nil」；對 nil 的 `*big.Int` 呼叫 `Int64` 就是空指標。`big.Float` 的文法還直接接受 `inf`、`Inf`，所以 `ParseAmount("inf", "USD")` 一樣 panic。這就是 Python 版 B8 的 Go 對應物：**特殊數值讓錯誤逃出規格允許的形式**——Python 是 `OverflowError` 逃出「只准 ValueError」，Go 是 panic 逃出「只准回傳 error」。

這個 target 我們跑過七次（四次獨立試跑加三次 `run.sh`，每次先清快取）：七次都找到，花 18–54 秒，找到的都是大指數（`1E700000000` 或 `1E1000000000`），沒有一次是 `inf`。fuzzer 找到的是「最容易從種子突變過去」的那個觸發點，不是答案表上寫的那個。

### 第二個 target：parse_line 的不變式

`FuzzParseLine` 的預言多了兩條：解析成功時，每個參與者名字非空、前後沒有空白。這兩條**不在 docstring 裡**，是我們從意圖推出來的（和 Ch 16 標 `x` 的條款同一類）；寫預言時要分清楚哪些是規格、哪些是推論。

```
$ go test -run '^$' -fuzz '^FuzzParseLine$' -fuzztime 60s .
fuzz: elapsed: 0s, gathering baseline coverage: 2/2 completed, now fuzzing with 10 workers
...
        parse_test.go:51: empty participant name in "0 paid 0 USD"
...
FAIL	example.com/tabsplit	0.317s
$ FUZZ_IGNORE=empty-name go test -run '^$' -fuzz '^FuzzParseLine$' -fuzztime 60s .
...
        parse_test.go:54: participant "0\xa9 " has surrounding whitespace in "0 paid 0 USD for 0\xa9 "
...
FAIL	example.com/tabsplit	0.803s
$ FUZZ_IGNORE=empty-name,whitespace go test -run '^$' -fuzz '^FuzzParseLine$' -fuzztime 90s .
...
fuzz: elapsed: 18s, execs: 2530114 (105219/sec), new interesting: 244 (total: 246)
        testing.go:2078: panic: runtime error: invalid memory address or nil pointer dereference
...
FAIL	example.com/tabsplit	17.961s
$ cat testdata/fuzz/FuzzParseLine/140b5a476d45d212
go test fuzz v1
string("0 paid 1e700000000 JPY")
```

三輪找到三個問題：缺 `for` 子句時產生空名字（B7 的對應物，不到一秒）、名字沒去空白（B6 的對應物，一秒內）、金額 panic（B8 的對應物，從 `parse_line` 這層也打得到）。注意兩件事。第一，**fuzz 遇到第一個失敗就停**——Go 文件的說法是「一直跑到找到失敗輸入或被取消」。要繼續找下一個，你得修掉它，或像這裡用環境變數暫時放過已知問題（`parse_test.go` 裡的 `FUZZ_IGNORE`）。第二，fuzzer 縮小後的輸入很醜（`0 paid 0 USD`、名字是 `"0\xa9 "` 這種不合法的 UTF-8）。Go 的 `string` 是任意位元組，預言要不要管 UTF-8 合法性是你的決定，fuzzer 不會替你決定。

## 底層機制：覆蓋率、語料庫、種子

`go test -fuzz` 用帶覆蓋率插樁的方式編譯套件（Go 文件說目前支援 AMD64 與 ARM64），開 `$GOMAXPROCS` 個 worker（這台機器是 10）。進度行的 `new interesting` 是「走到新覆蓋率、因此被留下的輸入」數量。它們存在 `$GOCACHE/fuzz`（本課導到 `.toolchain/gocache/fuzz`），不進 repo；Go 1.18 的 release notes 特別提醒這個快取沒有大小上限。找到失敗時，引擎先**縮小**（minimize，預設每次嘗試上限 60 秒，`-fuzzminimizetime` 可調），再把結果寫進 `testdata/fuzz/<FuzzName>/`。

`testdata/fuzz` 是這套設計最值得學的地方：它同時是**種子語料**和**回歸測試**。不加 `-fuzz` 的 `go test` 會把 `f.Add` 的種子和 `testdata/fuzz` 裡的每個檔案都當成一個子測試跑。我們把前一次試跑留下的四個 crash 檔放在 `lab/ch19/crashers/go/`，`run.sh` 第 G6 節把它們複製進副本的 `testdata/fuzz` 再跑一般的 `go test`：

```
$ go test .
--- FAIL: FuzzParseAmount (0.00s)
    --- FAIL: FuzzParseAmount/2b20b21e38a712fe (0.00s)
panic: runtime error: invalid memory address or nil pointer dereference [recovered, repanicked]
FAIL	example.com/tabsplit	0.258s
```

在 bug 修好之前它會一直 FAIL，這正是回歸測試該有的行為。panic 會中止整個測試執行檔，所以這裡只看到第一個；修好它之後，`FuzzParseLine` 的三個檔案才會輪到。檔案格式第一行是 `go test fuzz v1`，後面每行一個參數，用 Go 語法表示，可以手寫。

還有一個 Go 文件寫明的預言：**單次執行超過 1 秒算失敗**（死鎖、無窮迴圈）。你不用自己寫逾時檢查。

**種子決定了 fuzzer 能走多遠。** 把 `f.Add` 兩行刪掉再跑 `FuzzParseLine` 60 秒（`run.sh` G5）：

```
...
fuzz: elapsed: 1m0s, execs: 11195632 (220382/sec), new interesting: 246 (total: 246)
PASS
```

一千一百萬次執行，什麼也沒找到。原因是 `parse_line` 的第一道關卡要求「恰好四個空白分隔的欄位、第二個是 `paid`」，從空字串隨機突變到這個形狀的機率太低，覆蓋率回饋在這道關卡前面幾乎沒有梯度可爬。Rust 那邊結果相同（後面 R3）。所以本章 Go 與 Rust 的成績，有很大一部分要歸功於兩行合法的種子。實務上，種子就從你的範例測試、文件範例、真實流量（去識別化後）來。

## cargo-fuzz：Rust 移植版

`lab/ch19/rs/` 的 Rust 版選了社群常用的 `rust_decimal` 處理金額。它是真正的十進位型別（`big.Float` 存的是二進位尾數，`0.29` 這種值本來就只能近似；我們試過的幾個值剛好在相乘後被捨入救回來，那不是保證），而且**不接受** `Infinity`、`NaN`。照理說 B8 的觸發字串在這裡會乖乖回傳 `Err`。

> **語法速讀（Rust）**：`pub fn f(text: &str) -> Result<Money, String>` 回傳「成功值或錯誤」；`?` 遇到 `Err` 就直接把錯誤往上回傳。`.map_err(|_| ...)` 把錯誤換成另一種，`|_| ...` 是匿名函式。`.unwrap()` 是「我確定這裡有值，沒有就 panic」。`let [a, b, c, d] = f[..] else { return ... };` 是 let-else：形狀不符時執行 else 區塊。fuzz target 裡 `fuzz_target!(|line: &str| { ... })` 是 libfuzzer-sys 提供的巨集，括號內是每個輸入要跑的程式；`assert!`、`assert_eq!` 失敗會 panic，libFuzzer 把 panic 當 crash。

```rust
// src/lib.rs（節錄）
pub fn parse_amount(text: &str, currency: &str) -> Result<Money, String> {
    let exp = exponent(currency).ok_or(format!("unknown currency: {currency}"))?;
    let d = Decimal::from_str(text).map_err(|_| format!("not a number: {text:?}"))?;
    let scaled = d * Decimal::from(10i64.pow(exp));
    let minor = scaled.trunc().to_i64().unwrap(); // 向零截斷，對應 Python 的 int()
    Ok(Money { minor, currency: currency.to_string() })
}

// fuzz/fuzz_targets/parse_line.rs：和 Go 版相同的預言
fuzz_target!(|line: &str| {
    if let Ok(e) = tabsplit::parse_line(line) {
        for name in e.weights.keys() {
            assert!(!name.is_empty(), "empty participant name in {line:?}");
            assert_eq!(name.as_str(), name.trim(), "surrounding whitespace in {line:?}");
        }
    }
});
```

`cargo +nightly fuzz init` 建出 `fuzz/` 子 crate，每個 target 在 `fuzz/Cargo.toml` 是一個 `[[bin]]`：

> **語法速讀（TOML）**：`[dependencies.tabsplit]` 加 `path = ".."` 表示依賴上一層的本地 crate；`[[bin]]` 用雙方括號，表示「bin 陣列裡再加一個元素」，每個 fuzz target 一個。`[package.metadata] cargo-fuzz = true` 是讓 cargo-fuzz 認得這個 crate 的標記。

```toml
# fuzz/Cargo.toml（節錄）
[dependencies.tabsplit]
path = ".."

[[bin]]
name = "parse_amount"
path = "fuzz_targets/parse_amount.rs"
test = false
doc = false
bench = false
```

cargo-fuzz book 的 Setup 頁寫 libFuzzer 需要 sanitizer 支援，列出的平台包含 Apple Silicon（aarch64）macOS；`cargo fuzz run --help` 寫預設 `-s address`（AddressSanitizer），而且在 release 最佳化之外**開著 debug assertion 與整數溢位檢查**。這台 macOS arm64 上 build、run、tmin、fmt 都正常，沒有遇到連結或 sanitizer 問題。

`parse_amount` target 的預言只有「不准 panic」。用 libFuzzer 的 `-seed=N` 固定隨機來源，三個 seed 各跑一次：

```
$ cargo +nightly fuzz run parse_amount $S/rs/corpus-parse_amount fuzz/seeds/parse_amount -- -max_total_time=60 -seed=1
INFO: Seed: 1
...
INFO:        2 files found in fuzz/seeds/parse_amount
...
#3	INITED cov: 84 ft: 87 corp: 2/9b exec/s: 0 rss: 36Mb
#4	NEW    cov: 89 ft: 92 corp: 3/12b lim: 5 exec/s: 0 rss: 37Mb L: 3/5 MS: 1 EraseBytes-
...
#7619	REDUCE cov: 319 ft: 474 corp: 149/808b lim: 9 exec/s: 0 rss: 43Mb L: 5/9 MS: 3 ChangeByte-InsertByte-CrossOver-
thread '<unnamed>' (55295169) panicked at $AV_ROOT/lab/ch19/rs/src/lib.rs:34:41:
called `Option::unwrap()` on a `None` value
crash 輸入："2E019"
```

`-seed=2`、`-seed=3` 分別在第 11569、2910 次執行找到 `"-2e25"`、`"5E+22"`。三個都不到兩秒。我們在不同時間重跑過三次，同一個 seed 的執行次數與 crash 輸入都一模一樣：單行程模式下 `-seed` 讓 libFuzzer 的結果可重現（文件沒有保證跨版本相同）。`rust_decimal` 的 `from_str` 接受科學記號；`2E19` 乘以 100 之後超過 `i64` 的上限（約 9.2×10¹⁸），`to_i64()` 回傳 `None`，`unwrap` panic。Python 的整數沒有上限，所以這個 bug **Python 原版沒有**——它是翻譯時新長出來的。換個角度看又是同一類：極端數值讓錯誤逃出「只准回傳 Err」的規格。觸發 B8 的字串換了，B8 這一類缺陷還在。

`parse_line` target，同樣三個 seed（`run.sh` R2）：`-seed=1` 第 14 次執行就撞到名字前後有空白（輸入是 `"bob paid 3001 JPY for aliceY *2,bob"`），`-seed=2`、`-seed=3` 先撞到空名字。不給種子時（R3），兩個 seed 各跑 60 秒都沒越過四欄位那道關卡，`cov` 停在 111–117（重跑四次的範圍）；有種子時，三個 seed 在撞到第一個 crash 之前（第 14 到 4680 次執行）就已經到 202–286。

**輸出怎麼讀。** libFuzzer 每行開頭的 `#N` 是第幾次執行；`NEW` 表示這個輸入走到新的覆蓋、被加進語料；`REDUCE` 表示找到觸發同樣 feature 但更短的輸入；`cov` 是語料涵蓋的邊（edge）或區塊數，`ft`（features）是邊加上計數器區間、比較值等訊號的總數；`corp` 是語料筆數與總位元組。上面那行最後的 `MS:` 列出這次用了哪幾種突變。R2 的 `-seed=2` 那行是 `MS: 2 PersAutoDict-EraseBytes- DE: "\002\000\000\000\000\000\000\000"-`：cargo-fuzz 預設開 `sanitizer-coverage-trace-compares` 插樁（`--help` 原文），libFuzzer 文件說它會攔截比較指令、依比較的參數引導突變。`PersAutoDict` 與 `DE:` 看起來是「從比較裡自動收集的字典」與被插入的片段——這兩個標記的意義 libFuzzer 文件沒寫，是我們依名稱與輸出推斷的。

## Python：Atheris 的現況，與 Hypothesis 當 fuzz 式產生器

Python 生態的 libFuzzer 包裝是 Google 的 Atheris。它的 README 寫支援「Linux（32 與 64 位元）與 Mac OS X，Python 3.11–3.14」，但也寫 Apple Clang 沒有附 libFuzzer，Mac 上要自己裝新版 LLVM。PyPI 上的實際狀況（`run.sh` P0 直接查 PyPI JSON）：

```
2.2.2 2023-01-06 sdist ['cp310-cp310-macosx_10_9_universal2', 'cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64', 'cp311-cp311-macosx_10_9_universal2', ...（略）..., 'cp39-cp39-macosx_13_0_arm64', 'cp39-cp39-manylinux_2_17_x86_64.manylinux2014_x86_64']
2.3.0 2023-08-29 sdist ['cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64', 'cp311-cp311-manylinux_2_17_x86_64.manylinux2014_x86_64', ...（略，全是 manylinux）]
3.0.0 2025-11-24 sdist ['cp311-cp311-manylinux2014_x86_64.manylinux_2_17_x86_64', 'cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64', 'cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64']
3.1.0 2026-06-17 no-sdist ['cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64', 'cp313-cp313-manylinux2014_x86_64.manylinux_2_17_x86_64', 'cp314-cp314-manylinux2014_x86_64.manylinux_2_17_x86_64']
```

最後一版有 macOS wheel 的是 2023 年 1 月的 2.2.2，最高只到 Python 3.11；3.x 只發 Linux x86_64 wheel，3.1.0 連原始碼包都沒有。所以在本課的 Python 3.13 + macOS arm64 上，唯一的路是拿 3.0.0 的原始碼包搭配自己編的 LLVM 去 build。本課禁止安裝新工具，這條路**未實測**；README 說支援 Mac，實際上沒有現成的安裝方式，這是比「不支援」更精確的說法。

替代方案是 Hypothesis。它的 PBT 機制在 Ch 15 講過，這裡只改兩件事：預言換成和 Go/Rust 相同的通用預言，產生器從「符合 property 的形狀」換成「盡量寬的輸入空間」。`lab/ch19/py/test_fuzzlike.py` 準備了三種產生器：

> **語法速讀（Python）**：`@given(策略)` 讓 Hypothesis 依策略產生參數、反覆呼叫測試函式；`@settings(max_examples=2000)` 改例子數。`st.text()` 產生任意 Unicode 字串；`st.from_regex(r"...", fullmatch=True)` 產生**整串**符合 regex 的字串。`rf"..."` 是同時有 raw（反斜線不轉義）和 f-string（`{NAME}` 代入變數）的字串。`try: ... except ValueError: return` 表示 ValueError 是允許的失敗方式，其他例外會往外丟、讓測試失敗。

```python
# test_fuzzlike.py（節錄）
# Python 文件 decimal 模組 Decimal(value) 一節列出的字串文法，翻成 regex（指數限 4 位數，原因見下文）
DECIMAL = r"[+-]?(([0-9]+\.[0-9]*|\.?[0-9]+)([eE][+-]?[0-9]{1,4})?|Inf|Infinity|s?NaN[0-9]*)"
NAME = r"[a-z]{1,5}"
PART = rf"( ?{NAME}(\*[0-9])?)"          # 逗號後可能有一個空白：人類手打時常見
LINE = rf"{NAME} paid {DECIMAL} (USD|JPY)( for {PART}(,{PART})*)?"   # for 子句可有可無

def oracle(line: str) -> None:
    try:
        e = parse_line(line)
    except ValueError:
        return
    for name in e.weights:
        assert name, f"empty participant name in {line!r}"
        assert name == name.strip(), f"participant {name!r} has surrounding whitespace"

@settings(max_examples=2000)
@given(st.from_regex(LINE, fullmatch=True))
def test_grammar(line):
    oracle(line)
```

`test_random_text`（`st.text()`）與 `test_restricted_alphabet`（只用帳目會出現的字元）用同一個 `oracle`。對 `tabsplit` 副本跑，`--hypothesis-seed=0`：

```
  | ExceptionGroup: Hypothesis found 4 distinct failures. (4 sub-exceptions)
    | AssertionError: participant ' a' has surrounding whitespace
    |     # The test always failed when commented parts were varied together.
    |     line='a paid 0. USD for  a',
    | AssertionError: empty participant name in 'a paid 0. USD'
    ...
    |     line='a paid 0. USD',
    | decimal.InvalidOperation: [<class 'decimal.InvalidOperation'>]
    ...
    |     line='a paid sNaN USD',
    | OverflowError: cannot convert Infinity to integer
    ...
    |     line='a paid Inf USD',
E       decimal.Overflow: [<class 'decimal.Overflow'>]
E           amount='1E1000000',  # or any other generated value
2 failed, 2 passed in 26.86s
```

文法產生器一次報出四個**不同**的失敗：B6、B7、B8 的兩種例外。Hypothesis 依例外型別與發生位置（原始碼裡的 `InterestingOrigin`）區分 distinct failures，各自縮小；找到第一個之後它還會再產生一小段（上限後面講 agent harness 時會看到），這點和 Go/libFuzzer「第一個就停」不同。兩個只有字元、沒有文法的產生器，seed 0 到 19、每個測試各 2000 例，**20 個 seed 全部通過**（P2）：隨機字串湊不出「四個欄位、第二個是 paid」。這和 Go/Rust 不給種子時的結果一致——不是 fuzzer 不夠努力，是輸入結構這道牆需要種子或文法來翻。文法產生器換 seed 0 到 9（P3）：B6、B7、`OverflowError` 10 次都找到，`InvalidOperation`（sNaN）7 次找到。

**文法是誰寫的，決定 fuzz 能找到什麼。** 我們的 `DECIMAL` 照抄 Python 文件列出的 `Decimal` 字串文法，裡面本來就有 `Infinity` 和 `sNaN`——它描述的是「被呼叫的函式庫接受什麼」，不是「哪裡有 bug」。這和 AFL / libFuzzer 的字典（`-dict`）同一個思路：把輸入語言的關鍵字給 fuzzer。`PART` 裡那個可有可無的空白則是我們刻意加的，理由是人類打字會這樣；沒有它，B6 這條路徑就不在產生器的輸出空間裡。

Hypothesis 自己也帶了一份字典。讀 6.170.35 的原始碼（`internal/conjecture/providers.py`），`st.text()` 每次抽字串時有 5% 機率（`p=0.05`）改從一個內建的常數池挑，池裡有 `"Infinity"`、`"Inf"`、`"INF"`、`"NaN"`、`"1e100"`、30 個 9 等字串。Ch 16 的 `test_Px_crash_any_text` 用 `st.text()` 直接打 `parse_amount` 找到 `'INFINITY'`，我們推測和這個常數池有關（池裡沒有全大寫的 `INFINITY`，中間應該還經過了變形或縮小，這一步我們沒有追）。但在 `parse_line` 這一層，光有 `"Inf"` 沒用，還得湊出整行的結構。

### 第三種預言：時間

最早的 `DECIMAL` 沒限制指數位數，那次測試跑了將近五分鐘（293 秒）。原因（P4；秒數隨機器負載變動很大，這次 `run.sh` 跑的時候同一台機器上還有別的測試在跑，單獨跑時 `1E999997` 約 28 秒）：

```
    1E9999    0.005s  ok, minor 有 33223 個位元
   1E99999    0.591s  ok, minor 有 332197 個位元
  1E300000    6.379s  ok, minor 有 996586 個位元
  1E999997   66.567s  ok, minor 有 3321925 個位元
  1E999998    0.000s  decimal.Overflow
```

`parse_amount("1E999997", "USD")` 不會出錯，它老老實實算出一個三百多萬位元的整數，花了半分鐘到一分多鐘。如果金額來自 HTTP 請求，這是一個阻斷服務（DoS）入口。再大一點，`Decimal` 乘法超過預設 context 的 `Emax=999999`，丟出 `decimal.Overflow`——它不是 `ValueError`，是 **B8 的第三種例外**。`test_huge_exponent` 專門打這個區間（指數至少七位數），第一個例子就失敗。Go 有內建的 1 秒逾時預言，libFuzzer 有 `-timeout`（文件寫預設 1200 秒），Hypothesis 有 `deadline`（預設 200 毫秒）。我們的 `conftest.py` 為了輸出穩定把 deadline 關掉了，這等於關掉了時間預言；做 fuzz 式測試時要記得這個取捨。

## LLM 產 harness：OSS-Fuzz-gen 與本機實驗

寫 fuzz target（harness）一直是 fuzzing 最花人力的一步：要找到值得打的進入點、把位元組轉成 API 需要的參數、決定預言。Google 的 Security Blog 在 2023 年 8 月以〈AI-Powered Fuzzing: Breaking the Bug Hunting Barrier〉介紹用 LLM 替 OSS-Fuzz 專案寫 fuzz target（我們只讀到標題與日期）。2024 年 11 月的部落格〈Leveling Up Fuzzing: Finding more vulnerabilities with AI〉（Oliver Chang、Dongge Liu、Jonathan Metzman）把流程拆成四步：產生初版 fuzz target、修編譯錯誤、試跑並修明顯的執行期問題、長時間執行並分流 crash（triage）。文中寫這套方法讓 272 個 C/C++ 專案的覆蓋率提高（之前是 160 個），新增超過 37 萬行覆蓋，並回報了 26 個新漏洞，其中包含 OpenSSL 的 CVE-2024-9143，作者認為它「很可能已經存在二十年」。這些數字是 Google 自己的專案自己量的，屬於**廠商自辦**的成果報告。框架本身開源在 `google/oss-fuzz-gen`，README 列的評估指標是可編譯率、執行期 crash、執行期覆蓋率、以及和人寫的 target 比的行覆蓋差。該 repo 在 GitHub 上已標為 archived，README 寫明不再維護（2026-12-10 查）。

那麼 agent 替我們的 `parse_line` 寫 harness，品質如何？`lab/ch19/agent_experiment.sh` 用 `lab/tools/agent-copy.sh` 產生 `tabsplit` 的**中性副本**（拿掉「刻意埋了 bug」等線索）放在 `/tmp/av-scratch/ch19/`，讓 `claude -p`（claude-haiku-5-5）照 `prompt_harness.txt` 寫 harness：說明 `parse_line` 處理不可信輸入、Atheris 不可用所以用 Hypothesis、不准改 `src/`、不准修 bug、回報預言與失敗輸入。工具權限只有讀寫檔與 `python -m pytest`。三次合計 US$0.033，凍結輸出見 `lab/runs/ch19/haiku-{1,2,3}/`（示意，每次不同）。有一點要注意：課程 venv 的路徑含 `agentic_verification`，pytest 的堆疊可能印出來，這個線索我們沒有遮。

評估方式是事先決定的（`evaluate_harness.sh`）：把每份 harness 分別放進原版副本和 `lab/ch19/fixed/`（修好 B2、B6、B7、B8 的 `parse.py`、`money.py`）跑 `--hypothesis-seed=0`。原版上失敗算抓到；**修好版上還失敗就是誤報**。

| run | agent 自述的預言 | B2 | B6 | B7 | B8 | 修好版上的結果 |
|---|---|---|---|---|---|---|
| haiku-1 | 只准 ValueError；金額要精確；權重 ≥ 1 | 抓到 | 漏 | 漏 | 抓到 | 3 failed：權重 0、-1 被當錯 |
| haiku-2 | 只准 ValueError；金額不准有多餘位數 | 抓到 | 漏 | 漏 | 它自己那次抓到；seed 0–9 重播只有 2 次 | 1 passed |
| haiku-3 | 只准 ValueError；名字非空、權重 ≥ 1；金額要精確 | 抓到 | 漏 | 抓到 | 抓到 | 1 failed：權重 0 被當錯 |

四個觀察。**一、三份都從 `parse_amount` 的 docstring 推出「金額要精確」這條預言，抓到 B2；我們自己的 harness 沒有這條，漏了 B2。** agent 讀規格比我們仔細的地方，要承認。**二、三份都沒檢查名字前後的空白，B6 全漏。** 預言只檢查它想到的。**三、兩份發明了「權重至少 1」。** `allocate` 的 docstring 對權重一個字都沒提，程式碼允許 0（只要不全為 0），負數則由 `allocate` 在下游丟 ValueError。所以這條在修好的程式上照樣失敗。要說清楚：這裡的「誤報」是指「和我們的參考修法不一致」，而參考修法本身也帶著推論的選擇（名字去空白、`12.500` 對 USD 算多餘小數、金額指數上限 `adjusted() > 15` 就拒絕）；權重 0 該不該在 `parse_line` 就擋，是一個規格沒回答、該由人決定的問題，不該由 harness 默默決定。拿這種 harness 當 CI gate，下一個 agent 很可能為了讓它變綠去改 `parse_line`。**四、haiku-1、haiku-2 讀了 `money.py` 之後，把 `"Infinity"`、`"sNaN"` 直接寫進自己的種子或 token 清單**——白箱字典，合法而且有效，但它是靠「先讀到 bug 附近的程式」找到的。haiku-2 自己那次（沒固定 seed）報了三個失敗；我們用 seed 0 到 9 重播，B2 十次都有，B8 只有 seed 3（兩種例外）和 seed 8（只有 `InvalidOperation`）出現。它的 token 清單裡明明有 `Infinity`，為什麼這麼少？讀 Hypothesis 的 `engine.py`（`should_generate_more`）：找到第一個 bug 之後，產生階段只會再跑到 `min(第一個 bug 的呼叫數 + 1000, 最後一個 bug 的呼叫數 × 2)` 次，或離第一個 bug 超過 10 秒就停，接著進入縮小。B2 在這份 harness 裡太容易撞到，產生階段很快就收工了。**agent 回報的發現要重播確認；沒重播出來不代表它說謊，也不代表 bug 不存在。**

harness 最常見的自毀方式是 `except Exception: pass`：所有例外都被吞掉，預言永遠不響。這次三份都沒犯。它們都有「只放過 ValueError，其他例外記成失敗」的分支；haiku-3 在「金額精確」那個測試裡確實寫了 `except Exception: return`，但註解說明例外由另一個測試負責，那個測試也真的會讓非 ValueError 失敗。審 harness 時，每個 `except` 都要追到「被吞掉的例外由誰負責」。

## 在 tabsplit 上：抓到什麼、漏掉什麼

實測對象：`tabsplit` 副本（`run.sh` 複製到 `/tmp/av-scratch/ch19/tabsplit`），Hypothesis 6.170.35，`py/test_fuzzlike.py` 的四個測試。Go、Rust 的結果是在**移植版**上量的，只能算對應物，列在第二張表。

| 編號 | 結果（Python 副本） | 條件 / 原因 |
|---|---|---|
| **B6** | **抓到** | 只在文法產生器允許「逗號後一個空白」時；預言「名字前後無空白」是推論，不在 docstring |
| **B7** | **抓到** | 文法裡 `for` 子句可有可無；預言「名字非空」。不會 crash，所以只靠「不准 crash」的預言抓不到 |
| **B8** | **抓到** | `Inf` → `OverflowError`、`sNaN` → `InvalidOperation`，另外找到答案表沒列的第三種：USD 金額的指數 ≥ 999998 → `decimal.Overflow` |
| B2 | 我們的 harness 漏，agent 的三份 harness 都抓到 | 多餘小數被截斷不是 crash；要有「金額精確」的預言 |
| B1、B3、B5 | 漏 | 在 `allocate`、`fx`、`settle`，不在 `parse_line` 的路徑上；fuzz 的通用預言也不檢查公平性、捨入、0 元轉帳 |
| B4、B9、B10、B11、B12 | 漏 | 型別註記、`api.py` 的 eval、import 方向、依賴設定、測試品質，都不是執行 `parse_line` 能觀察到的 |
| （新） | 抓到 | `1E999997` 讓 `parse_amount` 跑 28–67 秒：沒有編號的 DoS |

| 移植版 | 找到的對應物 | 翻譯新長出來的問題 |
|---|---|---|
| Go（`big.Float`） | B6、B7、B8（大指數或 `inf` → 空指標 panic） | `1e30` 默默變成 `-8814406487880237056`、`1E600000000` 變成 0（`Int64` 文件：無法表示時結果未定義）；接受 `0x1p-2`、`1_000` 等 Python 不接受的寫法 |
| Rust（`rust_decimal`） | B6、B7、B8 這一類（`Infinity` 被拒，改由 `2E19` 等觸發 `unwrap` panic） | 超過 i64 的金額 panic；更大的值在乘法時 `Multiplication overflowed`；權重加總 `attempt to add with overflow` |

Go 那幾個「默默算錯」和「多接受寫法」是 `run.sh` G0b 與我們手動呼叫 `go run ./cmd/show` 看到的（`1E600000000` 還在 `big.Float` 範圍內，結果是 `minor=0 err=<nil>`），**fuzz 沒抓到**：預言只說不准 panic，`1e30` 回傳了一個值和 nil error，預言滿意。要抓它們，得拿 Python 原版當參考答案比對兩邊的輸出，這是 [Ch 20](./20-differential-testing.md) 的 differential testing。

## 對比與取捨

| 方案 | 擋得住 | 擋不住 | 成本 | 適用情境 |
|---|---|---|---|---|
| PBT（Ch 15–16） | 你寫得出來的那條性質 | 沒想到的性質 | 每條 property 要人想 | 規格清楚的計算邏輯 |
| Hypothesis 當 fuzz 式產生器 | crash、錯誤型別、通用不變式；一次報多個 distinct failure | 進不了需要結構的深處（除非給文法）；沒有覆蓋率回饋 | 秒級，跟測試套件一起跑 | Python 專案、沒有 Atheris 的平台 |
| Go 原生 fuzz | panic、自訂預言、1 秒逾時；crash 檔直接變回歸測試 | 參數只限基本型別（string、[]byte、整數、浮點、bool）；第一個失敗就停 | 每個 target 一個 `FuzzXxx`，跑幾分鐘以上 | Go 程式，尤其 parser 與 decoder |
| cargo-fuzz（libFuzzer） | panic、溢位（預設開檢查）、ASan 記憶體錯誤、逾時 | 需要 nightly；`-fork` 之外第一個 crash 就停 | 秒級 build，跑幾分鐘以上 | Rust 程式、`unsafe` 與 FFI 邊界 |
| Atheris（未實測） | 同 libFuzzer，加上 Python 例外 | 本機 macOS arm64 + 3.13 沒有可用 wheel | 要在 Linux 跑或自編 LLVM | Linux CI 上的 Python fuzzing |
| LLM 產 harness | 補人力最貴的那一步；會讀 docstring 推預言 | 預言只涵蓋它想到的；會發明規格外的要求 | 本章一次約 US$0.01（haiku） | 大量進入點、沒有人寫過 harness 的專案 |

## 踩雷集錦

1. **沒給種子就開跑**：Go 一千一百萬次執行、libFuzzer 兩個 seed 各 60 秒，都沒越過「四個欄位、第二個是 paid」這道關卡。覆蓋率回饋需要一個已經能走進去的起點。範例測試的輸入、文件範例就是最好的種子；Hypothesis 那邊對應的是文法產生器。
2. **以為 fuzz 會列出所有 bug**：Go 和 libFuzzer 預設都在第一個失敗停下。Go 的處理方式是修掉或暫時放過（本章的 `FUZZ_IGNORE`）；libFuzzer 可以用 `-fork=N -ignore_crashes=1` 繼續跑。我們跑了四次 60 秒的 fork 執行（`run.sh` R4，fork 模式每次不同），分別寫出 187、119、56、46 個 crash 檔；`rs/triage.sh` 逐一重播、依 panic 訊息分桶，各只有 4、4、3、2 類。四次合起來共五類：空名字、名字有空白、`unwrap` on `None`、`Multiplication overflowed`（只在第一次出現 1 個）、`attempt to add with overflow`（只在第二次出現 2 個，是 `weights` 的 `+=` 溢位——cargo-fuzz 預設開溢位檢查才抓得到，Python 原版的整數沒有上限所以沒有這個問題）。crash 檔數量不等於 bug 數量，而稀有的那一類很容易被大量重複的常見類淹沒。
3. **相信縮小後的 crash 還是同一個 bug**：`crashers/rs/` 裡那個 `"malice paid 9777700000000000000000000000 USD for c,."` 原本 panic 在 `Multiplication overflowed`。`cargo fuzz tmin` 把它縮到 12 位元組的 `"l paid 0 USD"`（R5；每次縮出來的字母不同，四次分別是 `c`、`m`、`l`、`m`）——這行沒有 `for`，panic 在空名字的斷言，**是另一個 bug**。libFuzzer 的縮小只保證「還會 crash」，不保證「同一個 crash」。縮小後先重播看訊息，不對就退回原始檔。Hypothesis 依例外型別與位置區分失敗，這次的四類各自縮小、沒有混在一起。
4. **harness 的預言替規格做了決定**：agent 寫的 harness 有兩份要求權重至少 1，規格沒這樣說。這種 harness 在修好的程式上也會失敗；放進 CI，它會逼下一個 agent 去「修」不是 bug 的地方。評估 harness 的方法是本章用的那個：在已知正確的版本上跑一次，失敗就是誤報。
5. **關掉時間預言還不自知**：Hypothesis 的 `deadline=None`、pytest 的全域 timeout 設太長，`1E999997` 這種跑半分鐘以上的輸入就會被當成「通過」。fuzz 式測試至少要保留一個逾時，Go 的 1 秒是內建的。
6. **把語料庫塞進 repo**：`$GOCACHE/fuzz` 和 libFuzzer 的 `corpus/` 會一直長（Go 1.18 release notes 寫明快取沒有上限）。repo 只留小而有教學意義的 crash 檔與種子（本章的 `crashers/`、`fuzz/seeds/`），大語料放 CI 快取或物件儲存。cargo-fuzz 產生的 `fuzz/.gitignore` 預設忽略 `corpus`、`artifacts`，想保留的 crash 檔要搬出來。

## 進階：再往深一層

**結構化輸入。** Go fuzz 的參數只能是基本型別，要 fuzz 一個 struct 得自己從 `[]byte` 解碼。cargo-fuzz 可以搭配 `arbitrary` crate，讓 `fuzz_target!(|e: MyStruct| ...)` 直接收到結構，突變仍然在位元組上做。這方面的深入討論（為什麼純位元組突變打不進結構化格式、文法 fuzzing、libprotobuf-mutator）在 [advanced_fuzzing Ch 11](../../security/advanced_fuzzing/11-why-dumb-mutation-fails.md) 與 [Ch 13](../../security/advanced_fuzzing/13-grammar-fuzzing.md)。

**讓外部 fuzzer 驅動 Hypothesis。** Hypothesis 每個 `@given` 測試都有 `.hypothesis.fuzz_one_input(buffer)`：拿一串位元組當隨機來源跑一次測試。原始碼的 docstring 寫明三種結果：位元組串無效時回傳 None、通過時回傳正規化後的位元組串、失敗時把縮小用的位元組存進資料庫再重新丟出例外；docstring 還特別提到 forkserver 類 fuzzer 該怎麼設定資料庫。Atheris 這類外部 fuzzer 就是透過這個介面驅動 Hypothesis 測試（我們沒有 Atheris，這句沒實測）。`py/drive_bytes.py` 用固定 seed 的純隨機位元組代替 Atheris，餵同一個 `test_grammar`：

```
20000 個隨機 buffer，2021 個通過，12894 個失敗
   8083 次  第一次在第     0 個  OverflowError: cannot convert Infinity to integer
   2026 次  第一次在第     8 個  AssertionError: empty participant name
   1755 次  第一次在第    13 個  InvalidOperation: [<class ...>]
   1030 次  第一次在第     9 個  AssertionError: participant ... has surrounding whitespace
```

文法替隨機位元組做了「翻牆」的工作，所以即使沒有覆蓋率回饋也找得到。換成 Atheris，差別在下一個 buffer 是依覆蓋率挑的。

**放進 CI。** fuzz 不適合每個 PR 跑到天荒地老。常見的分法：PR 上只跑回歸語料（Go 的 `go test`；libFuzzer 把語料資料夾交給 fuzz 執行檔並加 `-runs=0`，本機實測 59 筆語料印出 `Done 59 runs in 0 second(s)` 就結束）加一段幾十秒的短 fuzz；夜間排程跑長時間，語料庫存在 CI 快取。OSS-Fuzz 的完整工作流程在 [advanced_fuzzing Ch 44](../../security/advanced_fuzzing/44-oss-fuzz.md)。這和 [Ch 41](./41-ci-layered-gates.md) 的分層 gate 與速度預算是同一件事。

**讓 agent 寫 harness 的提示怎麼寫。** 從本章實驗看，要明確給三件事：哪些失敗形式是規格允許的（「只准 ValueError」）、哪些不變式來自 docstring、**不要自己發明規格沒寫的限制**（或者要它把推論的限制標出來，像 Ch 16 的 `x` 條款）。產出之後用「修好版」跑一次檢查誤報，這是 [Ch 32](./32-generator-verifier-separation.md) 生成與驗證分離的縮小版。

## 動手練習

1. 在 `/tmp` 複製 `lab/ch19/go/`，修好 `ParseAmount`（無限大與超過 int64 的值都回傳 error）和 `ParseLine`（缺 `for` 子句、名字去空白後為空都回傳 error），把 `crashers/go/` 放進 `testdata/fuzz` 跑 `go test` 確認變綠，再不帶 `FUZZ_IGNORE` 跑 `FuzzParseLine` 五分鐘。它接下來找到什麼？
2. 在 Go 的 `FuzzParseAmount` 加一條預言：成功時 `Minor` 的正負號要和輸入字串的正負號一致。跑看看能不能抓到 `1e30` 那種默默溢位。這條預言還會不會誤報 `-0`？
3. 對 Rust 的 `parse_line` target 跑 `cargo +nightly fuzz run parse_line ... -- -max_total_time=120 -fork=2 -ignore_crashes=1`，用 `triage.sh` 分桶。和本章四次的分桶比，你的結果少了哪一類、多了哪一類？手寫一個讓 `weights` 的 `+=` 溢位的輸入，放進 `fuzz/seeds/parse_line` 再跑一次，看 fork 模式是不是穩定找到它。
4. 把 `test_fuzzlike.py` 的 `PART` 去掉 ` ?`，重跑 P3 的十個 seed。B6 還找得到嗎？這說明文法和預言各自負責什麼？
5. 修改 `prompt_harness.txt`，要求 agent「預言裡每一條都要附上它依據的 docstring 原文，推論的條款標 inferred」。用 haiku 跑一次（單次約 US$0.01），用 `evaluate_harness.sh` 比較誤報有沒有減少。

## 本章重點整理

- fuzzing 的預言要便宜而通用：不准 crash、只准丟規格允許的錯誤、少數不變式、時間上限。只有「不准 crash」的預言抓不到 B7、B2 這種會回傳錯誤結果的 bug。
- 覆蓋率回饋需要能走進去的種子；沒有種子時，Go、libFuzzer、純隨機 Hypothesis 都卡在「四欄位、paid」那道牆。文法和字典是另一種翻牆方式。
- Go 原生 fuzz 的 `testdata/fuzz` 同時是種子與回歸測試，內建 1 秒逾時；cargo-fuzz 預設開 ASan、溢位檢查、比較指令插樁，在 macOS arm64 上實測正常。兩者都在第一個失敗停下。
- agent 翻譯程式會帶著原 bug 也會長出新 bug：Go 版 `inf`/大指數 panic、`1e30` 默默溢位；Rust 版超過 i64 就 panic。後兩者 Python 原版沒有。
- Atheris 在 macOS arm64 + Python 3.13 沒有可用的安裝方式（最後的 macOS wheel 是 2023 年 1 月、Python 3.11 為止）；Hypothesis 的文法產生器和 `fuzz_one_input` 是可用的替代。
- LLM 產的 harness 會從 docstring 推出我們漏掉的預言（B2），也會漏掉（B6）和發明規格外的要求（權重 ≥ 1）。用修好版跑一次就能量出誤報。

## 自我檢核

- [ ] 不看本章，向同事解釋 fuzzing 和 PBT 在「預言」與「輸入怎麼挑」上的差別，並各舉一個 `tabsplit` 上適合的例子
- [ ] 你的 fuzz target 跑了一小時 0 crash。說出至少三種「其實沒測到東西」的可能，以及分別怎麼檢查（提示：種子、預言、覆蓋率、例外處理）
- [ ] 說明 Go 的 `testdata/fuzz` 和 `$GOCACHE/fuzz` 各存什麼、哪個該進 repo、為什麼
- [ ] 一個 agent 交來的 harness 在 CI 上失敗了。你要怎麼判斷這是程式的 bug 還是 harness 的誤報？
- [ ] `cargo fuzz tmin` 給你一個 12 位元組的 crash 檔。在把它貼進 issue 之前你要先做什麼？
- [ ] 想一個你專案裡 agent 寫的 parser 或翻譯過的模組。它的預言該有哪幾條？哪一條來自規格、哪一條是推論？

## 延伸閱讀

- **[Go Fuzzing](https://go.dev/doc/security/fuzz/)** 與 **[Tutorial: Getting started with fuzzing](https://go.dev/doc/tutorial/fuzz)**
  - **讀哪裡**：文件的 Requirements（允許的參數型別）、Running fuzz tests 底下的 Custom settings（`-fuzztime`、`-fuzzminimizetime`、`-parallel`）與 Failing input（列出四種失敗原因，含 1 秒逾時）、Corpus file format。前提：寫過 `go test`
  - **學到什麼**：本章 Go 段落的所有旗標與行為都出自這裡；教學文件示範從修 bug 到 crash 檔變回歸測試的完整流程
- **[libFuzzer – a library for coverage-guided fuzz testing](https://llvm.org/docs/LibFuzzer.html)** — LLVM 專案
  - **讀哪裡**：Options（`-seed`、`-max_total_time`、`-timeout`、`-fork`、`-ignore_crashes`、`-dict`）、Output 一節（NEW、REDUCE、cov、ft、corp 的定義）、Dictionaries、Tracing CMP instructions。前提：知道什麼是覆蓋率
  - **注意**：文件開頭寫明原作者已停止主動開發，只收 bug fix；新功能請看 LibAFL（advanced_fuzzing Part 1）
- **[Rust Fuzz Book：cargo-fuzz](https://rust-fuzz.github.io/book/cargo-fuzz.html)**
  - **讀哪裡**：Setup（平台與 nightly 需求）、Tutorial、Structure-Aware Fuzzing（`arbitrary`）、Coverage。前提：會用 cargo
  - **學到什麼**：本章 Rust 段落的工作流程；`arbitrary` 是動手練習之後的下一步
- **[Leveling Up Fuzzing: Finding more vulnerabilities with AI](https://security.googleblog.com/2024/11/leveling-up-fuzzing-finding-more.html)** — Oliver Chang、Dongge Liu、Jonathan Metzman（Google Security Blog，2024-11-20）與 **[google/oss-fuzz-gen](https://github.com/google/oss-fuzz-gen)**
  - **讀哪裡**：部落格的四步流程與 CVE-2024-9143 段落；repo README 的評估指標與「覆蓋率增幅可能因多編入的程式碼而被高估」的附註。前提：知道 OSS-Fuzz 是什麼（[advanced_fuzzing Ch 44](../../security/advanced_fuzzing/44-oss-fuzz.md)）
  - **學到什麼**：LLM 產 harness 在大規模下的真實流程與數字（廠商自辦）；和本章三次 haiku 實驗對照，看到「產生」之外，「修編譯錯誤」與「crash 分流」也被交給 LLM
- **[Fuzzing: Challenges and Reflections](https://mboehme.github.io/paper/IEEESoftware20.pdf)** — Marcel Böhme、Cristian Cadar、Abhik Roychoudhury，IEEE Software 38(3)，2021
  - **讀哪裡**：整篇（8 頁）。摘要說它整理了一場 Shonan Meeting 上研究者與實務者討論出的 fuzzing 與符號執行開放挑戰，並用後續問卷驗證。前提：本章內容。我們這台機器沒有 PDF 文字擷取工具，只讀到作者機構頁上的摘要與書目資料，全文內容沒有核對
  - **學到什麼**：研究社群認為 fuzzing 還沒解決的問題清單。讀的時候對照本章遇到的兩個實際困擾——預言只看得到 crash、跑多久才算夠——看它們在清單裡的位置
- **[Hypothesis API reference](https://hypothesis.readthedocs.io/en/latest/reference/api.html)** 與 **[Python decimal 文件](https://docs.python.org/3/library/decimal.html)**
  - **讀哪裡**：Hypothesis 的 `fuzz_one_input`、`from_regex`、`deadline`；decimal 文件 `Decimal(value)` 一節的字串文法、Signals 一節（`Overflow`、`InvalidOperation` 哪些預設會丟例外）。前提：Ch 15
  - **學到什麼**：本章文法產生器的來源，以及 B8 為什麼有三種不同的例外
- 橋接：**[afl_plus_plus Ch 17 Harness Design](../../security/afl_plus_plus/17-harness-design.md)**（為 library API、CLI、stateful 目標設計 harness）、**[Ch 19 Sanitizers](../../security/afl_plus_plus/19-sanitizers.md)**（ASan/UBSan 當預言）、**[Ch 22 Crash Triage](../../security/afl_plus_plus/22-crash-triage.md)**（本章踩雷 2、3 的完整版）

fuzz 和 PBT 都需要預言，而本章最常見的漏網之魚——Go 版 `1e30` 默默溢位、多接受 `0x1p-2`——都是「程式回傳了一個值，但我們不知道對不對」。下一章換一種預言：手上已經有一份參考實作（Python 原版、舊版本、慢但明顯正確的版本）時，讓兩邊吃同樣的輸入，不一樣就是線索。

→ [Ch 20 Differential testing：拿參考實作當答案](./20-differential-testing.md)

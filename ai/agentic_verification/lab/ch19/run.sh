#!/usr/bin/env bash
# Ch 19 引用的所有輸出都由這支腳本重現（agent 實驗除外，見 agent_experiment.sh）。
# 用法：bash ai/agentic_verification/lab/ch19/run.sh            全部（約 15–20 分鐘，fuzz 每段有時間上限）
#       bash ai/agentic_verification/lab/ch19/run.sh go|rust|py  只跑一種語言
#
# 決定性：
# - Go fuzz 沒有 seed 旗標，找到什麼、花幾秒每次不同；本章的結果來自多次試跑，
#   若某次在時間上限內沒找到，腳本會印出 PASS，這也是合法結果（見章節的說明）。
# - libFuzzer 用 -seed=N 固定隨機來源；單行程模式下同一個 seed 通常走出同一條路，但不保證跨版本。
#   -fork 模式（第 R4 節）每次不同。
# - Hypothesis 用 --hypothesis-seed 固定；drive_bytes.py 用 random.Random(0)。
# - slow_probe.py 的秒數每次略有不同。
# 所有會被工具改寫的東西（Go 模組副本、testdata/fuzz、libFuzzer 語料與 artifacts、Hypothesis 資料庫）
# 一律放在 /tmp/av-scratch/ch19；repo 內只留原始碼、兩份種子、與 crashers/ 裡挑過的 crash 檔。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
S=/tmp/av-scratch/ch19
mkdir -p "$S"
export PYTHONDONTWRITEBYTECODE=1 HYPOTHESIS_STORAGE_DIRECTORY="$S/hyp"
WHAT="${1:-all}"

section() { printf '\n######## %s\n' "$1"; }
clean() { sed -e "s#$S#\$S#g" -e "s#$AV_ROOT#\$AV_ROOT#g" -e "s#$HOME#\$HOME#g"; }

# ---------------------------------------------------------------- Go
if [ "$WHAT" = all ] || [ "$WHAT" = go ]; then
G="$S/go"
rm -rf "$G" && cp -R "$HERE/go" "$G" && cd "$G"
gofuzz() {  # gofuzz <target> <秒數> [環境變數...]：清掉快取與 testdata，跑一次，印進度尾巴與 crash 檔
  local t="$1" secs="$2"; shift 2
  rm -rf testdata; go clean -fuzzcache
  env "$@" go test -run '^$' -fuzz "^$t\$" -fuzztime "${secs}s" . > "$S/go-$t.log" 2>&1
  grep -E '^fuzz: elapsed' "$S/go-$t.log" | tail -2
  grep -E 'parse_test.go:[0-9]+: |panic: runtime|Failing input|^(ok|FAIL|PASS)' "$S/go-$t.log" | grep -v '^FAIL$' | clean
  for f in testdata/fuzz/"$t"/*; do [ -f "$f" ] && { echo "--- $f"; cat "$f"; mkdir -p "$S/go-found/$t"; cp "$f" "$S/go-found/$t/"; }; done
}

section "G0. 版本與範例測試"
go version
go test . 2>&1 | clean

section "G0b. 「不准 panic」看不到的行為：同一個 ParseAmount 在幾個輸入上的實際結果"
go run ./cmd/show 12.50 12.345 1e30 0x1p-2 1_000 Infinity inf NaN

section "G1. FuzzParseAmount：預言只有「不准 panic」，上限 90 秒"
gofuzz FuzzParseAmount 90
echo "\$ go test -run=FuzzParseAmount/<檔名>   （重播；只留 panic 與本專案、math/big 的堆疊行）"
f=$(ls testdata/fuzz/FuzzParseAmount/ 2>/dev/null | head -1)
[ -n "$f" ] && go test -run="FuzzParseAmount/$f" . 2>&1 | grep -E -A1 '^(--- FAIL|    --- FAIL|panic:)|^math/big|^example.com' | grep -v '^--$' | clean

section "G2. FuzzParseLine 第 1 輪（名字非空、前後無空白），上限 60 秒"
gofuzz FuzzParseLine 60
section "G3. 第 2 輪：FUZZ_IGNORE=empty-name"
gofuzz FuzzParseLine 60 FUZZ_IGNORE=empty-name
section "G4. 第 3 輪：FUZZ_IGNORE=empty-name,whitespace，上限 90 秒"
gofuzz FuzzParseLine 90 FUZZ_IGNORE=empty-name,whitespace

section "G5. 對照：拿掉 f.Add 種子，FuzzParseLine 跑 60 秒"
sed -i '' '/f.Add(/d' parse_test.go
gofuzz FuzzParseLine 60
cp "$HERE/go/parse_test.go" parse_test.go

section "G6. crash 檔就是回歸測試：把 crashers/go 放進 testdata/fuzz，跑一般的 go test"
rm -rf testdata && mkdir -p testdata/fuzz && cp -R "$HERE/crashers/go/"* testdata/fuzz/
find testdata -type f | sort
go test . 2>&1 | grep -E -- '^(--- FAIL|    --- FAIL|ok|FAIL)|parse_test.go:[0-9]+: |^panic:' | clean
fi

# ---------------------------------------------------------------- Rust
if [ "$WHAT" = all ] || [ "$WHAT" = rust ]; then
cd "$HERE/rs"
R="$S/rs"; rm -rf "$R"; mkdir -p "$R"
cfuzz() {  # cfuzz <target> <log 名> <libFuzzer 參數...>
  local t="$1" log="$S/rs-$2.log"; shift 2
  rm -rf "$R/corpus-$t" "$R/art-$t"; mkdir -p "$R/corpus-$t" "$R/art-$t"
  cargo +nightly fuzz run "$t" "$R/corpus-$t" "$@" > "$log" 2>&1
  grep -E '^INFO: Seed|^#[0-9]+\s+(INITED|DONE)' "$log" | head -2
  grep -E '^#[0-9]+\s+(NEW|REDUCE)' "$log" | tail -1
  grep -A1 'panicked at' "$log" | clean
  local f; f=$(ls -t "$R/art-$t"/crash-* 2>/dev/null | head -1)   # 自訂 -artifact_prefix 時 cargo-fuzz 不印輸入，這裡自己印
  [ -n "$f" ] && echo "crash 輸入：$(cd "$HERE/rs" && cargo +nightly fuzz fmt "$t" "$f" 2>&1 | tail -1)"
}

section "R0. 版本、單元測試、build（macOS arm64，預設 -s address）"
cargo +nightly --version; cargo +nightly fuzz --version
cargo test -q 2>&1 | grep 'test result' | head -1
cargo +nightly fuzz build 2>&1 | tail -1

section "R1. parse_amount，-seed=1/2/3，各上限 60 秒"
for s in 1 2 3; do echo "== -seed=$s"; cfuzz parse_amount "amt-$s" fuzz/seeds/parse_amount -- -max_total_time=60 -seed=$s -artifact_prefix="$R/art-parse_amount/"; done
echo "== libFuzzer 輸出的前幾行（-seed=1）"
sed -n '/^INFO: Running with/,/^#[0-9]*\s*NEW/p' "$S/rs-amt-1.log" | clean | head -12

section "R2. parse_line，-seed=1/2/3，各上限 60 秒"
for s in 1 2 3; do echo "== -seed=$s"; cfuzz parse_line "line-$s" fuzz/seeds/parse_line -- -max_total_time=60 -seed=$s -artifact_prefix="$R/art-parse_line/"; done

section "R3. 對照：不給種子，parse_line 跑 60 秒"
for s in 1 2; do echo "== -seed=$s"; cfuzz parse_line "noseed-$s" -- -max_total_time=60 -seed=$s -artifact_prefix="$R/art-parse_line/"; done

section "R4. -fork=2 -ignore_crashes=1：遇到 crash 不停，60 秒後分桶"
cfuzz parse_line fork fuzz/seeds/parse_line -- -max_total_time=60 -seed=1 -fork=2 -ignore_crashes=1 -artifact_prefix="$R/art-parse_line/" >/dev/null
grep -E '^#[0-9]+: cov' "$S/rs-fork.log" | tail -1
echo "crash 檔數：$(ls "$R/art-parse_line" | grep -c '^crash-')"
bash triage.sh parse_line "$R/art-parse_line"

section "R5. tmin 會滑到別的 bug：縮小 crashers/rs 裡的 Multiplication overflowed"
C="$HERE/crashers/rs/parse_line/crash-ad857a50c1b56239fff9dfe0f777ba0b5138c9fb"
cargo +nightly fuzz fmt parse_line "$C" 2>&1 | tail -1
fuzz/target/*/release/parse_line "$C" 2>&1 | grep -A1 'panicked at' | tail -1
cp "$C" "$R/tmin-input"
cargo +nightly fuzz tmin parse_line "$R/tmin-input" -- -artifact_prefix="$R/tmin-" > "$S/rs-tmin.log" 2>&1
grep -E '^CRASH_MIN: failed to minimize beyond' "$S/rs-tmin.log" | clean
M=$(grep -oE "$R/tmin-minimized-from-[0-9a-f]+" "$S/rs-tmin.log" | tail -1)
[ -n "$M" ] && { cargo +nightly fuzz fmt parse_line "$M" 2>&1 | tail -1; fuzz/target/*/release/parse_line "$M" 2>&1 | grep -A1 'panicked at' | tail -1; }
rm -rf "$HERE/rs/fuzz/artifacts"   # cargo-fuzz 即使用了自訂 -artifact_prefix 也會建這個空資料夾
fi

# ---------------------------------------------------------------- Python
if [ "$WHAT" = all ] || [ "$WHAT" = py ]; then
rm -rf "$S/tabsplit" && cp -R "$AV_ROOT/lab/tabsplit" "$S/tabsplit"
export PYTHONPATH="$S/tabsplit/src"
cd "$HERE/py"
pyt() { python -m pytest -p no:cacheprovider -q "$@" 2>&1 | clean; }

section "P0. Atheris 在 PyPI 上的 wheel（查詢日的狀態）"
curl -s https://pypi.org/pypi/atheris/json | python -c '
import json, sys
d = json.load(sys.stdin)["releases"]
for v in ["2.2.2", "2.3.0", "3.0.0", "3.1.0"]:
    tags = sorted({f["filename"].split("-", 2)[2].removesuffix(".whl") for f in d[v] if f["filename"].endswith(".whl")})
    print(v, d[v][0]["upload_time"][:10], "sdist" if any(f["filename"].endswith(".tar.gz") for f in d[v]) else "no-sdist", tags)'

section "P1. 四個 Hypothesis 測試，--hypothesis-seed=0"
pyt --hypothesis-seed=0 test_fuzzlike.py | grep -E 'distinct|^ *\| [A-Za-z.]*(Error|Operation|Overflow)|^ *\|? *line=|amount=|^E +decimal|passed|failed'

section "P2. 只有字元、沒有文法：seed 0..19 各 2000 例"
for s in $(seq 0 19); do pyt --hypothesis-seed=$s test_fuzzlike.py -k "random_text or restricted" | tail -1; done | sed -E 's/ in [0-9.]+s//' | sort | uniq -c

section "P3. 文法產生器：seed 0..9 各自找到哪幾類"
for s in $(seq 0 9); do
  echo "seed $s: $(pyt --hypothesis-seed=$s test_fuzzlike.py -k grammar | grep -oE '^ *\| (AssertionError: (empty|participant)|OverflowError|decimal\.[A-Za-z]+)' | sed -E 's/^ *\| //' | sort | tr '\n' ' ')"
done

section "P4. 第三種預言：時間"
python slow_probe.py 1E9999 1E99999 1E300000 1E999997 1E999998

section "P5. fuzz_one_input：用隨機位元組驅動同一個 Hypothesis 測試（Atheris 的替身）"
python drive_bytes.py 20000

section "P6. agent 寫的 harness（凍結在 lab/runs/ch19）：原版 vs 修好版"
bash "$HERE/evaluate_harness.sh"
fi

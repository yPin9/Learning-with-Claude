#!/usr/bin/env bash
# Ch 28 引用的所有工具輸出都由這支腳本重現。
# 用法：bash ai/agentic_verification/lab/ch28/run.sh
#
# 不呼叫任何 agent（agent 實驗見 agent/agent_experiment.sh；這裡只對凍結的模型重跑 TLC）。
# TLC 用 BFS、單一 worker、-fp 1，輸出是決定性的；p check 固定 --seed 1。
# TLC 的 states/ 與 P 的編譯產物、bug trace 全部放 /tmp/av-scratch/ch28，結束時刪掉 repo 內的 PGenerated/。
# 計時每次不同，只在第 6 節印出，並標明。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
SCRATCH=/tmp/av-scratch/ch28
rm -rf "$SCRATCH" && mkdir -p "$SCRATCH"
bash "$AV_ROOT/lab/tools/home-diff.sh" mark >/dev/null

section() { printf '\n######## %s\n' "$1"; }
# 濾掉路徑、時間戳、隨機選的指紋多項式等每次不同的行
quiet() { grep -v -E "^(Parsing file|Semantic processing|Linting of module|Running breadth-first|Starting\.\.\.|Computing initial states|Finished computing initial|Finished in|Progress\()" | grep -v "^$"; }
# 同上，但保留「初始狀態有幾個」那一行（時間戳已先用 sed 去掉）
quiet_keep_init() { grep -v -E "^(Parsing file|Semantic processing|Linting of module|Running breadth-first|Starting\.\.\.|Computing initial states|Finished in|Progress\()" | grep -v "^$"; }
# tlc <目錄> <cfg> [其他旗標...]
tlc() {
  local dir="$1" cfg="$2"; shift 2
  (cd "$dir" && java -XX:+UseParallelGC -cp "$TLA2TOOLS_JAR" tlc2.TLC -fp 1 -nowarning -noGenerateSpecTE \
     -metadir "$SCRATCH/states/$(basename "$dir")-${cfg%.cfg}" "$@" -config "$cfg" Ledger.tla 2>&1)
}

section "versions"
java -version 2>&1 | head -1
java -cp "$TLA2TOOLS_JAR" tlc2.TLC -help 2>&1 | sed 's/\x1b\[[0-9;]*m//g' | grep -o "Version [0-9.]*" | head -1
p --version 2>&1 | head -1
dotnet --version

T="$HERE/tla"
section "1. v1（讀-改-寫）、不逾時：TLC 找到 lost update"
tlc "$T" v1.cfg -difftrace | quiet

section "2. v1，但模型把「讀」和「寫」合成一步（AtomicRMW = TRUE）：TLC 通過"
tlc "$T" v1_atomic.cfg | quiet

section "3. v2（CAS）、手機不逾時重送：TLC 通過"
tlc "$T" v2_notimeout.cfg | quiet

section "4. v2（CAS）、手機會逾時重送：TLC 找到重複記帳"
tlc "$T" v2.cfg -difftrace | quiet

section "5. v3（CAS + 冪等）：TLC 通過"
tlc "$T" v3.cfg | quiet

section "5b. 非空洞檢查：故意斷言「永遠不會全部完成」，TLC 應該給出一條走到完成的軌跡"
tlc "$T" v3_witness.cfg -difftrace | quiet | grep -E "violated|^State [0-9]+:|distinct states found"

section "6. 狀態爆炸：v3 在不同界限下（計時每次不同）"
S="$SCRATCH/scale"; mkdir -p "$S"; cp "$T/Ledger.tla" "$S/"
scale() { # 名稱 Expenses Workers MaxTries Mode Timeouts [SYMMETRY]
  { echo "SPECIFICATION Spec"; echo "CONSTANTS"; echo "  Expenses = $2"; echo "  Workers = $3"
    echo "  Mode = \"$5\""; echo "  Timeouts = $6"; echo "  AtomicRMW = FALSE"; echo "  MaxTries = $4"
    echo "INVARIANTS TypeOK NoDup AckedIsApplied"; [ -n "${7:-}" ] && echo "SYMMETRY Symm"; } > "$S/$1.cfg"
  printf '%-34s ' "$1"
  tlc "$S" "$1.cfg" | grep -v "^Progress" | grep -E "No error|violated|distinct states found|Finished in" | tr '\n' ' ' \
    | sed -E 's/ states generated,/ generated,/; s/, [0-9]+ states left on queue\.//; s/ at \([^)]*\)//'
  echo
}
scale v3-2exp-2wk-try2 "{a1, b1}" "{w1, w2}" 2 v3 TRUE
scale v3-2exp-2wk-try3 "{a1, b1}" "{w1, w2}" 3 v3 TRUE
scale v3-3exp-2wk-try2 "{a1, b1, c1}" "{w1, w2}" 2 v3 TRUE
scale v3-3exp-3wk-try2 "{a1, b1, c1}" "{w1, w2, w3}" 2 v3 TRUE
scale v3-3exp-3wk-try2-symmetry "{a1, b1, c1}" "{w1, w2, w3}" 2 v3 TRUE sym
scale v1-2exp-1wk-quiet "{a1, b1}" "{w1}" 2 v1 FALSE
scale v1-2exp-1wk-timeouts "{a1, b1}" "{w1}" 2 v1 TRUE

section "7. P：編譯（產物放 /tmp）"
(cd "$HERE/p" && p compile -o "$SCRATCH/pgen" 2>&1 | grep -E "Parsing|Type checking|Code generation|Build succeeded|Compilation succeeded|error")
rm -rf "$HERE/p/PGenerated"   # p compile 即使給了 -o 也會建立這個空目錄
DLL="$SCRATCH/pgen/PChecker/net8.0/Ledger.dll"
p check "$DLL" --list-tests 2>&1 | grep -E "^tc|List of test"

section "7b. P：p check，每個測試最多 1000 個 schedule，--seed 1"
for tc in tcV1Quiet tcV2Quiet tcV2Retry tcV3Retry; do
  echo "== $tc"
  p check "$DLL" -tc "$tc" -s 1000 --seed 1 -o "$SCRATCH/pout/$tc" 2>&1 \
    | grep -E "strategy|found a bug|Found [0-9]+ bug|Explored [0-9]+ schedule|buggy schedules"
  grep -h "ErrorLog" "$SCRATCH/pout/$tc"/BugFinding/*_0_0.txt 2>/dev/null
done

section "7c. P：tcV1Quiet 的 bug trace（只留 send / announce / 隨機選擇）"
grep -h -E "SendLog|AnnounceLog|ErrorLog|RandomLog" "$SCRATCH/pout/tcV1Quiet"/BugFinding/*_0_0.txt \
  | sed -E "s/ in state '[A-Za-z]+'//; s/with payload //; s#$SCRATCH/##g"

section "7d. P：--explore（找到 bug 也不停），1000 個 schedule 裡有幾個違反"
for tc in tcV1Quiet tcV2Retry tcV3Retry; do
  printf '%-10s ' "$tc"
  p check "$DLL" -tc "$tc" -s 1000 --seed 1 --explore -o "$SCRATCH/pexp/$tc" 2>&1 \
    | grep -E "Found [0-9]+ bug|buggy schedules" | sed 's/^\.* *//' | tr '\n' ' '; echo
done

section "8. 凍結的 agent 模型：在 agent 外面重跑 TLC（lab/runs/ch28/）"
for d in haiku-1 haiku-2 haiku-3 opus-1 noretry-haiku-1 noretry-haiku-2 noretry-haiku-3; do
  W="$SCRATCH/agent/$d"; mkdir -p "$W"; cp "$AV_ROOT/lab/runs/ch28/$d"/Ledger.tla "$AV_ROOT/lab/runs/ch28/$d"/Ledger.cfg "$W/"
  printf '%-16s ' "$d"
  tlc "$W" Ledger.cfg | grep -E "No error|is violated|distinct states found|unexpected exception|Attempted to check equality" | tr '\n' ' '
  echo "| CHECK_DEADLOCK: $(grep -E '^CHECK_DEADLOCK' "$W/Ledger.cfg" | awk '{print $2}')"
done

section "8b. noretry-haiku-3：把它自己的 PhoneRetries 開關打開，結果不變"
W="$SCRATCH/agent/noretry-haiku-3"
sed 's/PhoneRetries = FALSE/PhoneRetries = TRUE/' "$W/Ledger.cfg" > "$W/flip.cfg"
grep PhoneRetries "$W/flip.cfg" | grep -v '\\\*'
tlc "$W" flip.cfg | grep -E "No error|is violated|distinct states found"

section "8c. 非空洞檢查：在 agent 的模型外面包一層，斷言「沒有任何手機收到過 ok」"
witness() { # 目錄 手機變數 expense 集合
  cat > "$1/MC.tla" <<EOF
---- MODULE MC ----
EXTENDS Ledger
NoPhoneEverOk == \A e \in $3 : $2[e] # "ok"
====
EOF
  { grep -v -E '^INVARIANT' "$1/Ledger.cfg"; echo "INVARIANT NoPhoneEverOk"; } > "$1/MC.cfg"
  (cd "$1" && java -XX:+UseParallelGC -cp "$TLA2TOOLS_JAR" tlc2.TLC -fp 1 -nowarning -noGenerateSpecTE \
     -metadir "$SCRATCH/states/mc-$(basename "$1")" -config MC.cfg MC.tla 2>&1) \
    | grep -E "No error|is violated|distinct states found|^State [0-9]+:"
}
echo "== noretry-haiku-2"; witness "$SCRATCH/agent/noretry-haiku-2" phone Exp
echo "== noretry-haiku-3"; witness "$SCRATCH/agent/noretry-haiku-3" phoneState Expenses
echo "== noretry-haiku-3 的 PhoneRecv 為什麼永遠不會發生"
grep -n -E "^phoneVars|^PhoneRecv|phoneState' = \[phoneState EXCEPT !\[m" "$SCRATCH/agent/noretry-haiku-3/Ledger.tla"
sed -n '/^PhoneRecv/,/UNCHANGED/p' "$SCRATCH/agent/noretry-haiku-3/Ledger.tla" | tail -1

section "8d. 把 agent 的 CHECK_DEADLOCK FALSE 拿掉：健全的與空的模型都報 deadlock"
for d in noretry-haiku-2 noretry-haiku-3; do
  W="$SCRATCH/agent/$d"
  grep -v -E '^CHECK_DEADLOCK' "$W/Ledger.cfg" > "$W/dl.cfg"
  echo "== $d"
  tlc "$W" dl.cfg | grep -E "Deadlock reached|No error|is violated|^State [0-9]+:|distinct states found"
done

section "9. tabsplit 的 settle 迴圈（TLA+ 翻譯，不是 Python 本身）：B5 版與修正版"
for c in settle_b5 settle_fixed; do
  echo "== $c"
  (cd "$T" && java -XX:+UseParallelGC -cp "$TLA2TOOLS_JAR" tlc2.TLC -fp 1 -nowarning -noGenerateSpecTE \
     -metadir "$SCRATCH/states/$c" -config "$c.cfg" Settle.tla 2>&1) \
    | grep -v "^Computed [0-9]* initial" | sed -E 's/ generated at .*/ generated/' | quiet_keep_init
done

echo "== 把 TLC 的反例（債務人 1,1、債權人 1,1）餵給 tabsplit 原始的 Python settle"
(cd "$SCRATCH" && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$AV_ROOT/lab/tabsplit/src" \
  python -c 'from tabsplit.settle import settle; print(settle({"a": 1, "b": 1, "c": -1, "d": -1}))')

section "home-diff"
bash "$AV_ROOT/lab/tools/home-diff.sh" check
ls "$HERE/tla" "$HERE/p"

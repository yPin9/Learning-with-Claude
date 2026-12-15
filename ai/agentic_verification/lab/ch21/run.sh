#!/usr/bin/env bash
# Ch 21 引用的所有輸出都由這支腳本重現。
# 用法：bash ai/agentic_verification/lab/ch21/run.sh        （全部約 1 分鐘）
#
# 目錄：
#   ic/tabsplit/   tabsplit 副本 + icontract 契約（函式本體一字未改，bug 都還在）
#   dl/tabsplit/   tabsplit 副本 + deal 契約
#   tests_orig/    原版的 10 個範例測試（複製來的，沒改）
#   pbt/           Hypothesis 與 deal.cases：只產生輸入，判對錯全靠契約
# 決定性：Hypothesis 用 derandomize / deal.cases(seed=0)，反例每次相同；第 10 節的計時每次不同。
# Hypothesis 的資料目錄導到 /tmp/av-scratch/ch21/hyp，不寫進 repo。
# 這支腳本不執行任何 git 寫入指令；結尾的保險絲只確認課程 repo 的 HEAD 沒變。
# 很多指令是「故意失敗」的範例，所以不用 set -e。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
SCRATCH=/tmp/av-scratch/ch21
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo none)"
mkdir -p "$SCRATCH"
export HYPOTHESIS_STORAGE_DIRECTORY="$SCRATCH/hyp"
export NO_COLOR=1
ORIG="$AV_ROOT/lab/tabsplit/src"
cd "$HERE"

section() { printf '\n######## %s\n' "$1"; }
clean() { sed -e "s|$AV_ROOT/||g" -e $'s/\x1b\\[[0-9;]*m//g'; }   # 路徑縮短、去掉 ANSI 顏色
pyt() { python -m pytest -q -p no:cacheprovider "$@" 2>&1 | clean; }
# Hypothesis 的輸出很長：只留「哪個測試、哪條契約、哪個輸入」
pbt_summary() {
  grep -E '^_{5,} test_|(ViolationError|ContractError)(:|$)|^(E   |    \| )[^ ].*(Error|Overflow|Invalid).*|^(E   |    \| )?Failing test case|^(E   |    \| )    [a-z_]+=|passed|failed' \
    | grep -vE '_checkers.py|_validators.py|_contracts.py|^FAILED' | sed -E 's/^(E   |    \| )//'
}

section "versions"
python -c "import icontract, deal, hypothesis, sys; print('python', sys.version.split()[0], '| icontract', icontract.__version__, '| deal', deal.__version__, '| hypothesis', hypothesis.__version__)"

section "1. 已知會觸發 bug 的輸入：原版 / icontract / deal"
for v in "$ORIG" ic dl; do PYTHONPATH=$v python demo_catch.py | clean; echo; done

section "2. 違反時的完整訊息"
for v in ic dl; do PYTHONPATH=$v python show_messages.py | clean; done
echo "--- deal 的 raises 契約：原始例外掛在 __cause__"
PYTHONPATH=dl python -c "from tabsplit.money import parse_amount; parse_amount('Infinity', 'USD')" 2>&1 | clean | grep -E '^(OverflowError|The above|deal\.)'

section "3. 契約全開，跑原本的 10 個範例測試"
for v in ic dl; do echo "== $v"; PYTHONPATH=$v pyt tests_orig | tail -1; done

section "4. Hypothesis 產生輸入、契約當 oracle（測試本體沒有 assert）"
for v in ic dl; do echo "== $v"; PYTHONPATH=$v pyt --tb=short pbt/test_contracts_as_oracle.py | pbt_summary; done

section "5. python -m deal test：只靠型別註記產生輸入（每個函式 200 組）"
cd "$HERE/dl"
for f in money allocate parse settle; do
  python -m deal test --count 200 "tabsplit/$f.py" > "$SCRATCH/dealtest_$f.txt" 2>&1; rc=$?
  clean < "$SCRATCH/dealtest_$f.txt" | grep -E 'running|coverage|^ValueError|while generating' ; echo "   exit=$rc"
done
rm -rf "$HERE/dl/tabsplit/__pycache__"
cd "$HERE"

section "6. deal.cases + 自訂策略"
PYTHONPATH=dl pyt --tb=short pbt/test_deal_cases.py | grep -E '^_{5,} test_|^E   (deal\.|OverflowError)|failed|passed' | sed -E 's/^E   //'

section "7. assert 與 python -O"
python show_bytecode.py
for o in "" "-O"; do echo "== python $o"; PYTHONPATH="$ORIG" python $o demo_optimize.py; done
for v in ic dl; do echo "== $v 副本，python -O"; PYTHONPATH=$v python -O demo_catch.py | clean | sed -n '2,9p'; done

section "8. 踩雷實測"
for i in 1 2 3 4; do echo "-- $i"; python pitfalls.py $i 2>&1 | clean; done
echo "-- 4（python -O）"; python -O pitfalls.py 4

section "9. 進階：snapshot / OLD"
PYTHONPATH="$ORIG" python advanced_old.py | clean

section "10. 成本（µs／次，通過路徑；每次執行會不同）"
for v in ic dl; do for o in "" "-O"; do PYTHONPATH=$v python $o bench_cost.py; done; done

section "11. 生產環境開關"
echo "-- 預設";             PYTHONPATH="$ORIG" python prod_toggle.py
echo "-- ICONTRACT_SLOW=1"; ICONTRACT_SLOW=1 PYTHONPATH="$ORIG" python prod_toggle.py
echo "-- ICONTRACT_SLOW=1 + -O"; ICONTRACT_SLOW=1 PYTHONPATH="$ORIG" python -O prod_toggle.py
echo "-- SHADOW_RATE=1.0 + -O"; SHADOW_RATE=1.0 PYTHONPATH="$ORIG" python -O prod_toggle.py 2>&1 | clean

# 收尾：Python 快取不留在 repo；確認課程 repo 的 HEAD 沒被動到
find "$HERE" -name __pycache__ -type d -prune -exec rm -rf {} +
rm -rf "$HERE/.hypothesis"
NOW_HEAD="$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo none)"
[ "$REPO_HEAD" = "$NOW_HEAD" ] && echo "fuse: repo HEAD unchanged" || echo "FUSE BLOWN: repo HEAD changed $REPO_HEAD -> $NOW_HEAD"

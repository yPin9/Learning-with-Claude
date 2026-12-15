#!/usr/bin/env bash
# Ch 22 引用的所有輸出都由這支腳本重現。
# 用法：bash ai/agentic_verification/lab/ch22/run.sh
#
# 決定性：整支腳本的輸出每次都相同（模擬器只用種子化的 PRNG 與模擬時鐘；Hypothesis 用 --hypothesis-seed=0
# 而且不用資料庫）。牆上時間（真實秒數）一律不印。
# 第 7 節故意用不同的 PYTHONHASHSEED 跑兩次，示範決定性外洩；其他各節不固定 PYTHONHASHSEED，
# 正是為了確認「沒有外洩的版本」在任何雜湊種子下都一樣。
# 很多指令是「故意失敗」的範例，所以不用 set -e。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
unset CI   # CI 變數會讓 Hypothesis 自動切到 ci profile（見 Ch 15）
SCRATCH=/tmp/av-scratch/ch22
rm -rf "$SCRATCH" && mkdir -p "$SCRATCH"
export HYPOTHESIS_STORAGE_DIRECTORY="$SCRATCH/hyp"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$HERE/tabsplit/src:$HERE"
cd "$HERE"

section() { printf '\n######## %s\n' "$1"; }
clean() { sed -e "s#$HERE/##g" -e "s#$AV_ROOT#\$AV_ROOT#g"; }
dst() { python dst.py "$@"; }

section "versions"
python --version; python -c "import hypothesis; print('hypothesis', hypothesis.__version__)"

section "1. 一個 seed：v1、沒有故障，seed 1 綠、seed 22 紅"
dst one --version v1 --seed 1
dst one --version v1 --seed 22

section "2. seed 22 的完整軌跡（跑兩次，雜湊相同）"
dst one --version v1 --seed 22 --trace
dst one --version v1 --seed 22 | head -1

section "3. 掃 seed：v1、沒有故障"
dst sweep --version v1 --faults quiet --seeds 0:1000

section "4. 「加一把鎖」：seed 22 綠了，但掃一遍還是紅"
dst one --version v1lock --seed 22
dst sweep --version v1lock --faults quiet --seeds 0:1000
echo "== seed 0：v1 與 v1lock 的軌跡雜湊"
dst one --version v1 --seed 0 | head -1
dst one --version v1lock --seed 0 | head -1
echo "== seed 0、v1lock 的軌跡（節錄前 18 行）"
dst one --version v1lock --seed 0 --trace | head -18
echo "== 改了程式之後，同一個 seed 還是同一個情境嗎？"
python - <<'EOF'
from ledger import run, QUIET
a, b = run(22, "v1", QUIET), run(22, "v1lock", QUIET)
k = next(i for i, (x, y) in enumerate(zip(a.sim.trace, b.sim.trace)) if x != y)
print(f"seed 22：前 {k} 行相同，第 {k + 1} 行開始分岔")
print(f"  v1    : {a.sim.trace[k]}")
print(f"  v1lock: {b.sim.trace[k]}")
print(f"  總事件數 {len(a.sim.trace)} vs {len(b.sim.trace)}；模擬結束時間 {a.sim.now}ms vs {b.sim.now}ms")
EOF

section "5. v2（compare-and-set）：沒有故障全綠，打開丟包就紅；v3（再加冪等）全綠"
for v in v2 v3; do for f in quiet lossy; do dst sweep --version $v --faults $f --seeds 0:1000; done; done
echo "== seed 0、v2、lossy（最小化的軌跡見第 8 節）"
dst one --version v2 --faults lossy --seed 0
echo "== 密集負載（--think 0：兩筆之間不停頓）：不丟包也會重複"
for v in v1 v2 v3; do dst sweep --version $v --faults quiet --think 0 --seeds 0:1000 | head -3; done
dst sweep --version v3 --faults lossy --think 0 --seeds 0:1000
echo "== seed 11、v2、think=0：沒有任何 DROPPED，卻套用兩次"
dst one --version v2 --think 0 --seed 11 --trace | grep -E "conflict|TIMEOUT|DROPPED|^seed|^viol|dup="

section "6. 偵測率 vs 丟包率（每格 1000 個 seed）"
for v in v1 v2 v3; do echo "== $v"; dst rate --version $v --drops 0,0.001,0.01,0.05,0.2 --seeds 0:1000; done
echo "== 故障永不痊癒（until 超過模擬上限 60s）時，v3 的標籤"
python - <<'EOF'
from collections import Counter
from ledger import run
from sim import Faults
for drop in (0.2, 0.8):
    tags = Counter()
    for s in range(1000):
        tags.update(run(s, "v3", Faults(drop=drop, until=10**9)).violations)
    print(f"permanent drop={drop}: {dict(sorted(tags.items())) or 'none'}")
EOF

section "7. 決定性檢查：不同 PYTHONHASHSEED 的兩個行程，指紋要一樣"
for l in "" --leaky; do
  for h in 1 2; do echo "PYTHONHASHSEED=$h $(PYTHONHASHSEED=$h python dst.py fingerprint --version v1 --seeds 0:200 $l)"; done
done
echo "== leaky 版：seed 0..199 裡失敗的 seed"
for h in 1 2; do
  PYTHONHASHSEED=$h python -c "
from ledger import run, QUIET
print('PYTHONHASHSEED=$h', [s for s in range(200) if run(s, 'v1', QUIET, leaky=True).violations])"
done

section "8. Hypothesis 驅動：選擇由 Hypothesis 產生，失敗後縮小"
python -m pytest -p no:cacheprovider -q --hypothesis-seed=0 -W ignore::RuntimeWarning sim_props_test.py 2>&1 \
  | clean | grep -E "^(E  |  *\| )|distinct failures|passed|failed" \
  | grep -vE "^\s*\|?\s*(File|~|\^|check_safety\(|@given|assert |E +assert|\+  where|E +\+  where)" | grep -vE "^E *$" \
  | sed -E 's/ in [0-9.]+s$/ in ...s/'   # 秒數每次不同；記憶體位址那幾行已經濾掉
echo "== 同一個測試裡，模擬器在 Hypothesis 中途喊停時留下沒啟動的協程（RuntimeWarning 的來源）"
cat > "$SCRATCH/probe_test.py" <<'EOF'
from collections import Counter
from hypothesis import given, settings, strategies as st
import sim_props_test as m
from ledger import run, QUIET
seen = Counter()
@settings(database=None, deadline=None, max_examples=300)
@given(rng=st.randoms(use_true_random=False), plan=m.plans, drop=m.drops)
def test_probe(rng, plan, drop):
    try:
        run(rng, "v3", QUIET, plan=plan, drop_set=drop)
    except BaseException as e:
        seen[type(e).__name__] += 1
        raise
def test_report():
    print("\nrun() 內部丟出的例外:", dict(seen))
EOF
(cd "$SCRATCH" && python -m pytest -p no:cacheprovider -q -s --hypothesis-seed=0 -W ignore::RuntimeWarning probe_test.py 2>&1 | grep -E "例外|passed" | sed -E 's/ in [0-9.]+s$/ in ...s/')

section "9. tabsplit：結算規格（B5）與分攤公平性（B1）在模擬裡有沒有出現"
python - <<'EOF'
from collections import Counter
from ledger import LOSSY, QUIET, run
tags = Counter()
for v in ("v1", "v1lock", "v2", "v3"):
    for f in (QUIET, LOSSY):
        for s in range(1000):
            tags.update(run(s, v, f).violations)
print("4 個版本 × 2 種故障 × 1000 個 seed 的標籤總數:", dict(sorted(tags.items())))
EOF
echo "== 同一批負載裡，allocate 違反「同權重最多差 1」（B1）的花費有幾筆？"
python - <<'EOF'
from ledger import make_workload
from sim import Faults, Sim
from tabsplit.allocate import allocate
from tabsplit.money import Money
total = unfair = 0
example = None
for s in range(1000):
    for es in make_workload(Sim(s, Faults()).rng).values():  # 和 run() 用同一個 seed 產生同一批花費
        for e in es:
            total += 1
            sh = [m.minor for m in allocate(Money(e["amount"], "USD"), e["weights"])]
            for w in set(e["weights"]) - {0}:
                g = [x for x, wi in zip(sh, e["weights"]) if wi == w]
                if max(g) - min(g) > 1:
                    unfair += 1
                    example = example or (s, e["amount"], e["weights"], sh)
                    break
print(f"seed 0..999 的 {total} 筆花費裡，{unfair} 筆違反 B1；oracle 標記 0 次。第一筆：seed, amount, weights, shares = {example}")
EOF

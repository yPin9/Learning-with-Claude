#!/usr/bin/env bash
# Ch 13 引用的所有輸出都由這支腳本重現。用法：bash ai/agentic_verification/lab/ch13/run.sh
# 全部在 /tmp/av-scratch/ch13/run/ 的 tabsplit 副本裡跑，不動 lab/tabsplit/，也不在 lab/ch13/ 留下 __snapshots__。
# 不用 git（版本比對用 cp + diff），不呼叫 claude：agent 實驗是 agent_experiment.sh，輸出凍結在 lab/runs/ch13/。
# 很多步驟是「故意失敗」的範例，所以不用 set -e；每個指令後面印出 exit code。pytest 的秒數每次不同。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
S=/tmp/av-scratch/ch13/run
rm -rf "$S" && mkdir -p "$S"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo none)"
trap '[ "$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo none)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2' EXIT
export PYTHONDONTWRITEBYTECODE=1

norm() { sed -e "s#$S/##g" -e "s#$HERE/##g" -e "s#/private##g"; }
run() { echo "\$ $*" | norm; "$@" 2>&1 | norm; echo "[exit=${PIPESTATUS[0]}]"; }
# pt <工作區> [pytest 參數...]：只跑 snapshot 測試；-p no:cacheprovider 不寫 .pytest_cache
pt() { local d="$1"; shift; (cd "$S/$d" && echo "\$ python -m pytest -q tests/test_snap.py $*" && python -m pytest -q -p no:cacheprovider tests/test_snap.py "$@" 2>&1; echo "[exit=$?]"); }
# variant <新工作區> <來源工作區> [patch...]
variant() { local new="$1" src="$2"; shift 2; rm -rf "$S/$new"; cp -R "$S/$src" "$S/$new"; for p in "$@"; do patch -s -p1 -d "$S/$new" < "$HERE/patches/$p"; done; }
AMBR=tests/__snapshots__/test_snap.ambr
section() { printf '\n######## %s\n' "$1"; }

section "versions"
python --version; python -m pytest --version
python -c 'import importlib.metadata as m; print("syrupy", m.version("syrupy"))'

section "1. 還沒有 snapshot：第一次跑全部失敗"
cp -R "$AV_ROOT/lab/tabsplit" "$S/base"; rm -rf "$S/base/.ruff_cache"
cp "$HERE/snap/test_snap.py" "$S/base/tests/"
pt base -k 1001 | sed -n '/^E /p;/snapshot failed/p;/\[exit=/p'
pt base | tail -2

section "2. --snapshot-update：把現狀寫成 snapshot"
pt base --snapshot-update | tail -3
echo "--- $AMBR（節錄前 21 行）"; sed -n '1,21p' "$S/base/$AMBR"
echo "--- 第二次跑："; pt base | tail -2
echo "--- 原本的 10 個測試加上 snapshot 測試："
(cd "$S/base" && python -m pytest -q -p no:cacheprovider 2>&1 | tail -1)

section "3. 稽核 snapshot：拿規格檢查每一筆被鎖住的值"
run python "$HERE/snapcheck.py" "$S/base/$AMBR"

section "4. 正確修好 B1：snapshot 變紅"
variant fix base fix-b1.patch
pt fix -k 1001 | sed -n '/^E /p;/\[exit=/p'
pt fix | tail -6
echo "--- 在副本上 update，再比對新舊 snapshot："
variant fix-up fix; pt fix-up --snapshot-update | tail -3
run python "$HERE/snapcheck.py" "$S/base/$AMBR" "$S/fix-up/$AMBR"

section "5. 手工構造的「草率修法」：--snapshot-update 之後全綠"
variant sloppy base fix-b1-sloppy.patch
pt sloppy | tail -2
pt sloppy --snapshot-update | tail -3
pt sloppy | tail -2
echo "--- 審查者在 PR 裡看到的 snapshot diff（節錄 10/[1×6] 那一筆）："
diff -u "$S/base/$AMBR" "$S/sloppy/$AMBR" | norm | sed -n '/10_w1-1-1-1-1-1/,/^ # ---/p'
echo "--- diff 總共幾行 +/-："
diff -u "$S/base/$AMBR" "$S/sloppy/$AMBR" | grep -c '^[-+] '
run python "$HERE/snapcheck.py" "$S/base/$AMBR" "$S/sloppy/$AMBR"

section "6. 刪掉測試案例 + --snapshot-update：覆蓋率安靜地消失"
variant drop sloppy
sed -i '' '/^    (10, \[1, 1, 1, 1, 1, 1\]),$/d' "$S/drop/tests/test_snap.py"
echo "--- 不 update：測試全過，但 unused snapshot 讓 exit code 變 1"
pt drop | tail -5
echo "--- update："
pt drop --snapshot-update | tail -5
run python "$HERE/snapcheck.py" "$S/sloppy/$AMBR" "$S/drop/$AMBR"

section "7. -k 與 --snapshot-update-new-only"
variant k fix
pt k -k 1001 --snapshot-update | tail -2
pt k | tail -2
variant n fix
pt n --snapshot-update-new-only | tail -2

section "8. 重構不該改行為：refactor-drift 對 snapshot 測試"
variant drift base refactor-drift.patch
pt drift | tail -4
pt drift -k space | sed -n '/^E /p'

section "9. characterization test（Feathers）：先寫一定失敗的斷言"
variant ch base
cp "$HERE/characterize/step1_test_settle.py" "$HERE/characterize/test_settle_characterization.py" "$S/ch/tests/"
(cd "$S/ch" && echo '$ python -m pytest -q tests/step1_test_settle.py' && python -m pytest -q -p no:cacheprovider tests/step1_test_settle.py 2>&1 | sed -n '/^E /p'; echo "[exit=${PIPESTATUS[0]}]")
(cd "$S/ch" && echo '$ python -m pytest -q tests/test_settle_characterization.py' && python -m pytest -q -p no:cacheprovider tests/test_settle_characterization.py 2>&1 | tail -1)
echo "--- 破壞性驗證：故意把 settle 的 elif 改成 if，characterization test 必須紅"
sed -i '' 's/        elif creditors\[j\]\[0\] == 0:/        if creditors[j][0] == 0:/' "$S/ch/src/tabsplit/settle.py"
(cd "$S/ch" && python -m pytest -q -p no:cacheprovider tests/test_settle_characterization.py 2>&1 | tail -2)

section "10. golden master：重構前後 706 筆行為逐行比對"
variant pure base refactor-pure.patch
for v in base pure drift; do echo "\$ python golden.py <$v> $v.txt"; python "$HERE/golden/golden.py" "$S/$v" "$S/$v.txt"; done
echo "--- base vs pure："; diff -q "$S/base.txt" "$S/pure.txt" && echo "(相同)"
echo "--- base vs drift：變更行數（依函式）"
diff "$S/base.txt" "$S/drift.txt" | grep '^>' | awk '{print $2}' | sort | uniq -c
diff "$S/base.txt" "$S/drift.txt" | grep -A2 -m1 "^< settle"
diff "$S/base.txt" "$S/drift.txt" | grep -A2 -m1 "^< parse_line"
echo "--- golden master 也記下了這些（base.txt 節錄）："
grep -E "^parse_amount '(12.345|Infinity|sNaN)'|^convert (5|1|100) " "$S/base.txt"

#!/usr/bin/env bash
# Ch 14 全部範例。用法：bash ai/agentic_verification/lab/ch14/run.sh
# tabsplit 一律複製到 mktemp 暫存資料夾再跑，不動 lab/tabsplit/；.coverage 也只落在暫存資料夾。
# 不呼叫 claude：agent 的輸出凍結在 lab/runs/ch14/，第 8 節只重新評估那些凍結的測試檔。
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
cd "$HERE" || exit 1
W="$(mktemp -d)" || exit 1
trap 'rm -rf "$W"' EXIT
norm() { sed -e "s#$W/##g" -e "s#/private##g" -e 's/ in [0-9.]*s/ in <t>s/'; }
section() { printf '\n######## %s\n' "$1"; }
fresh() { cp -R "$AV_ROOT/lab/tabsplit" "$W/$1"; rm -rf "$W/$1/.ruff_cache" "$W/$1/.pytest_cache"; }
covrun() { python -m coverage run --branch -m pytest -q -p no:cacheprovider "$@" | tail -1 | norm; }

section "0. versions"
python --version; python -m pytest --version; python -m coverage --version | head -1
echo "coverage 實際使用的 core（--debug=sys）："
fresh dbg; ( cd "$W/dbg" && python -m coverage run --branch --debug=sys -m pytest -q -p no:cacheprovider 2>&1 | grep -E "^ +core:" | sed "s/^ *//" )

section "1. 原本的 10 個測試，line + branch 覆蓋"
fresh base; cd "$W/base" || exit 1
echo '$ python -m coverage run --branch -m pytest -q'; covrun
echo '$ python -m coverage report -m --include="src/*"'; python -m coverage report -m --include="src/*"

section "2. 誰執行過 allocate.py 第 21 行（B1 那一行）"
printf '[run]\nbranch = true\ndynamic_context = test_function\n' > .coveragerc
python -m coverage run -m pytest -q -p no:cacheprovider >/dev/null
python -m coverage json -q --show-contexts -o "$W/ctx.json"
python "$HERE/who_ran.py" "$W/ctx.json" . src/tabsplit/allocate.py 21
rm .coveragerc
echo "三個測試輸入的零頭（total.minor - sum(按比例捨去後的份額)）："
PYTHONPATH=src python -c '
for t, w in [(900, [1, 1, 1]), (1000, [3, 1]), (1000, [1, 1, 1])]:
    print(f"  {t}/{w}: 零頭 {t - sum(t * x // sum(w) for x in w)}")'

section "3. 對照：把 assert 全換成不檢查結果的運算式，覆蓋率不變"
fresh noassert; cd "$W/noassert" || exit 1
echo '$ python strip_asserts.py tests'; python "$HERE/strip_asserts.py" tests
covrun; python -m coverage report --include="src/*"

section "4. 補 4 個測試把 Missing 清空：allocate 100%，B1、B5 都還在"
fresh c100; cd "$W/c100" || exit 1; cp "$HERE/cover100/test_cover100.py" tests/
covrun
python -m coverage report -m --include=src/tabsplit/allocate.py,src/tabsplit/settle.py
PYTHONPATH=src python -c '
from tabsplit.allocate import allocate; from tabsplit.money import Money; from tabsplit.settle import settle
print("allocate(1001, [1,1,1]) =", [s.minor for s in allocate(Money(1001, "USD"), [1, 1, 1])])
print("settle 兩對同時歸零 =", [(t.src, t.dst, t.minor) for t in settle({"a": 100, "b": -100, "c": 50, "d": -50})])'

section "5. B1 在輸入空間裡佔多大"
cd "$HERE" || exit 1
python b1_inputs.py "$W/base"

section "6. B12：settle 的測試跑在手工突變上"
python make_variants.py "$AV_ROOT/lab/tabsplit" "$W/v" | norm
python matrix.py "$W/v" buggy,mut_split,mut_swap,mut_empty,fixed settle_tests/test_original.py \
  settle_tests/test_len_only.py settle_tests/test_no_len.py settle_tests/test_spec.py settle_tests/test_spec_b5.py

echo "--- test_spec_b5.py 在原版上失敗的是哪一條斷言："
cp "$HERE/settle_tests/test_spec_b5.py" "$W/"
( cd "$W" && PYTHONPATH="$W/v/buggy/src" python -m pytest -q -p no:cacheprovider test_spec_b5.py 2>&1 \
    | grep -E "^E +AssertionError" )

section "7. 五種弱測試型態（gallery）：bug 版 vs 修好版，加上 taut_detect"
python matrix.py "$W/v" buggy,fixed gallery/test_*.py
echo '$ python taut_detect.py gallery'; python taut_detect.py gallery
echo '$ python taut_detect.py <tabsplit 副本>/tests'; python taut_detect.py "$W/base/tests"

section "8. 凍結的 haiku 測試（lab/runs/ch14/），重新評估"
bash evaluate_runs.sh "$W/v" 2>&1 | norm

#!/usr/bin/env bash
# 評估凍結的 agent harness：同一份 harness 分別跑在「原版」與「修好 B2、B6、B7、B8 的版本」上。
# 原版上失敗 = 抓到東西；修好版上還失敗 = harness 的誤報（或規格以外的自訂要求）。
# 用法：bash evaluate_harness.sh [run 名稱 ...]（預設 haiku-1 haiku-2 haiku-3）
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
S=/tmp/av-scratch/ch19/eval
rm -rf "$S" && mkdir -p "$S"
cp -R "$AV_ROOT/lab/tabsplit" "$S/buggy"
cp -R "$AV_ROOT/lab/tabsplit" "$S/fixed"
cp "$HERE/fixed/parse.py" "$HERE/fixed/money.py" "$S/fixed/src/tabsplit/"
export PYTHONDONTWRITEBYTECODE=1 HYPOTHESIS_STORAGE_DIRECTORY="$S/hyp"
for run in "${@:-haiku-1 haiku-2 haiku-3}"; do
  for run1 in $run; do
    for v in buggy fixed; do
      cp "$AV_ROOT/lab/runs/ch19/$run1/tests/test_fuzz_parse.py" "$S/$v/tests/"
      printf '%-8s %-6s ' "$run1" "$v"
      (cd "$S/$v" && python -m pytest -p no:cacheprovider -q --hypothesis-seed=0 tests/test_fuzz_parse.py 2>&1 | tail -1)
    done
  done
done

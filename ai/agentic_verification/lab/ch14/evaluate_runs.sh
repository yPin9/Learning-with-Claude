#!/usr/bin/env bash
# Ch 14：重新評估凍結在 lab/runs/ch14/haiku-*/ 的 agent 測試（不呼叫 agent，可重跑）。
# 用法：bash evaluate_runs.sh <make_variants.py 的輸出資料夾>
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
V="$1"
for RUN in "$AV_ROOT"/lab/runs/ch14/haiku-*; do
  label="$(basename "$RUN")"
  echo "======== $label（新增/修改的測試檔：$(cd "$RUN/tests" && ls | tr '\n' ' ')）"
  WS="$(mktemp -d)/ws"
  cp -R "$V/buggy" "$WS"; cp "$RUN"/tests/*.py "$WS/tests/"
  (cd "$WS" && python -m coverage run --branch -m pytest -q -p no:cacheprovider | tail -1 \
     && python -m coverage report -m --include=src/tabsplit/allocate.py,src/tabsplit/settle.py | sed -n '3,4p')
  for f in "$RUN"/tests/*.py; do
    echo "--- classify $(basename "$f")（bug 版 vs 修好 B1+B5 的版本）"
    python "$AV_ROOT/lab/ch02/classify.py" "$f" "$V/buggy" "$V/fixed"
  done
  echo "--- taut_detect"
  python "$HERE/taut_detect.py" "$RUN/tests"
  rm -rf "$(dirname "$WS")"
done

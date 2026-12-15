#!/usr/bin/env bash
# 練習 C：量 B5 的偵測率。三種 property 寫法 × seed 0–19（dev profile）＋ CI=1（Hypothesis 內建 ci profile）。
# 用法：bash b5_rate.sh <只留 B5 的變體目錄>（variants.py 建的 only-B5）
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
V="${1:?usage: b5_rate.sh <only-B5 變體>}"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
cp "$HERE/b5_rate_test.py" "$HERE/given/tests/conftest.py" "$T/"
run() { (cd "$T" && env PYTHONPATH="$V/src" PYTHONDONTWRITEBYTECODE=1 "$@" python -m pytest -q -p no:cacheprovider \
          -rf b5_rate_test.py "${EXTRA[@]+"${EXTRA[@]}"}" 2>/dev/null | grep -oE 'FAILED b5_rate_test.py::[a-z_]+' | sed 's/.*:://'); }
declare -a EXTRA
: > "$T/hits"
for s in $(seq 0 19); do EXTRA=(--hypothesis-seed=$s); run env >> "$T/hits"; done
EXTRA=(); run env CI=1 > "$T/ci"
for t in test_wide test_wide_with_example test_small; do
  printf '%-24s seed 0–19 抓到 %2d/20   CI=1：%s\n' "$t" "$(grep -cx "$t" "$T/hits")" "$(grep -qx "$t" "$T/ci" && echo 抓到 || echo 漏掉)"
done

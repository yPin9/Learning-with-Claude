#!/usr/bin/env bash
# Ch 2 全部範例。用法：bash ai/agentic_verification/lab/ch02/run.sh
# tabsplit 一律複製到暫存資料夾再跑，不動 lab/tabsplit/。不會呼叫 claude：agent 的輸出已凍結在 lab/runs/ch02/。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
cd "$HERE"

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir "$WORK/buggy" "$WORK/fixed"
cp -R "$AV_ROOT/lab/tabsplit" "$WORK/buggy/"
cp -R "$AV_ROOT/lab/tabsplit" "$WORK/fixed/"
# 修好版：零頭一人 1 分、從第一個人開始給（和 oracles.py 的 ref_first 相同）
python - "$WORK/fixed/tabsplit/src/tabsplit/allocate.py" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
src = p.read_text()
assert "    shares[0] += remainder\n" in src
p.write_text(src.replace("    shares[0] += remainder\n", "    for i in range(remainder):\n        shares[i] += 1\n"))
PY

echo '$ python oracles.py <tabsplit 副本>'
python oracles.py "$WORK/buggy/tabsplit"

echo
echo '$ python fairness.py'
python fairness.py

echo
echo '$ python snapshot_tests.py <tabsplit 副本> test_snapshot.py'
python snapshot_tests.py "$WORK/buggy/tabsplit" "$WORK/test_snapshot.py"
echo '$ python classify.py test_snapshot.py <bug 版> <修好版>'
python classify.py "$WORK/test_snapshot.py" "$WORK/buggy/tabsplit" "$WORK/fixed/tabsplit"

echo
echo '$ python classify.py ../runs/ch02/test_haiku.py <bug 版> <修好版>'
python classify.py "$AV_ROOT/lab/runs/ch02/test_haiku.py" "$WORK/buggy/tabsplit" "$WORK/fixed/tabsplit"

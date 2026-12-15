#!/usr/bin/env bash
# Ch 1 全部範例。用法：bash ai/agentic_verification/lab/ch01/run.sh
# tabsplit 一律複製到暫存資料夾再跑，不動 lab/tabsplit/。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
cd "$HERE"

echo '$ python pipeline.py'
python pipeline.py

echo
echo '$ python spec_coverage.py <tabsplit 副本>'
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
cp -R "$AV_ROOT/lab/tabsplit" "$WORK/"
python spec_coverage.py "$WORK/tabsplit"

echo
echo '$ git show --shortstat --format= d2d12a3'
git show --shortstat --format= d2d12a3

echo
echo '$ python diff_sizes.py'
python diff_sizes.py

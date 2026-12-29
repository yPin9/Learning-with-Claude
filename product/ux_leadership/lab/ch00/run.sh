#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== doctor"; node ch00/doctor.mjs
echo "== axe 為什麼是 0"; node ch00/axe-zero.mjs
echo "== 三個問題"; node tools/repro-issues.mjs UX-03 UX-05 UX-11
echo "== API：訂一筆、撞一次"
node ch00/api.mjs
echo "== 埠被占用"
node ch00/port-clash.mjs
echo "== 資料可重現"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
uv run --quiet python data/gen_data.py "$T"
for f in "$T"/*.csv; do cmp -s "$f" "data/$(basename "$f")" || { echo "不同：$(basename "$f")"; exit 1; }; done
echo "六份 CSV 和 repo 裡的完全相同"
echo "== lighthouse（數字每次略有不同）"; bash ch00/lighthouse.sh

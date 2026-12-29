#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in photos images release truth readers teeth; do echo "== $s.py"; uv run --quiet python ch41/$s.py; done
echo "== review.py（有兩份該退回，結束碼要是 1）"
rc=0; uv run --quiet python ch41/review.py || rc=$?
[ "$rc" = 1 ] || { echo "review.py 的結束碼是 ${rc}，應該是 1"; exit 1; }
rc=0; uv run --quiet python ch41/review.py ch41/cards/none.json || rc=$?
[ "$rc" = 2 ] || { echo "找不到卡片時的結束碼是 ${rc}，應該是 2"; exit 1; }

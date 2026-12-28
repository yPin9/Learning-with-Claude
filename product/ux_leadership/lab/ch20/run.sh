#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 現行版"; node ch20/lint.mjs app/public || true   # 現行版有問題，lint 以 1 結束是預期的
echo "== 修正版"; node ch20/lint.mjs --render ch20/public
echo "== score.mjs"; node ch20/score.mjs
echo "== cost.py"; uv run --quiet python ch20/cost.py
node tools/repro-issues.mjs UX-15

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in before cost criteria; do uv run --quiet python "ch38/$f.py"; done
# 沒寫「要誰先點頭」的清單不應該算得出來
if out=$(uv run --quiet python ch38/before.py ch38/others_bad.csv 2>&1); then echo "壞清單不該通過"; exit 1; fi
echo "✗ others_bad.csv：${out##*ValueError: }"
if uv run --quiet python ch38/gate.py ch38/plan_v0.md; then echo "第一版不該通過"; exit 1; fi
uv run --quiet python ch38/gate.py ch38/plan_v1.md
uv run --quiet python ch38/break_it.py
uv run --quiet python tools/decision_check.py ch38/decision_terms.md

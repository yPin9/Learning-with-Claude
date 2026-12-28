#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 目標設在哪裡"; uv run --quiet python ch21/target.py
echo "== 檢查目標敘述"; uv run --quiet python ch21/lint_goals.py ch21/goals.json && { echo "應該要有問題"; exit 1; } || true
echo "== 把測試當門檻"; uv run --quiet python ch21/gate.py

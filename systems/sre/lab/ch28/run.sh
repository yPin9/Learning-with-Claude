#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch28.experiment
uv run --quiet python -m ch28.card ch28/cards/ai-off.json
rc=0; uv run --quiet python -m ch28.card ch28/cards/zone-draft.json || rc=$?
[ "$rc" -eq 1 ] || { echo "壞的實驗卡應該以 1 結束，實際 $rc"; exit 1; }

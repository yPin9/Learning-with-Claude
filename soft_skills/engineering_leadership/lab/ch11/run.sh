#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch11/adjusted.py; echo
uv run --quiet python ch11/forced.py; echo
uv run --quiet python ch11/log_check.py ch11/log_good.md
if uv run --quiet python ch11/log_check.py ch11/log_0630.md; then echo "檢查器沒有牙齒：六月三十日的紀錄也通過了"; exit 1; fi
if uv run --quiet python ch11/log_check.py /dev/null >/dev/null; then echo "檢查器沒有牙齒：空檔也通過了"; exit 1; fi
if sed '/2026-05-20/d' ch11/log_good.md | uv run --quiet python ch11/log_check.py /dev/stdin >/dev/null; then echo "檢查器沒有牙齒：刪掉一條事實也通過了"; exit 1; fi
uv run --quiet python tools/decision_check.py ch11/decision_calibration.md

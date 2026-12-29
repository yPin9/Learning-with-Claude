#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch15/timeline.py; echo
uv run --quiet python ch15/risk.py; echo
uv run --quiet python ch15/ledger.py ch15/ledger_good.csv; echo
red() { if uv run --quiet python ch15/ledger.py "$1" > "$2"; then echo "檢查器沒有牙齒：$3"; exit 1; fi; }
red ch15/ledger_bad.csv /dev/stdout "寫滿猜測的表也通過了"; echo
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
head -1 ch15/ledger_good.csv > "$T/a.csv"; red "$T/a.csv" /dev/null "空表也通過了"
sed 's/,2026-07-10$/,/' ch15/ledger_good.csv > "$T/b.csv"; red "$T/b.csv" /dev/null "沒有日期也通過了"
sed 's/計算,1,/計算,,/' ch15/ledger_good.csv > "$T/c.csv"; red "$T/c.csv" /dev/null "沒寫第二個人也通過了"
uv run --quiet python ch15/cost.py

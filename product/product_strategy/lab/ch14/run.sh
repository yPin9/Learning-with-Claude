#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet --locked python "$@"; }
py ch14/migrate.py; py ch14/when.py
py ch14/check_notice.py ch14/notices/good.txt
if py ch14/check_notice.py ch14/notices/bad.txt; then echo "壞的通知竟然通過了"; exit 1; fi

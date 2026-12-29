#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in rules profit before_after mean_n curve group; do echo "== $s.py"; uv run --quiet python ch03/$s.py; done
echo "== rules.py --wrong（故意忘記共變異數，應該變紅）"
if uv run --quiet python ch03/rules.py --wrong; then echo "檢查沒有牙齒"; exit 1; fi

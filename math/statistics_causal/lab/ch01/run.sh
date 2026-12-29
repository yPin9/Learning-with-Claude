#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in claim before worlds compare bigger; do echo "== $s.py"; uv run --quiet python ch01/$s.py; done

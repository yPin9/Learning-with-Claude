#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in four stages leak weak rules; do echo "== $s.py"; uv run --quiet python ch34/$s.py; done

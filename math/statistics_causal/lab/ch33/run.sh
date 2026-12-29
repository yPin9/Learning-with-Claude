#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in look lines window crowd half money width; do echo "== $s.py"; uv run --quiet python ch33/$s.py; done

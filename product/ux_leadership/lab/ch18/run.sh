#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in sus tasks funnel nps; do echo "== $s.py"; uv run --quiet python ch18/$s.py; done

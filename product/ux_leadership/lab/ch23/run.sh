#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in interest rank order wsjf plan; do echo "== $s.py"; uv run --quiet python ch23/$s.py; done

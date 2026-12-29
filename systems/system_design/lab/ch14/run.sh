#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for s in crash dedupe order reconcile; do uv run --quiet python -m "ch14.$s"; done

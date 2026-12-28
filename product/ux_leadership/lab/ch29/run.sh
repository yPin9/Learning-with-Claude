#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 採用率掃描"; node ch29/scan.mjs
echo "== 三年總成本（假設值）"; uv run --quiet python ch29/cost.py

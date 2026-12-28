#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== recognition"; node ch08/recognition.mjs
echo "== attention"; node ch08/attention.mjs
echo "== targets"; node ch08/targets.mjs
echo "== menu"; uv run --quiet python ch08/menu.py
echo "== 客服單"; for id in UX-07 UX-09; do echo "$id $(grep -c ",$id," data/support_tickets.csv) 張"; done

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
lint() { uv run --quiet python ch03/lint_scenarios.py "$@"; }
expect() { local want=$1 rc=0; shift; "$@" || rc=$?; echo "結束碼 $rc"; [ "$rc" = "$want" ]; }
expect 0 lint ch03/scenarios.md
expect 1 lint ch03/bad.md
expect 0 lint ch03/absurd.md
empty=$(mktemp -d); trap 'rm -rf "$empty"' EXIT
echo "# 還沒寫" > "$empty/empty.md"
expect 2 lint "$empty/empty.md"
uv run --quiet python ch03/measure.py

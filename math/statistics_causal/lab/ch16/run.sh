#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
pids=()
for s in repair quiet autopsy; do uv run --quiet python ch16/$s.py > "$tmp/$s" & pids+=($!); done
for s in chi threshold cut trigger bounds; do echo "== $s.py"; uv run --quiet python ch16/$s.py; done
for p in "${pids[@]}"; do wait "$p"; done
for s in repair quiet autopsy; do echo "== $s.py"; cat "$tmp/$s"; done

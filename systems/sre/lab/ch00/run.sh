#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
bash ch00/doctor.sh
uv run --quiet python data/gen_data.py --check > "$tmp/data" 2>&1 & p1=$!
uv run --quiet python -m ch00.virtual_time > "$tmp/vt" 2>&1 & p2=$!
uv run --quiet python -m tests.selftest > "$tmp/self" 2>&1 & p3=$!
uv run --quiet python -m ch00.first_service
rc=0
wait $p2 || rc=1; cat "$tmp/vt"
wait $p3 || rc=1; tail -3 "$tmp/self"
wait $p1 || rc=1; cat "$tmp/data"
exit $rc

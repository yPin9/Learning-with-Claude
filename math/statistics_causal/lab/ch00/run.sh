#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --quiet python tests/check_est.py > "$tmp/check" & a=$!
uv run --quiet python tests/check_est.py --teeth bh km > "$tmp/teeth" & b=$!
for s in doctor first sealed peek_factory loops; do echo "== $s.py"; uv run --quiet python ch00/$s.py; done
wait $a && ok=0 || ok=1; echo "== check_est.py"; cat "$tmp/check"
wait $b && ko=0 || ko=1; echo "== check_est.py --teeth bh km"; cat "$tmp/teeth"
exit $((ok + ko))

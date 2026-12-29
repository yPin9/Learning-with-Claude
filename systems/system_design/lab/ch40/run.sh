#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=$(mktemp -d); trap 'rm -rf "$out"' EXIT
one() { uv run --quiet python -m "ch40.$1" > "$out/$1" 2>&1; }

one hold & a=$!; one cache & b=$!; one codes & c=$!      # 三支比較久的一起跑
one race; one door
bad=0; for p in $a $b $c; do wait "$p" || bad=1; done
for f in race hold door codes cache; do cat "$out/$f"; echo; done
exit $bad

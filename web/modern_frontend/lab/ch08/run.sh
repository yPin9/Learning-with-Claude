#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node ch06/lens.ts ch08
for f in pick infer limits bus; do echo "-- $f.ts"; node "ch08/$f.ts"; done

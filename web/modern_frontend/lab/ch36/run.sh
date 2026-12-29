#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch36
echo "-- layers.ts"; node ch36/layers.ts
echo "-- styles.ts"; node ch36/styles.ts
echo "-- css.ts"; node ch36/css.ts

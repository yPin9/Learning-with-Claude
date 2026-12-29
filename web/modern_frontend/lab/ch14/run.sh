#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch14
node ch14/fuzz.ts
node ch14/hooks.ts
node ch14/latency.ts

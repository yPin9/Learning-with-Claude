#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch45
node ch45/compare.ts
node ch45/traps.ts
node ch45/exit.ts

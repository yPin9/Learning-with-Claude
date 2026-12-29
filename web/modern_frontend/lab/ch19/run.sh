#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch19
node tools/typecheck.ts ch19/app
node ch19/cascade.ts
node ch19/order.ts
node ch19/runtime.ts
node ch19/board.ts

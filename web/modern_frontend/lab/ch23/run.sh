#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch23
node tools/typecheck.ts ch23/app
node ch23/jam.ts
node ch23/list.ts
node ch23/board.ts

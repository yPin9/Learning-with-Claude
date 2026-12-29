#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch13
node ch13/fuzz.ts
node ch13/ops.ts
node ch13/identity.ts
node tools/repro.ts FE-03

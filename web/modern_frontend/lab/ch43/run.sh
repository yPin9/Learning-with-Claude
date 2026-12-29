#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch43
node ch43/boundary.ts
node ch43/workspace.ts
node ch43/micro.ts

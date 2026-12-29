#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch44
node ch44/peers.ts react vite typescript
node ch44/old-config.ts
node ch44/codemod/run.ts
node ch44/migrate.ts
node ch44/rollout.ts
node ch44/ratchet.ts

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p ch24
node tools/typecheck.ts ch24/app
node ch24/zones.ts
node ch24/intl.ts
node ch24/messages.ts
node ch24/layout.ts
node tools/repro.ts FE-12 --overlay ch24/app

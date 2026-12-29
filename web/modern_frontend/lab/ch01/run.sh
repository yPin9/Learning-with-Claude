#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node ch01/journey.ts
node ch01/stale.ts
node ch01/size.ts
node tools/repro.ts FE-01 FE-06 FE-09 FE-12

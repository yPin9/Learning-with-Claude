#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node ch06/lens.ts ch20
node ch20/cost.ts
node ch20/combos.ts
node ch20/behave.ts

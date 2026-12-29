#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node ch06/lens.ts ch06
node ch06/matrix.ts
echo "-- shape.ts"; node ch06/shape.ts
echo "-- unsound.ts"; node ch06/unsound.ts

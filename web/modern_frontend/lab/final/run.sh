#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node node_modules/typescript/bin/tsc -p final
echo "-- gate.ts（起點，預期失敗）"
if node final/gate.ts final/starter --hurry; then echo "起點不該通過"; exit 1; fi
echo "-- gate.ts（解答）"; node final/gate.ts final/solution
echo "-- gate.ts --only 大小（只跑一關，預期失敗）"
if node final/gate.ts final/solution --only 大小; then echo "只跑一關不該通過"; exit 1; fi
echo "-- teeth.ts --quick"; node final/teeth.ts --quick

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node ch04/closure.ts
node ch04/values.ts
node ch04/store.ts
node ch04/fetch.ts
node ch04/lost.ts
node ch04/using.ts

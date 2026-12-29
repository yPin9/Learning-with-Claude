#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node ch05/node.ts
node ch05/web.ts
node ch05/interop.ts
node ch05/packages.ts

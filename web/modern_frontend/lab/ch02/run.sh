#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node ch02/scripts.ts
node ch02/scanner.ts
node ch02/pipeline.ts
node ch02/thrash.ts
node ch02/visibility.ts
node ch02/board.ts

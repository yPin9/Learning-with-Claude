#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
node ch03/order.ts
node ch03/block.ts
node ch03/worker.ts

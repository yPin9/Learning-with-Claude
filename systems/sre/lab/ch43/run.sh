#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch43.prr
for f in ai-chat group-order gate; do
  rc=0; uv run --quiet python -m ch43.prr "ch43/services/$f.json" || rc=$?
  test "$rc" = 1                      # 這三份本來就不該過；過了代表檢查器壞了
done
uv run --quiet python -m ch43.prr ch43/services/group-order-ready.json --today 2027-04-23
uv run --quiet python -m ch43.mutate

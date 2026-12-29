#!/usr/bin/env bash
# 需要 docker、kind、kubectl，沒有就以 77 結束（沒有測，不是通過）。約 170 秒。
set -euo pipefail
cd "$(dirname "$0")/.."
bash tools/need-cluster.sh || exit $?
trap 'bash cluster/down.sh sre-ch38' EXIT
bash cluster/up.sh sre-ch38
PYTHONUNBUFFERED=1 uv run --quiet python -m ch38.live

#!/usr/bin/env bash
# 需要 docker、kind、kubectl，沒有就以 77 結束（沒有測，不是通過）。約 170～240 秒，看機器忙不忙。
set -euo pipefail
cd "$(dirname "$0")/.."
bash tools/need-cluster.sh || exit $?
trap 'bash cluster/down.sh sre-ch39' EXIT
bash cluster/up.sh sre-ch39
PYTHONUNBUFFERED=1 uv run --quiet python -m ch39.live

#!/usr/bin/env bash
# 第一支不需要叢集。後面需要 docker、kind、kubectl，沒有就以 77 結束（沒有測，不是通過）。約三到四分鐘，其中一分鐘在等叢集承認節點不見了。
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch40.wave
bash tools/need-cluster.sh || exit $?
trap 'bash cluster/down.sh sre-ch40' EXIT
bash cluster/up.sh sre-ch40
PYTHONUNBUFFERED=1 uv run --quiet python -m ch40.live

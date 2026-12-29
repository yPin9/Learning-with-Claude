#!/usr/bin/env bash
# 前半不需要叢集，會先印完；後半需要 docker、kind、kubectl，沒有就以 77 結束（沒有測）。約 150 秒。
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch36.mini
bash tools/need-cluster.sh || exit $?
trap 'bash cluster/down.sh sre-ch36' EXIT
bash cluster/up.sh sre-ch36
PYTHONUNBUFFERED=1 uv run --quiet python -m ch36.live

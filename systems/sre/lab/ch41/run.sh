#!/usr/bin/env bash
# 前兩支不需要叢集。後面會建一座 1.36 的叢集、原地升到 1.37；沒有 docker、kind、kubectl 就以 77 結束（沒有測，不是通過）。
# 第一次會下載 1.36 的節點映像檔，約 355 MB。之後整支約四分鐘。
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch41.skew
uv run --quiet python -m ch41.scan 1.37 ch41/app/*.yaml cluster/order.yaml && { echo "預期會抓到舊的 API，卻沒有" >&2; exit 1; } || [ $? -eq 1 ]
bash tools/need-cluster.sh || exit $?
trap 'docker rm -fv sre-ch41-source >/dev/null 2>&1 || true; bash cluster/down.sh sre-ch41' EXIT
KIND_IMAGE=$(uv run --quiet python -c 'from ch41.move import IMAGES; print(IMAGES["1.36"])') bash cluster/up.sh sre-ch41
PYTHONUNBUFFERED=1 uv run --quiet python -m ch41.inplace

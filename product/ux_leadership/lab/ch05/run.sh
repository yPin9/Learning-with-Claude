#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
echo "[工作坊版本，預期失敗]"
if py ch05/check_models.py ch05/draft/persona-v0.md; then echo "應該要失敗卻通過了"; exit 1; fi
echo "[定稿的三份模型]"
py ch05/check_models.py ch05/models/persona-proxy.md ch05/models/jobs.md ch05/models/journey-proxy.md
echo "[情緒曲線]"; py ch05/curve.py
echo "[代訂的資料模型]"; node ch05/proxy.mjs
echo "[先佔的影響，參數是假設]"; py ch05/hoarding.py

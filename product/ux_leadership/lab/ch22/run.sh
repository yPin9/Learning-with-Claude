#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
must_fail() { "$@" && { echo "應該要有問題"; exit 1; } || true; }
echo "== 直著切"; uv run --quiet python ch22/storymap.py
echo "== 照技術層切"; must_fail uv run --quiet python ch22/storymap.py --quiet --cut layer
echo "== 照流程步驟切"; must_fail uv run --quiet python ch22/storymap.py --quiet --cut step
echo "== 忘了轉告別人"; must_fail uv run --quiet python ch22/storymap.py --quiet --without S13
echo "== 第一版的流程，只畫順利的路"; must_fail node ch11/lint_flow.mjs ch22/flows/r1-happy.json
echo "== 第一版的流程，補上簡單的出口"; node ch11/lint_flow.mjs ch22/flows/r1.json
echo "== 套到現行 app 上走一次"; node ch22/r1.mjs

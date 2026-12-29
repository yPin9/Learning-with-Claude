#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 出錯之後（合成資料）"; uv run --quiet python ch11/conflict.py
echo "== 舊流程"; node ch11/lint_flow.mjs ch11/flows/old.json && { echo "應該要有問題"; exit 1; } || true
echo "== 流程圖和 app 一致嗎"; node ch11/walk_old.mjs
echo "== 新流程草稿"; node ch11/lint_flow.mjs ch11/flows/draft.json && { echo "應該要有問題"; exit 1; } || true
echo "== 新流程"; node ch11/lint_flow.mjs ch11/flows/new.json
echo "== 替代時段"; node ch11/slots_demo.mjs

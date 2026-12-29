#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pids=()
for s in salt exposure rollout alert; do uv run --quiet python ch33/$s.py > "$T/$s" & pids+=($!); done
echo "== 分桶"; node ch33/buckets.mjs
for p in "${pids[@]}"; do wait "$p"; done
echo "== 同一把鹽"; cat "$T/salt"
echo "== 曝光"; cat "$T/exposure"
echo "== 逐步放量"; cat "$T/rollout"
echo "== 關閉開關"; node ch33/kill.mjs
echo "== RUM"; node ch33/rum.mjs
echo "== 告警"; cat "$T/alert"
echo "== flag 健檢"; if node ch33/lint_flags.mjs; then echo "登記表裡故意放了問題，應該要被抓到"; exit 1; fi

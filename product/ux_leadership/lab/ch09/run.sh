#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 證據"; node tools/repro-issues.mjs UX-02 UX-07 UX-16 UX-18
echo "== 送出中狀態"; node ch09/status.mjs

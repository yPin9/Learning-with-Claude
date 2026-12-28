#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 三份示範頁，跑前面章節的檢查"; node ch37/audit.mjs
echo "== 新規則 facts.mjs：先確認 v2 本身是乾淨的"; node ch37/facts.mjs --public ch13/public
echo "== 設計系統當護欄"; node ch37/guardrail.mjs
echo "== 評審抽樣（假設值）"; uv run --quiet python ch37/sampling.py

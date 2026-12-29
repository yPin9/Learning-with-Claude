#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch31.expand_contract
want() { local code=$1 rc=0; shift; "$@" || rc=$?; [ "$rc" -eq "$code" ] || { echo "預期結束碼 ${code}，得到 ${rc}：$*" >&2; exit 1; }; }
want 1 uv run --quiet python -m ch31.preflight ch31/plans/draft.json
want 0 uv run --quiet python -m ch31.preflight ch31/plans/pay-state.json
want 2 uv run --quiet python -m ch31.preflight ch31/plans/no-such.json > /dev/null
uv run --quiet python -m ch31.pg_change      # 沒有 Docker 時以 77 結束（前面照常印，這一段沒有測）

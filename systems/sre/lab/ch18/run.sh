#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
uv run --quiet python -m ch11.board old
uv run --quiet python -m ch18.foresight
uv run --quiet python -m ch18.other_onsales
uv run --quiet python -m ch18.lint_postmortem
uv run --quiet python -m ch18.triggers
rc=0; uv run --quiet python -m ch18.lint_postmortem "$tmp/no-such.md" >/dev/null || rc=$?
[ "$rc" -eq 2 ] || { echo "檔案不存在應該回 2，得到 $rc" >&2; exit 1; }
rc=0; uv run --quiet python -m ch18.lint_postmortem ch18/template.md >/dev/null || rc=$?
[ "$rc" -eq 1 ] || { echo "空白模板應該回 1，得到 $rc" >&2; exit 1; }

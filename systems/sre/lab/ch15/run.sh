#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch15.read_chat
want() { local code=$1 rc=0; shift; uv run --quiet python -m ch15.record "$@" || rc=$?
  if [ "$rc" != "$code" ]; then echo "預期結束碼 ${code}，得到 ${rc}：$*" >&2; exit 1; fi; }
want 1 ch15/actual.md
want 0 ch15/managed.md --now 12:22
want 1 ch15/managed.md --now 12:31
want 1 ch15/template.md

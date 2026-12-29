#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
py() { uv run --quiet python "$@"; }
must_fail() { if "$@"; then echo "檢查器沒有牙齒：$*"; exit 1; fi; }
py ch13/tenure.py; echo
py ch13/ladder_check.py ch13/ladder_good.md
must_fail py ch13/ladder_check.py ch13/ladder_vague.md
must_fail py ch13/ladder_check.py /dev/null >/dev/null
echo
must_fail py ch13/packet_check.py ch13/packet_jiaying.md ch13/ladder_good.md
must_fail py ch13/packet_check.py /dev/null ch13/ladder_good.md 2>/dev/null

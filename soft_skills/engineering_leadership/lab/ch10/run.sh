#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in activity decompose leniency; do uv run --quiet python "ch10/$f.py"; echo; done
uv run --quiet python ch10/evidence_check.py ch10/review_good.md
if uv run --quiet python ch10/evidence_check.py ch10/review_vague.md; then echo "檢查器沒有牙齒：空泛的考績也通過了"; exit 1; fi
if uv run --quiet python ch10/evidence_check.py ch10/review_recent.md; then echo "檢查器沒有牙齒：只有最後一個月的考績也通過了"; exit 1; fi
if uv run --quiet python ch10/evidence_check.py /dev/null >/dev/null; then echo "檢查器沒有牙齒：空檔也通過了"; exit 1; fi

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
P="uv run --quiet --locked python"
$P ch38/two_rulers.py
if $P ch38/check_board.py ch38/drafts/v0.md; then echo "檢查沒有牙齒：第一稿也通過了"; exit 1; fi
if $P ch38/check_board.py ch38/drafts/nothing.md; then echo "檢查沒有牙齒：不存在的檔案也通過了"; exit 1; fi
$P ch38/check_board.py ch38/drafts/board.md
$P ch38/check_board.py --show ch38/drafts/board.md
$P ch38/check_board.py --numbers ch38/drafts/qa.md
$P ch38/check_board.py --numbers --show ch38/drafts/qa.md
$P ch38/teeth.py

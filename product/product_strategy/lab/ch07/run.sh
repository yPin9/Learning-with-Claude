#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
P="uv run --quiet --locked python"
# 第一份稿必須不通過；通過了代表檢查壞了
if $P ch07/check_positioning.py 連鎖=ch07/drafts/bad.csv; then echo "壞的定位稿竟然通過"; exit 1; fi
$P ch07/check_positioning.py 單店=ch07/drafts/single.csv 連鎖=ch07/drafts/chain.csv 診所=ch07/drafts/clinic.csv
$P ch07/compare.py
$P ch07/stores.py
$P ch07/audience.py
# 沒有給稿子、空的稿子都要失敗
if $P ch07/check_positioning.py >/dev/null 2>&1; then echo "沒給稿子竟然通過"; exit 1; fi
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
head -1 ch07/drafts/chain.csv > "$T/empty.csv"
if $P ch07/check_positioning.py 連鎖="$T/empty.csv" >/dev/null 2>&1; then echo "空的稿子竟然通過"; exit 1; fi

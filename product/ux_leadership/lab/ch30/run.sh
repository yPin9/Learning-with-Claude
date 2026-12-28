#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 修正前後"; node ch30/measure.mjs ch13/public ch30/public
echo "== 同樣 300 ms 的工作，四種安排"; node ch30/strategies.mjs
echo "== Lighthouse 看修正前的頁面"; node ch30/lighthouse.mjs ch13/public

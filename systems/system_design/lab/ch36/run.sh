#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
want() { local w=$1 rc=0; shift; "$@" || rc=$?; [ "$rc" = "$w" ] || { echo "結束碼應為 ${w}，拿到 $rc"; exit 1; }; echo "結束碼 $rc"; }

echo "--- facts"; py ch36/facts.py
echo "--- newcomer"; py ch36/newcomer.py
echo "--- standard"; py ch36/standard.py
echo "--- leave"; py ch36/leave.py
echo "--- popular"; want 1 py -m ch36.radar --today 2027-01-04 ch36/popular.csv
echo "--- radar"; want 0 py -m ch36.radar --today 2027-01-04 ch36/radar.csv --board
echo "--- march"; want 1 py -m ch36.radar --today 2027-03-01 ch36/radar.csv
echo "--- hollow"; want 0 py -m ch36.radar --today 2027-01-04 ch36/hollow.csv
echo "--- missing"; want 2 py -m ch36.radar --today 2027-01-04 ch36/nothing.csv
echo "--- teeth"; py ch36/teeth.py
if [ -f ch36/mine.csv ]; then echo "--- mine"; py -m ch36.radar --today 2027-01-04 ch36/mine.csv --board; fi

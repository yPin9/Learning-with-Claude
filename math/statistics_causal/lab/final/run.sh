#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
py() { uv run --quiet python "$@"; }
want() { local rc=0; py final/check.py "$2" > "$tmp/out" 2>&1 || rc=$?; [ "$rc" = "$1" ] || { cat "$tmp/out"; echo "check.py $2 的結束碼是 ${rc}，應該是 $1"; exit 1; }; }
made() { cp -r "final/$1" "$tmp/$1"; rm -rf "$tmp/$1/out"; py final/pipe.py lock "$tmp/$1"; py final/pipe.py build "$tmp/$1" > "$tmp/$1.txt"; }

py final/reveal.py > "$tmp/reveal" & r=$!
py final/teeth.py > "$tmp/teeth" & t=$!
echo "== case.py"; py final/case.py --csv "$tmp/csv"
[ "$(ls "$tmp/csv" | wc -l | tr -d ' ')" = 5 ] || { echo "CSV 沒有存滿五份"; exit 1; }
echo "== claim.py"; py final/claim.py
echo "== pipe.py lock、build、verify（示範）"; made solution; cat "$tmp/solution.txt"; py final/pipe.py verify "$tmp/solution"
echo "== check.py（示範 0、爛決策也是 0、空白 1、沒有檔案 2）"
want 0 "$tmp/solution"; cat "$tmp/out"; cat "$tmp/solution/out/memo.md"
made bad > /dev/null; want 0 "$tmp/bad"; tail -1 "$tmp/out"; cat "$tmp/bad/out/memo.md"
echo "== check.py --plan"; py final/check.py "$tmp/solution" --plan | tail -1; rc=0; py final/check.py final/starter --plan > "$tmp/out" || rc=$?; [ $rc = 1 ]; head -3 "$tmp/out"
want 1 final/starter; cat "$tmp/out"
want 2 final/nowhere; cat "$tmp/out"
echo "== solution/wait.py"; py final/solution/wait.py
wait $t || { cat "$tmp/teeth"; exit 1; }; echo "== teeth.py"; cat "$tmp/teeth"
wait $r; echo "== reveal.py"; cat "$tmp/reveal"

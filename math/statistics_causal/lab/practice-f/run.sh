#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
py() { uv run --quiet python "$@"; }
want() { local rc=0; py practice-f/check.py "$2" > "$tmp/out" 2>&1 || rc=$?; [ "$rc" = "$1" ] || { cat "$tmp/out"; echo "check.py $2 的結束碼是 ${rc}，應該是 $1"; exit 1; }; }

echo "== case.py"; py practice-f/case.py --csv "$tmp/csv" | grep -v "存到"
[ "$(ls "$tmp/csv" | wc -l | tr -d ' ')" = 3 ] || { echo "CSV 沒有存滿三份"; exit 1; }
for f in a_ride b_call c_locker; do
  echo "== reports/$f.py"; py practice-f/reports/$f.py | tee "$tmp/$f"
  awk '/^```/{f=!f; next} f' practice-f/reports/$f.md > "$tmp/$f.said"
  [ -s "$tmp/$f.said" ] || { echo "$f.md 沒有貼結果"; exit 1; }
  while IFS= read -r line; do grep -Fxq -- "$line" "$tmp/$f" || { echo "$f.md 的數字和程式不一致：$line"; exit 1; }; done < "$tmp/$f.said"
done
echo "== tone.py"; py practice-f/tone.py
echo "== solution/recalc.py"; py practice-f/solution/recalc.py
echo "== check.py（示範解答 0、空白 1、沒有檔案 2）"
want 1 practice-f/starter; cat "$tmp/out"
want 2 practice-f/nowhere; cat "$tmp/out"
want 0 practice-f/solution; cat "$tmp/out"
echo "== review.py"; py ch41/review.py practice-f/solution/a.json practice-f/solution/b.json practice-f/solution/c.json || [ $? = 1 ]
echo "== teeth.py"; py practice-f/teeth.py
echo "== reveal.py"; py practice-f/reveal.py

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
py() { PYTHONDONTWRITEBYTECODE=1 uv run --quiet python "$@"; }
want() { local code=$1 rc=0; shift; "$@" || rc=$?; [ "$rc" -eq "$code" ] || { echo "預期結束碼 ${code}，得到 ${rc}：$*" >&2; exit 1; }; }
py practice-d/real.py > "$tmp/real" 2>&1 & real=$!                  # 大多在等，和模擬一起跑
want 0 py practice-d/score.py practice-d/solution
want 0 py practice-d/score.py practice-d/machines
want 1 py practice-d/score.py practice-d/blank
want 1 py practice-d/score.py practice-d/broken
want 2 py practice-d/score.py practice-d/no-such-folder
py practice-d/mutate.py
wait "$real" || { cat "$tmp/real"; exit 1; }
cat "$tmp/real"
grep -q "二月的設定.*買不到" "$tmp/real" && grep -q "參考解答.*都買到" "$tmp/real" || { echo "真的服務和模擬的結論不一致" >&2; exit 1; }

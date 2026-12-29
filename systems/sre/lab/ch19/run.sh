#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
want() { local code=$1 rc=0; shift; "$@" || rc=$?; [ "$rc" -eq "$code" ] || { echo "預期結束碼 ${code}，得到 ${rc}：$*" >&2; exit 1; }; }
uv run --quiet python -m ch19.actions
uv run --quiet python -m ch19.mttr_noise
want 0 uv run --quiet python -m ch19.triage
echo "[弄壞它]"
sed 's/^A-01,做,詠晴/A-01,做,立安/' ch19/triage.csv > "$tmp/three.csv"
want 1 uv run --quiet python -m ch19.triage "$tmp/three.csv" | grep 有問題
grep -v '^A-37' ch19/triage.csv > "$tmp/missing.csv"
want 1 uv run --quiet python -m ch19.triage "$tmp/missing.csv" | grep 有問題
sed 's/^A-24,做/A-24,排隊/' ch19/triage.csv > "$tmp/merge.csv"
want 1 uv run --quiet python -m ch19.triage "$tmp/merge.csv" | grep 有問題
sed 's/^A-25,關閉,思妤/A-25,關閉,立安/' ch19/triage.csv > "$tmp/sign.csv"
want 1 uv run --quiet python -m ch19.triage "$tmp/sign.csv" | grep 有問題
head -1 ch19/triage.csv > "$tmp/empty.csv"
want 2 uv run --quiet python -m ch19.triage "$tmp/empty.csv"

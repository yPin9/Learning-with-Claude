#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
py() { PYTHONDONTWRITEBYTECODE=1 uv run --quiet python "$@"; }
want() { local code=$1 rc=0; shift; "$@" || rc=$?; [ "$rc" -eq "$code" ] || { echo "預期結束碼 ${code}，得到 ${rc}：$*" >&2; exit 1; }; }
py practice-e/naive.py
want 1 py -m ch31.preflight practice-e/ticket.json
py practice-e/solution/evidence.py
for who in "solution second" "another first"; do                    # 兩份立場相反的作答都要通過
  set -- $who
  want 0 py practice-e/scene.py "$tmp/$1" > /dev/null
  cp practice-e/"$1"/*.json "$tmp/$1/"
  py practice-e/solution/restore.py "$tmp/$1" "$2"
  want 0 py practice-e/check.py "$tmp/$1"
done
want 1 py practice-e/scene.py "$tmp/solution" 2> /dev/null          # 不能蓋掉做到一半的作答
want 0 py practice-e/scene.py "$tmp/new" > /dev/null
want 1 py practice-e/check.py "$tmp/new"                             # 空白作答要失敗
want 2 py practice-e/check.py "$tmp/no-such-folder" > /dev/null
py practice-e/mutate.py

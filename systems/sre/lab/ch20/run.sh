#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
want() { local code=$1 rc=0; shift; "$@" || rc=$?; [ "$rc" -eq "$code" ] || { echo "預期結束碼 ${code}，得到 ${rc}：$*" >&2; exit 1; }; }
go() { uv run --quiet python -m ch20.run_steps "$@"; }
want 1 go ch20/draft.md
want 0 go ch20/runbook.md
want 0 go ch20/runbook.md --practice
want 0 go ch20/runbook.md --practice --twice
for c in renamed moved paid seat-broken; do want 1 go ch20/runbook.md --practice --change "$c"; done
echo "[把手冊改壞，要抓得到]"
sed 's/percent=10"/minus=90"/' ch20/runbook.md > "$tmp/minus.md"
want 0 go "$tmp/minus.md" --practice | tail -1
want 1 go "$tmp/minus.md" --practice --twice | tail -2
sed 's/上次照做：2027-03-24/上次照做：2026-11-02/' ch20/runbook.md > "$tmp/old.md"
want 1 go "$tmp/old.md" | tail -1
sed 's|^curl -sS "$OPS/queue"$|rm -rf ./logs|' ch20/runbook.md > "$tmp/rm.md"
want 1 go "$tmp/rm.md" --practice | tail -1
want 2 go ch20/no-such.md > /dev/null
uv run --quiet python -m ch20.wait_rule

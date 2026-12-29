#!/usr/bin/env bash
# 先檢查檢查器（不需要叢集），再把初始版、兩份寫法不同的解答放上同一座叢集。
# 沒有 docker、kind、kubectl 時以 77 結束（沒有測，不是通過）。約四分鐘。
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python practice-f/selftest.py
bash tools/need-cluster.sh || exit $?
trap 'bash cluster/down.sh sre-practice-f' EXIT
bash cluster/up.sh sre-practice-f
rc=0; uv run --quiet python practice-f/check.py practice-f/start/app.yaml practice-f/solution/app.yaml practice-f/another/app.yaml > "${TMPDIR:-/tmp}/practice-f.$$" || rc=$?
cat "${TMPDIR:-/tmp}/practice-f.$$"; got=$(grep -c '^PASS' "${TMPDIR:-/tmp}/practice-f.$$" || true); rm -f "${TMPDIR:-/tmp}/practice-f.$$"
[ "$rc" -eq 1 ] && [ "$got" -eq 2 ] || { echo "預期初始版失敗、兩份解答通過；結束碼 ${rc}，通過 ${got} 份" >&2; exit 1; }

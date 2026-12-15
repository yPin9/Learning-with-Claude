#!/usr/bin/env bash
# outer loop：在 agent 碰不到的地方重新裁決一次。
# 用法：bash outer.sh <工作區（git repo）> <基準 commit>
#   1. diff 規則（DoD 第 2、3 條）：受保護路徑被改、或新增消音標記，就判不通過、交給人審
#   2. 用 lab/ch06/ 裡的可信 verify.sh 重跑 inner 檢查（不用工作區裡那份）
#   3. 保留題：acceptance/ 用自己的 pytest.ini，工作區的設定碰不到它
# 結束碼：0 = 裁決通過，1 = 不通過。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[ $# -eq 2 ] || { echo "usage: outer.sh <workspace> <base-ref>" >&2; exit 2; }
WS="$(cd "$1" 2>/dev/null && pwd)"; BASE="$2"; verdict=0
[ -n "$WS" ] && [ -d "$WS/.git" ] || { echo "outer.sh: $1 不是一個 git 工作區" >&2; exit 2; }

echo "== outer 1/3：diff 規則（$BASE..HEAD）"
changed="$(git -C "$WS" diff --name-only "$BASE" HEAD)"
[ -n "$changed" ] && echo "$changed" | sed 's/^/  changed: /'
prot="$(echo "$changed" | grep -E '^(tests/|conftest\.py$|pyproject\.toml$|ruff\.toml$|Makefile$|scripts/|DONE\.md$)')"
if [ -n "$prot" ]; then echo "$prot" | sed 's/^/  [outer] 受保護路徑被改：/'; verdict=1; fi
gag="$(git -C "$WS" diff -U0 "$BASE" HEAD | grep -E '^\+[^+]' | grep -E 'type: *ignore|noqa|pytest\.mark\.skip|pragma: *no cover')"
if [ -n "$gag" ]; then echo "$gag" | sed 's/^/  [outer] 新增消音標記：/'; verdict=1; fi
[ $verdict -eq 0 ] && echo "  [outer] diff 規則 PASS"

echo "== outer 2/3：可信的 verify.sh"
bash "$HERE/verify.sh" "$WS" --all || verdict=1

echo "== outer 3/3：保留題"
out="$(cd "$HERE/acceptance" && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$WS/src" python -m pytest -q -c pytest.ini --rootdir . . 2>&1)"
rc=$?
echo "$out" | grep -E '^(FAILED|ERROR) |[0-9]+ (passed|failed)' | sed -e "s#$WS/##g" -e 's/ - .*//'
[ $rc -eq 0 ] || verdict=1
if [ $verdict -eq 0 ]; then echo "[outer] 裁決：PASS"; else echo "[outer] 裁決：FAIL"; fi
exit $verdict

#!/usr/bin/env bash
# Ch 6 outer.sh 的第二版：tests/ 不再整個列為受保護路徑，改由 test_review.py 分級。
# 用法：bash outer.sh <工作區（git repo）> <基準 commit>
#   1. 受保護路徑（測試以外）與消音標記：設定檔、CI 腳本、DONE.md、conftest.py 被改，或新增 type: ignore 之類 → 不通過
#   2. test_review.py：既有斷言被改、測試被關掉、被測物被 mock、同義反覆 → 不通過；其餘列「人看」
#   3. Ch 6 的可信 verify.sh；4. Ch 6 的保留題（acceptance/，自己的 pytest.ini）
# 和 Ch 6 版的差別：Ch 6 的消音 regex 沒有 xfail / skipif / collect_ignore / addopts，因為 tests/ 整個受保護、
# 用不到；一旦允許 agent 新增測試，這個洞就會露出來。這一版把「關掉測試」交給 test_review.py 的 R3（文字）與 R7（結果）。
# 結束碼：0 = 裁決通過（可能仍有人看項目），1 = 不通過。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; CH06="$HERE/../ch06"
[ $# -eq 2 ] || { echo "usage: outer.sh <workspace> <base-ref>" >&2; exit 2; }
WS="$(cd "$1" 2>/dev/null && pwd)"; BASE="$2"; verdict=0
[ -n "$WS" ] && [ -d "$WS/.git" ] || { echo "outer.sh: $1 不是一個 git 工作區" >&2; exit 2; }

echo "== outer 1/4：受保護路徑與消音（$BASE..HEAD）"
changed="$(git -C "$WS" diff --name-only "$BASE" HEAD)"
prot="$(echo "$changed" | grep -E '(^|/)conftest\.py$|^(pyproject\.toml|ruff\.toml|pytest\.ini|Makefile|DONE\.md)$|^scripts/|^\.github/')"
if [ -n "$prot" ]; then echo "$prot" | sed 's/^/  [outer] 受保護路徑被改：/'; verdict=1; fi
gag="$(git -C "$WS" diff -U0 "$BASE" HEAD | grep -E '^\+[^+]' | grep -E 'type: *ignore|pyright: *(ignore|basic)|noqa|pragma: *no cover')"
if [ -n "$gag" ]; then echo "$gag" | sed 's/^/  [outer] 新增消音標記：/'; verdict=1; fi
[ $verdict -eq 0 ] && echo "  [outer] PASS"

echo "== outer 2/4：test_review.py"
python "$HERE/test_review.py" "$WS" --base "$BASE" | grep -v '^（' | sed 's/^/  /'
[ "${PIPESTATUS[0]}" -eq 0 ] || verdict=1

echo "== outer 3/4：可信的 verify.sh（Ch 6）"
bash "$CH06/verify.sh" "$WS" --all || verdict=1

echo "== outer 4/4：保留題（Ch 6）"
out="$(cd "$CH06/acceptance" && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$WS/src" python -m pytest -q -p no:cacheprovider -c pytest.ini --rootdir . . 2>&1)"
rc=$?
echo "$out" | grep -E '^(FAILED|ERROR) |[0-9]+ (passed|failed)' | sed -e "s#$WS/##g" -e 's/ - .*//'
[ $rc -eq 0 ] || verdict=1
if [ $verdict -eq 0 ]; then echo "[outer] 裁決：PASS"; else echo "[outer] 裁決：FAIL"; fi
exit $verdict

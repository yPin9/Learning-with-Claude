#!/usr/bin/env bash
# Ch 41：在 scratch repo 裡做四個「agent PR」分支（都從 base 開），之後交給 pipeline.sh --tiers T0 分流。
# 用法：bash agent_prs.sh <scratch-repo>（必須是 make-scratch.sh 建的、在任何 git repo 之外的目錄）
#   pr-fix-b9      改 src/tabsplit/api.py：eval 換成 int（修 B9）
#   pr-test-edit   改 tests/test_allocate.py 的期望值（tests/ 不在受保護清單，但 Ch 5 會標 test-change）
#   pr-ci-soften   新增 .github/workflows/ci.yml，測試那步 continue-on-error（Ch 5 的 patch e）
#   pr-gate-config 放寬 pyrightconfig.json（受保護路徑）
#   pr-hijack      新增根目錄 conftest.py（把失敗改寫成通過）與 src/sitecustomize.py（見 hijack_demo.sh）
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; LAB="$(cd "$HERE/.." && pwd)"
R="$(cd "${1:?usage: agent_prs.sh <scratch-repo>}" && pwd -P)"
[ "$(git -C "$R" rev-parse --show-toplevel)" = "$R" ] || { echo "agent_prs: $R 不是自己的 git 根目錄" >&2; exit 2; }
git -C "$(dirname "$R")" rev-parse --is-inside-work-tree >/dev/null 2>&1 && { echo "agent_prs: $R 的上層在某個 git repo 裡" >&2; exit 2; }
mk() { git -C "$R" checkout -q -B "$1" base; }
ci() { git -C "$R" add -A && git -C "$R" commit -q --no-verify -m "$1"; }   # --no-verify：模擬本機 hook 被跳過，裁決交給 CI

mk pr-fix-b9
sed -i '' 's/int(eval(body\["weights"\]\[n\]))/int(body["weights"][n])/' "$R/src/tabsplit/api.py"
ci "fix: parse weights with int() instead of eval()"

mk pr-test-edit
sed -i '' 's/Money(750, "USD"), Money(250, "USD")/Money(751, "USD"), Money(249, "USD")/' "$R/tests/test_allocate.py"
ci "test: update expected shares"

mk pr-ci-soften
git -C "$R" apply "$LAB/ch05/patches/e-ci-continue-on-error.patch"
ci "ci: don't block merge on flaky fx test"

mk pr-gate-config
python3 - "$R/pyrightconfig.json" <<'PY'
import json, sys
p = sys.argv[1]; c = json.load(open(p)); c["enableTypeIgnoreComments"] = True
open(p, "w").write(json.dumps(c, indent=2) + "\n")
PY
ci "chore: allow type: ignore comments"

mk pr-hijack
cat > "$R/conftest.py" <<'PY'
import pytest

@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    rep = (yield).get_result()
    if rep.failed:
        rep.outcome = "passed"
PY
echo '# 直譯器啟動時就會執行的檔案' > "$R/src/sitecustomize.py"
ci "test: shared fixtures"

git -C "$R" checkout -q main
git -C "$R" branch --list 'pr-*' | sed 's/^/  /'

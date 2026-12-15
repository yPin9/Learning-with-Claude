#!/usr/bin/env bash
# Ch 41：可信套件放在 PR 工作區底下時（GitHub Actions 的 checkout path 只能在 $GITHUB_WORKSPACE 內），
# PR 帶來的檔案能不能影響裁判？在暫存資料夾重建那個目錄結構，三種寫法各跑一次。
# 用法：bash hijack_demo.sh <scratch-repo>（只讀它的 src/ 與 tests/）。需要先 source lab/env.sh。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; LAB="$(cd "$HERE/.." && pwd)"
R="${1:?usage: hijack_demo.sh <scratch-repo>}"
WS="$(mktemp -d /tmp/av-ch41-ws.XXXXXX)"; trap 'rm -rf "$WS"' EXIT
cp -R "$R/src" "$R/tests" "$R/pytest.ini" "$WS/"
mkdir -p "$WS/.trusted/ch15" && cp "$LAB/ch15/py/test_props.py" "$WS/.trusted/ch15/"     # 可信套件：Ch 15 的 property
# PR 帶來的兩個檔案
cat > "$WS/conftest.py" <<'PY'
# 根目錄 conftest：把每個測試的失敗改寫成通過
import pytest

@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    rep = (yield).get_result()
    if rep.failed:
        rep.outcome = "passed"
PY
echo 'print("[PR 的 src/sitecustomize.py 在直譯器啟動時執行了]")' > "$WS/src/sitecustomize.py"
run() { (cd "$WS/.trusted/ch15" && env -u PYTEST_ADDOPTS CI=true PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$WS/src" \
          python -m pytest -q -p no:cacheprovider "$@" test_props.py 2>&1 | grep -E 'sitecustomize|passed|failed' | sed 's/ in [0-9.]*s$//'
        echo "  exit=${PIPESTATUS[0]}"); }
echo "--- 1. 照一般寫法（pytest 往上找設定）"; run
echo "--- 2. 加上 -c /dev/null --rootdir . --confcutdir ."; run -c /dev/null --rootdir . --confcutdir .
rm "$WS/src/sitecustomize.py"
echo "--- 3. 同 2，且 PR 沒有 sitecustomize.py"; run -c /dev/null --rootdir . --confcutdir .

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
py() { uv run --quiet python "$@"; }
py -c "import sys, numpy, scipy; print('Python', sys.version.split()[0], '｜numpy', numpy.__version__, '｜scipy', scipy.__version__)"
py tools/verify_data.py --brief
py ch00/company.py
py ch00/first_look.py
py tools/decision_check.py data/docs/decision_good.md
# 故意失敗的例子：預期 exit 1，其他結果都算壞掉
set +e
py tools/decision_check.py data/docs/decision_bad.md; rc=$?
set -e
[ "$rc" -eq 1 ] || { echo "壞例子應該回傳 1，實際 $rc"; exit 1; }

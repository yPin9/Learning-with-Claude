#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
bad=0
for s in averages ten curve hazard two shift immortal labels frailty; do echo "== $s.py"; uv run --quiet python ch25/$s.py; done
echo "== two.py --wrong（每次退訂都拿全部的人來比，核對應該變紅）"
if uv run --quiet python ch25/two.py --wrong | grep "核對"; then echo "檢查沒有牙齒"; bad=1; fi
exit $bad

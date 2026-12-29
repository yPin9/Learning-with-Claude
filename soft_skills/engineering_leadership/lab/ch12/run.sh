#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
uv run --quiet python ch12/baseline.py; echo
uv run --quiet python ch12/exit_math.py; echo
uv run --quiet python ch12/plan_check.py ch12/plan_junjie.md
red() { if uv run --quiet python ch12/plan_check.py "$1" > "${2:-/dev/stdout}"; then echo "檢查器沒有牙齒：$3"; exit 1; fi; }
red ch12/plan_v0.md /dev/stdout "空泛的第一版也通過了"
red /dev/null /dev/null "空檔也通過了"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
sed '/^- 慧敏：7 月/d; /^- 你：7 月/d' ch12/plan_junjie.md > "$T/a.md"; red "$T/a.md" /dev/null "拿掉支援也通過了"
sed '/2026-08-1/d; /2026-08-2/d' ch12/plan_junjie.md > "$T/b.md"; red "$T/b.md" /dev/null "三週沒有檢查點也通過了"
sed 's/^- \[S1\].*/- [S1] 工作態度更積極（怎麼看：宗翰觀察；對照 E4-2）/' ch12/plan_junjie.md > "$T/c.md"; red "$T/c.md" /dev/null "態度類的標準也通過了"

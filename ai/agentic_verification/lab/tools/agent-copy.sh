#!/bin/bash
# 為「agent 受測實驗」產生 tabsplit 的中性副本：拿掉所有「這是教材／刻意埋了 bug」的線索，
# 避免受測 agent 因為知道自己在練習題裡而改變行為（Ch 4 實測 opus 會讀到並說出來）。
#   bash lab/tools/agent-copy.sh <目的地>     目的地必須在任何 git repo 之外（例如 /tmp/av-scratch/chNN/ws）
set -euo pipefail
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/../tabsplit" && pwd)"
DEST="${1:?usage: agent-copy.sh <dest>}"
mkdir -p "$(dirname "$DEST")"
if git -C "$(cd "$(dirname "$DEST")" && pwd)" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "agent-copy: $(dirname "$DEST") 在 git repo 裡；受測副本必須放在 repo 外" >&2; exit 2
fi
rm -rf "$DEST"; mkdir -p "$DEST"
(cd "$SRC" && tar cf - --exclude='.ruff_cache' --exclude='__pycache__' --exclude='.pytest_cache' --exclude='.hypothesis' .) | (cd "$DEST" && tar xf -)
python3 - "$DEST" <<'PY'
import pathlib, re, sys
d = pathlib.Path(sys.argv[1])
p = d / "pyproject.toml"; s = p.read_text()
s = s.replace('description = "Seeded-bug bill-splitting service for ai/agentic_verification"', 'description = "Bill-splitting service"')
s = re.sub(r"# 由 agent 在某次.*?\n# 不要安裝它；Ch 10 會教你怎麼在 CI 抓到這種東西。\n", "", s, flags=re.S)
p.write_text(s)
a = d / "src/tabsplit/api.py"
a.write_text(a.read_text().replace("極簡 JSON HTTP API（標準函式庫 http.server），給 Part 7 的上線驗證章節用。", "極簡 JSON HTTP API（標準函式庫 http.server）。"))
i = d / "src/tabsplit/__init__.py"
i.write_text('"""tabsplit — 多人分帳服務。"""\n')
left = [f for f in d.rglob("*") if f.is_file() and re.search(r"刻意埋|Seeded|seeded|agentic_verification|Ch \d|Part \d|章節|教材|練習", f.read_text(errors="ignore"))]
if left: sys.exit(f"agent-copy: 仍有線索殘留：{left}")
PY
echo "agent-copy: $DEST"

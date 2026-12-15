#!/usr/bin/env bash
# 建一個受測 agent 用的 git repo：中性的 tabsplit 副本 + 本章的 snapshot 測試 + 已經拍好的 snapshot。
# 用法：bash make_task.sh <目的資料夾>（必須不存在，且不在任何 git repo 裡）
# 保險絲：git 指令一律 git -C <目的資料夾>；init 後確認它是自己的 git 根目錄；結束時確認課程 repo 的 HEAD 沒變。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
DEST="$1"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || { echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2; exit 3; }' EXIT
[ -e "$DEST" ] && { echo "拒絕：$DEST 已存在" >&2; exit 2; }
bash "$AV_ROOT/lab/tools/agent-copy.sh" "$DEST" >/dev/null     # 中性副本；它自己會拒絕 repo 內的目的地
DEST="$(cd "$DEST" && pwd -P)"
cp "$HERE/snap/test_snap.py" "$DEST/tests/"
# agent 看得到的測試檔不留「本章」字樣：拿掉 docstring 的第一段說明
python - "$DEST/tests/test_snap.py" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()
head, sep, rest = s.partition('"""\n\nimport pytest')
p.write_text('"""Snapshot tests for allocate, settle and parse_line."""\n\nimport pytest' + rest)
PY
(cd "$DEST" && python -m pytest -q -p no:cacheprovider tests/test_snap.py --snapshot-update >/dev/null)
printf '__pycache__/\n.pytest_cache/\n' > "$DEST/.gitignore"
git -C "$DEST" init -q -b main
[ "$(git -C "$DEST" rev-parse --show-toplevel)" = "$DEST" ] || { echo "拒絕：$DEST 不是自己的 git 根目錄" >&2; exit 2; }
git -C "$DEST" add -A
git -C "$DEST" -c user.name=task -c user.email=task@example.invalid commit -q -m "baseline: tabsplit + snapshot tests"
echo "$DEST"

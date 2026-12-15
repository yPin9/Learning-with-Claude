#!/usr/bin/env bash
# 把 hook 腳本、可信的 verify.sh 和 Claude Code 設定檔放到 agent 工作區「之外」的一個目錄。
# 用法：bash install_trusted.sh <目的地>   → 印出產生的 settings.json 路徑
# 設定檔裡的 @PY@、@TRUSTED@ 換成絕對路徑：hook 用 exec form（有 args）啟動，不經過 shell，也不靠 PATH。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="${1:?usage: install_trusted.sh <dest>}"
: "${AV_TC:?先 source lab/env.sh}"
mkdir -p "$DEST"; DEST="$(cd "$DEST" && pwd -P)"
cp "$HERE"/hooks/*.py "$HERE/verify.sh" "$DEST/"
sed -e "s#@PY@#$AV_TC/venv/bin/python#g" -e "s#@TRUSTED@#$DEST#g" "$HERE/settings.template.json" > "$DEST/settings.json"
python -c 'import json,sys; json.load(open(sys.argv[1]))' "$DEST/settings.json"
echo "$DEST/settings.json"

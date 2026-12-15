#!/usr/bin/env bash
# 把 agent hook 與護欄設定的「可信副本」裝到 repo 外（Ch 12 install_trusted.sh 的練習 B 版）。
# 用法：bash agent/install_trusted.sh <repo> <目的地>   → 印出 settings.json 的路徑
#   - 設定檔取 repo 的 HEAD（已 commit、審過的版本），不取工作目錄：agent 在工作目錄改了設定，可信副本不受影響
#   - 取哪些檔：HEAD 的 guardrails/protected.txt（沒有這個檔就失敗）
#   - hook 腳本：repo 的 agent/*.py（Ch 12 的 post_edit_check、stop_gate、guard_git 加上你的 guard.py）
#   - verify.sh：一支包裝，讓 Ch 12 原封不動的 stop_gate.py 改成「--all --trusted」呼叫 config/scripts/verify.sh
# 需要先 source lab/env.sh（hook 用 venv 的 python 啟動）。
set -euo pipefail
REPO="$(cd "${1:?usage: install_trusted.sh <repo> <dest>}" && pwd -P)"; DEST="${2:?dest}"
: "${AV_TC:?先 source lab/env.sh}"
[ ! -e "$DEST" ] || { echo "install_trusted: $DEST 已存在" >&2; exit 2; }
mkdir -p "$DEST"; DEST="$(cd "$DEST" && pwd -P)"
case "$DEST/" in "$REPO"/*) rm -rf "$DEST"; echo "install_trusted: 可信目錄不能放在 repo 裡" >&2; exit 2;; esac
PROT="$(git -C "$REPO" show HEAD:guardrails/protected.txt | grep -v -E '^[[:space:]]*(#|$)')" \
  || { echo "install_trusted: HEAD 裡沒有 guardrails/protected.txt" >&2; exit 2; }
mkdir "$DEST/config"
# shellcheck disable=SC2086  # PROT 是一行一個路徑的清單，刻意讓它分詞
git -C "$REPO" archive HEAD -- guardrails/protected.txt $PROT | tar -x -C "$DEST/config"
git -C "$REPO" archive HEAD -- agent | tar -x -C "$DEST" && mv "$DEST"/agent/*.py "$DEST/" && rm -rf "$DEST/agent"
cat > "$DEST/verify.sh" <<'WRAP'
#!/usr/bin/env bash
# Ch 12 的 stop_gate.py 呼叫 <這個目錄>/verify.sh <工作區>；這裡轉成「全部層、用可信設定」。
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec bash "$HERE/config/scripts/verify.sh" "$1" --all --trusted "$HERE/config"
WRAP
git -C "$REPO" show HEAD:agent/settings.template.json \
  | sed -e "s#@PY@#$AV_TC/venv/bin/python#g" -e "s#@TRUSTED@#$DEST#g" > "$DEST/settings.json"
rm -f "$DEST/settings.template.json"
python -c 'import json,sys; json.load(open(sys.argv[1]))' "$DEST/settings.json"
echo "$DEST/settings.json"

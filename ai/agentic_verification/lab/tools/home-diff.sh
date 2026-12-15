#!/bin/bash
# 檢查有沒有工具偷寫家目錄。
#   bash lab/tools/home-diff.sh mark    # 安裝前：放一個時間戳記
#   bash lab/tools/home-diff.sh check   # 安裝後：列出記號之後 ~ 底下新增/修改的檔案（已排除常見雜訊）
MARK="$(cd "$(dirname "$0")/../.." && pwd)/.toolchain/.home-marker"
case "$1" in
  mark) touch "$MARK"; echo "marked $(date)";;
  check)
    out="$( { find "$HOME" -maxdepth 4 \( -path "$HOME/Documents" -o -path "$HOME/.claude" -o -path "$HOME/Library" \
      -o -path "$HOME/.codex" -o -path "$HOME/.zsh_sessions" -o -path "$HOME/.npm/_logs" -o -path "$HOME/.local/state/claude" \) -prune \
      -o -newer "$MARK" -print 2>/dev/null | grep -v -E "^$HOME$|\.zsh_history|\.claude\.json|\.bash_history|\.DS_Store|\.cache$|\.local$|\.local/state$|\.npm$" ;
      find "$HOME/Library/Caches" "$HOME/Library/Application Support" -maxdepth 1 -newer "$MARK" 2>/dev/null \
      | grep -i -E "dotnet|nuget|lean|elan|java|jdk|gradle|codeql|promptfoo|inspect|semgrep|uv|pip|cargo|rustup|go-build|verus|tla|playwright|osv|stryker|hypothesis|mutmut" ; } )"
    if [ -n "$out" ]; then echo "$out"; exit 1; else echo "home-diff: clean"; exit 0; fi ;;
  *) echo "usage: $0 mark|check"; exit 2;;
esac

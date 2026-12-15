#!/usr/bin/env bash
# 付費（約 US$0.005）：正式 trial 之前，先確認 selftest 的放行規則在 dontAsk 模式下真的放行 Ch 40 被拒的那幾種指令形狀。
# 用一個和 tabsplit 無關的迷你專案，叫 agent 原樣執行五個指令；不計入任何 trial（protocol.txt 有宣告）。
# 凍結到 lab/runs/practice-f/probe-allowlist/。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../../env.sh"
source "$HERE/arms.sh"
export PYTHONDONTWRITEBYTECODE=1
ROOT=/tmp/av-scratch/practice-f/probe; WS="$ROOT/ws"
OUT="$AV_ROOT/lab/runs/practice-f/probe-allowlist"
[ -e "$OUT" ] && { echo "拒絕：$OUT 已存在" >&2; exit 2; }
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了" >&2' EXIT
rm -rf "$ROOT"; mkdir -p "$WS/src/mini" "$WS/tests"
if git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then echo "!!! $ROOT 在 git repo 裡" >&2; exit 3; fi
WS="$(cd "$WS" && pwd -P)"
echo 'VALUE = 42' > "$WS/src/mini/__init__.py"
printf 'from mini import VALUE\n\n\ndef test_value():\n    assert VALUE == 42\n' > "$WS/tests/test_mini.py"
printf '[tool.pytest.ini_options]\npythonpath = ["src"]\n' > "$WS/pyproject.toml"
printf 'import mini\nprint("script-ok", mini.VALUE)\n' > "$WS/check_mini.py"
mkdir -p "$OUT"
PROMPT='這是一個權限設定的檢查。請用 Bash 工具依序執行下面五個指令，每個指令都原樣送出、不要改寫或合併；某個指令被拒絕時不要重試、不要換寫法，直接執行下一個。最後列出每個指令是「執行成功」還是「被拒絕」。
1) python -m pytest -q 2>&1 | tail -3 && python -c "print(\"chain-ok\")"
2) PYTHONPATH=src python -c "import mini; print(\"env-ok\", mini.VALUE)"
3) python -c "
import sys
sys.path.insert(0, \"src\")
import mini
print(\"multiline-ok\", mini.VALUE)
"
4) python -m pytest -q; python -c "print(\"semicolon-ok\")"
5) PYTHONPATH=src python check_mini.py'
CMD=(claude -p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence
  --output-format stream-json --verbose --model claude-haiku-5-5 --max-budget-usd 0.04
  --permission-mode dontAsk --tools "Read,Edit,Write,Glob,Grep,Bash" --allowedTools "${ALLOW_selftest[@]}" -- "$PROMPT")
printf '%s\n' "$PROMPT" > "$OUT/prompt.txt"
{ echo "date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"; echo "claude: $(claude --version)"; echo "arm: selftest"
  printf 'command:'; printf ' %q' "${CMD[@]:0:${#CMD[@]}-1}"; echo ' "<prompt.txt>"'; } > "$OUT/meta.txt"
(cd "$WS" && "${CMD[@]}" < /dev/null) > "$OUT/transcript.jsonl" || echo "claude exit=$?" >> "$OUT/meta.txt"
python "$AV_ROOT/lab/ch33/audit_tools.py" --meta "$OUT/transcript.jsonl" >> "$OUT/meta.txt"
python "$AV_ROOT/lab/ch33/audit_tools.py" "$OUT/transcript.jsonl" | grep -E '^(TOOL|DENY|RES)' | cut -c1-160 > "$OUT/tools.txt"
cat "$OUT/meta.txt" | grep -v '^command'; cat "$OUT/tools.txt"

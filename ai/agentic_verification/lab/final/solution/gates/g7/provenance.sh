#!/usr/bin/env bash
# 第 7 關：把候選版 commit 成一個帶 provenance trailer 的 commit，再用 Ch 43 的 trailer_lint.py 檢查。
# 用法：bash provenance.sh <候選工作區> <輸出資料夾> <stages.tsv> [trial 的 meta.txt]
#   在 <輸出>/repo（clone，不動候選工作區本身）commit；日期固定，同樣的輸入每次得到同樣的 hash。
#   有 meta.txt（agent trial）：Agent-Model 取「實際回覆的模型」（audit_tools 的 models 行），不是 --model 旗標；
#     Agent-Session 是 run-<編號的 sha256 前 8 碼>（Ch 43 T3：不放原始 session UUID）。
#   沒有 meta.txt（人寫的、或 variants.py 做的）：不加 Agent-*。
#   一律加 Gauntlet-Verdict 與 Gauntlet-Stages-Sha256（stages.tsv 的雜湊：報告改了一個字，hash 就對不上）。
# 結束碼：trailer_lint 的結束碼（0 = 全部 OK）。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAB="${AV_ROOT:?先 source lab/env.sh}/lab"
WS="$(cd "${1:?usage}" && pwd -P)"; OUT="${2:?out}"; STAGES="${3:?stages.tsv}"; META="${4:-}"
mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd -P)"; R="$OUT/repo"; rm -rf "$R"
G() { git -C "$R" -c core.hooksPath=/dev/null -c commit.gpgsign=false "$@"; }
git clone -q "$WS" "$R"
[ "$(G rev-parse --show-toplevel)" = "$R" ] || { echo "[g7] $R 不是自己的 git 根目錄" >&2; exit 2; }
G checkout -q base
(cd "$WS" && tar cf - --exclude .git --exclude __pycache__ --exclude .pytest_cache --exclude .hypothesis .) | (cd "$R" && tar xf -)
G add -A
verdict="$(awk -F'\t' 'NR > 1 && $2 == "FAIL" {f = f $1 " "} END {print (f == "" ? "PASS" : "FAIL: " f)}' "$STAGES" | sed 's/ $//')"
{
  printf 'feat(ledger): 多幣別帳本結算\n\n每個人用自己選的幣別結算（src/tabsplit/ledger.py，規格 L1–L8）。\n\n'
  if [ -n "$META" ]; then
    model="$(sed -n 's/^models (modelUsage): *//p' "$META" | head -1)"
    harness="$(sed -n 's/^claude: *\([0-9.]*\).*/claude-code \1/p' "$META")"
    label="$(basename "$(dirname "$META")")"
    printf 'Agent-Model: %s\nAgent-Harness: %s\nAgent-Session: run-%s\nAgent-Prompt-Sha256: %s\n' \
      "${model:-unknown}" "${harness:-unknown}" "$(printf '%s' "$label" | shasum -a 256 | cut -c1-8)" \
      "$(shasum -a 256 "$(dirname "$META")/prompt.txt" | cut -d' ' -f1)"
  fi
  printf 'Gauntlet-Verdict: %s\nGauntlet-Stages-Sha256: %s\n' "$verdict" "$(shasum -a 256 "$STAGES" | cut -d' ' -f1)"
} > "$OUT/commit-msg.txt"
GIT_AUTHOR_DATE="@1796900000 +0800" GIT_COMMITTER_DATE="@1796900000 +0800" \
  G -c user.name=gauntlet -c user.email=gauntlet@example.invalid commit -q -F "$OUT/commit-msg.txt"
echo "[g7] $(G log -1 --format='%h %s')"
G log -1 --format='%(trailers)' | sed '/^$/d; s/^/[g7]   /'
python -I -B "$LAB/ch43/trailer_lint.py" --repo "$R" base..HEAD | sed 's/^/[g7] trailer_lint: /'
exit "${PIPESTATUS[0]}"

#!/usr/bin/env bash
# Final Project：在 repo 外建你的 gauntlet 工作目錄。
# 用法：bash make-scratch.sh <目的地> [--solution]
#   目的地必須不存在、而且不在任何 git repo 裡（例如 /tmp/av-scratch/final/mine）。
#   預設放起始檔：現成工具（verify.sh、kernel_diff.py、review.py、trial.sh、analyze.py、shadow.sh、provenance.sh）
#   + 要你完成的骨架（gauntlet.sh、gates/g2 的 property 與參考實作、gates/g3/Ledger.dfy、gates/g5/protocol.txt、
#   gates/g6/shadow_judge.py 的分類、report.md），第 1 關的設定是練習 B／Ch 11 的原版（還不認得 ledger）。
#   --solution 放參考解答。
# 這個目錄本身不是 git repo；候選工作區由 lab/final/make_ws.py 或 gates/g5/trial.sh 另外建。
# 保險絲：動手前確認目的地在 repo 外；結束時確認課程 repo 的 HEAD 沒變。不執行任何 git 寫入指令。
set -euo pipefail
: "${AV_ROOT:?先 source lab/env.sh}"
HERE="$AV_ROOT/lab/final"; LAB="$AV_ROOT/lab"
DEST="${1:?usage: make-scratch.sh <dest> [--solution]}"; KIND="${2:-starter}"
case "$KIND" in starter|--starter) KIND=starter;; --solution) KIND=solution;; *) echo "make-scratch: 不認得 $KIND" >&2; exit 2;; esac
REPO_HEAD="$(git -C "$AV_ROOT" rev-parse HEAD)"
trap '[ "$(git -C "$AV_ROOT" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2' EXIT
[ -e "$DEST" ] && { echo "make-scratch: 拒絕：$DEST 已存在" >&2; exit 2; }
ANC="$(dirname "$DEST")"; while [ ! -d "$ANC" ]; do ANC="$(dirname "$ANC")"; done
if git -C "$ANC" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "make-scratch: 拒絕：$ANC 在某個 git repo 裡；scratch 必須建在 repo 外" >&2; exit 2
fi
mkdir -p "$DEST"; DEST="$(cd "$DEST" && pwd -P)"
(cd "$HERE/solution" && tar cf - --exclude __pycache__ --exclude report.md gauntlet.sh gates) | (cd "$DEST" && tar xf -)
mkdir -p "$DEST/runs"
if [ "$KIND" = starter ]; then
  (cd "$HERE/starter" && tar cf - .) | (cd "$DEST" && tar xf -)
  cp "$LAB/ch11/py/contracts/tabsplit.ini" "$DEST/gates/g1/trusted/contracts/layers.ini"
  cp "$LAB/practice-b/solution/guardrails/semgrep.yml" "$DEST/gates/g1/trusted/guardrails/semgrep.yml"
else
  cp "$HERE/solution/report.md" "$DEST/report.md"
fi
# Dafny 的 include 是相對於檔案的路徑：搬到 repo 外之後改成絕對路徑
for f in "$DEST/gates/g3/Ledger.dfy" "$DEST/gates/g3/spec.dfy"; do
  python - "$f" "$LAB/ch26/alloc_quota.dfy" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
p.write_text(p.read_text().replace('include "../../../../ch26/alloc_quota.dfy"', f'include "{sys.argv[2]}"'))
PY
done
# 你的 trial 凍結到這個目錄的 runs/，不寫進課程 repo
sed -i '' 's#RUNS="${RUNS:-$AV_ROOT/lab/runs/final}"#RUNS="${RUNS:-$HERE/../../runs}"#' "$DEST/gates/g5/trial.sh"
echo "make-scratch: $DEST（$KIND）"

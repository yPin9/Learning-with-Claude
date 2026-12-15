#!/usr/bin/env bash
# Ch 30 引用的所有輸出都由這支腳本重現。用法：bash ai/agentic_verification/lab/ch30/run.sh
# 不呼叫任何 agent：四份 AI 審查的原始輸出凍結在 lab/runs/ch30/（呼叫方式見那裡的 commands.sh）。
# scratch 建在 mktemp 的暫存資料夾（repo 外），結束時刪掉；不動 lab/tabsplit/。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
export GIT_AUTHOR_DATE="2026-12-09T12:00:00+08:00" GIT_COMMITTER_DATE="2026-12-09T12:00:00+08:00"
W="$(mktemp -d)" || exit 1
W="$(cd "$W" && pwd -P)"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
finish() {
  rm -rf "$W"
  [ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2
}
trap finish EXIT
section() { printf '\n######## %s\n' "$1"; }

section "1. 審查對象：練習 A 的 PR #57（中性副本）"
bash "$HERE/../practice-a/make-scratch.sh" "$W/pr" >/dev/null
bash "$HERE/../practice-a/make-scratch.sh" "$W/base" - >/dev/null
git -C "$W/pr" --no-pager diff --stat base pr

section "2. 判定規則（讀輸出之前寫定）"
sed -n '/^| P | /,/^| P8 /p' "$HERE/rubric.md"

section "3. 計分：摘錄檢查、判定矩陣、工具呼叫稽核、成本"
(cd "$W" && python -I "$HERE/score.py")
echo "[exit=$?]"

section "4. reviewer 評論裡的具體例子，拿到 base 與 pr 上真跑"
(cd "$W" && python -I "$HERE/claims.py" "$W/base" "$W/pr")

section "5. 廠商設定檔範例：只做語法檢查（服務本身未實測）"
for f in "$HERE"/configs/*; do
  case "$f" in
    *.yaml) python -I -c 'import sys, yaml; d = yaml.safe_load(open(sys.argv[1])); print("ok", sys.argv[1].rsplit("/", 1)[1], "top-level keys:", list(d))' "$f" ;;
    *.json) python -I -c 'import sys, json; d = json.load(open(sys.argv[1])); print("ok", sys.argv[1].rsplit("/", 1)[1], "keys:", list(d))' "$f" ;;
    *) echo "ok $(basename "$f")（Markdown，自然語言規則，無語法可檢查）" ;;
  esac
done

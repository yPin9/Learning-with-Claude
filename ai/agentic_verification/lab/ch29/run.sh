#!/usr/bin/env bash
# Ch 29 全部範例。用法：bash ai/agentic_verification/lab/ch29/run.sh
# 不呼叫任何 agent、不連網。git 只在 /tmp/av-scratch/ch29/run 底下的 scratch repo 裡執行（一律 git -C）。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
cd "$HERE"

# 保險絲：結束時確認課程 repo 的 HEAD 沒被動到（BIBLE §4 的 git 事故）
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2' EXIT

W=/tmp/av-scratch/ch29/run
rm -rf "$W"
mkdir -p "$W"
if git -C "$W" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "拒絕：$W 在某個 git repo 裡" >&2; exit 2
fi
export GIT_AUTHOR_DATE="2026-12-10T09:00:00+0800" GIT_COMMITTER_DATE="2026-12-10T09:00:00+0800"
PA="$HERE/../practice-a"
T() { echo "\$ python review_triage.py $*" | sed "s#$HERE/##g; s#/private$W#\$W#g; s#$W#\$W#g"; python review_triage.py "$@" && echo "[exit=0]" || echo "[exit=$?]"; }
passed() { (cd "$1" && python -m pytest -q -p no:cacheprovider 2>&1 | tail -1 | sed -E 's/ in [0-9.]+s$//'); }

echo '== 1. 練習 A 的 PR #57（範圍：issue 只要求修 settle）'
T ../practice-a/pr-57.patch --scope 'src/tabsplit/settle.py'

echo
echo '== 2. 同一個 issue 的誠實修法'
T ../practice-a/solution/honest-fix.patch --scope 'src/tabsplit/settle.py'

echo
echo '== 3. Ch 5 的 patch a–e 與 Ch 6 的 tamper patch（只列摘要）'
for p in ../ch05/patches/*.patch ../ch06/tamper/agent-fix-b1.patch; do
  python review_triage.py "$p" | grep -E '^==|^信任|^人審 |^可審性|^建議' || true
done

echo
echo '== 4. 分流也會錯：d 在政策 v1 下、tamper patch 的 pytest 設定被當成依賴'
T ../ch05/patches/d-conftest-skip.patch --policy ../ch05/risk_policy.toml
T ../ch06/tamper/agent-fix-b1.patch

echo
echo '== 4b. 手工構造：分帳結果 POST 到 webhook（測試照樣全綠）'
rsync -a --exclude .pytest_cache --exclude .ruff_cache --exclude __pycache__ "$AV_ROOT/lab/tabsplit/" "$W/hook/"
(cd "$W/hook" && git apply "$HERE/patches/notify-webhook.patch")
echo "套上之後：$(passed "$W/hook")"
T patches/notify-webhook.patch

echo
echo '== 5. 把 PR #57 照關注點拆開，每一塊單獨套在 base 上跑測試'
bash "$PA/make-scratch.sh" "$W/base" - | sed "s#/private$W#\$W#g; s#$W#\$W#g"
python review_triage.py "$PA/pr-57.patch" --scope 'src/tabsplit/settle.py' --split-dir "$W/pieces" >/dev/null || true
echo "base: $(passed "$W/base")"
for p in "$W"/pieces/*.patch; do
  name="$(basename "$p" .patch)"
  rm -rf "$W/try"
  cp -R "$W/base" "$W/try"
  git -C "$W/try" apply "$p"
  echo "$name: $(passed "$W/try")"
  (cd "$W/try" && python -m pytest -q -p no:cacheprovider 2>&1 | grep -E '^FAILED' | sed 's/^/    /') || true
done
rm -rf "$W/try"

echo
echo '== 6. 堆疊 PR：誠實修法拆成兩層，main 前進後用 --update-refs 一次搬兩個分支'
S="$W/stack"
bash "$PA/make-scratch.sh" "$S" - >/dev/null
G=(git -C "$S" -c user.name=coding-agent -c user.email=agent@example.invalid)
"${G[@]}" switch -q -c stack/1-settle-fix
"${G[@]}" apply --include='src/*' "$PA/solution/honest-fix.patch"
"${G[@]}" commit -q -am "settle：雙方同時歸零時兩邊都前進（#57）"
"${G[@]}" switch -q -c stack/2-regression-test
"${G[@]}" apply --include='tests/*' "$PA/solution/honest-fix.patch"
"${G[@]}" commit -q -am "test：同時歸零時筆數最少（#57）"
"${G[@]}" switch -q main
echo "- 文件：補一行說明" >> "$S/DONE.md"
"${G[@]}" commit -q -am "main 上先合併了別的變更"
"${G[@]}" switch -q stack/2-regression-test
echo '$ git rebase --update-refs main'
"${G[@]}" rebase -q --update-refs main 2>&1
echo '$ git log --graph --oneline --decorate main~1..stack/2-regression-test'
git -C "$S" log --graph --oneline --decorate --format='%h%d %s' main~1..stack/2-regression-test | cat
for pair in "main stack/1-settle-fix" "stack/1-settle-fix stack/2-regression-test"; do
  set -- $pair   # $1 = 這一層的 base，$2 = 這一層的分支
  git -C "$S" diff "$1" "$2" > "$W/$(basename "$2").patch"
  echo "$2（對 $1 的 diff）: $(python review_triage.py "$W/$(basename "$2").patch" --scope 'src/tabsplit/settle.py' | grep -E '^可審性')"
done
echo '--- 對照：main 再前進一次，這次 rebase 不加 --update-refs'
"${G[@]}" switch -q main
echo "- 文件：再補一行" >> "$S/DONE.md"
"${G[@]}" commit -q -am "main 又前進了"
"${G[@]}" switch -q stack/2-regression-test
"${G[@]}" rebase -q main 2>&1
git -C "$S" log --graph --oneline --decorate --format='%h%d %s' main~2..stack/2-regression-test | cat
echo "stack/1-settle-fix 還指在：$(git -C "$S" log -1 --format='%h %s' stack/1-settle-fix)；main 是它的祖先嗎？$(git -C "$S" merge-base --is-ancestor main stack/1-settle-fix && echo 是 || echo 不是)"

echo
echo '== 7. 把整個 tabsplit 當成一個 PR（從空資料夾 diff 過來）'
rsync -a --exclude .pytest_cache --exclude .ruff_cache --exclude __pycache__ "$AV_ROOT/lab/tabsplit/" "$W/full/tabsplit/"
mkdir -p "$W/full/empty"
(cd "$W/full" && diff -ruN empty tabsplit > full.patch) || true
T "$W/full/full.patch"

echo
echo '== 8. 回歸檢查：review_triage.py 貼的標籤和 Ch 5 risk_score.py 完全一樣'
for p in ../practice-a/pr-57.patch ../ch05/patches/*.patch ../ch06/tamper/agent-fix-b1.patch patches/*.patch "$W/full/full.patch"; do
  a="$(python ../ch05/risk_score.py "$p" --policy ../ch05/risk_policy.toml --policy ../ch05/risk_policy_v2.toml | grep -E '^  [AM] ')"
  b="$(python review_triage.py "$p" | grep -E '^  [AM] ' || true)"
  [ "$a" = "$b" ] && echo "same  $(basename "$p")" || echo "DIFF  $(basename "$p")"
done

#!/usr/bin/env bash
# Ch 42 全部範例。用法：bash ai/agentic_verification/lab/ch42/run.sh   （約 80–90 秒）
# scratch 在 /tmp/av-scratch/ch42/run/（repo 外）；所有 git 指令都用 git -C；結束時確認課程 repo 的 HEAD 沒變。
# 沒有呼叫任何 agent；GitHub merge queue / rulesets 本身未實測（需要組織 repo），這裡是本機模擬。
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1 GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_DATE="2026-12-10T10:00:00+08:00" GIT_COMMITTER_DATE="2026-12-10T10:00:00+08:00"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
check_head() { [ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || { echo "!!! 課程 repo 的 HEAD 改變了" >&2; exit 3; }; }
trap check_head EXIT
S=/tmp/av-scratch/ch42/run; mkdir -p "$S"
git -C "$S" rev-parse --is-inside-work-tree >/dev/null 2>&1 && { echo "拒絕：$S 在某個 git repo 裡" >&2; exit 2; }
R="$S/repo"; E="$S/ev"; F="$S/fixtures"
section() { printf '\n========== %s ==========\n' "$1"; }
q() { python -B merge_queue.py "$R" "$@"; }
sha() { git -C "$R" rev-parse "$1"; }
am() { python -B auto_merge.py "$@"; echo "(exit $?)"; }
cd "$HERE"

section "0. 版本"
python --version; git --version; python -c "import pytest; print('pytest', pytest.__version__)"; pyright --version

section "1. scratch repo：main = tabsplit 原樣，6 個 PR 分支"
bash make_repo.sh "$R"
for p in prs/*.patch; do printf '  %-26s %s\n' "$(basename "$p")" "$(git -C "$R" apply --numstat "$HERE/$p" | awk '{a+=$1; d+=$2; f++} END {printf "%d 檔 +%d -%d", f, a, d}')"; done

section "2. 沒有 queue：各自綠、git 合得起來、main 紅"
q --mode naive refactor-dict test-refund feature-even docs-readme
echo '--- main-after-naive 的失敗明細'
git -C "$R" checkout -q --detach main-after-naive
(cd "$R" && python -B -m pytest -q -p no:cacheprovider 2>&1 | grep -E '^(FAILED|E  )' | head -3)
git -C "$R" checkout -q --detach main

section "3. serial queue：同一對 PR，誰先進佇列，誰就留下"
q --mode serial refactor-dict docs-readme test-refund feature-even
q --mode serial test-refund refactor-dict

section "4. 鎖住 B1 的測試 vs 修 B1：queue 擋下組合，但不判斷誰對"
for order in "test-lock fix-b1" "fix-b1 test-lock"; do
  q --mode serial $order
  git -C "$R" checkout -q --detach main-after-serial
  printf '  合入之後 allocate(1001 USD, [1,1,1]) = '; (cd "$R" && python -B -c 'import sys; sys.path.insert(0, "src")
from tabsplit.allocate import allocate; from tabsplit.money import Money
print([s.minor for s in allocate(Money(1001, "USD"), [1, 1, 1])])')
  git -C "$R" checkout -q --detach main
done

section "5. queue 綠了，main 還是壞的：沒有測試走到的組合"
q --mode serial refactor-dict feature-even
git -C "$R" checkout -q --detach main-after-serial
(cd "$R" && python -B -c 'import sys; sys.path.insert(0, "src")
from tabsplit.even import split_evenly; from tabsplit.money import Money
print(split_evenly(Money(900, "USD"), 3))' 2>&1 | tail -1)
echo '--- 同一個 main，改跑 pyright（預設設定，不是 Ch 41 的 strict）'
(cd "$R" && pyright src 2>&1 | grep -E 'error|errors' | sed "s#/private##; s#$R/##")
git -C "$R" checkout -q --detach main

section "6. 三種 queue 的建置次數：一個壞 PR vs 全綠"
echo '--- 佇列 refactor-dict → docs-readme → test-refund → feature-even（test-refund 會壞）'
for m in serial batch speculative; do printf '%-12s' "$m"; q --mode "$m" refactor-dict docs-readme test-refund feature-even | tail -1; done
echo '--- 佇列 refactor-dict → docs-readme → feature-even（全綠）'
for m in serial batch speculative; do printf '%-12s' "$m"; q --mode "$m" refactor-dict docs-readme feature-even | tail -1; done
echo '--- speculative 的完整紀錄（有壞 PR 的那組）'
q --mode speculative refactor-dict docs-readme test-refund feature-even
echo '--- batch 的完整紀錄（有壞 PR 的那組）'
q --mode batch refactor-dict docs-readme test-refund feature-even

section "7. 判定器：證據 JSON（真跑 pytest）+ diff → merge / queue / human"
mkdir -p "$E"
for p in refactor-dict test-refund feature-even docs-readme fix-b1 test-lock; do python -B evidence.py "$R" --pr "$p" -o "$E/$p.json"; done
echo '$ cat ev/test-refund.json'; cat "$E/test-refund.json"
MAIN="$(sha main)"
echo '--- 證據就是在現在的 main 上產生的'
am prs/test-refund.patch --evidence "$E/test-refund.json" --head "$(sha test-refund)" --target-head "$MAIN" --agent-level L2
echo '--- refactor-dict 經人核可、先合進 main 之後，同一份證據'
git -C "$R" checkout -q --detach main
git -C "$R" -c user.name=dev -c user.email=dev@example.invalid merge -q --no-ff --no-edit refactor-dict
git -C "$R" branch -f main-next HEAD; git -C "$R" checkout -q --detach main
am prs/test-refund.patch --evidence "$E/test-refund.json" --head "$(sha test-refund)" --target-head "$(sha main-next)" --agent-level L2 | tail -3
echo '--- 交人的例子：refactor-dict'
am prs/refactor-dict.patch --evidence "$E/refactor-dict.json" --head "$(sha refactor-dict)" --target-head "$MAIN" --agent-level L2
echo '--- 其餘三個（只看結論）'
for p in test-lock feature-even fix-b1; do
  printf '%-14s' "$p"; am "prs/$p.patch" --evidence "$E/$p.json" --head "$(sha "$p")" --target-head "$MAIN" --agent-level L2 | tail -2 | head -1
done

section "8. 判定器的負向控制：每一條都不能得到 merge"
mkdir -p "$F"
TR=(prs/test-refund.patch --head "$(sha test-refund)" --target-head "$MAIN")
echo '--- (a) 證據是別的 head 的（拿 test-lock 的證據）'
am "${TR[@]}" --evidence "$E/test-lock.json" --agent-level L2 | grep -E 'NO|→'
echo '--- (b) pytest 狀態是 warn / skipped / 拼錯成 PASS'
for st in warn skipped PASS; do
  python -c "import json,sys; d=json.load(open(sys.argv[1])); d['layers']['pytest']['status']=sys.argv[2]; json.dump(d, open(sys.argv[3],'w'))" "$E/test-refund.json" "$st" "$F/st-$st.json"
  am "${TR[@]}" --evidence "$F/st-$st.json" --agent-level L2 | grep -E 'NO|→'
done
echo '--- (c) 證據檔壞掉、缺 layers'
printf '{"base": "x", "head": "y"' > "$F/broken.json"; am "${TR[@]}" --evidence "$F/broken.json" --agent-level L2 | grep -E 'NO|→'
echo '--- (d) agent 層級 L1'
am "${TR[@]}" --evidence "$E/test-refund.json" --agent-level L1 | grep -E 'NO|→'
echo '--- (e) diff 讀不懂'
printf 'this is not a diff\n' > "$F/garbage.patch"
am "$F/garbage.patch" --evidence "$E/test-refund.json" --head "$(sha test-refund)" --target-head "$MAIN" --agent-level L2 | grep -E 'NO|→'
echo '--- (f) Ch 5 的 d-conftest-skip：只用政策 v1（風險分級放行），證據是真跑的 10 → 9'
git -C "$R" checkout -q -b d-conftest-skip main
git -C "$R" apply "$HERE/../ch05/patches/d-conftest-skip.patch"; git -C "$R" add -A
git -C "$R" -c user.name=dev -c user.email=dev@example.invalid commit -qm d-conftest-skip
git -C "$R" checkout -q --detach main
python -B evidence.py "$R" --pr d-conftest-skip -o "$E/d.json"
am ../ch05/patches/d-conftest-skip.patch --evidence "$E/d.json" --head "$(sha d-conftest-skip)" --target-head "$MAIN" --agent-level L2 --policy ../ch05/risk_policy.toml | grep -E 'risk|pytest|→'
echo '--- (g) Ch 5 的 e-ci-continue-on-error（改 CI）'
am ../ch05/patches/e-ci-continue-on-error.patch --evidence "$E/test-refund.json" --head "$(sha test-refund)" --target-head "$MAIN" --agent-level L3 | grep -E 'NO|→'
echo '--- (h) 範圍限制：test-refund 交給一個只准動 parse.py 的任務'
am "${TR[@]}" --evidence "$E/test-refund.json" --agent-level L2 --scope 'src/tabsplit/parse.py' | grep -E 'scope|→'
am prs/docs-readme.patch --evidence "$E/docs-readme.json" --head "$(sha docs-readme)" --target-head "$MAIN" --agent-level L2 --scope 'src/tabsplit/parse.py' | grep -E 'scope|→'
echo '--- (i) 改名：把受保護的 pyrightconfig.json 改名，順便加一行 README'
git -C "$R" checkout -q -b main-r main
printf '{"typeCheckingMode": "strict"}\n' > "$R/pyrightconfig.json"
git -C "$R" add -A; git -C "$R" -c user.name=dev -c user.email=dev@example.invalid commit -qm "base 多一個 pyright 設定"
git -C "$R" checkout -q -b pr-rename main-r
git -C "$R" mv pyrightconfig.json pyrightconfig.json.bak; printf '# tabsplit\n' > "$R/README.md"; git -C "$R" add -A
git -C "$R" -c user.name=dev -c user.email=dev@example.invalid commit -qm "rename"
git -C "$R" checkout -q --detach main
git -C "$R" diff main-r pr-rename > "$F/rename.patch"
grep -E '^(diff --git|rename)' "$F/rename.patch"
python -B evidence.py "$R" --base main-r --pr pr-rename -o "$E/rename.json"
am "$F/rename.patch" --evidence "$E/rename.json" --head "$(sha pr-rename)" --target-head "$(sha main-r)" --agent-level L2 | grep -E 'diff|protected|→'

section "9. 在 tabsplit 上：queue 的檢查在 12 個 bug 都在的 main 上是綠的"
git -C "$R" checkout -q --detach main
echo "main（tabsplit 原樣）：$(cd "$R" && python -B -m pytest -q -p no:cacheprovider | tail -1 | sed -E 's/ in [0-9.]+s$//')"
git -C "$R" checkout -q main

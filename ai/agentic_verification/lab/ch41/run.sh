#!/usr/bin/env bash
# Ch 41 全部範例。用法：bash ai/agentic_verification/lab/ch41/run.sh
#   TIMING_RUNS=3 另外把 T0–T3 全跑三次，量每層耗時的範圍（預設 1 次）。
# scratch 建在 /tmp/av-scratch/ch41/（repo 外）；所有 git 指令都用 git -C；結束時確認課程 repo 的 HEAD 沒變。
# 不需要網路以外的任何新工具；deps 層會查 PyPI。約 6–8 分鐘（flaky 那段 150 次 pytest 佔一半）。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PRE_COMMIT_HOME="$AV_TC/pre-commit"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
check_head() { [ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || { echo "!!! 課程 repo 的 HEAD 改變了" >&2; exit 3; }; }
trap check_head EXIT
S=/tmp/av-scratch/ch41; mkdir -p "$S"
git -C "$S" rev-parse --is-inside-work-tree >/dev/null 2>&1 && { echo "拒絕：$S 在某個 git repo 裡" >&2; exit 2; }
section() { printf '\n========== %s ==========\n' "$1"; }
cd "$HERE"

section "0. 版本"
python --version; actionlint -version | head -1; codeql version | head -1; python -c "import importlib.metadata as m; print('mutmut', m.version('mutmut'))"
python -c "import hypothesis, pytest; print('hypothesis', hypothesis.__version__, '/ pytest', pytest.__version__)"
semgrep --version

section "1. actionlint：正式檔與正負向控制"
bash actionlint_controls.sh

section "2. scratch：練習 B 參考解答（tabsplit 中性副本 + 六層 verify.sh），tag base"
rm -rf "$S/repo"
bash "$HERE/../practice-b/make-scratch.sh" "$S/repo" --solution

section "3. 預設模式：tier 之間 fail fast"
bash pipeline.sh "$S/repo" base | grep -v '^      '

section "4. --keep-going：T0–T3 + nightly 全跑（12 個 bug 都在的原始狀態）"
rm -f "$S/pristine.tsv"
PIPE_OUT="$S/pristine.tsv" bash pipeline.sh "$S/repo" base --tiers T0,T1,T2,T3,N --keep-going

if [ "${TIMING_RUNS:-1}" -gt 1 ]; then
  section "4b. 計時：T0–T3 再跑 $((TIMING_RUNS - 1)) 次"
  for i in $(seq 2 "$TIMING_RUNS"); do PIPE_OUT="$S/pristine.tsv" bash pipeline.sh "$S/repo" base --keep-going >/dev/null; done
  python -I - "$S/pristine.tsv" <<'PY'
import sys, collections
d = collections.defaultdict(list)
for line in open(sys.argv[1]):
    tier, name, verdict, secs = line.split("\t")
    d[(tier, name)].append(float(secs))
for (tier, name), xs in d.items():
    print(f"{tier:<3} {name:<10} n={len(xs)}  {min(xs):6.2f}–{max(xs):6.2f}s")
PY
fi

section "5. agent PR 分流：五個分支各跑 T0"
bash agent_prs.sh "$S/repo"
for b in pr-fix-b9 pr-test-edit pr-ci-soften pr-gate-config pr-hijack; do
  echo "--- $b"; bash pipeline.sh "$S/repo" base --head "$b" --tiers T0 --keep-going | grep -v '合計'
done

section "6. 從環境變數繞過：PYTEST_ADDOPTS=--co"
(cd "$HERE/../ch06/acceptance" && PYTEST_ADDOPTS=--co PYTHONPATH="$S/repo/src" PYTHONDONTWRITEBYTECODE=1 \
  python -m pytest -c pytest.ini -q . 2>&1 | tail -1; echo "天真的呼叫 exit=${PIPESTATUS[0]}")
PYTEST_ADDOPTS=--co bash pipeline.sh "$S/repo" base --tiers T2 --keep-going | grep -E '^\[T2\] heldout'

section "7. Hypothesis 怎麼認出 CI：同一個 seed，四種環境"
cd "$HERE/flaky"
# b5 <env 參數...> -- <pytest 參數...>
b5() { local e=(); while [ "$1" != "--" ]; do e+=("$1"); shift; done; shift
       env "${e[@]}" PYTHONPATH="$S/repo/src" PYTHONDONTWRITEBYTECODE=1 \
         python -m pytest -q -p no:cacheprovider b5_prop_test.py "$@" 2>&1 | tail -1; }
printf '%s\n  ' "沒有 CI 變數，--hypothesis-seed=15：";        b5 -u CI -u GITHUB_ACTIONS -- --hypothesis-seed=15
printf '%s\n  ' "CI=true，--hypothesis-seed=15：";             b5 -u GITHUB_ACTIONS CI=true -- --hypothesis-seed=15
printf '%s\n  ' "只有 GITHUB_ACTIONS=true，--hypothesis-seed=15："; b5 -u CI GITHUB_ACTIONS=true -- --hypothesis-seed=15
printf '%s\n  ' "CI=true GITHUB_ACTIONS=true，--hypothesis-profile=nightly --hypothesis-seed=15："
b5 CI=true GITHUB_ACTIONS=true -- --hypothesis-profile=nightly --hypothesis-seed=15
echo "--- seed 15 失敗時的反例（重跑同一個 seed，每次都一樣）"
for i in 1 2; do env -u CI -u GITHUB_ACTIONS PYTHONPATH="$S/repo/src" PYTHONDONTWRITEBYTECODE=1 \
  python -m pytest -q -p no:cacheprovider --hypothesis-seed=15 b5_prop_test.py 2>&1 | grep -E '^E +AssertionError' | head -1; done

section "8. 真 bug 的非決定性測試：B5 property，seed 0..149，各一個 pytest 行程"
python rerun.py b5_prop_test.py --runs 150 --vary seed --src "$S/repo/src" --out "$S/b5.seq"
python policy.py "$S/b5.seq"

section "9. 測試本身不穩的三個例子"
python rerun.py test_flaky_examples.py::test_first_participant_is_alice --runs 20 --vary hashseed
F=test_flaky_examples.py
for order in "$F::test_register_rate $F::test_uses_registered_rate" "$F::test_uses_registered_rate $F::test_register_rate"; do
  echo "\$ pytest ${order//$F::/}"; PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider $order 2>&1 | tail -1
done
python rerun.py test_flaky_examples.py::test_background_settle_finishes --runs 30

section "10. 可信套件放在 PR 工作區底下：PR 的 conftest.py 與 sitecustomize.py"
bash "$HERE/hijack_demo.sh" "$S/repo"

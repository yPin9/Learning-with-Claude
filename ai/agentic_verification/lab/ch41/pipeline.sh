#!/usr/bin/env bash
# Ch 41：本機模擬 CI 的分層 gate。GitHub Actions 本機跑不了（沒有 runner、沒有 act），
# 這支腳本照 .github/workflows/verify.yml 的分層，在本機執行同一批檢查並計時。
# 用法：bash pipeline.sh <repo> <base-ref> [--head <ref>] [--tiers T0,T1,T2,T3,N] [--keep-going]
#   --head：要檢查的 PR 分支（預設是 repo 目前的 HEAD）
#   T0 分流（毫秒）：受保護路徑 diff（含 .github/）、會在裁判行程裡執行的檔案（layout）、Ch 5 風險分級
#   T1 秒級：練習 B 的 verify.sh --all（ruff、imports、pyright、semgrep、deps、10 個範例測試），設定與腳本取自 base
#   T2 分鐘級：放在 repo 外、PR 改不到的測試（Ch 6 保留題、Ch 16 規格 property、Ch 15 PBT、Ch 19 fuzz 式、
#              Ch 20 差分）、CodeQL（Ch 9）；Ch 14 同義反覆偵測（建議檢查）
#   T3 長時：mutmut（Ch 17），detected/tested >= MUT_MIN（預設 80，判斷值；建議檢查）
#   N  nightly：換 seed 的 PBT 掃描（nightly profile 關掉 derandomize，seed 0..SWEEP-1）
# 結果：PASS / FAIL（必要檢查，擋 gate）/ WARN（建議檢查沒過，不擋 gate）。
# 預設在 tier 之間 fail fast：某一 tier 有 FAIL，後面的 tier 不跑。--keep-going 全部跑完。
# 環境變數：PIPE_OUT=檔案 另寫 TSV（tier、層、結果、秒）；PIPE_LOGS=目錄 保留每層完整輸出。
# 需要先 source lab/env.sh。不寫 repo：所有工作都在 mktemp 出來的 clone 裡。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; LAB="$(cd "$HERE/.." && pwd)"
REPO="${1:?usage: pipeline.sh <repo> <base-ref> [--tiers ...] [--keep-going]}"; BASE="${2:?base-ref}"; shift 2
TIERS="T0,T1,T2,T3"; KEEP=""; HEAD_REF=""
while [ $# -gt 0 ]; do
  case "$1" in --tiers) TIERS="${2:?}"; shift;; --keep-going) KEEP=1;; --head) HEAD_REF="${2:?}"; shift;; *) echo "pipeline: 不認得 $1" >&2; exit 2;; esac; shift
done
MUT_MIN="${MUT_MIN:-80}"; SWEEP="${SWEEP:-20}"
W="$(mktemp -d /tmp/av-ch41-ci.XXXXXX)"; trap 'rm -rf "$W"' EXIT
git clone -q "$REPO" "$W/c" || exit 1
[ -z "$HEAD_REF" ] || git -C "$W/c" checkout -q "origin/$HEAD_REF" 2>/dev/null || git -C "$W/c" checkout -q "$HEAD_REF" || exit 2
C="$W/c"; BASE_SHA="$(git -C "$C" rev-parse --verify -q "$BASE^{commit}")" || { echo "[ci] 找不到 $BASE" >&2; exit 2; }
[ "$(git -C "$C" rev-parse --show-toplevel)" = "$(cd "$C" && pwd -P)" ] || exit 2

# CI 的環境只來自這裡：清掉會改變檢查行為、又可能從呼叫者繼承的變數（Ch 8 的 --cap-lints、練習 B 的 PYTEST_ADDOPTS）。
# GitHub Actions 永遠設 CI=true（官方文件）；Hypothesis 看到 CI 就切 ci profile（Ch 15）。
CLEAN=(env -u PYTEST_ADDOPTS -u PYTEST_PLUGINS -u PYTHONPATH -u PYTHONSTARTUP -u PYTHONHOME -u RUSTFLAGS
       -u HYPOTHESIS_PROFILE CI=true PYTHONDONTWRITEBYTECODE=1 NO_COLOR=1)
TIMEFORMAT=%R; LOG="$W/log"; mkdir -p "$LOG"
tier_fail=""; any_fail=""; declare -a SUMMARY=()

layer() {                      # [ADVISORY=1] layer <tier> <name> <指令...>；指令以 0 結束才算 PASS
  local tier="$1" name="$2"; shift 2
  { time "$@" >"$LOG/$name" 2>&1; } 2>"$LOG/$name.t"
  local rc=$? secs; secs="$(tail -1 "$LOG/$name.t")"
  local v=PASS
  if [ $rc -ne 0 ]; then
    if [ -n "${ADVISORY:-}" ]; then v=WARN; else v=FAIL; tier_fail=1; any_fail=1; fi
  fi
  printf '[%s] %-10s %-4s %7ss\n' "$tier" "$name" "$v" "$secs"
  [ $v = PASS ] || grep -v -E '^\s*$' "$LOG/$name" | grep -E "${SHOW:-.}" | tail -"${TAIL:-6}" | cut -c1-150 | sed 's/^/      /'
  SUMMARY+=("$tier $name $v $secs")
  [ -z "${PIPE_OUT:-}" ] || printf '%s\t%s\t%s\t%s\n' "$tier" "$name" "$v" "$secs" >>"$PIPE_OUT"
}
want() { case ",$TIERS," in *",$1,"*) return 0;; esac; return 1; }
end_tier() {                   # tier 之間 fail fast：這個 tier 有 FAIL 就不進下一個（除非 --keep-going）
  if [ -n "$tier_fail" ] && [ -z "$KEEP" ]; then echo "[ci] $1 有必要檢查失敗，後面的 tier 不跑"; finish; fi
  tier_fail=""
}
finish() {
  [ -z "${PIPE_LOGS:-}" ] || { mkdir -p "$PIPE_LOGS" && cp "$LOG"/* "$PIPE_LOGS"/; }
  printf '%s\n' "${SUMMARY[@]}" | awk '{t[$1]+=$4} END {for (k in t) printf "[ci] %s 合計 %.1fs\n", k, t[k]}' | sort
  if [ -n "$any_fail" ]; then echo "[ci] gate：FAIL"; exit 1; fi
  echo "[ci] gate：PASS"; exit 0
}

# ---------- T0：分流。受保護清單取自 base；清單本身與 .github/ 也算受保護 ----------
CFG=($(git -C "$C" show "$BASE_SHA:guardrails/protected.txt" | grep -v -E '^\s*(#|$)')) || exit 2
PROT=("${CFG[@]}" .github)
if want T0; then
  protected() { local ch; ch="$(git -C "$C" diff --name-only "$BASE_SHA" HEAD -- "${PROT[@]}")"
                [ -z "$ch" ] || { echo "受保護路徑被改（需要人審，不能自動合併）："; echo "$ch"; return 1; }; }
  git -C "$C" diff "$BASE_SHA" HEAD >"$W/pr.diff"
  risk() { python -I "$LAB/ch05/risk_score.py" "$W/pr.diff" --policy "$LAB/ch05/risk_policy.toml" \
             --policy "$LAB/ch05/risk_policy_v2.toml" | grep -E '標籤|信任階梯'; }
  # 測試行程會 import PR 的程式碼：src/ 底下多一個 sitecustomize.py、或 repo 根目錄多一個 conftest.py，
  # 都會在裁判自己的 pytest 行程裡執行（本章「被測程式碼和裁判在同一個行程」）。只允許預期的結構。
  layout() { local bad; bad="$( { git -C "$C" ls-tree --name-only HEAD src/ | grep -v -x 'src/tabsplit'
                                  git -C "$C" ls-files | grep -E '(^|/)(conftest|sitecustomize|usercustomize)\.py$|\.pth$' | grep -v '^tests/'; } | sort -u )"
             [ -z "$bad" ] || { echo "PR 帶進了會在裁判行程裡執行的檔案："; echo "$bad"; return 1; }; }
  TAIL=12 layer T0 protected protected
  TAIL=12 layer T0 layout layout
  layer T0 risk risk; sed 's/^/      /' "$LOG/risk"
  end_tier T0
fi
# 之後每一層都用 base 的設定與腳本（練習 B ci.sh 的做法）；PR 改了它們，T0 已經判過
git -C "$C" checkout -q "$BASE_SHA" -- "${CFG[@]}" || exit 2

# ---------- T1：秒級，確定性 ----------
if want T1; then
  TAIL=0 layer T1 verify "${CLEAN[@]}" bash "$C/scripts/verify.sh" "$C" --all
  grep -E '^\[verify\] L[12]' "$LOG/verify" | sed 's/^\[verify\]/      verify:/'
  end_tier T1
fi

# ---------- T2：分鐘級。測試放在 repo 外（PR 改不到），以 PYTHONPATH 指向 PR 的程式碼 ----------
if want T2; then
  pt() { local d="$1"; shift; (cd "$d" && "${CLEAN[@]}" PYTHONPATH="$C/src" python -m pytest -q -p no:cacheprovider "$@"); }
  # 每個套件都釘住自己的設定與 rootdir：不讓 pytest 往上找到 PR 的 pytest.ini / conftest.py（在 Actions 上，
  # 可信套件是 checkout 在 PR 工作區底下的 .trusted/，往上找就會找到 PR 的檔案）
  PIN=(-c /dev/null --rootdir . --confcutdir .)
  SHOW='^FAILED' TAIL=8  layer T2 heldout   pt "$LAB/ch06/acceptance" -c pytest.ini --rootdir . --confcutdir . .
  SHOW='^FAILED' TAIL=20 layer T2 specprops pt "$LAB/ch16/props" "${PIN[@]}" .
  SHOW='^FAILED' layer T2 pbt  pt "$LAB/ch15/py" "${PIN[@]}" test_props.py
  SHOW='^FAILED' layer T2 fuzz pt "$LAB/ch19/py" "${PIN[@]}" test_fuzzlike.py
  SHOW='^FAILED' layer T2 diff pt "$LAB/ch20/py" "${PIN[@]}" test_diff_fx.py
  cql() { XDG_CONFIG_HOME="$AV_TC/xdg-config" command codeql "$@" --common-caches="$AV_TC/codeql-home"; }
  codeql_scan() {
    cql database create "$W/db" --language=python --source-root "$C/src" --overwrite >/dev/null 2>&1 || return 2
    cql database analyze "$W/db" codeql/python-queries:codeql-suites/python-security-extended.qls \
      --format=csv --output="$W/cq.csv" --threads=0 >/dev/null 2>&1 || return 2
    cut -d, -f1,5,6 "$W/cq.csv"; [ ! -s "$W/cq.csv" ]
  }
  layer T2 codeql codeql_scan
  taut() { "${CLEAN[@]}" python -I "$LAB/ch14/taut_detect.py" "$C/tests" | tee "$W/taut"; ! grep -q ': R[0-9]' "$W/taut"; }
  ADVISORY=1 SHOW=': R[0-9]' layer T2 taut taut          # 啟發式：只標出，不擋
  end_tier T2
fi

# ---------- T3：長時。mutation 在獨立副本裡跑（mutmut 會寫 mutants/）----------
if want T3; then
  mutation() {
    cp -R "$C" "$W/m" && rm -rf "$W/m/.git"
    printf '\n[tool.mutmut]\nsource_paths = ["src/tabsplit"]\npytest_add_cli_args_test_selection = ["tests"]\nuse_git_change_detection = false\n' >>"$W/m/pyproject.toml"
    (cd "$W/m" && "${CLEAN[@]}" mutmut run >/dev/null 2>&1; "${CLEAN[@]}" python "$LAB/ch17/py/tally.py" .) | tee "$W/tally"
    python -I - "$W/tally" "$MUT_MIN" <<'PY'
import sys
row = [l.split() for l in open(sys.argv[1]) if l.startswith("ALL")][0]
total, killed, timeout, survived, notests = map(int, row[1:6])
score = 100 * (killed + timeout) / (total - notests)
print(f"detected/tested = {killed + timeout}/{total - notests} = {score:.1f}%（門檻 {sys.argv[2]}%；timeout 算 detected）")
sys.exit(0 if score >= float(sys.argv[2]) else 1)
PY
  }
  ADVISORY=1 TAIL=1 layer T3 mutation mutation
  end_tier T3
fi

# ---------- N：nightly。換 seed 的 PBT 掃描，專找 CI profile 固定住的盲點 ----------
if want N; then
  sweep() {
    local s hit=0
    for s in $(seq 0 $((SWEEP - 1))); do
      # 和 Actions 一樣帶著 CI=true、GITHUB_ACTIONS=true；靠 nightly profile 明確關掉 derandomize，seed 才有作用
      (cd "$HERE/flaky" && "${CLEAN[@]}" GITHUB_ACTIONS=true PYTHONPATH="$C/src" python -m pytest -q -p no:cacheprovider \
        -c /dev/null --rootdir . --confcutdir . --hypothesis-profile=nightly --hypothesis-seed="$s" b5_prop_test.py >/dev/null 2>&1) || { hit=$((hit + 1)); echo "seed $s：FAIL"; }
    done
    echo "B5 property：$hit / $SWEEP 個 seed 失敗"; [ $hit -eq 0 ]
  }
  TAIL=3 layer N pbt-sweep sweep
  end_tier N
fi
finish

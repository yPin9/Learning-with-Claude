#!/usr/bin/env bash
# Ch 36 引用的所有輸出都由這支腳本重現。不呼叫 agent、不需要 Docker。
# 用法：bash ai/agentic_verification/lab/ch36/run.sh                 # 離線：只用 frozen/ 的凍結樣本
#       CH36_FETCH=1 bash ai/agentic_verification/lab/ch36/run.sh    # 另外從網路重抓，快取在 /tmp/av-ch36-cache，和凍結樣本比對
# 下載的東西一律當資料讀：不套用、不執行資料集裡的 patch 或 eval_script。凍結樣本不會被覆寫。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
PY="python -I -B"   # -I 會忽略 PYTHONDONTWRITEBYTECODE，所以另加 -B
F="$HERE/frozen"
W="$(mktemp -d)" || exit 1
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
finish() { rm -rf "$W"; [ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2; }
trap finish EXIT
section() { printf '\n######## %s\n' "$1"; }
cd "$W" || exit 1   # 不在 /tmp 根目錄跑 python（BIBLE：/tmp 有不明的 trace.py）

if [ "${CH36_FETCH:-0}" = "1" ]; then
  section "0. 重抓（CH36_FETCH=1）→ /tmp/av-ch36-cache，和凍結樣本比對"
  C=/tmp/av-ch36-cache; mkdir -p "$C/hf" "$C/tbsub"
  DS="https://datasets-server.huggingface.co"
  get() { curl -sS -f -o "$1" "$2" && echo "抓到 $(basename "$1")（$(wc -c < "$1" | tr -d ' ') bytes）"; }
  get "$C/hf/princeton-nlp__SWE-bench_Verified__test_0.json" "$DS/rows?dataset=princeton-nlp%2FSWE-bench_Verified&config=default&split=test&offset=0&length=1"
  get "$C/hf/SWE-bench__SWE-bench_Verified__test_0.json" "$DS/rows?dataset=SWE-bench%2FSWE-bench_Verified&config=default&split=test&offset=0&length=1"
  get "$C/hf/SWE-bench__SWE-bench_Verified__statistics.json" "$DS/statistics?dataset=SWE-bench%2FSWE-bench_Verified&config=default&split=test"
  get "$C/test_separable_base.py" "https://raw.githubusercontent.com/astropy/astropy/d16bfe05a744909de4b27f5875fe0d4ed41ce607/astropy/modeling/tests/test_separable.py"
  get "$C/leaderboards.json" "https://raw.githubusercontent.com/SWE-bench/swe-bench.github.io/master/data/leaderboards.json"
  swe_sha="$(gh api 'repos/SWE-bench/swe-bench.github.io/commits?path=data/leaderboards.json&per_page=1' --jq '.[0].sha')"
  tb_sha="$(gh api 'repos/harbor-framework/terminal-bench/commits?path=leaderboard/submissions&per_page=1' --jq '.[0].sha')"
  for f in $(gh api 'repos/harbor-framework/terminal-bench/contents/leaderboard/submissions' --jq '.[].name'); do
    [ -s "$C/tbsub/$f" ] || gh api "repos/harbor-framework/terminal-bench/contents/leaderboard/submissions/$f" --jq .content | base64 -d > "$C/tbsub/$f"
  done
  $PY "$HERE/make_excerpts.py" "$C/leaderboards.json" "$C/tbsub" "$C/excerpts" "$swe_sha" "$tb_sha"
  $PY - "$F" "$C" <<'EOF'
import json, pathlib, sys
F, C = map(pathlib.Path, sys.argv[1:3])
def rows(p): return [r["row"] for r in json.loads(p.read_text())["rows"]]
for n in ("princeton-nlp__SWE-bench_Verified__test_0.json", "SWE-bench__SWE-bench_Verified__test_0.json"):
    same = rows(F / "hf" / n) == rows(C / "hf" / n)
    print(f"{n}: {'與凍結樣本相同' if same else '!!! 與凍結樣本不同（資料集更新了？）'}")
for n in ("swebench_verified_excerpt.json", "terminal_bench_4-1-0_excerpt.json"):
    a, b = json.loads((F / "leaderboards" / n).read_text()), json.loads((C / "excerpts" / n).read_text())
    print(f"{n}: 凍結 {a['source_commit'][:7]} {len(a['rows'])} 列 → 現在 {b['source_commit'][:7]} {len(b['rows'])} 列"
          + ("（相同）" if a["rows"] == b["rows"] else "（排行榜變了：章節裡的數字以凍結日期為準）"))
EOF
  $PY "$HERE/param_map.py" "$C/hf/SWE-bench__SWE-bench_Verified__test_0.json" "$C/test_separable_base.py" | head -1
fi

section "1. princeton-nlp/SWE-bench_Verified 第 0 筆：欄位與角色"
$PY "$HERE/inspect_instance.py" "$F/hf/princeton-nlp__SWE-bench_Verified__test_0.json"

section "2. SWE-bench/SWE-bench_Verified 第 0 筆：同一題，多了 eval_script"
$PY "$HERE/inspect_instance.py" "$F/hf/SWE-bench__SWE-bench_Verified__test_0.json" | sed -n '1p;/原始型別/,$p'

section "3. 另外 5 筆（offset 120–124）：測試指令只跑 test_patch 碰到的測試模組"
$PY "$HERE/inspect_instance.py" "$F/hf/SWE-bench__SWE-bench_Verified__test_120-124.json" --brief

section "4. 500 題的欄位統計"
$PY "$HERE/stats.py" "$F/hf/SWE-bench__SWE-bench_Verified__statistics.json"

section "5. astropy-12907：parametrize 編號對回字典鍵"
$PY "$HERE/param_map.py" "$F/hf/SWE-bench__SWE-bench_Verified__test_0.json" "$F/hf/astropy-12907_base_compound_model_keys.json"

section "6. 排行榜片段"
$PY "$HERE/leaderboard.py" "$F/leaderboards"

section "7. Ch 35 的 b1-allocate → SWE-bench 格式（F2P/P2P 由實跑推導）"
if ! diff -rq "$HERE/tabsplit_task/from_ch35/b1-allocate" "$AV_ROOT/lab/ch35/tasks/b1-allocate" >/dev/null 2>&1; then
  echo "（注意：lab/ch35/tasks/b1-allocate 和本章凍結的副本不同；本章用凍結副本）"
fi
$PY "$HERE/to_swebench.py" "$HERE/tabsplit_task/from_ch35/b1-allocate" "$W/inst"
for f in "$W"/inst/*.json; do
  cmp -s "$f" "$HERE/tabsplit_task/$(basename "$f")" && echo "$(basename "$f")：與 lab 裡的版本一致" \
    || echo "!!! $(basename "$f") 與 lab/ch36/tabsplit_task/ 裡的版本不同"
done

section "8. 迷你 harness：六個候選 patch × 兩個 instance × 兩種評分器"
$PY "$HERE/grade_all.py" "$HERE/tabsplit_task"

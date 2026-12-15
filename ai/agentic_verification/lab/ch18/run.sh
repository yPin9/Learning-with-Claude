#!/usr/bin/env bash
# Ch 18 引用的所有輸出都由這支腳本重現。不呼叫任何 agent：模型的回覆凍結在 lab/runs/ch18/{ach,spec}/，
# 這裡只重新抽出測試、重跑過濾器與 mutmut。付費實驗本身是 agent_experiment.sh。
# 用法：bash ai/agentic_verification/lab/ch18/run.sh        （這台機器上約 10–11 分鐘；兩輪過濾各 4 分鐘左右）
#       CH18_LOAD=1 bash .../run.sh                      另外跑第 11 節的負載重現（多 2–4 分鐘，期間會開 10 個忙迴圈）
#
# 寫入的位置：/tmp/av-scratch/ch18/replay/（中性副本、修好版、過濾結果、每個政策各一份 mutmut 工作目錄）。
# 這支腳本不執行任何 git 寫入指令；結尾的保險絲只確認課程 repo 的 HEAD 沒變。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1   # 不在 lab/ch18/ 留 __pycache__
R=/tmp/av-scratch/ch18/replay
RUNS="$AV_ROOT/lab/runs/ch18"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo none)"
mkdir -p "$(dirname "$R")"
if git -C "$(dirname "$R")" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "!!! $(dirname "$R") 在 git repo 裡，停止" >&2; exit 3
fi
rm -rf "$R"; mkdir -p "$R"
cd "$HERE" || exit 1
section() { printf '\n######## %s\n' "$1"; }

section "0. versions"
python --version; python -c "import importlib.metadata as m; print('mutmut', m.version('mutmut'))"; python -m pytest --version
grep -E '^(claude|model flag):' "$RUNS/ach/meta.txt"

section "1. 中性副本 + mutmut：settle、allocate 的倖存者"
bash "$AV_ROOT/lab/tools/agent-copy.sh" "$R/ws" | sed "s#$R/##"
cat mutmut.toml >> "$R/ws/pyproject.toml"
(cd "$R/ws" && mutmut run 2>&1 | tr '\r' '\n' | grep -v '^\s*$' | tail -1)
python score.py "$R/ws" before
python -c 'from mut import verdicts; from pathlib import Path
s = sorted((n for n, v in verdicts(Path("'"$R/ws"'")).items() if v == "survived"), key=lambda n: (n.split(".")[1], int(n.rsplit("_", 1)[1])))
for mod in ("allocate", "settle"):
    xs = [n.rsplit("_", 1)[1] for n in s if n.split(".")[1] == mod]
    print(f"{mod} survivors ({len(xs)}):", " ".join(xs))'

section "2. 校準：用單行替換套 mutant、只跑該模組原本的測試，判決是否和 mutmut 一致"
python mut.py calibrate "$R/ws"

section "3. 一個 prompt 的結尾（allocate #27，ach 版）"
python make_prompt.py "$R/ws" tabsplit.allocate.x_allocate__mutmut_27 ach | tail -9
cmp -s <(python make_prompt.py "$R/ws" tabsplit.allocate.x_allocate__mutmut_27 ach) "$RUNS/ach/allocate.x_allocate__mutmut_27.prompt.txt" \
  && echo "（和凍結的 prompt 逐字相同）" || echo "!!! 和凍結的 prompt 不同"

section "4. 凍結的回覆：兩個 prompt 對 allocate #27 的完整回覆"
for v in ach spec; do
  echo "--- $v"
  python -c 'import json, sys; print(json.load(open(sys.argv[1]))["result"])' "$RUNS/$v/allocate.x_allocate__mutmut_27.json"
done

section "5. 修好版（B1、B5 修掉；Ch 14 的 make_variants.py）"
bash "$AV_ROOT/lab/tools/agent-copy.sh" "$R/neutral" >/dev/null
python "$AV_ROOT/lab/ch14/make_variants.py" "$R/neutral" "$R/variants" >/dev/null
python show_fixed.py "$R/ws" original
python show_fixed.py "$R/variants/fixed" fixed

section "6. 過濾器：ach（『在現在的版本上通過、在 mutant 上失敗』）"
python filter.py "$R/ws" "$R/variants/fixed" "$RUNS/ach" "$R/kept-ach"

section "7. 過濾器：spec（『從規格推預期值；原碼違反規格也照寫』）"
python filter.py "$R/ws" "$R/variants/fixed" "$RUNS/spec" "$R/kept-spec"

section "8. 被第 2 步（在原碼上通過）丟掉的 REVEAL 測試：依模組計數"
python - "$R" <<'PY'
import json, sys, collections
for v in ("ach", "spec"):
    rows = json.load(open(f"{sys.argv[1]}/kept-{v}/filter.json"))
    c = collections.Counter(r["mutant"].split(".")[0] for r in rows for x in r["cells"].values() if x == "REVEAL")
    print(v, dict(c))
PY

section "9. 模型宣稱 EQUIVALENT 的回覆，與一個「規格等價」判斷在有 bug 的原碼上不成立的例子"
python - "$RUNS" <<'PY'
import json, sys, pathlib
for v in ("ach", "spec"):
    for p in sorted(pathlib.Path(sys.argv[1], v).glob("*.json")):
        r = json.loads(p.read_text())["result"]
        if r.lstrip().startswith("EQUIVALENT"):
            print(f"[{v}] {p.stem}: {' '.join(r.split()[1:])}")
PY
echo "--- settle #9（排序方向）在 spec 版為它寫的殺手輸入上"
python show_mutant.py "$R/ws" tabsplit.settle.x_settle__mutmut_9 '{"a": 20, "d": 30, "b": -20, "c": -20, "e": -10}'

section "10. 人審輔助：依斷言形狀分類，三種政策各重跑一次 mutmut"
score() {  # score <標籤> <測試資料夾或空字串>
  # 模型寫的測試裡有自帶 1 秒看門狗的；機器忙時它在原碼上也會逾時，mutmut 的 stats run 就整個中止
  # （"failed to collect stats"，見第 11 節）。這裡印出失敗訊息後重跑，最多 3 次。
  local w="$R/score-$1" try out
  for try in 1 2 3; do
    rm -rf "$w"; cp -R "$R/neutral" "$w"; cat mutmut.toml >> "$w/pyproject.toml"
    [ -n "$2" ] && cp "$2"/test_*.py "$w/tests/"
    out="$(cd "$w" && mutmut run 2>&1 | tr '\r' '\n')"
    grep -q "failed to collect stats" <<<"$out" || break
    echo "  [$1 第 $try 次] mutmut 中止：$(grep -E '^FAILED' <<<"$out" | head -1)"
  done
  python score.py "$w" "$1"
}
for v in ach spec; do
  for p in all nolock property; do python review.py "$R/kept-$v" "$p" "$R/rev-$v-$p"; done
done
score before ""
for v in ach spec; do for p in all nolock property; do score "$v-$p" "$R/rev-$v-$p"; done; done
echo "--- 各政策之後還活著的（timeout 算 detected，不列）"
for l in ach-all ach-property spec-all spec-property; do
  printf '%-14s' "$l"; (cd "$R/score-$l" && mutmut results 2>&1 | grep -E '(settle|allocate).*survived' | sed -E 's/.*x_(settle|allocate)__mutmut_([0-9]+).*/\1#\2/' | tr '\n' ' '); echo
done

section "11. 模型寫的看門狗在負載下不穩定：背景開 10 個忙迴圈，對 spec-all 從頭跑 mutmut 3 次（每次結果可能不同）"
if [ "${CH18_LOAD:-0}" = 1 ]; then
  w="$R/load"; LOAD_PIDS=()
  trap 'kill "${LOAD_PIDS[@]}" 2>/dev/null' EXIT INT TERM    # 不論怎麼結束都收掉忙迴圈
  for k in $(seq 10); do python -c "while True: pass" & LOAD_PIDS+=($!); done
  for k in 1 2 3; do
    rm -rf "$w"; cp -R "$R/neutral" "$w"; cat mutmut.toml >> "$w/pyproject.toml"; cp "$R/rev-spec-all"/test_*.py "$w/tests/"
    out="$(cd "$w" && mutmut run 2>&1 | tr '\r' '\n')"
    if grep -q "failed to collect stats" <<<"$out"; then
      echo "run $k: $(grep -E '^(Failed:|FAILED|failed to collect)' <<<"$out" | tr '\n' ' ')"
    else
      echo "run $k: ok"
    fi
  done
  kill "${LOAD_PIDS[@]}" 2>/dev/null; wait 2>/dev/null; trap - EXIT INT TERM
else
  echo "（預設跳過；CH18_LOAD=1 才跑）"
fi

section "12. 花費（凍結的 total_cost_usd 加總）"
python - "$RUNS" <<'PY'
import json, sys, pathlib, collections
for v in ("ach", "spec"):
    rs = [json.loads(p.read_text()) for p in sorted(pathlib.Path(sys.argv[1], v).glob("*.json"))]
    models = collections.Counter(m for r in rs for m in r.get("modelUsage", {}))
    print(f"{v}: {len(rs)} calls, US${sum(r['total_cost_usd'] for r in rs):.4f}, turns={sorted({r['num_turns'] for r in rs})}, models={dict(models)}")
PY

[ "$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo none)" = "$REPO_HEAD" ] \
  || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2

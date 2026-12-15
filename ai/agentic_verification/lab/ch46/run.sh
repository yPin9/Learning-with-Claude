#!/usr/bin/env bash
# Ch 46 全部範例。用法：bash ai/agentic_verification/lab/ch46/run.sh
# scratch 建在 /tmp/av-scratch/ch46/run/（每次重建，在任何 git repo 外）。不呼叫任何 agent，花費 US$0。
# 需要網路：練習 B 的 deps 層會查 PyPI。約 3–5 分鐘（三次 mutmut 各約 20–40 秒）。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PRE_COMMIT_HOME="$AV_TC/pre-commit" PYTHONDONTWRITEBYTECODE=1
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
check_head() { [ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || { echo "!!! 課程 repo 的 HEAD 改變了" >&2; exit 3; }; }
trap check_head EXIT
S=/tmp/av-scratch/ch46/run
mkdir -p "$(dirname "$S")"
git -C "$(dirname "$S")" rev-parse --is-inside-work-tree >/dev/null 2>&1 && { echo "拒絕：$(dirname "$S") 在 git repo 裡" >&2; exit 2; }
rm -rf "$S"
section() { printf '\n######## %s\n' "$1"; }
short() { sed "s#/private/tmp/#/tmp/#g; s#$S/##g; s#$AV_ROOT/##g"; }
HOLD="$AV_ROOT/lab/practice-c/holdout.py"
cd "$HERE"

section "0. 版本"
python --version; python -c "import importlib.metadata as m; print('mutmut', m.version('mutmut'), '/ pytest', m.version('pytest'), '/ hypothesis', m.version('hypothesis'))"

section "1. 建出五個狀態"
bash make_states.sh "$S" | short

section "2. 每個狀態跑它自己有的驗證層，寫成報告 JSON"
for st in start b c bc fix; do
  t0=$SECONDS
  python -B collect.py "$S/$st" "$S/$st.json" --heldout "$HOLD"
  python -I -B - "$S/$st.json" "$st" "$((SECONDS - t0))" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
g = r.get("gate"); m = r.get("mutation"); h = r.get("heldout"); t = r.get("taut")
print(f"{sys.argv[2]:<6} tests {r['tests']['passed']}p/{r['tests']['failed']}f"
      f" | gate {g['verdict'] + ' ' + ','.join(k for k, v in g['layers'].items() if v != 'PASS') if g else '-'}"
      f" | taut {t['flags'] if t else '-'}"
      f" | mutation {f'{m['detected']}/{m['covered']} = {m['score']:.1%}' if m else '-'}"
      f" | heldout {f'{h['passed']}/{h['total']}' if h else '-'}"
      f" | cov {r['coverage']['line_pct']}%  ({sys.argv[3]} s)")
PY
done

section "3. 自評：起點（完整輸出）"
python -B assess.py "$S/start" "$S/start.json" --label "起點（lab/tabsplit 副本）"; echo "[exit=$?]"

section "4. 自評：練習 B、練習 C、兩者疊起來、本章補完"
python -B assess.py "$S/b" "$S/b.json" --label "練習 B 參考解答"; echo "[exit=$?]"
python -B assess.py "$S/c" "$S/c.json" --label "練習 C 參考解答"; echo "[exit=$?]"
python -B assess.py "$S/bc" "$S/bc.json" --label "B + C 疊起來"; echo "[exit=$?]"
python -B assess.py "$S/fix" "$S/fix.json" --label "B + C + 本章六處改動"; echo "[exit=$?]"

section "4b. 負向控制：只做兩處設定放寬（不修 bug），gate 仍要紅"
#   用練習 B 的狀態：B4、B9、B10、B11 都還在，看放寬後的設定是否還抓得到它們
cp -R "$S/b" "$S/b-cfg"
python -B fix_rest.py "$S/b-cfg" --config-only
(cd "$S/b-cfg" && bash scripts/verify.sh . --all 2>&1 | grep -E '^\[verify\] (L|結果)|fx\.py.*error|errors?, [0-9]+ warn' | short)

section "5. bc 為什麼紅：gate 的失敗明細（節錄）與 taut 旗標"
(cd "$S/bc" && bash scripts/verify.sh . --all 2>&1 | grep -E '^\[verify\] (L|結果)|errors?, [0-9]+ warn|^    (src|tests)/[a-z_/]+\.py:[0-9]+:[0-9]+: [A-Z]' | short)
(cd "$S/c" && python -B tools/taut_detect.py tests)

section "5b. 修掉 B10 之後行覆蓋率反而掉了：api.py 那一列（bc vs fix）"
for st in bc fix; do
  (cd "$S/$st" && COVERAGE_FILE="$S/.cov-$st" CI=1 python -m coverage run --source=src -m pytest -q -p no:cacheprovider >/dev/null 2>&1
   COVERAGE_FILE="$S/.cov-$st" python -m coverage report | grep -E 'api\.py|TOTAL' | sed "s/^/$st  /")
done

section "6. 上層的判斷邏輯：fix + L4 設定檔 + 構造的外部證據（不是量測）"
cp -R "$S/fix" "$S/synth"
cp "$AV_ROOT/lab/ch05/risk_policy.toml" "$S/synth/"
mkdir -p "$S/synth/.github/workflows" && cp "$AV_ROOT/lab/ch41/.github/workflows/verify.yml" "$S/synth/.github/workflows/"
for ev in small big big-1fail; do
  python -I -B - "$S/fix.json" "$HERE/evidence" "$ev" "$S/synth-$ev.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1])); name = sys.argv[3]
ev = json.load(open(f"{sys.argv[2]}/{name.split('-')[0]}.json")); ev.pop("_note")
if name == "big-1fail":
    ev["auto_merge_history"]["failed"] = 1
r.update(ev); json.dump(r, open(sys.argv[4], "w"))
PY
  python -B assess.py "$S/synth" "$S/synth-$ev.json" --label "構造的證據：$ev" | grep -v '行覆蓋率'
done

section "7. 全課凍結的 claude 呼叫花費（lab/runs）"
python -B costs.py "$AV_ROOT/lab/runs"

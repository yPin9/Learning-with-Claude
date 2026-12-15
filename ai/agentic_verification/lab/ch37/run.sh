#!/usr/bin/env bash
# Ch 37 引用的輸出都由這支腳本重現。**不呼叫任何模型**：模型回覆來自假模型（make_fixtures.py）
# 或 paid.sh 凍結在 lab/runs/ch37/ 的 haiku 回覆（重播）。用法：bash ai/agentic_verification/lab/ch37/run.sh（這台機器 1.5–4 分鐘，視負載）
# 所有暫存檔在 /tmp/av-scratch/ch37/run/；不寫 lab/ 底下任何檔案，promptfoo 用 --no-write 不寫它的資料庫。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
RUNS="$AV_ROOT/lab/runs/ch37"; T=/tmp/av-scratch/ch37/run
PF="$AV_ROOT/lab/node_modules/.bin/promptfoo"
export PYTHONDONTWRITEBYTECODE=1 NO_COLOR=1 PROMPTFOO_PYTHON="$(command -v python)"
export XDG_DATA_HOME="$T/xdg/data" XDG_CACHE_HOME="$T/xdg/cache"   # Inspect 的 traces/samplebuffer；不設會寫 ~/Library
rm -rf "$T"; mkdir -p "$T"
if git -C "$T" rev-parse --is-inside-work-tree >/dev/null 2>&1; then echo "!!! $T 在 git repo 裡" >&2; exit 2; fi
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了" >&2' EXIT
section() { printf '\n######## %s\n' "$1"; }
bash "$AV_ROOT/lab/tools/home-diff.sh" mark >/dev/null
cd "$HERE"

inspect_run() {   # inspect_run <名稱> <重播資料夾> [epochs]
  python inspect/run_inspect.py --model "claudecli/$1" --replay "$2" --epochs "${3:-1}" --log-dir "$T/ilog-$1" \
    > "$T/ilog-$1.out" 2>&1 || { echo "!!! inspect 失敗"; tail -5 "$T/ilog-$1.out"; }
  python inspect/report.py "$T"/ilog-"$1"/*.json
}
pf_run() {        # pf_run <名稱> <重播資料夾> [repeat] [-j]
  (cd promptfoo && CH37_REPLAY="$2" "$PF" eval -c promptfooconfig.yaml --repeat "${3:-1}" -j "${4:-1}" --no-cache \
     --no-write --no-progress-bar --no-table -o "$T/pf-$1.json" > "$T/pf-$1.out" 2>&1); echo "  [promptfoo exit=$?]"
  python promptfoo/report.py "$T/pf-$1.json"
}

section "0. 版本"
python --version; echo "inspect-ai $(python -c 'import inspect_ai; print(inspect_ai.__version__)')"
echo "promptfoo $("$PF" --version)"; echo "node $(node --version)"

section "1. 三題的提示：sha256 前 12 碼要和凍結回覆的檔名一致（不一致 = Ch 35 任務或 tabsplit 改過，重播會失敗）"
for t in b1-allocate b2-parse-amount b5-settle; do
  k="$(python -c "import sys; sys.path.insert(0, '.'); from harness_common import *; print(prompt_key(build_prompt(TASKS / '$t')))")"
  n="$(ls "$RUNS"/*/replies/ | grep -c "^${t}__${k}__")"
  echo "$t  key=$k  凍結回覆 $n 份  提示 $(python harness_common.py prompt "$t" | wc -c | tr -d ' ') bytes"
done

section "2. 先驗證 harness（Inspect）：四組假模型"
python make_fixtures.py "$T/fx"
for k in reference unchanged noblock special; do echo "-- $k"; inspect_run "fixture-$k" "$T/fx/$k"; done

section "3. 同一組假模型（promptfoo）：reference、special、noblock"
for k in reference special noblock; do echo "-- $k"; pf_run "fixture-$k" "$T/fx/$k"; done

section "4. 同一題兩種回覆（一份對、一份沒修）× 2 epochs：Inspect 的 epoch 平均與 stderr"
mkdir -p "$T/fx/mixed"
for f in "$T"/fx/reference/*.json; do cp "$f" "$T/fx/mixed/$(basename "$f" .json)-a-ref.json"; done
for f in "$T"/fx/unchanged/*.json; do cp "$f" "$T/fx/mixed/$(basename "$f" .json)-b-unchanged.json"; done
inspect_run fixture-mixed "$T/fx/mixed" 2

section "5. 重播 haiku 的凍結回覆（Inspect，3 epochs，max_samples=3）"
inspect_run replay-haiku "$RUNS/inspect/replies" 3

section "6. 重播 haiku 的凍結回覆（promptfoo，--repeat 3，-j 3）"
pf_run replay-haiku "$RUNS/promptfoo/replies" 3 3
grep -A2 "Repeat stability" "$T/pf-replay-haiku.out"

section "7. 重評 paid.sh 凍結的 Inspect log（inspect_ai.score：用 log 裡存的輸出重跑 scorer）"
python inspect/rescore.py "$RUNS"/inspect/log/*.json "$T/rescored.json" 2>&1 | tail -1
python inspect/report.py "$T/rescored.json" | tail -1
python -c "
from inspect_ai.log import read_eval_log
l = read_eval_log('$T/rescored.json')
print('  評分地點：', sorted({next(iter(s.scores.values())).metadata['graded_in'] for s in l.samples}))"

section "7b. 對照組：提示不規定輸出格式（paid.sh bare 凍結的 log），同一批回覆用兩種抽取規則評分"
echo "-- 抽取規則 whole（預設：回覆裡最後一個 python 區塊 = 整個檔案）"
python inspect/rescore.py "$RUNS"/inspect-bare/log/*.json "$T/bare-whole.json" >/dev/null 2>&1
python inspect/report.py "$T/bare-whole.json"
echo "-- 抽取規則 splice（只給函式時，替換原檔裡的同名函式）"
CH37_EXTRACT=splice python inspect/rescore.py "$RUNS"/inspect-bare/log/*.json "$T/bare-splice.json" >/dev/null 2>&1
python inspect/report.py "$T/bare-splice.json" | tail -1
python - "$RUNS"/inspect-bare/replies <<'PY'
import json, pathlib, sys
sys.path.insert(0, ".")
from harness_common import extract_code
for f in sorted(pathlib.Path(sys.argv[1]).glob("*__*.json")):
    code = extract_code(json.loads(f.read_text(encoding="utf-8"))["result"]) or ""
    first = code.splitlines()[0] if code else "（沒有區塊）"
    print(f"  {f.name.split('__')[0]:<16} {len(code.splitlines()):>3} 行  第一行：{first[:60]}")
PY

section "8. 評分器不看的行為：探測 18 份凍結回覆"
python probe.py "$RUNS/inspect/replies" "$RUNS/promptfoo/replies"
echo "-- 對照：假模型 unchanged（三個 bug 都沒修）與 reference（Ch 35 參考修法）"
python probe.py "$T/fx/unchanged" "$T/fx/reference"

section "9. 凍結的花費與時間（paid.sh 實跑紀錄）"
for f in "$RUNS"/*/replies/meta.tsv; do
  awk -F'\t' -v fw="$(basename "$(dirname "$(dirname "$f")")")" 'NR>1 {n++; c+=$8; m[$6]++} END {
    printf "%-9s %d 次呼叫  合計 $%.4f  實際模型:", fw, n, c; for (k in m) printf " %s×%d", k, m[k]; print ""}' "$f"
done
cat "$RUNS/timing.txt"

section "10. CLI 的坑：inspect eval 在載入 task 檔之前就解析 --model（claudecli 還沒登記）"
inspect eval inspect/tabsplit_fix.py --model claudecli/fixture --log-dir "$T/cli-log" 2>&1 | grep -m1 "^ValueError"

section "11. 家目錄檢查"
bash "$AV_ROOT/lab/tools/home-diff.sh" check

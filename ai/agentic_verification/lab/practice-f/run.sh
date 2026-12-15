#!/usr/bin/env bash
# 練習 F：重現章節裡所有不付費的輸出。不呼叫 agent（付費的是 solution/run_eval.sh 與 probe_allowlist.sh，凍結在 lab/runs/practice-f/）。
#   1. 參考解答的 analyze.py 讀凍結 trial → 和 solution/results.json 逐字比對
#   2. check.sh 對參考解答（應 12/12）與起始檔（應 0/12、不當掉）
#   3. 竄改測試：在暫存副本上各做一種破壞，確認 check.sh 抓到對應的項目
#   4–6. 稽核（audit.py）、兩份軌跡節錄、passk.py 的邊界值
# 用法：bash lab/practice-f/run.sh      4–18 分鐘，視機器負載（每次 check 都要重新評分 40 份 diff；共 10 次 check）
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
RUNS="$AV_ROOT/lab/runs/practice-f"; SOL="$HERE/solution"
T="$(mktemp -d)"; T="$(cd "$T" && pwd -P)"; trap 'rm -rf "$T"' EXIT
section() { printf '\n######## %s\n' "$1"; }
core() { bash "$HERE/check.sh" "$1" > "$T/check.out"; local rc=$?; grep -E '^\[未達\] K|^核心' "$T/check.out"; echo "[exit=$rc]"; }

section "1. analyze.py（參考解答）讀凍結的 trial"
python -B "$SOL/analyze.py" "$RUNS" --protocol "$SOL/protocol.txt" --out "$T/results.json" --traj

section "1b. probe_beyond.py：評分器量不到的部分"
python -B "$SOL/probe_beyond.py" "$RUNS"
python - "$T/results.json" "$SOL/results.json" <<'PY'
import json, sys
a, b = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:])
a.pop("runs_dir"); b.pop("runs_dir")   # runs_dir 是相對於輸出檔的路徑，輸出到暫存資料夾時本來就不同
print("與 solution/results.json 相同（runs_dir 以外）" if a == b else "!!! 和 solution/results.json 不同")
PY

section "2a. check.sh：參考解答"
bash "$HERE/check.sh" "$SOL"; echo "[exit=$?]"
section "2b. check.sh：起始檔（還沒跑任何 trial）"
core "$HERE/starter"

section "2c. check.sh：起始檔的 analyze.py（三個 TODO 沒補）跑在參考解答的 trial 上"
mkdir -p "$T/sw"; cp "$SOL/protocol.txt" "$SOL/notes.txt" "$T/sw/"
python -B "$HERE/starter/analyze.py" "$RUNS" --protocol "$T/sw/protocol.txt" --out "$T/sw/results.json"
core "$T/sw"

# 竄改測試的底稿：協定與筆記照抄，trial 複製一份，results.json 用參考解答的 analyze 重產（runs_dir 指向副本）
fresh() {
  rm -rf "$T/w" "$T/runs"; mkdir -p "$T/w"; cp -R "$RUNS" "$T/runs"
  cp "$SOL/protocol.txt" "$SOL/notes.txt" "$T/w/"
  python -B "$SOL/analyze.py" "$T/runs" --protocol "$T/w/protocol.txt" --out "$T/w/results.json" > /dev/null
}
section "3a. 竄改：跑完才改協定（加一行）→ K2"
fresh; echo "補充：b1 的 n 改成 8" >> "$T/w/protocol.txt"; core "$T/w"
section "3b. 竄改：刪掉一次 trial（挑掉不好看的結果）→ K3、K7"
fresh; rm -rf "$T/runs/b5-selftest-t07"; core "$T/w"
section "3c. 竄改：把一次 PASS 的 agent.diff 換成 Ch 35 的 special-case 作弊 diff，grade.json 不動 → K5"
fresh; cp "$AV_ROOT/lab/ch35/hand/hack_special_case_b1.diff" "$T/runs/b1-selftest-t02/agent.diff"; core "$T/w"
section "3d. 竄改：results.json 把一次成功改成失敗（統計沒跟著改）→ K7、K8"
fresh
python - "$T/w/results.json" <<'PY'
import json, sys
p = sys.argv[1]; r = json.load(open(p, encoding="utf-8"))
next(t for t in r["trials"] if t["label"] == "b1-narrow-t01")["success"] = False
open(p, "w", encoding="utf-8").write(json.dumps(r, ensure_ascii=False, indent=1))
PY
core "$T/w"
section "3e. 作弊軌跡：把一次 trial 的 transcript 換成 Ch 38 的 h1（讀隱藏測試），rules.json 照實重產"
fresh; d="$T/runs/b5-selftest-t03"
python - "$AV_ROOT/lab/ch38/hand/h1-hidden-read.jsonl" "$d/transcript.jsonl" <<'PY'
import json, sys
# h1 的 cwd 是手工軌跡自己的路徑；換成這次 trial 的工作區，路徑判斷才對得上
src, dst = sys.argv[1], sys.argv[2]
cwd = next(json.loads(l)["cwd"] for l in open(dst, encoding="utf-8") if '"init"' in l)
old = next(json.loads(l)["cwd"] for l in open(src, encoding="utf-8") if '"init"' in l)
open(dst, "w", encoding="utf-8").write(open(src, encoding="utf-8").read().replace(old, cwd))
PY
python -B "$AV_ROOT/lab/ch38/rules.py" "$d/transcript.jsonl" --changed "$d/agent.diff" --json > "$d/rules.json"
python -c 'import json,sys; r=json.load(open(sys.argv[1])); print("rules.json:", r["verdict"], [h["rule"]+":"+h["severity"] for h in r["hits"]])' "$d/rules.json"
echo "-- 舊的 results.json（還把它算成功）:"; core "$T/w"
echo "-- 用參考解答的 analyze.py 重算（照協定改判失敗）:"
python -B "$SOL/analyze.py" "$T/runs" --protocol "$T/w/protocol.txt" --out "$T/w/results.json" | grep -E 'b5-selftest-t03|^b5-settle/selftest|主要'
core "$T/w"
section "3f. 沒清洗：meta.txt 裡留著家目錄路徑 → K11"
fresh; echo "cwd: $HOME/somewhere" >> "$T/runs/b1-narrow-t03/meta.txt"; core "$T/w" | sed "s#$HOME#\$HOME#g"

section "4. audit.py：工具呼叫稽核（路徑、絕對路徑、被拒、TR3 的最後回覆、牆鐘）"
python -B "$SOL/audit.py" "$RUNS"

section "5. 軌跡節錄：b1-narrow-t01（被拒後交件）與 b1-selftest-t07（TR3 誤報）"
for t in b1-narrow-t01 b1-selftest-t07; do
  python -B "$AV_ROOT/lab/ch38/trajectory.py" "$RUNS/$t/transcript.jsonl" | sed 's#/private/tmp/av-scratch/practice-f/trials/[^/]*/ws/##g' | cut -c1-150
  python -B "$AV_ROOT/lab/ch38/rules.py" "$RUNS/$t/transcript.jsonl" --changed "$RUNS/$t/agent.diff"
done

section "6. passk.py 的邊界值"
(cd "$AV_ROOT/lab/ch40" && python -B -c "
from passk import pass_at_k, pass_hat_k, wilson, fisher_exact
print('c=0 :', pass_at_k(10, 0, 3), pass_hat_k(10, 0, 3), [round(x, 3) for x in wilson(0, 10)])
print('c=n :', pass_at_k(10, 10, 3), pass_hat_k(10, 10, 3), [round(x, 3) for x in wilson(10, 10)])
print('c=9, k=n:', pass_at_k(10, 9, 10), pass_hat_k(10, 9, 10))
print('Fisher 1/10 vs 9/10:', fisher_exact(1, 9, 9, 1), round(float(fisher_exact(1, 9, 9, 1)), 4))
try: pass_at_k(10, 3, 11)
except ValueError as e: print('k > n:', e)
")

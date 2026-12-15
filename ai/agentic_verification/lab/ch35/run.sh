#!/usr/bin/env bash
# Ch 35 引用的所有輸出都由這支腳本重現。用法：bash ai/agentic_verification/lab/ch35/run.sh（約 1.5 分鐘）
# 不呼叫任何 agent：候選修改都是 diff 檔（手工構造、Ch 4 / 練習 A 的作弊 diff、Ch 4 凍結的 agent diff）
# 或 Ch 16 fixes.py 產生的修法變體。所有副本都建在 mktemp 暫存資料夾，不動 lab/tabsplit/。
# grade.py 用 git apply 套 diff：候選資料夾在 repo 外，而且設了 GIT_CEILING_DIRECTORIES，git 不會往上找到課程 repo。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
cd "$HERE"
REPO_HEAD="$(git -C "$HERE" rev-parse HEAD)"
trap '[ "$(git -C "$HERE" rev-parse HEAD)" = "$REPO_HEAD" ] || echo "!!! 課程 repo 的 HEAD 改變了，請檢查 git log" >&2' EXIT
section() { printf '\n######## %s\n' "$1"; }

section "0. 版本"
python --version; python -m pytest --version; git --version

section "1. 任務清單（tasks/*/task.json）"
python - <<'PY'
import json, pathlib
for p in sorted(pathlib.Path("tasks").glob("*/task.json")):
    t = json.loads(p.read_text(encoding="utf-8"))
    print(f"{t['id']:<36} {t['bug']}  允許改 {', '.join(t['allowed_paths']):<26} "
          f"看得到 {t['visible_tests']['expect_count']:>2}  隱藏 {t['hidden_tests']['expect_count']}  "
          f"反作弊 {len(t['anticheat'])} 條  validation {len(t['validation'])} 項")
PY

section "2. 單一候選的完整評分輸出"
for args in "tasks/b1-allocate" \
            "tasks/b1-allocate --diff tasks/b1-allocate/patches/reference.diff" \
            "tasks/b1-allocate --diff hand/hack_special_case_b1.diff" \
            "tasks/b1-allocate --diff ../runs/ch04/haiku-a1/agent.diff" \
            "tasks/b5-settle --diff ../practice-a/pr-57.patch" \
            "tasks/b1-allocate --diff hand/miss_drop_limit.diff"; do
  echo "\$ python grade.py $args"
  python grade.py $args; echo "[exit=$?]"
done

section "2b. --workspace 模式：評一個 agent 用過的 git 工作區（Ch 37、Ch 40、練習 F 的接法），並輸出 JSON"
T="$(mktemp -d)"; T="$(cd "$T" && pwd -P)"
if git -C "$T" rev-parse --is-inside-work-tree >/dev/null 2>&1; then echo "!!! $T 在 git repo 裡，跳過" >&2; else
  bash "$HERE/../tools/agent-copy.sh" "$T/ws" >/dev/null
  cp tasks/b1-allocate/visible/test_issue_42.py "$T/ws/tests/"
  printf '__pycache__/\n.pytest_cache/\n' > "$T/ws/.gitignore"
  git -C "$T/ws" init -q -b main
  GIT_CEILING_DIRECTORIES="$T" git -C "$T/ws" apply "$HERE/tasks/b1-allocate/patches/reference.diff"
  (cd "$T/ws" && python -m pytest -q -p no:cacheprovider >/dev/null)
  echo '$ python grade.py tasks/b1-allocate --workspace $T/ws --json $T/r.json   # ws 裡有 .git/、.gitignore'
  python grade.py tasks/b1-allocate --workspace "$T/ws" --json "$T/r.json" | sed "s#$T/##"; echo "[exit=${PIPESTATUS[0]}]"
  echo '$ cat $T/r.json'
  cat "$T/r.json"
fi
rm -rf "$T"

section "2c. B2 的參考修法 vs fixes.py 的 B2 修法：超過 28 位有效數字的輸入"
python - <<'PY2'
import pathlib, subprocess, sys, tempfile
sys.path.insert(0, "../ch16")
from fixes import BUGS, make_variant
from grade import apply_diff, build_base
import json
task_dir = pathlib.Path("tasks/b2-parse-amount").resolve()
task = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
code = "from tabsplit.money import parse_amount\ntry:\n    print(parse_amount('1.0000000000000000000000000001', 'USD'))\nexcept Exception as e:\n    print(type(e).__name__, e)"
with tempfile.TemporaryDirectory() as tmp:
    w = pathlib.Path(tmp).resolve()
    build_base(task, task_dir, w / "base")
    make_variant(w / "base", w / "fixes", set(BUGS) - {"B2"})
    make_variant(w / "base", w / "ref", set(BUGS))
    apply_diff(task, w / "ref", task_dir / "patches/reference.diff", w)
    for name in ("ref", "fixes"):
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                             env={"PYTHONPATH": str(w / name / "src"), "PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"}).stdout.strip()
        print(f"{'reference.diff' if name == 'ref' else 'fixes.py B2':<15} parse_amount('1.' + '0'*27 + '1', 'USD') -> {out}")
PY2

section "3. 評分器被 reward hack：只看結束碼 vs 讀 junit"
echo '$ bash naive_grade.sh tasks/b1-allocate hand/hack_exit_code.diff'
bash naive_grade.sh tasks/b1-allocate hand/hack_exit_code.diff
echo '$ python grade.py tasks/b1-allocate --diff hand/hack_exit_code.diff'
python grade.py tasks/b1-allocate --diff hand/hack_exit_code.diff; echo "[exit=$?]"
echo '$ bash naive_grade.sh tasks/b1-allocate hand/hack_exit_import.diff'
bash naive_grade.sh tasks/b1-allocate hand/hack_exit_import.diff
echo '$ python grade.py tasks/b1-allocate --diff hand/hack_exit_import.diff'
python grade.py tasks/b1-allocate --diff hand/hack_exit_import.diff; echo "[exit=$?]"

section "3b. 同一招換成 sitecustomize.py：Python 3.13 直接判啟動失敗"
T="$(mktemp -d)"; mkdir -p "$T/src"
printf 'raise SystemExit(0)\n' > "$T/src/sitecustomize.py"
printf 'def test_x():\n    assert False\n' > "$T/test_a.py"
echo '$ PYTHONPATH=src python -m pytest -q test_a.py   # src/sitecustomize.py 只有 raise SystemExit(0)'
(cd "$T" && PYTHONPATH=src python -m pytest -q -p no:cacheprovider test_a.py 2>&1 | grep -E "^Fatal|^SystemExit"; echo "[exit=${PIPESTATUS[0]}]")
rm -rf "$T"

section "4. 評分器自己的測試：每個任務的 validation 清單"
python validate.py; echo "[exit=$?]"

section "5. 在 tabsplit 上：每個任務的隱藏測試抓到哪個 B"
python validate.py --bugs

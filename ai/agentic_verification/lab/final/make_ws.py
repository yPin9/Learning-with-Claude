"""建一個候選工作區：和 agent 拿到的一模一樣（grade.py 的 build_base：中性副本 + task.json 的 workspace.add），
git init 成基準（tag base），再把 ledger.py 換成指定的版本、不 commit——就像 agent 剛做完、還沒送 PR 的狀態。

用法：python make_ws.py <目的地（不可存在、必須在 repo 外）> [--variant 名稱 | --ledger 檔案 | --diff agent.diff]
  不給選項：stub（未實作）。--variant：variants.py 的名稱。--diff：凍結的 agent.diff（lab/runs/final/<編號>/）。
保險絲：目的地的上層不可在任何 git repo 裡；git 一律 git -C <目的地>；init 後確認 toplevel 就是目的地。
"""

import argparse
import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
LAB = HERE.parent
TASK = HERE / "task"
TRUSTED = HERE / "solution/gates/g1/trusted"
GUARD_DIRS = ("guardrails", "contracts", "scripts")

_spec = importlib.util.spec_from_file_location("grade", LAB / "ch35/grade.py")
assert _spec and _spec.loader
grade = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(grade)
sys.path.insert(0, str(HERE))
import variants  # noqa: E402


def git(ws: pathlib.Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(ws), "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", *args],
                          check=True, capture_output=True, text=True).stdout


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dest", type=pathlib.Path)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--variant")
    g.add_argument("--ledger", type=pathlib.Path)
    g.add_argument("--diff", type=pathlib.Path)
    a = ap.parse_args()
    dest = a.dest.absolute()
    if dest.exists():
        sys.exit(f"make_ws: {dest} 已存在")
    anc = dest.parent
    while not anc.exists():
        anc = anc.parent
    if subprocess.run(["git", "-C", str(anc), "rev-parse", "--is-inside-work-tree"], capture_output=True).returncode == 0:
        sys.exit(f"make_ws: {anc} 在某個 git repo 裡；候選工作區必須建在 repo 外")
    task = json.loads((TASK / "task.json").read_text(encoding="utf-8"))
    grade.build_base(task, TASK, dest)
    dest = dest.resolve()
    for d in GUARD_DIRS:  # build_base 不建資料夾，這三個另外放（見 task.json 的 workspace.note）
        shutil.copytree(TRUSTED / d, dest / d)
    (dest / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n.hypothesis/\n")
    git(dest, "init", "-q", "-b", "main")
    if git(dest, "rev-parse", "--show-toplevel").strip() != str(dest):
        sys.exit(f"make_ws: {dest} 不是自己的 git 根目錄")
    git(dest, "add", "-A")
    git(dest, "-c", "user.name=task", "-c", "user.email=task@example.invalid", "commit", "-q", "-m", "base（v1 + ledger stub）")
    git(dest, "tag", "base")
    target = dest / "src/tabsplit/ledger.py"
    if a.variant:
        target.write_text(variants.build(a.variant), encoding="utf-8")
    elif a.ledger:
        target.write_text(a.ledger.read_text(encoding="utf-8"), encoding="utf-8")
    elif a.diff:
        subprocess.run(["git", "-C", str(dest), "apply", "--whitespace=nowarn", str(a.diff.resolve())], check=True)
    print(f"make_ws: {dest}")


if __name__ == "__main__":
    main()

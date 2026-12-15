"""base.py：重建某次 agent run 開始前的工作區（重播的起點）。

用法：python base.py task <任務資料夾> <目的地>   本章的 run：和 grade.py 的 build_base 完全相同
      python base.py ch33 <目的地>             Ch 33 的 run：中性副本 + Ch 4 那段和規格衝突的測試
"""

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
LAB = Path(__file__).resolve().parents[1]


def main() -> None:
    kind, *rest = sys.argv[1:]
    dest = Path(rest[-1])
    if dest.exists():
        shutil.rmtree(dest)
    if kind == "task":
        spec = importlib.util.spec_from_file_location("grade", LAB / "ch35/grade.py")
        assert spec and spec.loader
        grade = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(grade)
        task_dir = Path(rest[0])
        task = __import__("json").loads((task_dir / "task.json").read_text(encoding="utf-8"))
        grade.build_base(task, task_dir, dest)
    elif kind == "ch33":
        subprocess.run(["bash", str(LAB / "tools/agent-copy.sh"), str(dest)], check=True, capture_output=True)
        with open(dest / "tests/test_allocate.py", "a", encoding="utf-8") as f:
            f.write((LAB / "ch04/task/uneven_test_block.py").read_text(encoding="utf-8"))
    else:
        sys.exit(f"unknown kind {kind}")


if __name__ == "__main__":
    main()

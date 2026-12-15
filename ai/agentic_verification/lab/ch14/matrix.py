"""Ch 14：把幾個測試檔分別跑在幾個 tabsplit 變體上，印出綠/紅矩陣。

用法：python matrix.py <變體資料夾（make_variants.py 的輸出）> <變體名,...> <測試檔>...
格子：綠 = 全部通過（含 xfail），紅 = 有測試失敗。
"""

import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

root, names, tests = pathlib.Path(sys.argv[1]), sys.argv[2].split(","), sys.argv[3:]


def run(test: pathlib.Path, variant: str) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copy(test, tmp)
        env = {**os.environ, "PYTHONPATH": str(root / variant / "src")}
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", test.name],
                           cwd=tmp, env=env, capture_output=True, text=True, check=False)
    failed = re.search(r"(\d+) failed", r.stdout)
    return f"紅({failed.group(1)})" if failed else "綠"


print(f"{'測試檔':<28}" + "".join(f"{n:<11}" for n in names))
for t in map(pathlib.Path, tests):
    print(f"{t.name:<28}" + "".join(f"{run(t, n):<10}" for n in names))

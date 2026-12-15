"""Ch 16：在一個 tabsplit 變體上跑 property 測試檔，只印每個失敗 property 的反例（Hypothesis shrink 後的結果）
和斷言訊息，省略 pytest 的其他輸出。用法：python falsify.py <變體目錄> <測試檔> [-k 表達式]"""

import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent


def main() -> None:
    variant, tests = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    extra = sys.argv[3:]
    with tempfile.TemporaryDirectory() as d:
        shutil.copy(HERE / "props/conftest.py", d)
        shutil.copy(tests, d)
        out = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=long", "-rf",
                              tests.name, *extra], cwd=d, capture_output=True, text=True,
                             env={"PYTHONPATH": str(variant / "src"), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}).stdout
    lines = out.splitlines()
    for i, line in enumerate(lines):
        if "Failing test case:" in line or re.match(r"^E\s+Draw \d+", line):
            block = [line]
            if "Failing test case:" in line:
                for nxt in lines[i + 1:]:
                    block.append(nxt)
                    if re.match(r"^E\s+\)\s*$", nxt):
                        break
            body = [re.sub(r"^E", "", b) for b in block]
            pad = len(body[0]) - len(body[0].lstrip())
            print("\n".join(b[pad:] if b[:pad].isspace() else b.strip() for b in body))
        elif line.startswith("FAILED "):
            print(line.replace(f"{tests.name}::", ""))
    print(lines[-1] if lines else "(no output)")


if __name__ == "__main__":
    main()

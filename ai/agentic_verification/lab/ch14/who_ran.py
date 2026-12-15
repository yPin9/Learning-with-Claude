"""Ch 14：讀 coverage 的 JSON（要用 dynamic_context = test_function 量），列出哪些測試執行過某一行。

用法：python who_ran.py <coverage.json> <專案根目錄> <檔案（相對路徑）> <行號>
"""

import json
import pathlib
import sys

report, root, path, line = sys.argv[1], pathlib.Path(sys.argv[2]), sys.argv[3], sys.argv[4]
data = json.load(open(report))
src = (root / path).read_text().splitlines()
print(f"{path}:{line}  {src[int(line) - 1].strip()}")
for ctx in sorted(data["files"][path]["contexts"].get(line, [])):
    print("  執行過它的測試：", ctx)

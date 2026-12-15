"""從凍結的 claude -p JSON 輸出取出 slug.py 與 test_slug.py。

用法：python extract.py <run-N.json> <輸出資料夾>
規則：回覆裡第一個 ```python code block 是 slug.py，第二個是 test_slug.py（prompt.txt 要求的格式）。
"""

import json
import re
import sys
from pathlib import Path

data = json.loads(Path(sys.argv[1]).read_text())
blocks = re.findall(r"```(?:python|py)?\n(.*?)```", data["result"], flags=re.S)
if len(blocks) < 2:
    sys.exit(f"{sys.argv[1]}: 只找到 {len(blocks)} 個 code block")
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
(out / "slug.py").write_text(blocks[0])
(out / "test_slug.py").write_text(blocks[1])
print(f"{out.name}: slug.py {len(blocks[0].splitlines())} 行、test_slug.py {len(blocks[1].splitlines())} 行")

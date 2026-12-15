"""讀 mutmut 的結果（mutants/**/*.meta），印 settle、allocate 與兩者合計的 mutation score。

用法：python score.py <跑過 mutmut 的專案目錄> <標籤>
detected = killed + timeout；這兩個模組沒有 no tests，所以 Ch 17 的兩種分母在這裡相同。
"""

import json
import sys
from collections import Counter
from pathlib import Path

from mutmut.stats import status_by_exit_code

root, label = Path(sys.argv[1]), sys.argv[2]
per = {}
for mod in ("settle", "allocate"):
    codes = json.loads((root / f"mutants/src/tabsplit/{mod}.py.meta").read_text())["exit_code_by_key"]
    per[mod] = Counter(status_by_exit_code[v] for v in codes.values())
per["both"] = per["settle"] + per["allocate"]
cells = []
for mod, c in per.items():
    n = sum(c.values())
    assert c["no tests"] == 0 and c["not checked"] == 0, c
    cells.append(f"{mod} {c['killed'] + c['timeout']}/{n} {100 * (c['killed'] + c['timeout']) / n:5.1f}%")
print(f"{label:<22}" + "   ".join(cells))

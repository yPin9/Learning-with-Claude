"""逐模組統計 mutmut 結果，並用兩種分母算 mutation score。

用法：在跑過 mutmut 的專案目錄執行 `python tally.py`（讀 mutants/**/*.meta）。
狀態碼對照直接借用 mutmut 自己的 status_by_exit_code，避免和工具不一致。
"""

import json
import sys
from collections import Counter
from pathlib import Path

from mutmut.stats import status_by_exit_code

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
rows = []
total = Counter()
for meta in sorted((root / "mutants").rglob("*.py.meta")):
    codes = json.loads(meta.read_text())["exit_code_by_key"]
    # "not checked"：這次 `mutmut run <pattern>` 沒選到的 mutant，不算進分數
    c = Counter(s for v in codes.values() if (s := status_by_exit_code[v]) != "not checked")
    if not c:
        continue
    rows.append((meta.name.removesuffix(".py.meta"), c))
    total += c

def line(name: str, c: Counter) -> str:
    n = sum(c.values())
    dead = c["killed"] + c["timeout"]
    tested = n - c["no tests"]
    s1 = f"{100 * dead / n:5.1f}%" if n else "   - "
    s2 = f"{100 * dead / tested:5.1f}%" if tested else "   - "
    return (f"{name:<10}{n:>6}{c['killed']:>8}{c['timeout']:>9}{c['survived']:>10}"
            f"{c['no tests']:>10}{s1:>11}{s2:>14}")

print(f"{'module':<10}{'total':>6}{'killed':>8}{'timeout':>9}{'survived':>10}{'no tests':>10}"
      f"{"score/all":>11}{"score/tested":>14}")
for name, c in rows:
    print(line(name, c))
print(line("ALL", total))

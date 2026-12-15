"""Ch 2：「跑一次實作、把輸出抄成期望值」產生測試——oracle 與實作同源。

用法：python snapshot_tests.py <tabsplit 副本的路徑> <輸出的測試檔>
這正是 agent 被要求「寫測試並讓它通過」時最省力的做法：期望值不是從規格推出來的，是從程式跑出來的。
"""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(sys.argv[1]) / "src"))

from tabsplit.allocate import allocate
from tabsplit.money import Money

INPUTS = [(900, [1, 1, 1]), (1001, [1, 1, 1]), (-10, [1, 1, 1]), (5, [1, 1, 1, 1, 1, 1])]

lines = ["from tabsplit.allocate import allocate", "from tabsplit.money import Money", ""]
for total, weights in INPUTS:
    observed = [m.minor for m in allocate(Money(total, "USD"), weights)]   # 期望值的來源：實作本身
    name = f"test_allocate_{str(total).replace('-', 'neg')}_{len(weights)}"
    lines += [
        "",
        f"def {name}():",
        f"    shares = allocate(Money({total}, \"USD\"), {weights})",
        f"    assert [s.minor for s in shares] == {observed}",
        "",
    ]
pathlib.Path(sys.argv[2]).write_text("\n".join(lines))
print(f"寫出 {len(INPUTS)} 個測試到 {pathlib.Path(sys.argv[2]).name}")

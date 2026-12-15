"""呼叫 `dafny translate py` 產生的 Allocate，餵 tabsplit 的 B1 觸發輸入。
用法：python -I call_alloc.py <translate 輸出資料夾>（例：W/alloc-py）"""
import sys

sys.path.insert(0, sys.argv[1])
import _dafny  # noqa: E402  Dafny 的 Python runtime（--include-runtime 一起產生）
from module_ import default__  # noqa: E402

for total, w in [(1001, [1, 1, 1]), (-10, [1, 1, 1]), (1, [0, 1, 1]), (100, [1, 2, 3]), (2, [4, 1, 3]), (6, [2, 1, 1])]:
    print(f"{total:>5} {w} -> {list(default__.Allocate(total, _dafny.Seq(w)))}")

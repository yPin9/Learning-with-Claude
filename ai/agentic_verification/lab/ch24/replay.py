"""把 CrossHair 回報的反例拿回「沒有 CrossHair」的 Python 重跑，看實際會發生什麼、是哪條契約。

用法：python replay.py <副本目錄> <crosshair 輸出檔>
輸出檔裡的 `when calling f(...)` 是 CrossHair 用 repr 印出的呼叫；這裡用 eval 重建它。
eval 只用在我們自己剛跑出來的工具輸出上（可信來源），不要拿這招處理外部輸入（那正是 B9）。
"""

import re
import sys
from decimal import Decimal  # noqa: F401  （讓 repr 裡的 Decimal 可以重建）

sys.path.insert(0, sys.argv[1])
from tabsplit.allocate import allocate  # noqa: E402,F401
from tabsplit.money import Money, parse_amount  # noqa: E402,F401
from tabsplit.parse import parse_line  # noqa: E402,F401
from tabsplit.settle import settle  # noqa: E402,F401

for line in open(sys.argv[2], encoding="utf-8"):
    m = re.search(r"when calling (\w+\(.*?\))(?: \(which returns|$)", line.strip())
    if not m:
        continue
    call = m.group(1)
    try:
        out = f"回傳 {eval(call)!r}"
    except Exception as e:  # noqa: BLE001
        msg = str(e).splitlines()
        hint = next((s for s in msg if "：" in s or "must" in s or "number" in s), msg[0] if msg else "")
        out = f"{type(e).__name__}: {hint[:70]}"
    print(f"{call[:70]:70} -> {out}")

"""回填和正常寫入搶同一件：把步驟的先後全部排一遍，數出有幾種順序會留下錯的資料。"""
import itertools
import sys

sys.path.insert(0, ".")
from sdlab.stats import table


def orders(a, b):
    """兩串步驟各自照順序，交錯起來的所有排法。"""
    for spots in itertools.combinations(range(len(a) + len(b)), len(a)):
        x, y = iter(a), iter(b); yield [next(x) if i in spots else next(y) for i in range(len(a) + len(b))]


def play(order, fill, app, event):
    """old、new 各存一件 (版本, 值)；墓碑是 (版本, None)。回傳最後兩邊一不一樣。"""
    old, new, hand = (1, "舊"), None, None
    after = (2, "新") if event == "改值" else (2, None)
    for step in order:
        if step == "回填讀": hand = old
        elif step == "回填讀寫": hand = old; step = "回填寫"
        if step == "回填寫" and hand and hand[1] is not None:
            if fill == "直接蓋" or new is None or (fill == "版本較新才蓋" and hand[0] > new[0]): new = hand
        if step == "程式改舊": old = after
        if step == "程式改新":
            if event == "改值": new = after if (app != "只更新" or new) else new
            else: new = after if app == "留墓碑" else None
    val = lambda r: r[1] if r else None
    return val(old) == val(new)


WAYS = [("直接蓋過去", "直接蓋", "有就改沒有就加", False), ("沒有才補；程式只會 UPDATE", "沒有才補", "只更新", False), ("沒有才補；程式有就改、沒有就加", "沒有才補", "有就改沒有就加", False),
        ("版本較新才蓋；刪除是真的刪掉", "版本較新才蓋", "有就改沒有就加", False), ("版本較新才蓋；刪除留下墓碑", "版本較新才蓋", "留墓碑", False), ("讀和寫中間鎖住那一件", "沒有才補", "有就改沒有就加", True)]


def bad(fill, app, locked, event):
    if locked: all_ = [["回填讀寫", "程式改舊", "程式改新"], ["程式改舊", "程式改新", "回填讀寫"]]       # 同一個資料庫、同一筆交易，誰也插不進中間
    else: all_ = list(orders(["回填讀", "回填寫"], ["程式改舊", "程式改新"]))
    return sum(not play(o, fill, app, event) for o in all_), len(all_)


def main():
    rows = [(name, *("{}／{}".format(*bad(f, a, l, e)) for e in ("改值", "刪除"))) for name, f, a, l in WAYS]
    print("[回填和正常寫入搶同一件] 會留下錯誤的順序／全部順序"); table(rows, ["回填怎麼寫", "程式在改值", "程式在刪除"], right=(1, 2))
    o = next(o for o in orders(["回填讀", "回填寫"], ["程式改舊", "程式改新"]) if not play(o, "版本較新才蓋", "有就改沒有就加", "刪除")); print(f"[刪掉的又回來了] {' → '.join(o)}")
    assert [bad(f, a, l, e)[0] == 0 for _, f, a, l in WAYS for e in ("改值", "刪除")] == [False, False, False, False, True, False, True, False, True, True, True, True]


if __name__ == "__main__": main()

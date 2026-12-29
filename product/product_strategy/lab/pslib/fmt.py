"""把表格印成對得齊的純文字（中文字算兩格寬）。"""
import unicodedata


def width(s):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def pad(s, w, right=True):
    s = str(s); gap = " " * max(0, w - width(s))
    return gap + s if right else s + gap


def table(rows, head, indent="  "):
    """第一欄靠左，其餘靠右。rows 是字串的 list of list。"""
    rows = [[str(x) for x in r] for r in rows]
    if not rows: raise ValueError("表格沒有任何一列")
    ws = [max(width(r[i]) for r in [head, *rows]) for i in range(len(head))]
    for r in [head, *rows]:
        print((indent + "  ".join(pad(x, ws[i], right=i > 0) for i, x in enumerate(r))).rstrip())


def wan(x, d=0):
    """元 → 萬元字串。"""
    return f"{x / 1e4:,.{d}f} 萬"


def pct(x, d=1):
    return "—" if x is None or x != x else f"{x * 100:.{d}f}%"


def bar(x, top, w=30):
    return "█" * int(round(w * max(0, x) / top))

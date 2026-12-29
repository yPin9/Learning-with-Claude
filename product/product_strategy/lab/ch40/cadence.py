"""同一個數字，每月看、每季看、每半年看，各會誤響幾次、真的變差時抓得到幾次。用連鎖勝率示範。"""
import sys
from math import comb
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data
from pslib.fmt import pct, table

LINE, WORSE = .22, .12           # 22% 是 Ch 9 起沿用的線；12% 是假設的「真的變差」


def below(n, p):
    """n 筆結案、真正勝率 p 時，看到的勝率低於 LINE 的機會。"""
    if n < 1: raise ValueError("沒有結案，算不出勝率")
    return sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(n + 1) if i / n < LINE)


if __name__ == "__main__":
    d = data.load("deals"); d = d[d.result != "進行中"]; base = (d.result == "贏").mean(); y = d[d.close_month >= "2026-01"]
    g = y.assign(win=y.result == "贏").groupby("close_month").win.agg(["sum", "size"])
    if len(g) != 12: sys.exit(f"2026 年只有 {len(g)} 個月有結案")
    print("[2026 連鎖商機，贏／結案] " + "、".join(f"{int(m[5:])} 月 {r['sum']}/{r['size']}" for m, r in g.iterrows()))
    low = [int(m[5:]) for m, r in g.iterrows() if r["sum"] / r["size"] < LINE]; q = g.groupby([(int(m[5:]) - 1) // 3 for m in g.index]).sum()
    print(f"[低於 {LINE:.0%} 的月份] {'、'.join(map(str, low))} 月；四季是 " + "、".join(pct(r["sum"] / r["size"], 0) for _, r in q.iterrows()) + f"；全年 {pct(g['sum'].sum() / g['size'].sum(), 0)}；兩年 {pct(base, 0)}")
    per = len(y) / 12; rows = []
    for name, k in (("每月", 1), ("每季", 3), ("每半年", 6), ("每年", 12)):
        n = round(per * k); f, h = below(n, base), below(n, WORSE); rows.append([name, n, pct(f, 0), f"{f * 12 / k:.1f} 次", pct(h, 0)])
    print(f"[多久看一次] 真正的勝率一直是 {base:.0%}，低於 {LINE:.0%} 就響"); table(rows, ["", "結案筆數", "誤響", "一年誤響", f"真的掉到 {WORSE:.0%} 會響"])

"""固定比例的帳：從現在的占比拉到兩成，功能少多少；配額和新增速度的差距。"""
import sys
from collections import defaultdict
from datetime import datetime as D
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ellab.data import TEAMS, between, rows

H1, H2 = (D(2026, 1, 1), D(2026, 7, 1)), (D(2026, 7, 1), D(2027, 1, 1))


def mix(half, team=None):
    out = defaultdict(float)
    for x in between(rows("work_items"), "finished", *half):
        if team in (None, x["team"]):
            out[x["type"]] += x["est_days"]
    return out


if __name__ == "__main__":
    m = mix(H2); total = sum(m.values())
    print(f"[2026 下半年] 共 {total:,.0f} 人日；技術債 {m['技術債']:.0f}（{m['技術債'] / total:.0%}）、功能 {m['功能']:,.0f}")
    for q in (.15, .2, .3):
        more = total * q - m["技術債"]
        print(f"  拉到 {q:.0%}：半年多 {more:3.0f} 人日，全部從功能拿 → 功能少 {more / m['功能']:.0%}，大約每 {m['功能'] / more:.0f} 個少做一個")
    print("[還完要幾個半年] 帳上 600 人日的債（假設），每半年又借進新的（假設）")
    print("  配額            借進 0    借進 200   借進 400 人日")
    for q in (.11, .2, .3):
        pay = total * q
        line = [f"{600 / (pay - n):4.1f}" if pay > n else "  還不完" for n in (0, 200, 400)]
        print(f"  {q:.0%}＝{pay:3.0f} 人日    " + "     ".join(line))
    print("[各隊] 還債占比（上半年 → 下半年）    修錯加插單占比（上半年 → 下半年）")
    for t in TEAMS:
        a, b = mix(H1, t), mix(H2, t); s = lambda d, *k: sum(d[x] for x in k) / sum(d.values())
        print(f"  {t}   {s(a, '技術債'):4.0%} → {s(b, '技術債'):4.0%}                      {s(a, '修錯', '插單'):4.0%} → {s(b, '修錯', '插單'):4.0%}")
    from interest import DAY
    week = mix(H2, "派車隊")["功能"] / 26
    print(f"[換算] 下半年還債 {m['技術債']:.0f} 人日，約 {m['技術債'] * DAY:.0f} 萬元；派車隊一週做完約 {week:.0f} 人日的功能，15 人日＝{15 / week:.1f} 週、45 人日＝{45 / week:.1f} 週")

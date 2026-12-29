"""刪掉規則之後，少叫幾次、賠掉什麼。新規則只能重放二月（一月沒有每分鐘的流量資料）。"""
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from ch02.text import pad
from ch12.derive import anyof, over, ranges
from ch12.inc24 import weekday
from ch13.audit import by_rule
from ch14.load import is_night, pages
from srelab import traffic as T
from srelab.data import rows
from srelab.slo import RULES, Series, factor

FEB = datetime(2027, 2, 1)
PLAN = json.loads((Path(__file__).resolve().parent / "plan.json").read_text(encoding="utf-8"))


def new_pages(gap=60):
    """二月會叫人的新規則：[(時間, 旅程)]。同一條旅程相隔一小時內只算一次。"""
    out = []
    for j, target in T.TARGET.items():
        total, bad = T.load(j)
        if j == "checkout":
            total, bad = weekday(total), weekday(bad)
        s = Series(total, bad)
        flags = anyof(*(over(s, target, lo, factor(sp, lo / 60), sh) for _, lo, sh, sp, act in RULES if act == "page"))
        flags = [f and s.window(m, 60)[1] >= 3 for m, f in enumerate(flags, 1)]
        if j == "checkout":                             # 開賣第一小時：五分鐘內失敗超過 5%
            raw = Series(*T.load(j))
            for stamp, _, _ in T.ONSALES:
                g = T.minute(stamp)
                for m in range(g + 1, g + 61):
                    t, b = raw.window(m, min(5, m - g))
                    flags[m - 1] = b / t > 0.05
        last = None
        for a, b in ranges(flags):
            if last is None or a - last > gap:
                out.append((T.when(a), j))
            last = b
    return sorted(out)


def first_alert(ps, inc):
    return min((p["t"] for p in ps if p["incident"] == inc), default=None)


def main():
    ps = pages()
    print("[從最吵的開始，一條一條拿掉] 只刪、不補")
    print("  " + pad("拿掉", 34) + "".join(pad(h, w, True) for h, w in (("剩下", 6), ("少掉的有做事", 14), ("INC-24", 10), ("INC-25", 10))))
    left, lost = ps, 0
    start = {r["id"]: datetime.strptime(r["start"], "%Y-%m-%d %H:%M") for r in rows("incidents")}
    for rule in by_rule(ps):
        gone, left = [p for p in left if p["rule"] == rule], [p for p in left if p["rule"] != rule]
        lost += sum(p["acted"] for p in gone)
        cell = []
        for inc in ("INC-24", "INC-25"):
            t = first_alert(left, inc)
            cell.append("沒有告警" if t is None else f"{(t - start[inc]).seconds // 60} 分")
        print("  " + pad(rule, 34) + pad(len(left), 6, True) + pad(lost, 14, True) + "".join(pad(c, 10, True) for c in cell))

    print("[照 plan.json 改]")
    assert set(PLAN) == {p["rule"] for p in ps}, "有規則沒有決定去處"
    kind = Counter(PLAN[p["rule"]]["to"] for p in ps)
    print("  八週 498 次的去處：" + "、".join(f"{k} {kind[k]}" for k in ("叫人", "開票", "只記錄", "取代")))
    feb = [p for p in ps if p["t"] >= FEB]
    keep = [p for p in feb if PLAN[p["rule"]]["to"] == "叫人"]
    new = new_pages()
    print(f"  二月叫人：舊 {len(feb)} 次（半夜 {sum(is_night(p['t']) for p in feb)}）→ 新 {len(keep) + len(new)} 次"
          f"（半夜 {sum(is_night(p['t']) for p in keep) + sum(is_night(t) for t, _ in new)}）")
    print(f"  　留下的外部探測 {len(keep)} 次，有做事 {sum(p['acted'] for p in keep)} 次")
    for t, j in new:
        print(f"  　新規則 {t:%m/%d %H:%M}　{T.NAMES[j]}")
    print("[二月有做事、以後不會叫人的]")
    for p in feb:
        if p["acted"] and not p["incident"] and PLAN[p["rule"]]["to"] != "叫人":
            print(f"  {p['t']:%m/%d %H:%M}　{'半夜' if is_night(p['t']) else '白天'}　{pad(p['rule'], 28)}→ {PLAN[p['rule']]['to']}")


if __name__ == "__main__":
    main()

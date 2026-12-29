"""把 alerts.csv 換成人的負擔：誰、哪幾晚、被叫醒幾次、有幾次真的要做事。"""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from statistics import median

from ch02.text import pad
from srelab.data import rows

WEEK0, GAP = datetime(2027, 1, 4), timedelta(minutes=30)      # 同一晚相隔 30 分鐘內的呼叫，只算叫醒一次


def pages():
    out = []
    for r in rows("alerts"):
        if r["severity"] == "page":
            t = datetime.strptime(r["time"], "%Y-%m-%d %H:%M")
            out.append(r | {"t": t, "week": (t - WEEK0).days // 7, "acted": r["outcome"] == "acted"})
    return out


def is_night(t):
    return t.hour >= 23 or t.hour < 7


def night_of(t):
    """23:00 之後算進隔天早上那一晚，所以 2/18 23:55 和 2/19 04:11 是同一晚。"""
    return (t + timedelta(hours=1)).date()


def wakes(ps):
    """一晚裡的呼叫 -> 叫醒幾次。"""
    n, last = 0, None
    for p in sorted(ps, key=lambda p: p["t"]):
        n += last is None or p["t"] - last > GAP
        last = p["t"]
    return n


def by_night(ps):
    d = defaultdict(list)
    for p in ps:
        if is_night(p["t"]):
            d[night_of(p["t"])].append(p)
    return d


def main():
    ps = pages()
    weeks = max(p["week"] for p in ps) + 1
    nights = by_night(ps)
    total = sum(len(v) for v in nights.values())
    print(f"[八週，叫醒人的 {len(ps)} 次] 每人值兩週；半夜是 23:00 到 7:00")
    print("  " + pad("", 6) + "".join(pad(h, 12, True) for h in ("全部呼叫", "半夜呼叫", "叫醒幾次", "有被叫的夜", "最多的一晚", "半夜要做事")))
    for who in ("立安", "佩珊", "冠宇", "詠晴"):
        mine = [p for p in ps if p["oncall"] == who]
        n = by_night(mine)
        print("  " + pad(who, 6) + "".join(pad(str(x), 12, True) for x in (
            len(mine), sum(map(len, n.values())), sum(map(wakes, n.values())), len(n), max(map(len, n.values())),
            sum(p["acted"] for v in n.values() for p in v))))
    quiet = weeks * 7 - len(nights)
    print(f"  八週 {weeks * 7} 個晚上，完全沒有被叫的 {quiet} 晚")
    ack = lambda night: median(int(p["ack_min"]) for p in ps if is_night(p["t"]) is night)
    print(f"  從響到確認的中位數：白天 {ack(False):.0f} 分鐘，半夜 {ack(True):.0f} 分鐘")

    print("[2/19 中午以前，冠宇的五個晚上]")
    cut, seen, need = datetime(2027, 2, 19, 12), 0, 0
    for day, v in sorted(by_night([p for p in ps if p["week"] == 6 and p["t"] < cut]).items()):
        seen, need = seen + len(v), need + sum(p["acted"] for p in v)
        print(f"  {day:%m/%d} 天亮前　{len(v)} 次　" + "、".join(f"{p['t']:%H:%M}" + ("（有處理）" if p["acted"] else "") for p in v))
    print(f"  合計 {seen} 次，需要做事的 {need} 次")

    print("[換一種安排，每人每四週在半夜被叫幾次]")
    by_rule = Counter((p["rule"], p["acted"]) for v in nights.values() for p in v)
    rules = {r for r, _ in by_rule}
    keep = {r for r in rules if by_rule[r, True] / (by_rule[r, True] + by_rule[r, False]) >= 0.2}
    left = sum(n for (r, _), n in by_rule.items() if r in keep)
    lost = sum(n for (r, a), n in by_rule.items() if a and r not in keep)
    all_acted = sum(n for (r, a), n in by_rule.items() if a)
    per = lambda n, people: n / weeks * 4 / people
    print(f"  4 人輪，告警不動　　　　　　　　　　　{per(total, 4):5.1f}")
    print(f"  8 人輪，告警不動　　　　　　　　　　　{per(total, 8):5.1f}")
    print(f"  4 人輪，半夜只留有兩成以上要做事的規則{per(left, 4):5.1f}")
    print(f"  8 人輪，同上　　　　　　　　　　　　　{per(left, 8):5.1f}")
    print(f"  留下的規則：{'、'.join(sorted(keep))}")
    print(f"  代價：半夜真的要做事的 {all_acted} 次裡，有 {lost} 次會改成早上才看到")


if __name__ == "__main__":
    main()

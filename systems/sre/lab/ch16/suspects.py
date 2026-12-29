"""「最近有改東西」是多強的線索？先問：沒出事的日子，最近也有改東西嗎？"""
from datetime import datetime, timedelta

from srelab.data import rows

PATH = {"order", "seat", "payment"}                       # 下單會經過的服務
RANK = (("最近 2 小時，任何服務", 2, None), ("最近 24 小時，任何服務", 24, None), ("最近 24 小時，下單會經過的三個服務", 24, PATH),
        ("最近 2 小時，下單會經過的三個服務", 2, PATH))


def main():
    ch = [(datetime.strptime(r["time"], "%Y-%m-%d %H:%M"), r["service"], r["kind"]) for r in rows("changes")]
    first, last = ch[0][0].date(), ch[-1][0].date()
    noons = [datetime(first.year, first.month, first.day, 12) + timedelta(days=d) for d in range(1, (last - first).days + 1)]
    noons = [t for t in noons if t.weekday() < 5]
    hot = lambda t, h, only: [c for c in ch if t - timedelta(hours=h) <= c[0] < t and (only is None or c[1] in only)]
    print(f"[隨便挑一個上班日的中午，往前看有沒有變更] {len(noons)} 個上班日")
    for name, h, only in RANK:
        n = sum(bool(hot(t, h, only)) for t in noons)
        print(f"  {n / len(noons):4.0%}　{name}")
    t = datetime(2027, 2, 19, 12)
    print("[2/19 12:00 往前看]")
    for name, h, only in RANK:
        got = hot(t, h, only)
        print(f"  {name}：" + ("、".join(f"{c[0]:%m/%d %H:%M} {c[1]} 的 {c[2]}" for c in got) or "沒有"))


if __name__ == "__main__":
    main()

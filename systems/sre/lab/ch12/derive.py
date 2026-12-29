"""從「錯誤率超過目標就叫人」一步步改到多窗口、多燃燒率。每一步都拿二月重放，看它換到什麼、賠掉什麼。"""
from ch02.text import pad
from srelab import slo, traffic as T
from srelab.slo import RULES, Series, burn, factor

END = {"INC-24": ("checkout", "2027-02-05 15:10", "2027-02-05 16:52"),
       "INC-25": ("checkout", "2027-02-19 12:01", "2027-02-19 12:48"),
       "INC-26": ("browse", "2027-02-23 20:15", "2027-02-25 03:15")}

HEAD, WIDE = ("響幾次", "無關事故", "INC-24", "INC-25", "結束後多久停", "INC-26"), (8, 10, 9, 9, 14, 11)


def ranges(flags):
    """每分鐘的真假 -> [開始, 結束)。"""
    out, start = [], None
    for m, on in enumerate([*flags, False], 1):
        if on and start is None:
            start = m
        elif not on and start is not None:
            out.append((start, m))
            start = None
    return out


def over(s, target, minutes, threshold, short=None):
    """長窗（和短窗）的燃燒率都超過門檻的每一分鐘。"""
    def hot(m, w):
        return burn(*s.window(m, w), target) > threshold
    return [hot(m, minutes) and (short is None or hot(m, short)) for m in range(1, s.n + 1)]


def held(flags, minutes):
    """Prometheus 的 for：條件要連續成立這麼久才響，中間斷一次就重新計時。"""
    out, run = [], 0
    for on in flags:
        run = run + 1 if on else 0
        out.append(run > minutes)
    return out


def anyof(*rows):
    return [any(x) for x in zip(*rows)]


def steps(s, target):
    """(名稱, 哪幾分鐘在響, 其中會叫人的)。最慢的那一組只開票，不算進「多久停」。"""
    ten = over(s, target, 10, 1)
    for name, flags in (("1 十分鐘錯誤率超過目標", ten), ("2 窗口拉長到 36 小時", over(s, target, 2160, 1)),
                        ("3 第 1 條加上持續一小時", held(ten, 60)), ("4 一小時燃燒率 13.44", over(s, target, 60, factor(.02, 1)))):
        yield name, flags, flags
    for name, use_short in (("5 三組燃燒率", False), ("6 三組，各加一個短窗", True)):
        fast, mid, slow = (over(s, target, lo, factor(sp, lo / 60), sh if use_short else None) for _, lo, sh, sp, _ in RULES)
        yield name, anyof(fast, mid, slow), anyof(fast, mid)


def judge(series):
    """兩條旅程一起看：每一種規則響幾次、幾次和事故無關、三起事故多久抓到、INC-25 結束後多久才停。"""
    rows = {}
    for j, s in series.items():
        for name, flags, pages in steps(s, T.TARGET[j]):
            r = rows.setdefault(name, {"n": 0, "noise": 0, "stop": None})
            mine = [(T.minute(a), T.minute(b), i) for i, (k, a, b) in END.items() if k == j]
            if j == "browse":                                   # INC-25 也拖累了查活動，不算誤報
                mine.append((T.minute(END["INC-25"][1]), T.minute(END["INC-25"][2]), None))
            for a, b in ranges(flags):
                r["n"] += 1
                hit = [(x, y, i) for x, y, i in mine if a < y + 60 and b > x]
                r["noise"] += not hit
                for x, y, i in hit:
                    if i and a <= y:
                        r.setdefault(i, max(0, a - x))
            if j == "checkout":
                y = T.minute(END["INC-25"][2])
                r["stop"] = next((b - y for a, b in ranges(pages) if a < y <= b), None)
    return rows


def span(m):
    return "沒有" if m is None else f"{m} 分" if m < 100 else f"{m / 60:.1f} 小時"


def main():
    series = {j: Series(*T.load(j)) for j in ("checkout", "browse")}
    print("[門檻從哪裡來] 燃燒率 ＝ 願意花掉的預算 × 目標窗的小時數 ÷ 長窗的小時數")
    print("  " + pad("花掉多少預算", 16) + "".join(pad(h, 14, True) for h in ("28 天的窗", "30 天的窗", "下單的錯誤率")))
    for _, lo, _, sp, _ in RULES:
        f = factor(sp, lo / 60)
        print("  " + pad(f"{lo // 60} 小時花掉 {sp:.0%}", 16) + pad(f"{f:.2f}", 14, True)
              + pad(f"{factor(sp, lo / 60, 30):.1f}", 14, True) + pad(f"{f * .005:.2%}", 14, True))
    print("[六種規則重放二月] 送出訂單與查活動")
    print("  " + pad("規則", 26) + "".join(pad(h, w, True) for h, w in zip(HEAD, WIDE)))
    for name, r in judge(series).items():
        print("  " + pad(name, 26) + "".join(pad(str(x), w, True) for x, w in zip(
            (r["n"], r["noise"], *(span(r.get(k)) for k in ("INC-24", "INC-25", "stop", "INC-26"))), WIDE)))


if __name__ == "__main__":
    main()

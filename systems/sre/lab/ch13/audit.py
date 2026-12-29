"""逐條檢查舊告警：叫了幾次、有幾次真的做了事、半夜幾次。次數太少的不下結論。"""
from collections import defaultdict
from datetime import datetime
from statistics import median

from ch02.text import pad
from ch05.low_traffic import wilson
from ch14.load import is_night, pages

ENOUGH, WORTH = 10, 0.20                              # 少於 10 次不下結論；兩成以上有做事才算值得


def by_rule(ps):
    d = defaultdict(list)
    for p in ps:
        d[p["rule"]].append(p)
    return dict(sorted(d.items(), key=lambda x: -len(x[1])))


def verdict(n, k):
    """用區間判斷，不用點估計：3 次全中，真正的比例仍可能不到五成。"""
    if n < ENOUGH:
        return "樣本不足"
    lo, hi = wilson(n - k, n)
    return "不值得叫人" if hi < WORTH else "值得" if lo >= WORTH else "說不準"


def main():
    ps = pages()
    print(f"[八週、{len(ps)} 次叫人] 有做事 {sum(p['acted'] for p in ps)} 次；直接忽略 {sum(p['outcome'] == 'ignored' for p in ps)} 次；其餘自己好了")
    print("  " + pad("規則", 34) + "".join(pad(h, w, True) for h, w in (("次數", 6), ("半夜", 6), ("有做事", 8), ("比例的 95% 區間", 18))) + "  判斷")
    total = 0
    for rule, v in by_rule(ps).items():
        n, k = len(v), sum(p["acted"] for p in v)
        lo, hi = wilson(n - k, n)
        word = verdict(n, k)
        total += n if word == "不值得叫人" else 0
        print("  " + pad(rule, 34) + "".join(pad(str(x), w, True) for x, w in (
            (n, 6), (sum(is_night(p["t"]) for p in v), 6), (k, 8), (f"{lo:.0%}～{hi:.0%}", 18))) + "  " + word)
    print(f"  不值得叫人的規則合計 {total} 次，占 {total / len(ps):.0%}")

    print("[前 24 小時被叫越多次，確認得越慢嗎？] 從響到確認的中位數（分鐘）")
    print("  " + pad("前 24 小時的次數", 18) + pad("白天", 8, True) + pad("半夜", 8, True))
    for name, lo, hi in (("5 次以下", 0, 5), ("6～11 次", 6, 11), ("12 次以上", 12, 999)):
        cell = {False: [], True: []}
        for i, p in enumerate(ps):
            before = sum((p["t"] - q["t"]).total_seconds() < 86400 for q in ps[:i])
            if lo <= before <= hi:
                cell[is_night(p["t"])].append(int(p["ack_min"]))
        print("  " + pad(name, 18) + "".join(pad(f"{median(cell[x]):.0f}", 8, True) for x in (False, True)))

    a, z = datetime(2027, 2, 23, 20, 15), datetime(2027, 2, 25, 1, 5)
    v = [p for p in ps if a <= p["t"] <= z]
    print(f"[INC-26 開始到客戶來說的 {(z - a).total_seconds() / 3600:.0f} 小時] 叫了 {len(v)} 次，有做事 {sum(p['acted'] for p in v)} 次")
    for p in v:
        if p["service"] == "browse":
            print(f"  {p['t']:%m/%d %H:%M}　{pad(p['rule'], 28)}{pad(p['ack_min'], 3, True)} 分鐘後確認　{'忽略' if p['outcome'] == 'ignored' else '自己好了'}")


if __name__ == "__main__":
    main()

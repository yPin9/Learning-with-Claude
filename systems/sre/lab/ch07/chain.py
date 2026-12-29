"""依賴鏈：硬依賴的承諾相乘，就是這條旅程能承諾的上限。資料在 data/deps.json。"""
from math import prod

from ch02.text import pad
from srelab import slo, traffic as T
from srelab.data import deps, rows

MONTH = 28 * 24 * 60


def known(D, ids):
    """清單裡提到、卻沒有登記的元件，不能默默略過。"""
    lost = [i for i in ids if i not in D["components"]]
    if lost:
        raise ValueError(f"依賴清單沒有登記：{', '.join(lost)}")
    return {i: D["components"][i] for i in ids}


def with_fallback(a, works):
    """主要的壞掉時，退路有 works 的比例能接住。works=0 是沒有退路。"""
    return 1 - (1 - a) * (1 - works)


def ceiling(D, journey, soften=None):
    """soften：{元件: 退路接得住的比例}。軟依賴不乘進來。"""
    soften = soften or {}
    unknown = [k for k in soften if k not in D["journeys"][journey]]
    if unknown:
        raise ValueError(f"{journey} 沒有這個依賴：{', '.join(unknown)}")
    parts = known(D, D["journeys"][journey])
    hard = {i: with_fallback(c["availability"], soften.get(i, 0)) for i, c in parts.items() if c["hard"]}
    if not hard:
        raise ValueError(f"{journey} 沒有任何硬依賴，多半是清單漏填")
    return prod(hard.values()), hard


def actual(journey):
    s = sorted(slo.sli(int(r["total"]), int(r["bad"])) for r in rows("months") if r["journey"] == journey)
    return (s[5] + s[6]) / 2                          # 十二個月的中位數


if __name__ == "__main__":
    D = deps()
    print("[硬依賴的承諾相乘]")
    print("  " + pad("旅程", 12) + pad("目標", 8, True) + pad("相乘", 10, True) + pad("去年平常的月份", 18, True) + "   相乘夠不夠")
    for j, target in T.TARGET.items():
        c, _ = ceiling(D, j)
        print("  " + pad(T.NAMES[j], 12) + pad(f"{target:.1%}", 8, True) + pad(f"{c:.2%}", 10, True) + pad(f"{actual(j):.2%}", 18, True)
              + f"   {'夠，剩 ' + format(c - target, '.2%') if c >= target else '不夠，差 ' + format(target - c, '.2%')}")
    print("[送出訂單] 目標 99.5%，每個依賴各會用掉多少預算")
    _, hard = ceiling(D, "checkout")
    for i, a in sorted(hard.items(), key=lambda x: x[1]):
        print("  " + pad(D["components"][i]["name"], 22) + f"{a:.2%}　28 天可停 {(1 - a) * MONTH:4.0f} 分　占預算 {(1 - a) / 0.005:4.0%}")
    out = int(next(r for r in rows("incidents") if r["id"] == "INC-19")["mitigate_min"])
    print(f"  INC-19 付安中斷 {out} 分鐘 → 那 28 天 {1 - out / MONTH:.2%}，仍在承諾的 {D['components']['fuan']['availability']:.2%} 以內")
    print("[把硬的變軟，或加一條退路] 相乘之後")
    plans = [("browse", "現在", {}), ("browse", "AI 客服逾時就不顯示", {"ai": 1}),
             ("browse", "再加：後端壞了給快取的舊頁，九成接得住", {"ai": 1, "browse": 0.9, "cloud-zone": 0.9}),
             ("gate", "現在", {}), ("gate", "離線驗票，九成五接得住", {"gate": .95, "tickets-db": .95, "cloud-zone": .95}),
             ("checkout", "現在", {}), ("checkout", "第二家金流，九成切得過去", {"fuan": 0.9}),
             ("checkout", "先保留座位、晚點付款，八成接得住", {"fuan": 0.8})]
    for j, name, soft in plans:
        c, _ = ceiling(D, j, soft)
        print("  " + pad(T.NAMES[j], 10) + pad(name, 44) + f"{c:.2%}　{'≥' if c >= T.TARGET[j] else '＜'} {T.TARGET[j]:.1%}")
    c, _ = ceiling(D, "checkout", {"fuan": 1})
    print(f"  付安完全不算，下單也只有 {c:.2%}，離 99.9% 還很遠")

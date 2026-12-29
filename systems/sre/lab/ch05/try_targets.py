"""把不同的目標套到過去十二個月，看一年會有幾個月沒達標。"""
from ch02.text import pad
from srelab import slo, traffic as T
from srelab.data import rows

TARGETS = {"99%": 0.99, "99.5%": 0.995, "99.8%": 0.998, "99.9%": 0.999, "99.95%": 0.9995}


def history(journey):
    return [(r["month"], int(r["total"]), int(r["bad"])) for r in rows("months") if r["journey"] == journey]


def missed(journey, target):
    return [m for m, t, b in history(journey) if slo.sli(t, b) < target]


if __name__ == "__main__":
    print("[十二個月裡，沒達標的月數] ＊是目前的暫定目標")
    print("  " + pad("旅程", 10) + "".join(pad(n, 9, True) for n in TARGETS) + "    平常的月份（中位數）")
    for j, now in T.TARGET.items():
        mid = sorted(slo.sli(t, b) for _, t, b in history(j))
        mid = (mid[5] + mid[6]) / 2
        print("  " + pad(T.NAMES[j], 10) + "".join(
            pad(f"{len(missed(j, t))}{'＊' if t == now else '　'}", 9, True) for t in TARGETS.values()) + f"    {mid:.2%}")
    print("[沒達標的月，預算用掉幾倍] 用暫定目標")
    for j, target in T.TARGET.items():
        for m, t, b in history(j):
            if slo.sli(t, b) < target:
                print(f"  {pad(T.NAMES[j], 10)}{m}　SLI {slo.sli(t, b):6.2%}　{slo.used(t, b, target):5.1f} 倍")

"""同一個二月，換四種寫法：擋下多少、停幾天、有沒有人因此得做什麼。"""
from copy import deepcopy
from datetime import timedelta

from ch02.text import pad
from ch05.window import days as feb_and_march
from ch06.policy import HERE, T, blocked, daily, grade, onsale_misses, read
from srelab import slo
from srelab.data import rows

PATH = {"order", "seat", "payment"}                   # 開賣會用到的服務
ALL = sorted({c["service"] for c in rows("changes")})


def variants(p):
    literal = deepcopy(p)                             # 一條下單目標、只有「用完就全停」
    literal.pop("onsale")
    literal["levels"] = [v for v in p["levels"] if v["used"] == 1.0]
    literal["objectives"] = [{**ob, "services": ALL, "skip_onsale_hour": False} for ob in p["objectives"]]
    monthly = deepcopy(literal)
    split = deepcopy(p)                               # 把開賣拆出去了，卻沒有替它寫規則
    split.pop("onsale")
    return [("照抄範例，全公司停", literal, "回到預算內"), ("同上，但每月一號歸零", monthly, "回到預算內"),
            ("拆出開賣，忘了寫規則", split, None), ("本章的提案", p, p["onsale"]["exit"])]


def stopped_days(name, p):
    """2/20 起連續停幾天。三月沿用 Ch 5 的假設：沒有新事故、沒有大型開賣。"""
    if "onsale" in p:
        return "看完成條件"
    if any(ob.get("skip_onsale_hour") for ob in p["objectives"]):
        return "0 天"
    if "歸零" in name:
        return f"{len(daily(p["objectives"][0])) - 19} 天"      # 2/20～2/28
    d, i = feb_and_march(), 18                        # 索引 18 是 2/19；第 i 天結束時的結論管第 i+1 天
    while slo.used(*map(sum, zip(*d[max(0, i - 27):i + 1])), 0.995) >= 1:
        i += 1
    return f"{i - 18} 天"


if __name__ == "__main__":
    p = read(HERE / "policy.json")
    print("[同一個二月，四種寫法]")
    print("  " + pad("", 24) + pad("擋下", 8, True) + pad("和開賣無關", 14, True) + pad("停多久", 14, True) + "  2/19 之後規定要完成的事")
    for name, v, leave in variants(p):
        hit = blocked(v)
        off = sum(c["service"] not in PATH for c, _, _ in hit)
        must = "沒有" if leave in (None, "回到預算內") else "兩件指定的工作"
        print("  " + pad(name, 24) + pad(f"{len(hit)} 筆", 8, True) + pad(f"{off} 筆", 14, True) + pad(stopped_days(name, v), 14, True) + f"  {must}")
    every = rows("changes")
    print(f"[凍結 28 天會積多少變更] 照十二週的平均：全公司 {len(every) / 3:.0f} 筆，只停開賣的三個服務 {sum(c['service'] in PATH for c in every) / 3:.0f} 筆")
    ob = next(o for o in p["objectives"] if o["id"] == "checkout")
    print("[2/10、2/11 的指標沒有收到] 送出訂單（平日）")
    lost = grade(p, ob, daily(ob, missing={9, 10}))
    as_zero = daily(ob)
    as_zero[9] = as_zero[10] = (0, 0)
    for i in (8, 9, 10, 11):
        u, lv, why = lost[i]
        u2, lv2, _ = grade(p, ob, as_zero)[i]
        d = T.START + timedelta(days=i)
        print(f"  {d.month}/{d.day:<3}" + pad(f"本章：{lv}" + (f"（{why}）" if why else f"（用掉 {u:.0%}）"), 30) + f"把缺的當成 0：{lv2}（用掉 {u2:.0%}）")

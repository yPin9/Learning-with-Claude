"""六家的替換順序。份量與客服單來自資料，「怪規則」「學到多少」是 1–5 的主觀分數；用一萬組權重看結論穩不穩。"""
import random
import sys
from collections import Counter

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import table

SHARE = {r["carrier"]: float(r["share"]) for r in costs.read("carriers.csv")}
TICKETS = {c: sum(int(i["tickets"]) for i in costs.read("incidents.csv") if c in i["what"]) for c in SHARE}
ODD = {"灰雁速遞": 1, "石虎快遞": 2, "藍鯨貨運": 3, "企鵝冷鏈": 3, "水獺店到店": 4, "山羌物流": 5}       # 文彬憑印象給的
LEARN = {"灰雁速遞": 2, "石虎快遞": 3, "藍鯨貨運": 3, "企鵝冷鏈": 4, "水獺店到店": 3, "山羌物流": 2}     # 做完這家，下一家會省多少
norm = lambda d: {k: v / max(d.values()) for k, v in d.items()}


def rank(w, pain):
    """分數＝痛＋學習－怪規則－出錯時波及的份量。高的先做。"""
    p, l, o, s = norm(pain), norm(LEARN), norm(ODD), norm(SHARE)
    return sorted(SHARE, key=lambda c: -(w[0] * p[c] + w[1] * l[c] - w[2] * o[c] - w[3] * s[c]))


def study(title, pain, n=10_000):
    rng = random.Random(case.SEED); first, last, place = Counter(), Counter(), Counter()
    for _ in range(n):
        w = [rng.expovariate(1) for _ in range(4)]; r = rank(w, pain); first[r[0]] += 1; last[r[-1]] += 1
        for i, c in enumerate(r, 1): place[c] += i
    print(title); by = sorted(SHARE, key=lambda c: place[c])
    table([(c, f"{SHARE[c]:.0%}", pain[c], ODD[c], LEARN[c], f"{place[c] / n:.1f}", f"{first[c] / n:.0%}", f"{last[c] / n:.0%}") for c in by],
          ["物流商", "份量", "去年客服單", "怪規則", "學到", "平均名次", "排第一", "排最後"], right=range(1, 8))


def main():
    study("[照現在的痛] 一萬組隨機權重", TICKETS)
    fixed = {**TICKETS, "山羌物流": 0}
    study("[先在寫入端做好內容去重，重送不再重複通知]", fixed)


if __name__ == "__main__": main()

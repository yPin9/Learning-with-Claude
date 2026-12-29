"""同樣的記憶體比例，短網址和包裹查詢的命中率。熱門程度照 1/名次^s 遞減，s 是假設；包裹流量沿用 Ch 11。"""
import math
import random
import sys

sys.path.insert(0, ".")
from ch11.traffic import pages
from sdlab import cachesim
from sdlab.case import SEED
from sdlab.stats import table

KEYS, REQUESTS, SHARE = 50_000, 400_000, (.001, .01, .10)


def links(s, seed=SEED): return list(enumerate(cachesim.zipf_keys(KEYS, REQUESTS, s, random.Random(seed))))


def hits(trace, keys): return [f"{cachesim.simulate(trace, max(1, round(keys * x))).hit_ratio:.0%}" for x in SHARE]


def reread(s, rate, ttl=60, links=600_000_000):
    """Ch 11 的公式 λT÷(1+λT)，依熱門名次加總。名次多到加不完，1,000 名以後用等比分段近似。"""
    bins, k = [(i, 1) for i in range(1, 1_001)], 1_001.0
    while k < links: e = min(k * 1.02, links); bins.append((math.sqrt(k * e), e - k)); k = e
    total = sum(w / r ** s for r, w in bins)
    return sum(w * (p := 1 / r ** s / total) * (x := rate * ttl * p) / (1 + x) for r, w in bins)


if __name__ == "__main__":
    P = pages(); rows = [(f"短網址，s={s}", *hits(links(s), KEYS)) for s in (0, .8, 1.0, 1.2)] + [("包裹查詢頁（Ch 11）", *hits(P, len({k for _, k in P})))]
    print("[命中率] 只存一部分，滿了丟掉最久沒用的，不設過期時間"); table(rows, ["流量", "存 0.1%", "存 1%", "存 10%"], right=(1, 2, 3))
    each = 1e9 / 30 / 86_400 * 10 / 8; print(f"[每 60 秒重讀一次] 6 億個連結，8 個程式各自記，尖峰每個程式每秒 {each:,.0f} 次：" + "、".join(f"s={s} {reread(s, each):.0%}" for s in (.8, 1.0, 1.2)) + "；包裹 24%（Ch 11）")
    assert abs(reread(0, 50, links=2_000) - 0.6) < .01          # 平均分布時每個連結 λT＝1.5，命中 60%
    avg = 1e9 / 30 / 86_400; peak = avg * 10; hot = 20_000
    print(f"[要多少位置] 每月 10 億次點擊：平均每秒 {avg:,.0f}，尖峰十倍 {peak:,.0f}；查一次 1 毫秒 → {peak / 1000:.1f} 個位置")
    print(f"  某個連結突然每秒 {hot:,} 次 → 多要 {hot / 1000:.0f} 個位置；放進 8 個程式的記憶體、每 60 秒重讀 → 每秒 {8 / 60:.2f} 次")

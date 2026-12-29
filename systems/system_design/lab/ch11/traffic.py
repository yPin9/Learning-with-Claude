"""四種流量。同一套快取，差別只在誰來看什麼。全部是合成的，形狀的假設寫在各函式。"""
import random

from sdlab import cachesim, case, costs


def pages(parcels=20_000, seed=case.SEED):
    """收件人看自己的包裹：每件約 5 次，偶爾連續重新整理。"""
    return cachesim.tracking_views(parcels, random.Random(seed))


def shops(rate, seconds, seed=case.SEED):
    """每開一次查詢頁，都要拿店家的名稱與設定。店家出現的機率照每月件數。"""
    rng = random.Random(seed); T = costs.read("tenants.csv"); t, out = 0.0, []
    while (t := t + rng.expovariate(rate)) < seconds: out.append(t)
    return list(zip(out, rng.choices([r["tenant_id"] for r in T], [int(r["parcels_per_month"]) for r in T], k=len(out))))


def polling(parcels=5_000, every=3_600, days=3, seed=case.SEED):
    """店家程式每小時把還沒送達的包裹全部問一次。"""
    rng = random.Random(seed); out = []
    for p in range(parcels):
        t = rng.random() * every
        while t < days * 86_400 * rng.uniform(.5, 1): out.append((t, p)); t += every
    return sorted(out)


def updates(trace, seed=case.SEED):
    """每件包裹八次狀態更新，相隔平均五小時，從第一次有人看之前半天開始。用來數命中了幾次舊資料。"""
    rng = random.Random(seed); first = {}
    for t, k in trace: first.setdefault(k, t)
    out = {}
    for k, t in first.items():
        t -= 43_200; u = []
        for _ in range(case.EVENTS_PER_PARCEL): t += rng.expovariate(1 / 18_000); u.append(t)
        out[k] = u
    return out

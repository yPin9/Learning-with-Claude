"""過期那一秒誰去算。一塊全站共用的「延誤公告＋各物流商準時率」，算一次 2 秒，TTL 60 秒，尖峰每秒 167 次。"""
import random
import sys

sys.path.insert(0, ".")
from sdlab import case
from sdlab.cachesim import stampede
from sdlab.stats import mean, table

RATE, COST, TTL, SPAN = case.per_second(5)[1], 2.0, 60, 3_600


def soft(rate, compute_s, ttl, seconds, seed=1):
    """軟 TTL：過期後先給舊的，同時只派一個人去重算。硬 TTL 遠大於重算時間，這裡不會碰到。"""
    rng = random.Random(seed); t, expires, busy, n, waited = 0.0, 0.0, None, 0, 0
    while (t := t + rng.expovariate(rate)) < seconds:
        if busy and busy <= t: expires, busy = busy + ttl, None
        if t >= expires:
            if not n: waited += 1                          # 第一次還沒有舊的可以給
            if not busy: busy, n = t + compute_s, n + 1
    return n, 1, waited


def main():
    rows = []
    for name, f in (("沒命中就自己算", lambda s: stampede(RATE, COST, TTL, SPAN, "none", s)), ("只准一個人算，其他人等", lambda s: stampede(RATE, COST, TTL, SPAN, "single", s)),
                    ("快過期時機率提早算", lambda s: stampede(RATE, COST, TTL, SPAN, "early", s)), ("先給舊的，背後一個人算", lambda s: soft(RATE, COST, TTL, SPAN, s))):
        r = [f(s) for s in range(1, 6)]; rows.append((name, f"{mean([x[0] for x in r]):,.0f}", f"{max(x[1] for x in r)}", f"{mean([x[2] for x in r]):,.0f}"))
    print(f"一小時、每秒 {RATE:.0f} 次；資料庫只有 {case.DB_SLOTS} 個位置（五個種子）"); table(rows, ["做法", "重算次數", "同時最多幾個人在算", "要等的請求"], right=(1, 2, 3))
    print("[只看開頭 10 秒，快取是空的] 同時在算的人：" + "、".join(f"{n} {stampede(RATE, COST, TTL, 10, k, 1)[1]}" for n, k in (("自己算", "none"), ("一個人算", "single"), ("提早算", "early"))))
    print("[冷門的東西] 每 10 秒才有一個人看，同樣算 2 秒、TTL 60 秒"); rows = []
    for name, st in (("沒命中就自己算", "none"), ("只准一個人算", "single"), ("提早算", "early")):
        r = [stampede(.1, COST, TTL, 36_000, st, s) for s in range(1, 6)]; rows.append((name, f"{mean([x[0] for x in r]):,.0f}", max(x[1] for x in r)))
    table(rows, ["做法", "十小時重算", "同時最多"], right=(1, 2))
    print("[很多鍵一起過期] 1,200 家店的設定在部署後同一秒載入，TTL 600 秒，持續有人看"); rows = []
    for j in (0, .1, .3):
        rng = random.Random(1); per = {}
        for _ in range(case.TENANTS):
            t = rng.random()
            while t < 3_600: t += 600 * (1 + rng.uniform(-j, j)); per[int(t)] = per.get(int(t), 0) + 1
        waves = [max((n for s, n in per.items() if lo <= s < lo + 600), default=0) for lo in (300, 1_500, 2_700)]
        rows.append((f"±{j:.0%}", *waves))
    table(rows, ["TTL 加的隨機量", "第 1 波每秒最多", "第 3 波", "第 5 波"], right=(1, 2, 3))


if __name__ == "__main__": main()

"""店家按下「建立包裹」之後要等誰。串越多，成功率越低、越慢；把外部那一步移到背景會怎樣。
簡化：每一步互相獨立；內部每一步 99.95% 成功、中位數 8 ms、p99 60 ms（假設）；物流商照 carriers.csv 的中位數、p99、錯誤率。"""
import math
import random
import sys

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import pct, table

INSIDE = (.9995, 8, 60)
CARRIER = {r["carrier"]: (1 - float(r["error_rate"]), float(r["median_ms"]), float(r["p99_ms"])) for r in costs.read("carriers.csv") if r["pull"] == "API"}
N, LIMIT = 40_000, 5_000              # 店家的系統最多等 5 秒（假設）


def ms(median, p99, rng): return rng.lognormvariate(math.log(median), math.log(p99 / median) / 2.326)


def chain(steps, seed=case.SEED):
    """依序呼叫 steps。回傳 (明確成功, 明確失敗, 等到逾時, 每次花的毫秒)。"""
    rng = random.Random(seed); ok = bad = late = 0; took = []
    for _ in range(N):
        t, alive = 0.0, True
        for good, med, p99 in steps:
            t += ms(med, p99, rng)
            if t > LIMIT: late += 1; t = LIMIT; alive = False; break
            if rng.random() > good: bad += 1; alive = False; break
        ok += alive; took.append(t)
    return ok / N, bad / N, late / N, took


def row(name, steps):
    ok, bad, late, took = chain(steps); return name, f"{ok:.2%}", f"{bad:.2%}", f"{late:.2%}", f"{pct(took, 50):,.0f}", f"{pct(took, 99):,.0f}"


if __name__ == "__main__":
    head = ["店家要等的步驟", "成功", "明確失敗", "等不到回音", "p50 ms", "p99 ms"]
    print("[每多串一個內部服務]"); table([row(f"{n} 個內部服務", [INSIDE] * n) for n in (1, 3, 8)], head, right=range(1, 6))
    print("  直接相乘：" + "，".join(f"{n} 個 {INSIDE[0] ** n:.2%}" for n in (1, 3, 8)))
    print("[最後一步是物流商]")
    table([row(f"2 個內部＋{c}", [INSIDE] * 2 + [CARRIER[c]]) for c in CARRIER] + [row("1 個內部，物流商移到背景", [INSIDE])], head, right=range(1, 6))
    day = case.PARCELS_PER_MONTH / case.DAYS; share = {r["carrier"]: float(r["share"]) for r in costs.read("carriers.csv")}
    lost = sum(day * share[c] * (chain([INSIDE] * 2 + [CARRIER[c]])[2]) for c in CARRIER)
    print(f"[換成件數] 三家用 API 的物流商一天 {day * sum(share[c] for c in CARRIER):,.0f} 件，其中等不到回音的約 {lost:,.0f} 件")

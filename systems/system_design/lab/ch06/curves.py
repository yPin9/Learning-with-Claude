"""占用和等待的曲線：公式對模擬；分開排對一起排；越滿，量測越不穩。"""
import random
import sys

sys.path.insert(0, ".")
from sdlab import case, queueing as q
from sdlab.stats import mean, table

S = .1                                    # 平均服務 100 毫秒
LOADS = (.5, .7, .8, .9, .95)


def one_slot(load, s=S): return s * load / (1 - load)          # 第三節推出來的公式


def formula_and_simulation():
    rows = []
    for u in LOADS:
        row = [f"{u:.0%}"]
        for c in (1, 4, 16):
            sim = mean(q.mmc_sim(u * c / S, S, c, seconds=200_000 / (u * c / S) * 2, seed=case.SEED).waits)
            row += [f"{q.mmc_wait(u * c / S, S, c) * 1000:,.1f}", f"{sim * 1000:,.1f}"]
        rows.append(row)
        assert abs(one_slot(u) - q.mmc_wait(u / S, S, 1)) < 1e-12
    print("[占用與等待] 每次平均 100 ms，平均排隊幾毫秒")
    table(rows, ["占用", "1 個 公式", "模擬", "4 個 公式", "模擬", "16 個 公式", "模擬"], right=range(7))


def chance_and_wait():
    rows = []
    for c in (1, 4, 16, 64):
        rate = .8 * c / S; p = q.erlang_c(rate, S, c); w = q.mmc_wait(rate, S, c)
        rows.append((c, f"{p:.1%}", f"{w / p * 1000:.0f}", f"{w * 1000:.1f}"))
    print("[同樣八成滿] 位置越多，越少人要等，要等的人也等得越短")
    table(rows, ["位置", "要排隊的機率", "排到的人平均等 ms", "全部人平均等 ms"], right=range(4))


def weekday():
    """平日的查詢頁、API 與寫入，換算成同樣時間的請求後套公式。"""
    api = case.PARCELS_PER_MONTH / case.DAYS * case.API_CALLS_PER_PARCEL / 86_400
    need = case.per_second(case.VIEWS_PER_PARCEL)[0] * .09 + api * .06 + case.per_second(case.EVENTS_PER_PARCEL)[0] * .005
    print(f"[平日應該等多久] 需要 {need:.1f} 個位置，有 {case.DB_SLOTS} 個：公式算的平均排隊 {q.mmc_wait(need / .09, .09, case.DB_SLOTS) * 1000:.6f} ms")


def balance(a, c):
    """進階一節的推導：從「0 個人」開始，用進出平衡一格一格推出每種人數的機率，再加總「位置全滿」的部分。"""
    p = [1.0]
    for k in range(1, 5000): p.append(p[-1] * a / min(k, c))
    return sum(p[c:]) / sum(p)


def spare():
    rows = []
    for a in (1, 15, 100, 500):
        c = int(a) + 1
        while q.erlang_c(a, 1, c) > .2: c += 1
        assert abs(balance(a, c) - q.erlang_c(a, 1, c)) < 1e-9
        rows.append((a, c, c - a, f"{a / c:.0%}", f"{(c - a) / a ** .5:.1f}"))
    print("[要留多少空位] 讓需要排隊的人不超過兩成"); table(rows, ["平均要用幾個", "要準備幾個", "多出來的", "占用", "多出來的 ÷ √要用的"], right=range(5))


def pooled():
    rng = random.Random(case.SEED); a = q.poisson(256, 1200, rng); service = q.exponential(S, rng)
    one = q.simulate(a, service, 32); rows = [("一起排，32 個位置", one.waits)]
    mine = [[] for _ in range(4)]
    for t in a: mine[rng.randrange(4)].append(t)
    rows.append(("隨機分給 4 台，各 8 個", sum((q.simulate(x, service, 8).waits for x in mine), [])))
    rows.append(("輪流分給 4 台，各 8 個", sum((q.simulate(a[i::4], service, 8).waits for i in range(4)), [])))
    print("[一起排還是分開排] 每秒 256 次、共 32 個位置、占用 80%")
    table([(n, f"{mean(w) * 1000:.1f}", f"{sum(x > 0 for x in w) / len(w):.0%}") for n, w in rows], ["排法", "平均排隊 ms", "要排隊的人"], right=(1, 2))


def wobble():
    rows = []
    for u in (.5, .8, .9, .95):
        got = sorted(mean(q.mmc_sim(u * 16 / S, S, 16, 120, seed).waits) * 1000 for seed in range(1, 21)); want = q.mmc_wait(u * 16 / S, S, 16) * 1000
        rows.append((f"{u:.0%}", f"{want:.1f}", f"{got[0]:.1f}～{got[-1]:.1f}"))
    print("[越滿越不穩] 16 個位置，各量兩分鐘、量 20 次，平均排隊的範圍")
    table(rows, ["占用", "長期平均 ms", "20 次量到的範圍 ms"], right=range(3))


if __name__ == "__main__":
    for f in (formula_and_simulation, chance_and_wait, weekday, pooled, wobble, spare): f()

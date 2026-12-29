"""同樣的占用、同樣的平均，忽大忽小就是比較慢。公式的 (Ca²＋Cs²)÷2 對模擬。"""
import math
import random
import sys

sys.path.insert(0, ".")
from sdlab import case, costs, queueing as q
from sdlab.stats import mean, table

S, LOAD, N = .1, .8, 400_000
SIGMA = 1.5


def cv2(v): m = mean(v); return sum((x - m) ** 2 for x in v) / len(v) / m ** 2       # 變異數 ÷ 平均²


def remaining():
    """九件 10 ms、一件 910 ms，平均 100 ms。隨便挑一個時刻走進來，正在做的那件還剩多久？"""
    rng = random.Random(case.SEED); jobs = [.01] * 9 + [.91]; long_share = .91 / sum(jobs); got = []
    for _ in range(200_000):
        job = rng.choices(jobs, weights=jobs)[0]; got.append(job * rng.random())       # 越長的工作越容易被撞見
    print(f"[撞見長工作] 九件 10 ms、一件 910 ms：平均 {mean(jobs) * 1000:.0f} ms；走進來撞見長的那件的機率 {long_share:.0%}，"
          f"平均還剩 {mean(got) * 1000:.0f} ms（公式 {mean(jobs) * (1 + cv2(jobs)) / 2 * 1000:.0f}）")


def compare():
    rng = random.Random(case.SEED); heavy = math.exp(SIGMA ** 2) - 1; rows = []
    for name, service, cs, bunch in (("每次一樣久", q.constant(S), 0, 1), ("指數分布", q.exponential(S, rng), 1, 1),
                                     ("長尾（對數常態）", q.lognormal(S, SIGMA, rng), heavy, 1), ("指數，但五個一起來", q.exponential(S, rng), 1, 5)):
        row = [name]
        for c in (1, 16):
            rate = LOAD * c / S; a = [t for t in q.poisson(rate / bunch, N / rate, rng) for _ in range(bunch)]
            guess = q.mmc_wait(rate, S, c) * (bunch + cs) / 2
            row += [f"{guess * 1000:,.0f}", f"{mean(q.simulate(a, service, c).waits) * 1000:,.0f}"]
        rows.append(row)
    print("[忽大忽小的代價] 平均都是 100 ms、占用都是 80%，平均排隊幾毫秒")
    table(rows, ["", "1 個 公式", "模擬", "16 個 公式", "模擬"], right=range(1, 5))


def our_queries():
    v = [float(r["db_ms"]) for r in costs.read("latency.csv") if r["period"] == "weekday"]; kept = [x for x in v if x <= 900]
    rows = [(n, f"{mean(x):.0f}", f"{cv2(x):.2f}", f"{(1 + cv2(x)) / 2:.2f}") for n, x in (("現在", v), (f"拿掉 {len(v) - len(kept)} 筆超過 900 ms 的", kept))]
    print("[我們的查詢頁] 平日 5,000 次的資料庫時間")
    table(rows, ["", "平均 ms", "變異 Cs²", "等待乘上幾倍"], right=range(1, 4))


if __name__ == "__main__": remaining(); compare(); our_queries()

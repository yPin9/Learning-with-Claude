"""Little's Law：平均在場人數＝到達率×平均停留時間。先用四種很不一樣的隊伍驗證，再用它回答三個問題。"""
import random
import sys

sys.path.insert(0, ".")
from sdlab import case, queueing as q
from sdlab.stats import mean, table


def headcount(arrivals, stays):
    """逐時數現場有幾個人，對時間平均。從第一秒數到最後一個人離開。"""
    area = n = prev = 0
    for t, d in sorted([(a, 1) for a in arrivals] + [(a + s, -1) for a, s in zip(arrivals, stays)]):
        area += n * (t - prev); n += d; prev = t
    return area / prev, prev


def check():
    rng = random.Random(case.SEED); rows = []
    for name, rate, service, slots in (("很閒、每次一樣久", 40, q.constant(.1), 8), ("八成滿、隨機", 64, q.exponential(.1, rng), 8),
                                       ("八成滿、有長尾", 64, q.lognormal(.1, 1.5, rng), 8), ("超載兩成", 96, q.exponential(.1, rng), 8)):
        a = q.poisson(rate, 300, rng); r = q.simulate(a, service, slots); seen, span = headcount(a, r.latencies)
        rows.append((name, f"{seen:.2f}", f"{len(a) / span:.2f}", f"{mean(r.latencies):.3f}", f"{len(a) / span * mean(r.latencies):.2f}"))
    print("[驗證] 8 個位置，跑到最後一個人離開")
    table(rows, ["隊伍", "逐時數的平均人數", "每秒到達", "平均停留秒", "兩者相乘"], right=range(1, 5))


def uses():
    views = case.per_second(case.VIEWS_PER_PARCEL)[1]; workers = case.APP_SERVERS * case.WORKERS_PER_SERVER
    print(f"[用法一 要幾個位置] 查詢頁每秒 {views:.0f} 次 × 每次占 0.09 秒 ＝ 平均占住 {views * .09:.1f} 個位置")
    print(f"[用法二 還要等多久] 前面有 10,000 筆，匯入器每秒做 {case.importer_rate():.0f} 筆 → {10_000 / case.importer_rate() / 60:.1f} 分鐘")
    print(f"[用法三 最多多少] {workers} 個工作程序，每個請求占住 " +
          "；".join(f"{s * 1000:,.0f} ms 時每秒最多 {workers / s:,.0f} 次" for s in (.1, .3, 1.3)))


if __name__ == "__main__": check(); uses()

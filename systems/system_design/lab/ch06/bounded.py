"""隊伍要讓人排多長：沒超載時長度幾乎沒差；超載時，拒絕的比例由占用決定，長度只決定大家等多久。"""
import random
import sys

sys.path.insert(0, ".")
from sdlab import case, queueing as q
from sdlab.stats import table

SLOTS, S, SIGMA, SECONDS = case.DB_SLOTS, .09, .8, 600       # 查詢頁一次占資料庫 90 ms


def run(load, limit):
    rng = random.Random(case.SEED)
    return q.simulate(q.poisson(load * SLOTS / S, SECONDS, rng), q.lognormal(S, SIGMA, rng), SLOTS, limit)


if __name__ == "__main__":
    print(f"[隊伍上限] {SLOTS} 個位置、每次平均 {S * 1000:.0f} ms、每秒最多做 {SLOTS / S:.0f} 次，跑 {SECONDS} 秒"); rows = []
    for limit in (10, 50, 200, 1000, None):
        row = ["不限" if limit is None else limit]
        for load in (.8, 1.1, 1.6):
            r = run(load, limit); row += [f"{r.p(95) * 1000:,.0f} ms", f"{r.rejected / (r.rejected + len(r.waits)):.1%}"]
        rows.append(row)
    table(rows, ["最多排幾個", "80%：p95", "拒絕", "110%：p95", "拒絕", "160%：p95", "拒絕"], right=range(7))
    print("  做不完的比例，1 − 1÷占用：" + "，".join(f"{u:.0%} → {1 - 1 / u:.1%}" for u in (1.1, 1.6)))
    print("[長度怎麼訂] 願意讓人等多久 × 每秒做幾次：" + "，".join(f"{w * 1000:.0f} ms → {w * SLOTS / S:.0f} 個" for w in (.2, .3, 1)))

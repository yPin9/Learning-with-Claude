"""加快取之後，哪些數字變好、哪些不動、哪些變差。查一次快取 1 ms，沒命中時還要寫回去 1 ms（假設）。"""
import random
import sys

sys.path.insert(0, ".")
from ch01.options import API_MS, WRITE_MS, WRITES, api, api_e, views, views_e
from sdlab import case, costs, queueing as q
from sdlab.stats import mean, pct, table

LOOK, STORE = 1.0, 1.0


def average(db, hit): return LOOK + (1 - hit) * (db + STORE)
def even(db): return 1 - (db - LOOK) / (db + STORE)             # 平均延遲打平的命中率


def main():
    print("[命中率要多少，平均延遲才不會變差]")
    table([(f"{d:g} ms", f"{average(d, .24):.1f} ms", f"{average(d, .95):.1f} ms", f"{even(d):.0%}" if even(d) < 1 else "再高也沒用") for d in (.5, 2, 5, 36, 90)],
          ["資料庫本來要", "命中 24%", "命中 95%", "打平的命中率"], right=(1, 2, 3))
    rng = random.Random(case.SEED); draw = q.lognormal(36, .8, rng); base = [draw() for _ in range(50_000)]; rows = []
    for h in (0, .24, .43, .9, .97):
        x = [LOOK if h and rng.random() < h else b + (LOOK + STORE if h else 0) for b in base]
        rows.append((f"{h:.0%}" if h else "沒有快取", f"{mean(x):.0f}", f"{pct(x, 50):.0f}", f"{pct(x, 95):.0f}", f"{pct(x, 99):.0f}"))
    print("[不排隊時的延遲，毫秒；資料庫平均 36 ms，也就是加了索引之後]"); table(rows, ["命中率", "平均", "p50", "p95", "p99"], right=range(1, 5))
    slot = costs.price("db.16vcpu") / case.DB_SLOTS; cost = costs.price("cache.8gb") + 12 * case.PERSON_DAY / 12
    print(f"[省下的位置值多少] 一個位置每月 NT${slot:,.0f}；一台共用快取連人力每月 NT${cost:,.0f}，要省 {cost / slot:.1f} 個位置才打平")
    rows = []
    for title, v, ms in (("現況", views, 90), ("加索引後", views, 36), ("加索引＋大象", views + views_e, 36)):
        rows.append((title, *(f"{v * h * ms / 1000:.1f}" for h in (.24, .43, .9))))
    table(rows, ["尖峰省下幾個位置", "命中 24%", "43%", "90%"], right=(1, 2, 3))
    v, a = views + views_e, api + api_e; room = .75 * case.DB_SLOTS * 1000 - a * API_MS - WRITES * WRITE_MS
    print(f"[答案什麼時候反過來] 沒有索引、加上大象，光靠快取把占用壓到 75%：命中率要 {1 - room / (v * 90):.0%}")
    limit = (.75 * case.DB_SLOTS * 1000 - WRITES * WRITE_MS - a * API_MS * .4) / 36
    print(f"             有索引、碰到每秒 {limit:.0f} 次的觸發條件之後，快取能把線推到：" + "、".join(f"命中 {h:.0%} → 每秒 {limit / (1 - h):.0f} 次" for h in (.24, .43)))
    print(f"             同樣的情況，資料庫加倍每月多 NT${costs.price('db.32vcpu') - costs.price('db.16vcpu'):,.0f}，快取連人力 NT${cost:,.0f}")


if __name__ == "__main__": main()

"""延遲的分布：平均藏了什麼、百分位數不能怎麼用、一頁呼叫很多次會怎樣。
資料：data/latency.csv，查詢頁平日與檔期尖峰各 5,000 筆，合成。"""
import random
import sys

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import mean, pct, table

COLUMNS = ("app_ms", "db_ms", "queue_ms", "total_ms")


def load(period, column="total_ms"):
    v = [float(r[column]) for r in costs.read("latency.csv") if r["period"] == period]
    if not v: raise ValueError(f"latency.csv 沒有 {period}")
    return v


def ms(x): return f"{x:,.0f}"


def over(values, limit): return sum(v > limit for v in values) / len(values)


def distribution():
    rows = []
    for name, p in (("平日", "weekday"), ("檔期尖峰", "peak")):
        v = load(p); rows.append((name, ms(mean(v)), *(ms(pct(v, q)) for q in (50, 95, 99, 99.9)), f"{over(v, 300):.0%}"))
    print("[分布] 查詢頁延遲（毫秒）")
    table(rows, ["", "平均", "p50", "p95", "p99", "p99.9", "超過 300"], right=range(1, 7))
    slow = [d > 900 for d in load("weekday", "db_ms")]; v = load("weekday")
    kept = [x for x, s in zip(v, slow) if not s]
    print(f"[平日的慢查詢] 資料庫超過 900 ms 的有 {sum(slow)} 筆（{sum(slow) / len(v):.1%}），一天約 {sum(slow) / len(v) * case.PARCELS_PER_MONTH / case.DAYS * case.VIEWS_PER_PARCEL:,.0f} 次")
    table([("全部", ms(mean(v)), ms(pct(v, 50)), ms(pct(v, 99))), ("拿掉這些", ms(mean(kept)), ms(pct(kept, 50)), ms(pct(kept, 99)))],
          ["", "平均", "p50", "p99"], right=range(1, 4))


def parts():
    print("[時間花在哪] 每一段自己的 p95，相加，和整頁真的 p95（毫秒）"); rows = []
    for name, p in (("平日", "weekday"), ("檔期尖峰", "peak")):
        each = [pct(load(p, c), 95) for c in COLUMNS[:3]]
        rows.append((name, *(ms(x) for x in each), ms(sum(each)), ms(pct(load(p), 95))))
    table(rows, ["", "應用程式", "資料庫", "等連線", "三段相加", "整頁"], right=range(1, 6))
    print(f"  等連線的平均：平日 {ms(mean(load('weekday', 'queue_ms')))} ms，尖峰 {ms(mean(load('peak', 'queue_ms')))} ms")
    rng = random.Random(case.SEED)
    call = lambda: 1000 if rng.random() < .03 else 10
    three = [[call() for _ in range(3)] for _ in range(100_000)]
    print(f"[相加也會低估] 三次呼叫，各有 3% 會花 1000 ms，其餘 10 ms：每次的 p95 是 {pct([t[0] for t in three], 95)}，"
          f"相加 {3 * pct([t[0] for t in three], 95)}，整頁真的 p95 是 {ms(pct([sum(t) for t in three], 95))}")


EDGES = [round(1.2 ** k, 3) for k in range(60)]        # 直方圖的格子：每格比前一格寬 20%


def histogram(values):
    h = [0] * len(EDGES)
    for v in values: h[next(i for i, e in enumerate(EDGES) if v <= e)] += 1
    return h


def from_histogram(h, q):
    need, seen = q / 100 * sum(h), 0
    for n, e in zip(h, EDGES):
        seen += n
        if seen >= need: return e
    raise ValueError("空的直方圖")


def hosts():
    """三台正常，一台不正常。不正常那台拿到的請求比例不同，平均 p95 會往不同方向錯。"""
    rng = random.Random(case.SEED); good, bad = load("weekday"), load("peak"); rows = []
    for name, sizes in (("壞的那台流量少", (1600, 1600, 1600, 200)), ("壞的那台流量多", (800, 800, 800, 2600))):
        h = [rng.choices(good, k=n) for n in sizes[:3]] + [rng.choices(bad, k=sizes[3])]
        each = [pct(x, 95) for x in h]; merged = [sum(c) for c in zip(*map(histogram, h))]
        rows.append((name, " / ".join(ms(x) for x in each), ms(mean(each)), ms(pct(sum(h, []), 95)), ms(from_histogram(merged, 95))))
    print("[平均各主機的 p95] 四台主機，一台不正常（毫秒）")
    table(rows, ["情況", "各台 p95", "平均起來", "真的 p95", "合併直方圖"], right=range(2, 5))


def samples():
    v = load("weekday"); rows = []
    for n in (100, 1000, 5000):
        got = {q: sorted(pct(random.Random(s).choices(v, k=n), q) for s in range(1, 21)) for q in (50, 95, 99)}
        rows.append((f"{n:,} 筆", *(f"{ms(g[0])}～{ms(g[-1])}" for g in got.values())))
    print("[要量幾筆] 從平日資料抽樣 20 次，每次算出來的範圍（毫秒）")
    table(rows, ["每次抽", "p50", "p95", "p99"], right=range(1, 4))


def fan_out():
    rng = random.Random(case.SEED); v = load("weekday"); limit = pct(v, 99); rows = []
    for n in (1, 5, 10, 20, 50, 100):
        pages = [max(rng.choices(v, k=n)) for _ in range(20_000)]
        rows.append((n, f"{1 - .99 ** n:.0%}", f"{over(pages, limit):.0%}", ms(pct(pages, 50)), ms(pct(pages, 95))))
    print(f"[扇出] 一頁同時呼叫 n 次，全部回來才算完；慢＝超過單次的 p99（{ms(limit)} ms）")
    table(rows, ["n", "公式：至少一次慢", "模擬", "整頁 p50", "整頁 p95"], right=range(5))


def batching():
    """寫入一批的時間＝固定 4 ms＋每筆 1 ms（假設；一筆剛好是 case 的 5 ms）。事件每秒 100 筆等間隔到達。"""
    fixed, each, rate = 4, 1, 100; assert fixed + each == case.IMPORT_DB_MS; rows = []
    for b in (1, 10, 50, 200):
        work = fixed + each * b; rows.append((b, f"{b / work * 1000:,.0f}", work, ms((b - 1) / rate * 1000 + work)))
    print("[吞吐和延遲] 一批寫幾筆，換到什麼、付出什麼")
    table(rows, ["一批幾筆", "每秒最多幾筆", "寫一批 ms", "第一筆要等幾 ms"], right=range(4))


if __name__ == "__main__":
    for f in (batching, distribution, parts, hosts, samples, fan_out): f()

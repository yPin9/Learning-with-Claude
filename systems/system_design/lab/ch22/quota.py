"""別人的限流就是你的上限。石虎檔期每秒最多 20 次。三種問法、多少工作者、花多久。"""
import math
import sys

sys.path.insert(0, ".")
from ch06 import burst
from sdlab import case, costs, queueing as q
from sdlab.stats import table

R = next(r for r in costs.read("carriers.csv") if r["carrier"] == "石虎快遞")
SHARE, MED, P99, QUOTA = float(R["share"]), int(R["median_ms"]) / 1000, int(R["p99_ms"]) / 1000, 20
IN_TRANSIT_DAYS, EVERY_S, PAGE = 3, 300, 100       # 假設：一件在路上約 3 天；要做到五分鐘內，就每 5 分鐘問一輪；清單一頁 100 筆
E = case.ELEPHANT


def need(kind, ours, theirs):
    """ours、theirs 是那一天的件數；回傳最忙一小時每秒要問幾次。假設大象的物流商占比和現在一樣。"""
    parcels = (ours + theirs) * SHARE; events = parcels * case.EVENTS_PER_PARCEL * case.PEAK_HOUR_SHARE / 3600
    return {"逐件問：路上的每一件，5 分鐘一輪": parcels * IN_TRANSIT_DAYS / EVERY_S, "有變動才問明細：一筆一次": events, "拿變動清單：一頁 100 筆": events / PAGE}[kind]


def ways():
    day, e = case.PARCELS_PER_MONTH / case.DAYS, E["parcels_per_month"] / case.DAYS
    days = [("平日", day, 0), ("檔期", day * case.PEAK_DAY, 0), ("檔期加大象", day * case.PEAK_DAY, e * E["peak_day"])]
    kinds = ["逐件問：路上的每一件，5 分鐘一輪", "有變動才問明細：一筆一次", "拿變動清單：一頁 100 筆"]
    print(f"[三種問法] 石虎占 {SHARE:.0%}，上限每秒 {QUOTA} 次；表中是最忙一小時每秒要問幾次")
    table([(k, *(f"{need(k, a, b):,.1f}" for _, a, b in days)) for k in kinds], ["問法", *(d[0] for d in days)], right=(1, 2, 3))


def drain():
    hourly = [case.PARCELS_PER_MONTH / case.DAYS * case.PEAK_DAY * SHARE * case.EVENTS_PER_PARCEL * h / 60 for h in case.HOURLY for _ in range(60)]
    calm = [x / case.PEAK_DAY for x in hourly]; print("[有變動才問明細，檔期那天要拉多久] 前後都是平日")
    rows = []
    for n in (4, 5, 8, 16):
        rate = min(n / MED, QUOTA); left = q.backlog(hourly + calm * 3, rate * 60); worst = max(range(len(left)), key=left.__getitem__)
        clear = next(i for i in range(worst, len(left)) if left[i] < 1)
        rows.append((n, f"{n / MED:.0f}", f"{rate:.0f}", f"{left[worst] / rate / 60:.0f}", f"第 {clear // 1440 + 1} 天 {clear % 1440 // 60:02d} 點"))
    table(rows, ["工作者", "推得動 每秒", "實際 每秒", "最多晚 分", "拉完"], right=(0, 1, 2, 3))


def slots():
    print("[額度換成位置] 每秒次數 × 每次花的時間 ＝ 同時在外面等的呼叫數")
    table([(n, f"{s * 1000:,.0f} ms", f"{QUOTA * s:.1f}") for n, s in (("平常（中位數）", MED), ("每一次都像最慢的 1%", P99))], ["石虎的速度", "每次", "要用滿額度得幾個位置"], right=(1, 2))


def button():
    views = case.per_second(case.VIEWS_PER_PARCEL)[1] * .11; seats = case.APP_SERVERS * case.WORKERS_PER_SERVER
    print(f"[查詢頁直接問水獺] 檔期每秒 {views:.0f} 次；32 個工作程序，水獺掛住時 {seats / views:.1f} 秒全部占滿")
    for limit in (12, 2, .5): print(f"  每次最多等 {limit} 秒 → 平均占住 {views * limit:.0f} 個程序（共 {seats} 個）")


if __name__ == "__main__": ways(); drain(); slots(); button()

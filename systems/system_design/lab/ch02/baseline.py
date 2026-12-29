"""現況表的每一格從哪裡算出來。所有輸入都在 sdlab/case.py 與 data/。"""
import sys

sys.path.insert(0, ".")
from ch02.incident import replay
from sdlab import case, costs
from sdlab.stats import mean, pct, table


def traffic():
    rows = []
    for name, per in (("物流事件寫入", case.EVENTS_PER_PARCEL), ("查詢頁", case.VIEWS_PER_PARCEL), ("通知", case.NOTICES_PER_PARCEL)):
        avg, peak = case.per_second(per); busy = case.per_second(per, peak_day=1)[1]
        rows.append((name, per, f"{avg:.1f}", f"{busy:.1f}", f"{peak:.1f}", f"{peak / avg:.1f} 倍"))
    print("[每秒量]"); table(rows, ["", "每件幾次", "平日平均", "平日最忙一小時", "檔期最忙一小時", "檔期÷平均"], right=range(1, 6))


def importer():
    r = case.importer_rate(); batch = case.per_second(8, peak_day=1)[1] * case.IMPORT_EVERY_MIN * 60
    print(f"[匯入器] 每秒最多 {r:.0f} 筆；平日最忙一批 {batch:,.0f} 筆，要跑 {batch / r / 60:.1f} 分鐘（排程每 {case.IMPORT_EVERY_MIN} 分鐘一次）")
    old = 20_000 * case.EVENTS_PER_PARCEL * case.PEAK_HOUR_SHARE / 4
    print(f"         2019 年一天 2 萬件、還沒有同步通知：最忙一批 {old:,.0f} 筆，每筆 {case.IMPORT_DB_MS} ms，要跑 {old * case.IMPORT_DB_MS / 1000:.0f} 秒")
    worst = {d: max(replay(f"2026-11-{d}")[1]) for d in range(10, 16)}
    print("         最後一筆要等幾分鐘，當天最高：" + "  ".join(f"11/{d} {x:.0f}" for d, x in worst.items()))


def latency():
    rows = []
    for p, name in (("weekday", "平日"), ("peak", "檔期尖峰")):
        L = [r for r in costs.read("latency.csv") if r["period"] == p]; col = lambda k: [float(r[k]) for r in L]; t = col("total_ms")
        rows.append((name, f"{mean(t):,.0f}", f"{pct(t, 50):,.0f}", f"{pct(t, 95):,.0f}", f"{mean(col('app_ms')):.0f}", f"{mean(col('queue_ms')):,.0f}", f"{mean(col('db_ms')):.0f}"))
    print("[查詢頁，伺服器端毫秒]"); table(rows, ["", "平均", "p50", "p95", "其中應用", "等資料庫", "資料庫執行"], right=range(1, 7))


def money():
    p = case.PARCELS_PER_MONTH; n = case.NOTICES_PER_PARCEL * case.notice_cost()
    rows = [("營收", case.REVENUE_PER_MONTH, case.REVENUE_PER_MONTH / p), ("雲端", case.CLOUD_PER_MONTH, case.CLOUD_PER_MONTH / p), ("通知費", n * p, n)]
    print("[每月的錢]"); table([(a, f"{b:,.0f}", f"{c:.3f}") for a, b, c in rows], ["", "NT$", "每件"], right=(1, 2))


def tenants():
    T = sorted(costs.read("tenants.csv"), key=lambda r: -int(r["parcels_per_month"])); size = [int(r["parcels_per_month"]) for r in T]; fee = [int(r["monthly_fee"]) for r in T]
    print("[租戶集中度]")
    table([(f"前 {k} 家", f"{sum(size[:k]) / sum(size):.1%}", f"{sum(fee[:k]) / sum(fee):.1%}") for k in (1, 10, 120)], ["", "占件數", "占營收"], right=(1, 2))
    e = case.ELEPHANT["parcels_per_month"]
    print(f"  最大的是 {T[0]['tenant_id']}，每月 {size[0]:,} 件；中位數 {pct(size, 50):,} 件；大象 {e:,} 件，是最大那家的 {e / size[0]:.1f} 倍")


if __name__ == "__main__": traffic(); importer(); latency(); money(); tenants()

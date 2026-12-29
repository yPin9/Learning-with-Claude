"""把匯入和通知拆開：INC-10 與 2027-06-18 的流量下，兩段各要幾個工作者。
流體模型，一分鐘一格。簡化：匯入器一直在跑（沒有 15 分鐘的班次）、工作者共用一條隊伍、
每多一個工作者速度等比例增加、通知供應商沒有限流、拆開不增加每筆寫庫的時間。"""
import sys
from datetime import date

sys.path.insert(0, ".")
from ch06 import burst
from sdlab import case, costs, queueing as q
from sdlab.stats import table

SYNC = case.importer_rate()                       # 每秒 105 筆：寫庫＋等通知送完
IMPORT = 1000 / case.IMPORT_DB_MS                 # 拆開後，一個匯入工作者每秒 200 筆
SEND = 1000 / case.IMPORT_NOTIFY_MS               # 一個發送工作者每秒 83 則
PER_EVENT = case.NOTICES_PER_PARCEL / case.EVENTS_PER_PARCEL   # 每筆事件平均 0.375 則通知


def stage(arrivals, rate_at):
    """一段工作：每分鐘進來 arrivals[i]，第 i 分鐘每秒最多做 rate_at(i)。
    回傳 (每分鐘完成量, 每分鐘最後進來的那一筆真正等了幾分鐘)。"""
    left, came, did, done, cum = 0.0, 0.0, 0.0, [], []
    for i, x in enumerate(arrivals):
        left += x; d = min(left, rate_at(i) * 60); left -= d; done.append(d); did += d; cum.append(did)
    wait, j = [], 0
    for i, x in enumerate(arrivals):
        came += x; j = max(j, i)
        while j < len(cum) and cum[j] < came - 1e-3: j += 1
        if j == len(cum): raise ValueError("觀察期間內沒有消化完，請加長")
        # 第 j 分鐘裡做到第幾成時輪到它；同一分鐘內做完的算 0
        wait.append(0.0 if j == i else j - i - (cum[j] - came) / done[j])
    return done, wait


def end_to_end(first, second):
    """某一分鐘進來的事件，先等第一段，再接上那時候第二段的隊伍。"""
    n = len(second); return max(a + second[min(n - 1, i + round(a))] for i, a in enumerate(first))


def minutes(hourly): return [h / 60 for h in hourly for _ in range(60)]


def run(flow, importers, senders, send_rate=lambda i: SEND):
    done, wi = stage(flow, lambda i: IMPORT * importers)
    _, wn = stage([d * PER_EVENT for d in done], lambda i: send_rate(i) * senders)
    return max(wi), max(wn), end_to_end(wi, wn)


def june():
    """借 Ch 6 的壞情況：我們照 11 月的形狀，大象同一天衝到五倍。"""
    e = case.ELEPHANT; ours = burst.ours(e["first_peak"]) / case.DAYS; theirs = e["parcels_per_month"] / case.DAYS
    lift = [*burst.LIFT, 1, 1, 1, 1, 1]
    return [(ours * k + theirs * (k * e["peak_day"] / case.PEAK_DAY if i < 5 else 1)) * h * case.EVENTS_PER_PARCEL
            for i, k in enumerate(lift) for h in case.HOURLY]


def show(title, flow, sizes):
    peak = max(flow) * 60 / 3600
    print(f"[{title}] 最忙時每秒 {peak:.0f} 筆事件、{peak * PER_EVENT:.0f} 則通知")
    old = max(stage(flow, lambda i: SYNC)[1]); rows = [("現在：同步，1 個程序", f"{SYNC:.0f}", f"{old:.0f}", "－", f"{old:.0f}")]
    for a, b in sizes:
        x, y, z = run(flow, a, b); rows.append((f"拆開：匯入 {a}、發送 {b}", f"{IMPORT * a:.0f}", f"{x:.0f}", f"{y:.0f}", f"{z:.0f}"))
    table(rows, ["做法", "匯入每秒", "匯入最多晚 分", "通知再等 分", "收到通知最多晚 分"], right=(1, 2, 3, 4))


def slow():
    """平日，第二天 20 點起通知供應商變慢十倍，一小時。"""
    flow = minutes([case.PARCELS_PER_MONTH / case.DAYS * case.EVENTS_PER_PARCEL * h for _ in range(3) for h in case.HOURLY])
    bad = range(1440 + 20 * 60, 1440 + 21 * 60); ms = lambda i: case.IMPORT_NOTIFY_MS * (10 if i in bad else 1)
    _, sync = stage(flow, lambda i: 1000 / (case.IMPORT_DB_MS + ms(i) * PER_EVENT))
    x, _, z = run(flow, 1, 1, lambda i: 1000 / ms(i))
    print("[平日 20 點，通知供應商慢了十倍，持續一小時]")
    table([("現在：同步", f"{max(sync):.0f}", f"{max(sync):.0f}"), ("拆開：匯入 1、發送 1", f"{x:.0f}", f"{z:.0f}")], ["做法", "狀態最多晚 分", "通知最多晚 分"], right=(1, 2))


def slots(flow):
    """佇列表自己也要占資料庫的位置。每則三個小動作：排入、取、記完成。毫秒數是假設。"""
    peak = max(flow) * 60 / 3600 * PER_EVENT
    print("[佇列表占主庫多少] 每則三個小動作合計的時間是假設")
    table([(f"{ms} ms", f"{peak * ms / 1000:.2f}", f"{peak * ms / 1000 / case.DB_SLOTS:.0%}") for ms in (3, 6, 15)], ["每則合計", "要幾個位置", "占 16 個的"], right=(0, 1, 2))


if __name__ == "__main__":
    nov = minutes([int(r["events"]) for r in burst.november()]); jun = minutes(june())
    show("INC-10，2026-11-12", nov, [(1, 1), (1, 2), (2, 1), (2, 2)])
    show("2027-06-18，加上大象的壞情況", jun, [(1, 2), (2, 1), (2, 2), (3, 2), (3, 3)])
    slow(); slots(jun)
    old = burst.report(june(), SYNC * 2)[0]; new = run(jun, 1, 9)[0]
    print(f"[和 Ch 6 對一下] ×2 的整數倍 {SYNC * 2:.0f} 筆／秒：{old:.0f} 分；一個工作者實際 {IMPORT:.0f} 筆／秒：{new:.0f} 分")

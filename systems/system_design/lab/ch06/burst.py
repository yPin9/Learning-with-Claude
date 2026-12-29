"""INC-10 重算：積壓什麼時候長、長到多少、什麼時候消化完；匯入器變快 2、3 倍會怎樣；加上大象之後。
簡化：同一小時內均勻到達、匯入器一直在跑（真實是每 15 分鐘啟動一次，至少再多等幾分鐘）、不分物流商。"""
import sys
from datetime import date, timedelta

sys.path.insert(0, ".")
from sdlab import case, costs, queueing as q
from sdlab.stats import table

RATE = case.importer_rate()
LIFT = (2.5, 4.0, 3.0, 2.0, 1.5)                              # 2026-11-11 到 15 日，每天是平日的幾倍（同 data/gen_data.py）
GROWTH = (case.MONTH_NOW - case.MONTH_START) / (case.RETENTION_MONTHS - 1)       # 每月多幾件，直線成長


def minutes(hourly, rate):
    """每分鐘結束時的積壓筆數，與此刻排在最後那一筆還要等幾分鐘。"""
    left = q.backlog([h / 60 for h in hourly for _ in range(60)], rate * 60)
    return left, [x / rate / 60 for x in left]


def clock(i, first): return f"{(first + timedelta(minutes=i + 1)):%m-%d %H:%M}"


def report(hourly, rate):
    """(最長延遲分鐘, 發生在第幾分鐘, 延遲超過 60 分鐘的總分鐘數, 之後第一次清空的分鐘)"""
    left, d = minutes(hourly, rate); top = max(range(len(d)), key=d.__getitem__)
    clear = next((i for i in range(top, len(left)) if left[i] == 0), None)
    return d[top], top, sum(x > 60 for x in d), clear


def november(): return [r for r in costs.read("hourly.csv") if "2026-11-10" <= r["day"] <= "2026-11-16"]


def incident():
    from datetime import datetime
    rows = november(); ev = [int(r["events"]) for r in rows]; first = datetime.fromisoformat(rows[0]["day"]); left, d = minutes(ev, RATE)
    print(f"[INC-10] 匯入器每秒 {RATE:.0f} 筆；11-12 當天"); out = []
    for h in range(15, 26):
        i = 48 + h; out.append((f"{h % 24:02d}–{h % 24 + 1:02d} 點" + ("（隔天）" if h > 23 else ""), f"{ev[i] / 3600:.0f}", f"{left[i * 60 + 59]:,.0f}", f"{d[i * 60 + 59]:.0f}"))
    table(out, ["時段", "每秒到達", "小時結束時積壓", "排最後的要等幾分"], right=(1, 2, 3))
    day = ev[48:72]; _, dd = minutes(ev[:72], RATE); print(f"  當天延遲超過一小時的時間共 {sum(x > 60 for x in dd[-1440:])} 分鐘；全天進來 {sum(day) / 1e4:.0f} 萬筆，一天做得完 {RATE * 86400 / 1e4:.0f} 萬筆")
    out = []
    for k in (1, 2, 3):
        w, top, bad, clear = report(ev, RATE * k)
        out.append((f"×{k}（每秒 {RATE * k:.0f}）", f"{w:.0f}", "－" if w == 0 else clock(top, first), bad, "－" if w == 0 else clock(clear, first)))
    print("[如果匯入器快一點] 同一週的流量"); table(out, ["匯入速率", "最長延遲 分", "發生在", "超過 1 小時 分", "清空時間"], right=(1, 3))


def ours(day):
    """某一天我們自己的每月件數，2026-12 起照原來的直線繼續長。"""
    return case.PARCELS_PER_MONTH + GROWTH * (day - date(2026, 12, 15)).days / 30.4


def daily_peak(parcels): return parcels / case.DAYS * case.EVENTS_PER_PARCEL * case.PEAK_HOUR_SHARE / 3600


def ordinary_days():
    e = case.ELEPHANT; rows = []
    for d in (case.NOW, e["go_live"], date(2027, 7, 1), date(2027, 12, 31)):
        a, b = daily_peak(ours(d)), daily_peak(ours(d) + e["parcels_per_month"]); after = d >= e["go_live"]
        rows.append((d, f"{a:.0f}", f"{a / RATE:.0%}", f"{b:.0f}" if after else "－", f"{b / RATE:.0%}" if after else "－"))
    print("[平日 20 點] 每秒幾筆、匯入器占用"); table(rows, ["日期", "沒有大象", "占用", "有大象", "占用"], right=range(1, 5))
    for name, wobble in (("照直線成長", 1), ("事件多 5%", 1.05), ("事件少 5%", .95)):
        d = e["go_live"]
        while daily_peak(ours(d) + e["parcels_per_month"]) * wobble <= RATE: d += timedelta(days=1)
        print(f"  {name}：有大象時，平日 20 點第一次追不上是 {d}" + ("（切換當天就是）" if d == e["go_live"] else ""))


def june():
    """第一個檔期：我們照 11 月的形狀、當天 4 倍；大象同形狀、當天 5 倍，兩邊同一天最高。"""
    from datetime import datetime
    e = case.ELEPHANT; first = datetime(2027, 6, 17); base = ours(e["first_peak"]) / case.DAYS; theirs = e["parcels_per_month"] / case.DAYS
    spread = [h + case.PEAK_HOUR_SHARE / 3 if i in (21, 22) else h / 3 if i == 20 else h for i, h in enumerate(case.HOURLY)]    # 20 點的量分到三小時
    def flow(with_e, shape=case.HOURLY):
        lift = [*LIFT, 1, 1, 1, 1, 1]
        return [(base * k * h + (theirs * (k * e["peak_day"] / case.PEAK_DAY if i < 5 else 1) * g if with_e else 0)) * case.EVENTS_PER_PARCEL
                for i, k in enumerate(lift) for h, g in zip(case.HOURLY, shape)]
    rows = []
    for name, w in (("只有我們", False), ("加上大象", True)):
        for k in (1, 2, 3, 4):
            f = flow(w); worst, top, bad, clear = report(f, RATE * k)
            rows.append((name, f"×{k}", f"{max(f) / 3600:.0f}", f"{worst:.0f}", "－" if worst == 0 else clock(top, first), "－" if worst == 0 else (clock(clear, first) if clear is not None else "十天內清不完")))
    print("[2027-06-18 檔期] 同一天衝到最高的壞情況"); table(rows, ["", "匯入速率", "最高每秒", "最長延遲 分", "發生在", "清空時間"], right=(2, 3))
    print("  如果大象的 20 點那一批分到 20、21、22 點回傳，最長延遲：" + "，".join(f"×{k} {report(flow(True, spread), RATE * k)[0]:.0f} 分" for k in (2, 3, 4)))


if __name__ == "__main__": incident(); ordinary_days(); june()

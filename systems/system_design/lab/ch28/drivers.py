"""帳單為什麼長大：把 2026-01 到 12 的變化拆成「件數變多」和「每件用得更多」，再找出突然跳起來的月份。
單價假設一整年沒變（prices.csv 只有一組），所以沒有「單價」那一塊；真實帳單要先把它拆出來。"""
import sys

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import table

MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]
STEP = (case.MONTH_NOW - case.MONTH_START) / (case.RETENTION_MONTHS - 1)


def parcels(month):
    """那個月的件數：2024-09 到 2026-12 直線成長；11 月用 hourly.csv 的實際值（檔期）。"""
    if month == "2026-11": return sum(int(r["events"]) for r in costs.read("hourly.csv")) / case.EVENTS_PER_PARCEL
    return case.MONTH_START + STEP * (15 + int(month[-2:]))


def kept(month): n = 16 + int(month[-2:]); return n * (case.MONTH_START + case.MONTH_START + STEP * (n - 1)) / 2


def growth(a="2026-01", b="2026-12"):
    x, y = costs.bill(a), costs.bill(b); v = parcels(b) / parcels(a) - 1; tx, ty = sum(x.values()), sum(y.values())
    print(f"[{a} → {b}] 總額 {tx:,} → {ty:,}（{ty / tx - 1:+.0%}）；每月件數 {v:+.0%}；累積件數 {kept(b) / kept(a) - 1:+.0%}；每件 {tx / parcels(a):.3f} → {ty / parcels(b):.3f} 元")
    rows = [(k, f"{x[k]:,}", f"{y[k]:,}", f"{y[k] / x[k] - 1:+.0%}", f"{x[k] * v:+,.0f}", f"{y[k] - x[k] * (1 + v):+,.0f}") for k in sorted(y, key=lambda k: x[k] - y[k])]
    rows.append(("合計", f"{tx:,}", f"{ty:,}", f"{ty / tx - 1:+.0%}", f"{tx * v:+,.0f}", f"{ty - tx * (1 + v):+,.0f}"))
    table(rows, ["服務", "一月", "十二月", "變化", "件數變多", "每件用得更多"], right=range(1, 6))


def recount():
    real = costs.bill("2026-12"); e = costs.explain_bill(); print("[用量 × 單價，算得回來嗎] 2026-12")
    table([(k, how, f"{amt:,.0f}", f"{real[k]:,}") for k, (how, amt) in e.items()] + [("其他", "算不出來", "－", f"{real['其他']:,}")], ["服務", "怎麼算", "算出來", "帳單"], right=(2, 3))


def jumps(limit=.15, floor=10_000, months=MONTHS, get=costs.bill):
    """和前三個月平均比，跳超過 15% 而且超過一萬元。回傳 [(月, 服務, 金額, 前三月平均)]。"""
    if len(months) < 4: raise ValueError("少於四個月，沒有東西可以比")
    B = {m: get(m) for m in months}; out = []
    for i in range(3, len(months)):
        for k, v in B[months[i]].items():
            base = sum(B[m].get(k, 0) for m in months[i - 3:i]) / 3
            if abs(v - base) > max(floor, base * limit): out.append((months[i], k, v, base))
    return out


def november():
    print("[突然跳起來的] 和前三個月平均比，超過 15% 而且超過一萬元")
    v = parcels("2026-11") / (sum(parcels(m) for m in ("2026-08", "2026-09", "2026-10")) / 3) - 1
    table([(m, k, f"{b:,.0f}", f"{x:,}", f"{x / b - 1:+.0%}") for m, k, x, b in jumps()], ["月份", "服務", "前三月平均", "當月", "變化"], right=(2, 3, 4))
    print(f"  11 月件數比前三個月平均多 {v:.0%}；11 月總額 {sum(costs.bill('2026-11').values()):,}")


if __name__ == "__main__": growth(); recount(); november()

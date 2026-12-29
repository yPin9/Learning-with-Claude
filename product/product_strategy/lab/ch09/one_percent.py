"""漲價 x%，走掉多少客戶剛好打平：全公司、四個區隔、流失率慢慢變高，以及走的是大客戶的情況。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import cohorts, data, scenario, unit
from pslib.fmt import pct, table, wan


def allowed(arpa, seg, up):
    """漲 up 之後，走掉多少比例的客戶，貢獻毛利剛好和原來一樣。負值＝降價後要多來多少客戶。"""
    new = unit.margin(arpa * (1 + up), seg)
    if new <= 0: raise ValueError(f"{seg} 降 {-up:.0%} 之後每家都在賠錢，多少客戶都打不平")
    return 1 - unit.margin(arpa, seg) / new


if __name__ == "__main__":
    snap, m = unit.snapshot(), data.mrr_matrix()[data.LAST]; f = data.load("finance_monthly").set_index("month").loc[data.LAST]; c = data.customers(); keep = 1 - data.PAY_RATE
    short = f[["hosting_payment_ai", "support", "sales_marketing", "rd", "admin"]].sum() - f.mrr - f.jobs_revenue
    one = m.sum() * .01 * keep
    print(f"[漲 1%，沒有人走] 每月多 {one:,.0f} 元；每月短少 {wan(short, 1)} → {wan(short - one, 1)}，補了 {pct(one / short)}")
    print(f"  完全沒有人走的話，要漲 {short / (m.sum() * keep):.0%} 才補得平")
    print("[打平] 漲價後最多可以走幾成客戶；降價則是要多來幾成")
    ups = (-.2, -.1, .01, .05, .1, .15, .2); rows = []
    for s in data.SEGMENTS:
        rows.append([s, *[(f"走 {pct(x)}" if x > 0 else f"來 {pct(-x, 0)}") for x in (allowed(snap[s]["arpa"], s, u) for u in ups)]])
    table(rows, ["", *[f"{u:+.0%}" for u in ups]])
    u = .1; rows = []; m2 = c.set_index("customer_id").segment
    for s in data.SEGMENTS:
        a = allowed(snap[s]["arpa"], s, u); g = m[(m > 0) & (m2.reindex(m.index) == s)].sort_values(ascending=False); gain = (unit.margin(g * (1 + u), s) - unit.margin(g, s)).sum()
        lost, k = 0.0, 0
        while lost < gain: lost += unit.margin(g.iloc[k] * (1 + u), s); k += 1
        rows.append([s, len(g), f"{gain:,.0f}", f"{a * len(g):.0f} 家", f"{k} 家"])
    print("[漲 10%，換成家數]"); table(rows, ["", "現有", "沒人走時每月多", "走的是平均客戶", "走的是最大的幾家"])
    H = 24; rows = []
    for s in ("單店", "多店"):
        S = cohorts.survival(c[c.segment == s], H)[:H]; old = unit.margin(snap[s]["arpa"], s) * S.sum()
        for u in (.05, .1):
            x = scenario.breakeven(lambda p: sum(S[t] * (1 - p["d"]) ** t for t in range(H)) * unit.margin(snap[s]["arpa"] * (1 + u), s), {}, "d", 0, .1, old)
            rows.append([s, f"+{u:.0%}", pct(allowed(snap[s]["arpa"], s, u)), f"{x * 100:.2f} 個百分點"])
    print("[同樣的打平，換一種走法] 看 24 個月"); table(rows, ["", "漲價", "一次走完", "或每月流失率多"])
    try: allowed(snap["單店"]["arpa"], "單店", -.9)
    except ValueError as e: print("[邊界] " + str(e))

"""四問法：清掉矛盾的答卷、畫四條線、讀交點。合在一起算一次，分區隔再算一次。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import data, pricing
from pslib.fmt import pct, table

G = np.arange(100, 4001, 5)
rng_ = lambda a, b: f"{a:,.0f}–{b:,.0f}"


def lines(d):
    """四條累積曲線，價格是 G。空的答卷由 pricing.psm 擋下。"""
    r = pricing.psm(d, G); return r["too_cheap"], r["cheap"], r["expensive"], r["too_expensive"]


def ranges(d):
    """兩種「可接受範圍」、兩個交點，以及太便宜與太貴兩條線都貼在 0 的那一段（沒有這一段就是 None）。"""
    r = pricing.psm(d, G); tc, ch, ex, te = (r[k] for k in pricing.Q); at = lambda a, b: float(G[np.argmax(b >= a)])
    flat = G[(tc == 0) & (te == 0)]
    return dict(narrow=(r["pmc"], r["pme"]), wide=(at(tc, 1 - ch), at(1 - ex, te)), opp=r["opp"], ipp=r["ipp"], flat=(flat[0], flat[-1]) if len(flat) else None)


if __name__ == "__main__":
    raw = pricing.survey(); d, bad = pricing.psm_clean(raw); print(f"[答卷] {len(raw)} 份，順序矛盾 {bad} 份（{pct(bad / len(raw), 0)}），留下 {len(d)} 份")
    n0 = raw.segment.value_counts(); n1 = d.segment.value_counts(); print("  " + "、".join(f"{s} {n0[s]}→{n1[s]}" for s in data.SEGMENTS))
    g = d[d.segment == "單店"]; L = lines(g); rows = []
    for p in (300, 450, 600, 750, 890, 1050, 1200, 1490): rows.append([f"{p:,}", *[pct(x[np.where(G >= p)[0][0]], 0) for x in L]])
    print(f"[單店 {len(g)} 份] 在這個價格，有多少人這樣想"); table(rows, ["元／店／月", "太便宜", "便宜", "貴", "太貴"])
    print("[交點] 元／店／月"); rows = []
    for name, g in [("合在一起", d), *[(s, d[d.segment == s]) for s in data.SEGMENTS]]:
        r = ranges(g); rows.append([name, len(g), f"{r['opp']:,.0f}", f"{r['ipp']:,.0f}", rng_(*r["narrow"]), rng_(*r["wide"])])
    table(rows, ["", "份數", "「最佳價」", "無差異價", "範圍（窄）", "範圍（原始）"])
    p = 935; rows = []
    for s in data.SEGMENTS:
        L = lines(d[d.segment == s]); k = np.where(G >= p)[0][0]; tc, ch, ex, te = (x[k] for x in L); rows.append([s, pct(tc, 0), pct(ch - tc, 0), pct(1 - ch - ex, 0), pct(ex - te, 0), pct(te, 0)])
    print(f"[把 {p} 元拿去問四群]"); table(rows, ["", "太便宜", "便宜", "不便宜也不貴", "貴", "太貴"])
    now = data.customers(); now = now[~now.churned].segment.value_counts(); w = {s: now[s] / n1[s] for s in data.SEGMENTS}; r = np.random.default_rng(10)
    boot = d.sample(20000, replace=True, weights=d.segment.map(w), random_state=10); print(f"  問卷裡單店占 {pct(n1['單店'] / len(d), 0)}，客戶裡占 {pct(now['單店'] / now.sum(), 0)}；照客戶的比例重新配重，「最佳價」從 {ranges(d)['opp']:,.0f} 變成 {ranges(boot)['opp']:,.0f}")
    print("[兩條線都是 0 的那一段] 沒有人嫌太便宜，也沒有人嫌太貴"); rows = []
    for s in data.SEGMENTS:
        g = d[d.segment == s]; f = ranges(g)["flat"]; x = g.too_cheap.idxmax(); rows.append([s, rng_(*f) if f else "沒有", f"{g.too_cheap.max():,}（{g.rid[x]}）", f"{ranges(g)['opp']:,.0f}", f"{ranges(g.drop(x))['opp']:,.0f}"])
    table(rows, ["", "範圍", "「太便宜」填最高的人", "程式回報的最佳價", "拿掉那個人之後"])
    rows = []
    for s in data.SEGMENTS:
        for k, n in ((1, "客戶"), (0, "非客戶")): g = d[(d.segment == s) & (d.is_customer == k)]; r_ = ranges(g); rows.append([f"{s}{n}", len(g), f"{r_['ipp']:,.0f}", f"{g.cheap.median():,.0f}", f"{g.expensive.median():,.0f}"])
    print("[問客戶和問非客戶]"); table(rows, ["", "份數", "無差異價", "「便宜」中位數", "「貴」中位數"])
    try: pricing.psm(d[d.segment == "日本"])
    except ValueError as e: print(f"[邊界] 日本客戶：{e}")

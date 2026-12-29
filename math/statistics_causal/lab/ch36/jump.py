"""前後相減、分段迴歸、三種標準誤。--wrong：斜率欄位不從降價那週起算，核對應該變紅。"""
from common import CUT, WEEKS, ar_fit, columns, design, est, money, np, span, sys, txt, world

WRONG = "--wrong" in sys.argv
df, truth = world.fee_change()
y, t = df.y.to_numpy(), np.arange(WEEKS)
X = design(shape="jump")
if WRONG:
    X[:, 7] = (t >= CUT) * t
b, se, phi, sd, e = ar_fit(y, X)
line = columns(t) @ b[:6]                                   # 沒降價的話：趨勢加季節往後畫

print("[每週單量，千單] ●＝實際，○＝沒降價的話，┊＝降價")
print(txt.line({"○": line, "●": y}, rows=12, cols=80, vline=CUT))
gap = y[CUT:].mean() - y[:CUT].mean()
part = lambda v: v[CUT:].mean() - v[:CUT].mean()
print(f"[前後相減] {y[:CUT].mean():.1f} → {y[CUT:].mean():.1f}，{gap:+.1f} 千單。拆開：")
print(f"  成長 {part(b[1] * t):+.1f}、季節 {part(columns(t)[:, 2:] @ b[2:6]):+.1f}、降價 {part(X[:, 6:] @ b[6:]):+.1f}、剩下的 {part(e):+.1f}")

print("[降價當下跳幾千單、之後每週再多幾千單]")
rows = []
for name, f in (("每週當成獨立", est.ols(y, X, se="iid")), ("Newey–West 4 期", est.newey_west(y, X, 4)), ("把記憶寫進模型", None)):
    s = se if f is None else f.se
    rows.append([name] + [f"{v:+.{d}f}（{lo:+.{d}f}～{hi:+.{d}f}）" for d, (v, lo, hi) in ((1, span(b, s, 6)), (2, span(b, s, 7)))])
print(txt.table(rows, ["標準誤怎麼算", "水準", "斜率"]))
before = np.linalg.lstsq(np.column_stack([np.ones(CUT), t[:CUT] - CUT]), y[:CUT] - columns(t[:CUT])[:, 2:] @ b[2:6], rcond=None)[0]
after = np.linalg.lstsq(np.column_stack([np.ones(WEEKS - CUT), t[CUT:] - CUT]), y[CUT:] - columns(t[CUT:])[:, 2:] @ b[2:6], rcond=None)[0]
ok = np.allclose(after - before, b[6:], atol=1e-6)
print(f"  核對：扣掉季節後兩段各畫一條線，在第 80 週的落差 {after[0] - before[0]:+.2f}、斜率差 {after[1] - before[1]:+.3f} → {'一致' if ok else '不符'}")

m, sm, *_ = ar_fit(y, design())
v, lo, hi = span(m, sm)
base = y[CUT:].mean() - v
print(f"[40 週平均] 每週 {v:+.1f} 千單（{lo:+.1f}～{hi:+.1f}）；照舊的話每週 {base:.0f} 千單，打平點 {2 * base / 58:.1f}")
print(f"  每週多賺：前後相減 {money(gap, y[:CUT].mean()):+,.0f} 千元；分段迴歸 {money(v, base):+,.0f} 千元（{money(lo, y[CUT:].mean() - lo):+,.0f}～{money(hi, y[CUT:].mean() - hi):+,.0f}）")
print(f"[打開答案] 水準 {truth['level']:+.1f}、斜率 {truth['slope']:+.2f}、40 週平均 {truth['mean_effect']:+.2f}")

"""對手同一週退場：哪些檢查會響？成長本來就在放慢呢？"""
from common import CUT, WEEKS, acf, ar1, ar_fit, design, np, sim, span, txt, world, PHI, SHOCK


def fake(y, cut):
    """只用降價前的 80 週，假裝第 cut 週降價。"""
    b, se, *_ = ar_fit(y[:CUT], design(CUT, cut, "level"))
    return span(b, se)


runs = []
for rival in (False, True):
    df, truth = world.fee_change(rival_exit=rival)
    y = df.y.to_numpy()
    b, se, phi, sd, e = ar_fit(y, design())
    v, lo, hi = span(b, se)
    f, fl, fh = fake(y, 60)
    runs.append([f"{v:+.1f}（{lo:+.1f}～{hi:+.1f}）", f"{1 - e.var() / y.var():.1%}", f"{phi:.2f}", f"{sd:.2f}", f"{acf(e, 1)[1]:+.2f}", f"{f:+.1f}（{fl:+.1f}～{fh:+.1f}）"])
names = ["40 週平均多幾千單", "R²", "記憶 φ", "剩下的標準差", "殘差隔一週的相關", "假裝第 60 週降價"]
print("[兩個世界的報告] 降價的真值都是 +10.95")
print(txt.table([[n, a, c] for n, a, c in zip(names, *runs)], ["", "只有降價", "對手同週退場"]))

t = np.arange(WEEKS)
curve = 42 * (1 - np.exp(-t / 60)) / (1 - np.exp(-2))        # 前快後慢，120 週一共長 42，和每週 0.35 的直線相同
wave = 12 * np.sin(2 * np.pi * t / 52) + 5 * np.cos(4 * np.pi * t / 52)


def slowing(g, shape=curve):
    y = 310 + shape + wave + ar1(g, PHI, SHOCK, 1, WEEKS)[0]
    b, se, *_ = ar_fit(y, design())
    v, lo, hi = span(b, se)
    f = [fake(y, c) for c in (40, 50, 60)]
    return v, lo > 0 or hi < 0, any(a > 0 or c < 0 for _, a, c in f)


print("[沒有降價，只是成長的形狀不同] 500 條，每條 120 週")
rows = []
for name, s in (("每週固定多 0.35", 0.35 * t), ("前快後慢，總量相同", curve)):
    r = sim.repeat(lambda g: slowing(g, s), 500, seed=38)
    rows.append([name, f"{r[:, 0].mean():+.1f}", f"{r[:, 1].mean():.0%}", f"{r[:, 2].mean():.0%}"])
print(txt.table(rows, ["成長", "平均估到", "顯著", "三個假日期至少一個響"]))

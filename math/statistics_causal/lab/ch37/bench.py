"""拿看得見的欄位當尺：漏掉的東西和它一樣強（或幾倍強）時，還剩多少單。"""
from common import EVEN, SEEN, est, fit, np, pr2, txt, with_const, world

df, truth = world.card_observational(confounding="hidden")
b, se, n = fit(df)
y, d = df.orders.to_numpy(float), df.card.to_numpy(float)
NAME = {"orders_pre": "前期單數", "tenure": "註冊幾個月", "dist": "離商圈幾公里", "office": "地址是辦公室"}


def bound(col, k):
    """Cinelli–Hazlett 4.4 節的界限：漏掉的東西對「誰辦卡」「點幾單」的解釋力，都是這一欄的 k 倍。"""
    other = [df[c] for c in SEEN if c != col]
    rd = pr2(d, df[col].to_numpy(float), with_const(*other))
    ry = pr2(y, df[col].to_numpy(float), with_const(d, *other))
    zd = k * rd / (1 - rd)
    zx = k * rd ** 2 / ((1 - k * rd) * (1 - rd))
    zy = ((np.sqrt(k) + np.sqrt(zx)) / np.sqrt(1 - zx)) ** 2 * ry / (1 - ry)
    return zd, min(zy, 1.0)


rows = []
for col, k in [("office", 1), ("dist", 1), ("tenure", 1), ("orders_pre", 0.1), ("orders_pre", 0.25), ("orders_pre", 0.5), ("orders_pre", 1)]:
    zd, zy = bound(col, k)
    left = b - est.ovb_bias(se, n, zy, zd)
    rows.append([f"{NAME[col]} × {k:g}", f"{100 * zd:.2f}%", f"{100 * zy:.2f}%", f"{left:+.2f}", "還在打平點上" if left > EVEN else "翻案"])
print(txt.table(rows, ["和誰一樣強", "解釋誰辦卡", "解釋點幾單", "剩下幾單", "決定"]))
lo, hi = 0.0, 1.0
for _ in range(60):
    m = (lo + hi) / 2
    zd, zy = bound("orders_pre", m)
    lo, hi = (m, hi) if b - est.ovb_bias(se, n, zy, zd) > EVEN else (lo, m)
print(f"  只要有前期單數的 {lo:.2f} 倍強，就翻過打平點")

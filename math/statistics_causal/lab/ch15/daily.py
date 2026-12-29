"""同一個實驗，逐日累積：一般的區間與隨時有效的區間。"""
from common import est, txt, world

df, truth = world.checkout_ab()
rows = []
for d in range(14):
    m = df[df.day <= d]
    a, b = m[m.arm == 0], m[m.arm == 1]
    e = est.diff_ratio(a.orders, a.sessions, b.orders, b.sessions)
    lo, hi = est.always_valid(100 * e.est, 100 * e.se, tau=1.5)
    if d + 1 in (1, 2, 3, 4, 5, 7, 10, 14):
        rows.append([f"{d + 1}", f"{len(m):,}", f"{100 * e.est:+.2f}", f"{100 * e.se:.2f}", f"{e.p:.4f}",
                     f"{100 * e.lo:+.2f}～{100 * e.hi:+.2f}", f"{lo:+.2f}～{hi:+.2f}"])
print("[一頁結帳] 結帳成功率差（百分點），逐日累積")
print(txt.table(rows, ["第幾天", "累積人數", "估計", "標準誤", "p", "一般的 95% 區間", "隨時有效的區間"]))
print(f"  打開答案：{100 * truth['conversion_lift']:+.2f}")

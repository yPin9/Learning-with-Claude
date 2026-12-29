"""先看圖：每 20 點一格，平均幾單。再看窗子開多大，直接相減會差多少。"""
from common import CUT, est, np, txt, world

df, _ = world.points_gift()
x, y = df.points.to_numpy(), df.orders.to_numpy()
over = x >= CUT
print(f"[投影片] 拿到送卡 {over.sum():,} 人 {y[over].mean():.2f} 單，沒拿到 {(~over).sum():,} 人 {y[~over].mean():.2f} 單，差 {y[over].mean() - y[~over].mean():+.2f}")
print(f"  領卡之前的四週就差 {df.orders_pre[over].mean() - df.orders_pre[~over].mean():+.2f}")
print("[每 20 點一格] 之後四週的平均單數")
rows = [(f"{a}–{a + 20} 點", y[(x >= a) & (x < a + 20)].mean()) for a in range(180, 420, 20)]
lines = txt.bars(rows, cols=40).splitlines()
print("\n".join(lines[:6] + ["  ───────────── 滿 300 點，自動送卡 ─────────────"] + lines[6:]))
out = []
for h in (5, 10, 20, 40, 80, 160):
    a, b = y[(x < CUT) & (x > CUT - h)], y[over & (x < CUT + h)]
    e = est.diff(a, b)
    out.append([f"±{h}", f"{len(a):,}", f"{len(b):,}", f"{e.est:+.2f}", f"{e.lo:.2f}～{e.hi:.2f}"])
print("[窗子裡直接相減]")
print(txt.table(out, ["離門檻幾點", "沒卡", "有卡", "差距", "95% 區間"]))

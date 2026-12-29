"""兩側各畫一條直線，量門檻上的落差。手寫、est.rdd、statsmodels 三個版本對答案，再換窗子。"""
import statsmodels.api as sm
from common import CUT, est, mine, np, txt, world

df, truth = world.points_gift()
x, y, h = df.points.to_numpy(), df.orders.to_numpy(), 80
e = est.rdd(y, x, CUT, h)
d = x - CUT
m = np.abs(d) < h
X = np.column_stack([d[m] >= 0, np.ones(m.sum()), d[m], d[m] * (d[m] >= 0)]).astype(float)
s = sm.WLS(y[m], X, weights=1 - np.abs(d[m]) / h).fit(cov_type="HC1")
print(f"[±{h} 點，{m.sum():,} 人] 手寫 {mine(y, x, CUT, h):+.4f}、est.rdd {e.est:+.4f}（標準誤 {e.se:.4f}）、statsmodels {s.params[0]:+.4f}（{s.bse[0]:.4f}）")
print(f"  左線在門檻的高度 {s.params[1]:.2f} 單，斜率每 10 點 {10 * s.params[2]:+.2f} 單；右線的端點 {s.params[1] + s.params[0]:.2f} 單")
t = truth.open()["effect_at_cutoff"]
print("[換窗子] ┊＝真值")
rows = [(f"±{k} 點", *est.rdd(y, x, CUT, k)[:1], *est.rdd(y, x, CUT, k)[2:4]) for k in (20, 40, 80, 120, 160, 240)]
print(txt.forest(rows, lo=0, truth=t))
print("[用同樣的方法量「不該跳」的東西]")
out = [["前期單數", est.rdd(df.orders_pre, x, CUT, h)], ["年資（月）", est.rdd(df.tenure, x, CUT, h)],
       ["距離（公里）", est.rdd(df.dist, x, CUT, h)], ["辦公室比例", est.rdd(df.office, x, CUT, h)]]
for c in (200, 250, 360, 420):
    side = (x < CUT) if c < CUT else (x >= CUT)  # 假門檻只用同一側的人，免得把真的落差算進來
    out.append([f"假門檻 {c} 點", est.rdd(y[side], x[side], c, 50)])
print(txt.table([[k, f"{v.est:+.2f}", f"{v.lo:+.2f}～{v.hi:+.2f}", f"{v.p:.2f}"] for k, v in out], ["欄位", "落差", "95% 區間", "p"]))

"""四個事先指定的分群，和它們之間的差。"""
import numpy as np
from common import est, gap, lift, txt, world

df, truth = world.checkout_ab()
cut = {"新用戶": df.new_user == 1, "老用戶": df.new_user == 0, "舊手機": df.old_phone == 1, "新手機": df.old_phone == 0}
e = {k: lift(df[m]) for k, m in cut.items()}
print("[結帳成功率差，百分點]")
print(txt.forest([("全部", *lift(df)[:1], *lift(df)[2:4])] + [(k, v.est, v.lo, v.hi) for k, v in e.items()], cols=36))
print(txt.table([[k, f"{cut[k].sum():,}", f"{v.p:.2g}", "是" if v.p < .05 else "否"] for k, v in e.items()], ["分群", "人數", "p", "p < 0.05"]))
d = [("新用戶 − 老用戶", gap(e["老用戶"], e["新用戶"])), ("舊手機 − 新手機", gap(e["新手機"], e["舊手機"]))]
print("[兩群的效果差多少]")
print(txt.table([[k, f"{v.est:+.1f}", f"{v.lo:+.1f}～{v.hi:+.1f}", f"{v.p:.2g}", f"{h:.2g}"] for (k, v), h in zip(d, est.holm([v.p for _, v in d]))],
                ["比較", "差距", "95% 區間", "p", "Holm 校正後"]))
line = 100 * (df.orders - df.orders.sum() / df.sessions.sum() * df.sessions) / df.sessions.mean()
one, a, o = np.ones(len(df)), df.arm, df.old_phone
f = est.ols(line, np.column_stack([a * o, a, o, one])).at(0)
print(f"[迴歸的交互作用項] 舊手機 × 新版：{f.est:+.1f}（{f.lo:+.1f}～{f.hi:+.1f}）")
print("[打開答案] " + "、".join(f"{k} {100 * v:+.1f}" for k, v in truth["by_segment"].items()))

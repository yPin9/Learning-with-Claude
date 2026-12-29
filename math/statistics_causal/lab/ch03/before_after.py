"""同一個人前後兩段的差：真實資料裡的共變異數。"""
import numpy as np

from common import txt, world

df, _ = world.card_observational()
a, b = df.orders_pre.to_numpy(), df.orders.to_numpy()
cov = np.cov(a, b, ddof=0)[0, 1]
print(f"Var(前) {a.var():.2f}、Var(後) {b.var():.2f}、Cov {cov:.2f}、相關係數 {cov / a.std() / b.std():.2f}")
rng = np.random.default_rng(5)
rows = [["同一個人：後 − 前", f"{a.var() + b.var() - 2 * cov:.2f}", f"{(b - a).var():.2f}"],
        ["隨便配兩個人：後 − 前", f"{a.var() + b.var():.2f}", f"{(b - rng.permutation(a)).var():.2f}"],
        ["同一個人：後 ＋ 前", f"{a.var() + b.var() + 2 * cov:.2f}", f"{(b + a).var():.2f}"]]
print(txt.table(rows, ["", "照規則算", "資料直接算"]))

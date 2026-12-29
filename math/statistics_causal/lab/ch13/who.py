"""實驗內部都沒問題，招到的人不同，答案就不同。"""
import numpy as np
from common import txt, world

df, truth = world.card_observational()
h, g = truth.hidden, np.random.default_rng(5)
tau, n = (h.y1 - h.y0).to_numpy(float), len(df)
cell = np.minimum(df.orders_pre, 8).to_numpy() * 2 + df.office.to_numpy()  # 前期單數 × 地址類型
share = np.bincount(cell, minlength=18) / n


def reweight(m):
    k = np.bincount(cell[m], minlength=18)
    return float(share @ (np.bincount(cell[m], tau[m], 18) / k))


rows = []
for name, m in [("全部使用者隨機抽", g.random(n) < 0.2), ("App 首頁橫幅招募", g.random(n) < 1 - np.exp(-0.12 * h.lam.to_numpy())),
                ("只在辦公大樓發傳單", (df.office == 1).to_numpy() & (g.random(n) < 0.4))]:
    fix = f"{reweight(m):.2f}" if np.bincount(cell[m], minlength=18).min() else "做不到"
    rows.append([name, f"{m.sum():,}", f"{h.y0[m].mean():.2f}", f"{tau[m].mean():.2f}", fix])
print(f"全部使用者的平均效果：{tau.mean():.2f}")
print(txt.table(rows, ["怎麼招到人", "人數", "沒有卡時單數", "這群人的效果", "依格子重新加權"]))

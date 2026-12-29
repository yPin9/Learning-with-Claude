"""新用戶沒有前期紀錄。四種補法。"""
import numpy as np
from common import est, leftover, txt, world

df, truth = world.checkout_ab()
real = df.sessions * (truth.hidden.p1 - truth.hidden.p0)  # 每個人真正多出來的單數
y, arm, new = df.orders.to_numpy(float), df.arm.to_numpy(), df.new_user.to_numpy() == 1
x = np.where(new, np.nan, df.orders_pre)  # 假裝註冊四個月內的人查不到前期資料


def row(name, keep, cols):
    v = leftover(y[keep], cols) if cols else y[keep]
    e = est.diff(v[arm[keep] == 0], v[arm[keep] == 1])
    return [name, f"{keep.sum():,}", f"{e.est:+.3f}", f"{e.se:.4f}", f"{100 * (1 - v.var() / y[keep].var()):.0f}%"]


every, x0 = np.ones(len(y), bool), np.where(new, 0, x)
print(f"真值：全部 {real.mean():+.3f}、老用戶 {real[~new].mean():+.3f}、新用戶 {real[new].mean():+.3f}")
print(f"新用戶占 {100 * new.mean():.0f}%；平均單數 新 {y[new].mean():.2f}、老 {y[~new].mean():.2f}")
print(txt.table([row("不調整", every, []), row("丟掉新用戶", ~new, [x[~new]]), row("缺的補 0", every, [x0]),
                 row("缺的補 0，另加一欄「有沒有資料」", every, [x0, new.astype(float)]), row("只對新用戶做的實驗", new, [])],
                ["做法", "人數", "估計", "標準誤", "變異縮減"]))

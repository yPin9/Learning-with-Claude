"""A/A：兩組完全一樣，檢查流程自己會不會亂叫。"""
import numpy as np
from common import est, heads, sim, txt, world

R, N = 800, 4_000


def once(g):
    df, _ = world.checkout_ab(n=N, effect=0, seed=int(g.integers(2 ** 31)))
    arm, y, s = df.arm.to_numpy(), df.spend.to_numpy(), df.sessions.to_numpy()
    again = g.random(N) < 1 - 0.93 ** s  # 記錄重送：造訪越多越容易重複
    i = np.r_[np.arange(N), np.flatnonzero(again)]
    i = np.r_[i, np.flatnonzero(again)]  # 重複的人各出現三列
    out = [est.srm(heads(arm)) < .01, est.srm(np.bincount(arm, s)) < .01, est.srm(heads(arm[i])) < .01]
    return out + [est.diff(y[arm == 0], y[arm == 1]).p < .05, est.diff(y[i][arm[i] == 0], y[i][arm[i] == 1]).p < .05, len(i) / N]


r = sim.repeat(once, R, seed=18).mean(0)
print(f"[A/A，{R:,} 次，每次 {N:,} 人]")
print(txt.table([["數人（正確）", f"{100 * r[0]:.1f}%", f"{100 * r[3]:.1f}%"], ["數造訪次數", f"{100 * r[1]:.1f}%", "—"],
                 [f"記錄重複，列數變 {r[5]:.2f} 倍", f"{100 * r[2]:.1f}%", f"{100 * r[4]:.1f}%"]], ["怎麼數", "SRM 誤報（門檻 1%）", "指標誤報（門檻 5%）"]))

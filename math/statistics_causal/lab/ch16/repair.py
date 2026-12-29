"""人數可以補回來，少掉的那種人補不回來。兩種消失的機制，人數看起來一樣。"""
import numpy as np
from common import est, heads, lift, sim, txt, world

R = 120


def once(g):
    df, _ = world.checkout_ab(n=40_000, seed=int(g.integers(2 ** 31)))
    risk = ((df.arm == 1) & (df.old_phone == 1)).to_numpy()
    fail = (df.sessions - df.orders).to_numpy()
    out = [lift(df)]
    for p in (np.full(len(df), 0.35), 1 - 0.66 ** fail):  # 甲：誰都可能消失；乙：結帳每失敗一次，有 34% 機會當掉、記錄全失
        d = df[~(risk & (g.random(len(df)) < p))]
        a, b = heads(d.arm[d.old_phone == 1])
        w = np.where((d.arm == 1) & (d.old_phone == 1), a / b, 1.0)  # 把舊手機的新版使用者加重，補回 1:1
        out += [b / a, est.srm(heads(d.arm)) < .001, lift(d), lift(d, w), lift(d[d.old_phone == 0])]
    return out


r = sim.repeat(once, R, seed=16)
m, s = r.mean(0), r.std(0, ddof=1)
rows = [[name, f"{m[i]:.2f}", f"{100 * m[i + 1]:.0f}%", *(f"{m[k]:+.2f}" for k in (i + 2, i + 3, i + 4))] for name, i in (("甲：隨機消失", 1), ("乙：失敗的人消失", 6))]
print(f"[重做 {R} 次，每次四萬人] 沒有人消失時量到 {m[0]:+.2f} 個百分點（單次晃動 {s[0]:.2f}，平均的模擬誤差 {s[0] / np.sqrt(R):.2f}）")
print(txt.table(rows, ["舊手機的新版", "剩下的比例", "SRM 響", "直接算", "加權補回 1:1", "只看新手機"]))
_, t = world.checkout_ab(n=400_000, seed=99)
k = t["by_segment"]
print(f"真值：全部 {100 * t['conversion_lift']:+.2f}、舊手機 {100 * k['舊手機']:+.2f}、新手機 {100 * k['新手機']:+.2f}")

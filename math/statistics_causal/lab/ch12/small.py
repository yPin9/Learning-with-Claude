"""delta method 什麼時候不準：人少，而且分母很不平均。"""
import numpy as np

from common import Z, sim, txt, world

df, truth = world.checkout_ab()
S, P = df.sessions.to_numpy(), truth.hidden.p0.to_numpy()
g, rows = sim.rng(5), []
for name, s in (("一頁結帳", S), ("5% 的人次數 ×12", np.where(sim.rng(6).random(len(S)) < 0.05, 12 * S, S))):
    r = (s * P).sum() / s.sum()
    for n in (10, 30, 100, 1_000):
        reps = 20_000 if n <= 100 else 4_000
        out = []
        for c in sim.chunks(reps, n, 2_000_000):
            i = g.integers(0, len(s), (c, n))
            si, ki = s[i], g.binomial(s[i], P[i])
            rh = ki.sum(1) / si.sum(1)
            se = (ki - rh[:, None] * si).std(axis=1, ddof=1) / np.sqrt(n) / si.mean(1)
            out.append((rh, se))
        boot = "—"
        if n <= 100:                                      # 以人重抽：另外 2,000 份樣本，每份重抽 600 次
            hit = 0
            for _ in range(2_000):
                i = g.integers(0, len(s), n)
                si, ki = s[i], g.binomial(s[i], P[i])
                j = g.integers(0, n, (600, n))
                lo, hi = np.percentile(ki[j].sum(1) / si[j].sum(1), [2.5, 97.5])
                hit += lo <= r <= hi
            boot = f"{hit / 20:.1f}%"
        rh, se = (np.concatenate(v) for v in zip(*out))
        rows.append([name if n == 10 else "", f"{n:,}", f"{s.std() / s.mean() / np.sqrt(n):.2f}", f"{se.mean() / rh.std():.2f}", f"{100 * (np.abs(rh - r) <= Z * se).mean():.1f}%", boot])
print(txt.table(rows, ["", "幾人", "分母的標準誤 ÷ 平均", "估的標準誤是真的幾倍", "delta 區間命中", "自助法命中"]))

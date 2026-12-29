"""接下來 12 週：預測、每一週的範圍、12 週總量的範圍，再對照實際發生的事。"""
import numpy as np

from common import acf, columns, est, forecast, sim, txt, weekly, world

H = 12
y = weekly()
mid, V, phi = forecast(y, H)
half = 1.96 * np.sqrt(np.diag(V))
quiet = weekly(80 + H)[80:]
real = world.fee_change()[0].y.to_numpy()[80:80 + H]
print(f"[第 80 週起，往後 {H} 週，千單] 記憶 φ 估 {phi:.2f}")
print(txt.table([[f"第 {80 + k} 週", f"{mid[k]:.0f}", f"{mid[k] - half[k]:.0f}～{mid[k] + half[k]:.0f}", f"{quiet[k]:.0f}", f"{real[k]:.0f}"] for k in (0, 1, 3, 7, 11)],
                ["", "預測", "95% 範圍", "沒降價會是", "實際（降了外送費）"]))
total = 1.96 * np.sqrt(V.sum())
print(f"  {H} 週合計：預測 {mid.sum():,.0f}±{total:.0f}；沒降價會是 {quiet.sum():,.0f}，實際 {real.sum():,.0f}")

R, hit, tot, wide = 1_500, np.zeros((4, H)), np.zeros(2), []
for s in range(R):
    z = weekly(80 + H, 5_000 + s)
    past, new = z[:80], z[80:]
    f = est.ols(past, columns(range(80)), se="iid")
    F = columns(range(80, 80 + H))
    line, sd = F @ f.b, np.sqrt(f.resid @ f.resid / 74)
    m, C, _ = forecast(past, H)
    hit += [np.abs(new - line) < 1.96 * np.sqrt(np.einsum("ij,jk,ik->i", F, f.V, F)), np.abs(new - line) < 1.96 * sd,
            np.abs(new - line) < 1.96 * np.sqrt(sd ** 2 + np.einsum("ij,jk,ik->i", F, f.V, F)), np.abs(new - m) < 1.96 * np.sqrt(np.diag(C))]
    w = 1.96 * sd * np.sqrt(H), 1.96 * np.sqrt(C.sum())
    wide.append(w)
    tot += [abs(new.sum() - line.sum()) < w[0], abs(new.sum() - m.sum()) < w[1]]
print(f"[95% 範圍真的有 95% 嗎] 另外 {R:,} 條 80 週的資料，各往後看 {H} 週")
names = ["線的信賴區間", "±1.96×殘差標準差", "兩者合起來，當成獨立", "把記憶寫進模型"]
print(txt.table([[n, *(f"{100 * hit[i, k] / R:.0f}%" for k in (0, 3, 11))] for i, n in enumerate(names)], ["範圍怎麼算", "下一週", "第 4 週", "第 12 週"]))
a, b = np.mean(wide, 0)
print(txt.table([["每週獨立：√12 倍", f"±{a:.0f}", f"{100 * tot[0] / R:.0f}%"], ["把記憶寫進模型", f"±{b:.0f}", f"{100 * tot[1] / R:.0f}%"]], ["12 週合計", "平均半寬", "命中"]))

"""五種停法放在一起：誤報、檢定力、用掉多少人、停下來時報出的數字。"""
import numpy as np
from common import FRAC, SE14, est, first, paths, txt

R, some = 40_000, [2, 6, 9, 13]
z95 = 1.959964
spend = est.gs_bounds(FRAC[some], shape="spend")
rules = [("只看第 14 天", [13], np.array([z95])), ("每天看，1.96", range(14), np.full(14, z95)),
         ("每天看，Pocock", range(14), est.gs_bounds(FRAC, shape="pocock")), ("看四次，alpha 花費", some, spend), ("每天看，信賴序列", range(14), None)]
for effect, name in ((0.0, "沒有效果"), (0.9, "效果 0.9，剛好打平"), (1.77, "效果 1.77，工廠的真值")):
    e, se = paths(np.random.default_rng(155), R, FRAC, effect)
    rows = []
    for label, days, c in rules:
        d = list(days)
        ee, ss = e[:, d], np.broadcast_to(se[d], (R, len(d)))
        half = est.always_valid(0, ss, 1.5)[1] if c is None else c * ss
        k = first(np.abs(ee) > half)
        stop, i = np.where(k < 0, len(d) - 1, k), np.arange(R)
        x, win = ee[i, stop], k >= 0
        cover = np.abs(x - effect) <= (half[i, stop] if c is None else z95 * ss[i, stop])
        rows.append([label, f"{100 * win.mean():.1f}%", f"{100 * FRAC[np.array(d)[stop]].mean():.0f}%",
                     f"{x[win].mean():+.2f}" if effect else "—", f"{x.mean():+.2f}", f"{100 * cover.mean():.1f}%"])
    print(f"[{name}] {R:,} 次")
    print(txt.table(rows, ["停法", "喊有差", "平均用掉幾成的人", "喊的時候估計", "全部的平均", "區間命中"]))

step = np.arange(1, 121) / 20  # 不設終點：每多收 5% 的人看一次，最多收到 6 倍
e, se = paths(np.random.default_rng(1551), R, step, 0.9)
got = np.maximum.accumulate(np.abs(e) > est.always_valid(0, se, 1.5)[1], axis=1).mean(0)
print("[信賴序列不設終點] 效果 0.9；原計畫 4 萬人，收到幾倍時，已經喊有差的比例")
print(txt.table([[f"{100 * got[int(20 * k) - 1]:.0f}%" for k in (1, 1.5, 2, 3, 4)]], [f"{k} 倍" for k in (1, 1.5, 2, 3, 4)]))

"""alpha 花費：檢查時間和原本說的不一樣，門檻當場算。以及差一點就延長的後果。"""
import numpy as np
from common import FRAC, est, paths, sim, txt
from scipy import stats

budget = lambda t: 2 * stats.norm.sf(1.959964 / np.sqrt(t))  # noqa: E731
print("[花費表] O'Brien–Fleming 型：看到幾成資料時，最多可以花掉多少誤報")
print(txt.table([[f"{100 * v:.0f}%", f"{100 * budget(v):.3f}%"] for v in (.2, .4, .6, .8, 1)], ["資料進度", "累積可花"]))
g = np.random.default_rng(153)
for name, t in (("照計畫 第 3、7、10、14 天", FRAC[[2, 6, 9, 13]]), ("臨時變 第 2、5、14 天", FRAC[[1, 4, 13]])):
    c = est.gs_bounds(t, shape="spend")
    e, se = paths(g, 200_000, t, se=1)
    p, m = sim.rate((np.abs(e / se) > c).any(1))
    print(f"[{name}] 進度 {'、'.join(f'{100 * v:.0f}%' for v in t)}")
    print(f"  門檻 {'、'.join(f'{v:.2f}' for v in c)}；誤報 {100 * p:.2f}%（±{200 * m:.2f}）")
t = np.array([1, 1.5])  # 原本的終點，與加跑一半
e, se = paths(g, 400_000, t, se=1)
p = 2 * stats.norm.sf(np.abs(e / se))
near = (p[:, 0] >= .05) & (p[:, 0] < .20)
print("[差一點，再跑一週] 沒有效果；p 在 0.05～0.20 就多收一半的人，再用 0.05 判一次（四十萬次）")
print(f"  延長了 {100 * near.mean():.1f}%；總誤報 {100 * np.mean((p[:, 0] < .05) | (near & (p[:, 1] < .05))):.1f}%")

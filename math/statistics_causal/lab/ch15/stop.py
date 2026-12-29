"""為傷害停、為無望停：兩種不是宣布勝利的停法。"""
import numpy as np
from common import FRAC, SE14, est, first, paths, sim, txt
from scipy import stats

R = 40_000
print("[為傷害停] 每天看，只要新版明顯較差就關掉")
cs = est.always_valid(0, SE14 / np.sqrt(FRAC), 1.5)[1] / (SE14 / np.sqrt(FRAC))
rows = []
for effect in (0, -1, -3, -6):
    e, se = paths(np.random.default_rng(158), R, FRAC, effect)
    row = [f"{effect:+d}" if effect else "0"]
    for c in (np.full(14, 1.96), np.full(14, 3.0), cs):
        k = first(e / se < -c)
        row += [f"{100 * (k >= 0).mean():.0f}%", f"{np.mean(np.where(k < 0, 13, k)) + 1:.1f}"]
    rows.append(row)
print(txt.table(rows, ["真正的效果", "z<−1.96", "平均跑幾天", "z<−3", "平均跑幾天", "信賴序列", "平均跑幾天"]))

delta, d = 1.05, 2  # 設計時想看到的效果；第 3 天檢查
t = FRAC[d]
print(f"[為無望停] 第 {d + 1} 天（{100 * t:.0f}% 的人），照原計畫的效果 {delta} 算，最後會顯著的機會低於門檻就停（{R:,} 次）")
rows = []
for cut in (0, .1, .2, .4):
    row = [f"{100 * cut:.0f}%" if cut else "不停"]
    for effect in (0.0, delta):
        e, _ = paths(np.random.default_rng(159), R, FRAC[[d, 13]], effect)
        score = (e[:, 0] * t + delta * (1 - t)) / SE14  # 後面的人照計畫的效果走，最後的 z 平均會是多少
        chance = stats.norm.sf((1.96 - score) / np.sqrt(1 - t))
        go = chance >= cut
        row += [f"{100 * (~go).mean():.0f}%", f"{100 * np.mean(go & (e[:, 1] / SE14 > 1.96)):.1f}%"]
    rows.append(row)
print(txt.table(rows, ["門檻", "沒效果：停掉", "誤判成變好", "有效果：停掉", "檢定力"]))

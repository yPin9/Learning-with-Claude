"""每天看、把握過 97.5% 就喊贏。兩種保證各自怎麼了。真正效果的單位是百分點。"""
import sys
from pathlib import Path

import numpy as np

sys.path.append(str(Path(__file__).resolve().parents[1] / "ch15"))
from common import SE, sim, stats, txt  # noqa: E402

FRAC = np.r_[1 - np.exp(-np.arange(1, 14) / 4.5), 1.0]  # 第 1～14 天累積的人數比例，同 Ch 15
N, CUT = stats.norm, 0.975


def sure(x, v, spike, sd):
    """先驗：spike 的機率剛好是 0，其餘 N(0, sd²)。回傳 (真正效果 > 0 的把握, 後驗平均)。"""
    keep = sd ** 2 / (sd ** 2 + v)
    odds = (1 - spike) / spike * np.sqrt(v / (v + sd ** 2)) * np.exp(x ** 2 / v * keep / 2) if spike else np.inf
    alive = 1 / (1 + 1 / odds) if spike else 1.0
    return alive * N.cdf(keep * x / np.sqrt(keep * v)), alive * keep * x


def world(seed, spike, sd, R):
    g = sim.rng(seed)
    tau = np.where(g.random(R) < spike, 0, sd * g.normal(size=R))[:, None]
    step = np.diff(np.r_[0, FRAC])
    walk = np.cumsum(g.normal(size=(R, 14)) * np.sqrt(step), axis=1)
    return tau[:, 0], tau + SE * walk / FRAC, SE ** 2 / FRAC


def play(seed, truth, prior, days, R=200_000):
    """回傳 喊贏的比例、喊贏時自稱的把握、其中真的 > 0、自稱的效果、真正的效果。"""
    tau, x, v = world(seed, *truth, R)
    q, m = sure(x[:, days], v[days], *prior)
    hit = q > CUT
    won, at = hit.any(1), hit.argmax(1)
    r = np.arange(R)[won]
    return won.mean(), q[r, at[won]].mean(), (tau[won] > 0).mean(), m[r, at[won]].mean(), tau[won].mean()


ONCE, DAILY = [13], list(range(14))
CASES = [("先驗對：效果都來自 N(0, 1²)", (0, 1), (0, 1)), ("先驗對：九成是 0", (0.9, 1), (0.9, 1)), ("先驗錯：九成是 0，卻用 N(0, 1²)", (0.9, 1), (0, 1))]
rows = []
for i, (name, truth, prior) in enumerate(CASES):
    for how, days in (("只看最後", ONCE), ("每天看", DAILY)):
        won, said, true, claim, real = play(i, truth, prior, days)
        rows.append([name if how == "只看最後" else "", how, f"{won:.1%}", f"{said:.1%}", f"{true:.1%}", f"{claim:+.2f}", f"{real:+.2f}"])
print("[很多個實驗，喊贏的那些] 各 200,000 個\n" + txt.table(rows, ["情境", "怎麼看", "喊贏", "自稱的把握", "真的比舊版好", "自稱效果", "真正效果"]))
rows = []
for name, prior in (("不表態（近乎平的）", (0, 100)), ("N(0, 1²)", (0, 1)), ("九成是 0、一成 N(0, 1²)", (0.9, 1))):
    rows.append([name] + [f"{play(9, (1, 1), prior, d)[0]:.1%}" for d in (ONCE, DAILY)])
print("[同一個改版，真正效果固定是 0] 喊贏的比例\n" + txt.table(rows, ["用的先驗", "只看最後", "每天看"]))

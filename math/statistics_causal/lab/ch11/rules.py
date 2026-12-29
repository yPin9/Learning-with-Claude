"""「任何一個贏」「全部都要贏」「全部護欄都要過」：三種規則的錯誤往不同方向長。"""
import numpy as np
from scipy import stats

from common import Z, sim, txt

g, R = sim.rng(7), 400_000


def draw(k, rho, shift):
    return shift + np.sqrt(rho) * g.normal(size=(R, 1)) + np.sqrt(1 - rho) * g.normal(size=(R, k))


rows = []
for rho in (0.0, 0.5):
    null, real = draw(3, rho, 0), draw(3, rho, Z + 0.8416)
    rows.append([f"相關 {rho}", f"{100 * (null > Z).any(1).mean():.1f}%", f"{100 * (null > stats.norm.isf(0.025 / 3)).any(1).mean():.1f}%", f"{100 * (null > Z).all(1).mean():.2f}%", f"{100 * (real > Z).all(1).mean():.0f}%"])
print("[三個主指標] 單獨看：沒用時 2.5% 顯著變好、有用時檢定力 80%")
print(txt.table(rows, ["", "任一個贏就上：誤報", "同左，門檻除以 3", "三個都要贏：誤報", "三個都有用時全贏"]))
print("[k 個護欄全部要過] 新版完全無害，每個護欄單獨看有這麼大的機會過關")
rows = []
for one in (0.80, 0.90, 0.99):
    s = Z + stats.norm.ppf(one)
    rows.append([f"{100 * one:.0f}%"] + [f"{100 * (draw(k, r, s) > Z).all(1).mean():.0f}%" for k, r in ((3, 0), (5, 0), (5, 0.5), (10, 0))])
print(txt.table(rows, ["單獨過關", "3 個全過", "5 個全過", "5 個（相關 0.5）", "10 個全過"]))

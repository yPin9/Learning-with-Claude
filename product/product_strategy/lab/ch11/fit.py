"""聯合分析：合在一起估、分四群估，換算成每店每月多少錢；區間照「人」重抽，並檢查基準是不是問對了。"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch11")]
import numpy as np
from pslib import data, pricing
from pslib.fmt import pct, table
from recover import fit as newton

ROWS = {"範本": (1, None), "AI 草稿": (2, None), "AI 草稿，已經有範本": (2, 1), "含出勤": (3, None), "專人導入": (4, None)}


def value(b, have, base=None):
    """從 base（None＝手動）換到 have，每店每月值多少錢。價格係數不是負的就報錯。"""
    if b[0] >= 0: raise ValueError("價格係數不是負的，換算不出願付價格")
    return -(b[have] - (b[base] if base else 0)) / b[0] * 100


def people(d, times=200, seed=11):
    """一次抽一個人（連同那 8 題），重估 times 次；抽到兩次就算兩倍的權重。"""
    X, y = pricing.cbc_design(d); ids, who = np.unique(d.rid.to_numpy(), return_inverse=True); r = np.random.default_rng(seed)
    if len(ids) < 5: raise ValueError(f"只有 {len(ids)} 位受訪者")
    return np.array([newton(X, y, np.bincount(r.integers(len(ids), size=len(ids)), minlength=len(ids))[who])[0] for _ in range(times)])


if __name__ == "__main__":
    C = pricing.conjoint(); q = C.iloc[2]; print(f"[一題長這樣] {q.rid} 第 {q.task} 題，選了 {q.choice}")
    table([[f"方案 {i}", f"{q[f'price{i}']:,}", q[f"sched{i}"], q[f"att{i}"], q[f"support{i}"]] for i in (1, 2, 3)] + [["都不要", "—", "—", "—", "—"]], ["", "元／店／月", "排班方式", "含出勤", "導入"])
    print("[各群選「都不要」的比例] " + "、".join(f"{s} {pct((g.choice == 0).mean(), 0)}（{g.rid.nunique()} 人）" for s in data.SEGMENTS for g in [C[C.segment == s]]))
    fit = {"合在一起": pricing.mnl_fit(C)} | {s: pricing.mnl_fit(C[C.segment == s]) for s in data.SEGMENTS}
    print("[係數] 括號是標準誤"); table([[c, *[f"{b[i]:.2f}（{se[i]:.2f}）" for b, se in fit.values()]] for i, c in enumerate(pricing.COLS)], ["", *fit])
    z = {s: people(C if s == "合在一起" else C[C.segment == s]) for s in fit}; rows = []
    for name, (h, base) in ROWS.items():
        cell = []
        for s, (b, _) in fit.items(): lo, hi = np.percentile([value(x, h, base) for x in z[s]], [2.5, 97.5]); cell.append(f"{value(b, h, base):,.0f}（{lo:,.0f}～{hi:,.0f}）")
        rows.append([name, *cell])
    print("[換算成錢] 每店每月，元；括號是照人重抽的 95% 區間"); table(rows, ["", *fit])
    print("[標準誤有沒有偏小] 照人重抽 ÷ 公式給的"); table([[c, *[f"{z[s][:, i].std() / fit[s][1][i]:.2f}" for s in fit]] for i, c in enumerate(pricing.COLS) if i in (0, 2, 3)], ["", *fit])
    d = C.copy(); d["choice"] = np.random.default_rng(3).integers(0, 4, len(d)); b, se = pricing.mnl_fit(d)
    print(f"[邊界] 亂按的 200 個人：價格係數 {b[0]:.3f}（標準誤 {se[0]:.3f}）", end="，")
    try: print(f"AI 草稿「值」{value(b, 2):,.0f} 元")
    except ValueError as e: print(e)

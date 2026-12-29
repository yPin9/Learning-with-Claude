"""連鎖 26 份的答案會跳多遠；再用「已經知道真值」的模擬市場，檢查四問法的各個數字要幾份才可靠。"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch10")]
import numpy as np
import pandas as pd
from pslib import data, pricing
from pslib.fmt import table
from demand import peak
from psm import ranges

NAMES = ["「最佳價」", "改報中點", "無差異價", "收最多錢的價格"]


def four(d):
    """四種「答案」。中點：太便宜與太貴兩條線都是 0 的那一段，取中間，不取最左邊。"""
    r = ranges(d); return r["opp"], np.mean(r["flat"]) if r["flat"] else r["opp"], r["ipp"], peak(d)[0]


def boot(d, times=200, seed=10):
    """重抽同樣份數，回傳每個數字的 2.5% 與 97.5%。"""
    if len(d) < 5: raise ValueError(f"只有 {len(d)} 份，重抽樣只會在同幾個人裡打轉")
    r = np.random.default_rng(seed); return np.percentile([four(d.iloc[r.integers(len(d), size=len(d))]) for _ in range(times)], [2.5, 97.5], axis=0).T


def market(d, n, r):
    """假想的市場：形狀照這 26 份（對數常態，四題一起動），份數可以任意多。真值用 2 萬人算。"""
    x = np.log(np.column_stack([d.too_cheap, d.cheap / d.too_cheap, d.expensive / d.cheap, d.too_expensive / d.expensive]))
    z = np.exp(r.multivariate_normal(x.mean(0), np.cov(x.T), n)); z[:, 1:] = np.maximum(z[:, 1:], 1.02); q = np.cumprod(z, axis=1).round(-1)
    b = d[["buy_at_cheap", "buy_at_expensive"]].to_numpy()[r.integers(len(d), size=n)]
    return pd.DataFrame(np.column_stack([q, b]).astype(int), columns=[*pricing.Q, "buy_at_cheap", "buy_at_expensive"])


if __name__ == "__main__":
    d, _ = pricing.psm_clean(pricing.survey()); rows = []
    for s in data.SEGMENTS:
        g = d[d.segment == s]; rows.append([s, len(g), *[f"{v:,.0f}（{lo:,.0f}–{hi:,.0f}）" for v, (lo, hi) in zip(four(g), boot(g))]])
    print("[重抽樣] 每個數字的 95% 區間，元"); table(rows, ["", "份數", *NAMES])
    c = d[d.segment == "連鎖"]; r = np.random.default_rng(26); big = market(c, 20000, r); true = four(big); rows = [["真值（2 萬人）", *[f"{t:,.0f}" for t in true]]]
    for n in (26, 100, 400):
        lo, mid, hi = np.percentile([four(market(c, n, r)) for _ in range(60)], [5, 50, 95], axis=0); rows.append([f"問 {n} 份", *[f"{m:,.0f}（{a:,.0f}–{b:,.0f}）" for a, m, b in zip(lo, mid, hi)]])
    print("[已知真值的模擬市場] 重做 60 次，中位數（九成的結果落在）"); table(rows, ["", *NAMES])
    few = [ranges(market(c, 26, r)) for _ in range(60)]; whole = ranges(big)
    for k, n in (("narrow", "窄"), ("wide", "原始")):
        z, t = np.median([f[k] for f in few], axis=0), whole[k]; print(f"  範圍（{n}）：真值 {t[0]:,.0f}–{t[1]:,.0f}，問 26 份的中位數 {z[0]:,.0f}–{z[1]:,.0f}")
    hit = np.zeros(4)
    for k in range(40):
        b = boot(market(c, 26, r), 100, k); hit += (b[:, 0] <= true) & (true <= b[:, 1])
    print("[重抽樣的 95% 區間，26 份時真的蓋到真值的次數] " + "、".join(f"{n} {h:.0f}/40" for n, h in zip(NAMES, hit)))
    try: boot(c.head(3))
    except ValueError as e: print(f"[邊界] {e}")

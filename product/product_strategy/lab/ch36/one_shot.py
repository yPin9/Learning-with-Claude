"""不知道對方的底線時：一次喊一個價，和先問清楚再對分，差在哪裡。用抽樣算，不用公式。"""
import numpy as np
from zopa import OURS, THEIRS, ours, theirs
from pslib.fmt import pct, table

low, high = theirs(), theirs(**THEIRS["派人搬，再打六折"])
floor = np.random.default_rng(36).uniform(low, high, 40_000)                 # 對方的底線：只知道落在這個範圍（假設每個值機會相同）
print(f"[我們只知道] 對方至少要拿到 {low:.0f}～{high:.0f} 萬之間的某個數"); rows = []
for name in ("本來就要做", "三家分攤"):
    v = ours(OURS[name]); bids = np.arange(np.floor(low), np.ceil(v) + 1); got = np.array([((floor <= b) * (v - b)).mean() for b in bids]); k = got.argmax()
    ask = floor <= v; half = np.where(ask, (v - floor) / 2, 0)
    rows += [[f"{name}（最多讓 {v:.0f}）", f"一次喊 {bids[k]:.0f}", pct((floor <= bids[k]).mean(), 0), f"{got[k]:.1f}"], ["", "先問出底線，好處對分", pct(ask.mean(), 0), f"{half.mean():.1f}"]]
table(rows, ["", "做法", "談成", "我們平均留下（萬）"])

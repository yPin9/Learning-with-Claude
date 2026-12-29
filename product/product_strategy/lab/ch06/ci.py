"""調整 Wald 區間（z²＝3.84，做法見 ux_leadership Ch 6）與共用的讀檔。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data


def ci(x, n):
    if n == 0: raise ValueError("分母是 0，沒有比例可以算")
    m = n + 3.84; q = (x + 1.92) / m; w = 1.96 * (q * (1 - q) / m) ** .5
    return max(0, q - w), min(1, q + w)


def closed():
    """已結案的商機，加上談了幾個月。"""
    d = data.load("deals"); d = d[d.result != "進行中"].copy(); k = {m: i for i, m in enumerate(data.MONTHS)}
    d["long"] = [k[b] - k[a] for a, b in zip(d.open_month, d.close_month)]
    return d

"""Ch 28 共用：匯入路徑、偏相關、免運卡的兩張圖。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import dag, est, sim, txt, world  # noqa: E402,F401

SEEN = ["orders_pre", "tenure", "dist", "office"]
BASE = """need -> orders_pre, need -> orders, tenure -> orders_pre, tenure -> orders, dist -> orders_pre, dist -> orders,
office -> orders_pre, office -> orders, orders_pre -> card, dist -> card, tenure -> card, card -> orders"""
GRAPH_A = dag.parse(BASE)                     # 圖甲：辦不辦卡，只看有記錄的欄位
GRAPH_B = dag.parse(BASE + ", need -> card")  # 圖乙：多一條箭頭，依賴程度也會讓人去辦卡


def with_const(*cols):
    return np.column_stack([np.ones(len(cols[0])), *cols])


def leftover(v, Z):
    return v - Z @ np.linalg.solve(Z.T @ Z, Z.T @ v)


def partial(data, x, y, given=()):
    """控制 given 之後 x 和 y 的相關（先扣再扣，Ch 20）。"""
    Z = with_const(*[data[g] for g in given]) if given else np.ones((len(data[x]), 1))
    return np.corrcoef(leftover(data[x], Z), leftover(data[y], Z))[0, 1]

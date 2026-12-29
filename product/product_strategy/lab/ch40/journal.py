"""結果好壞和決定好壞是兩件事：同一個好決定跑一千次；一年的紀錄分不分得出誰判斷得好。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib.fmt import pct, table

GOOD, POOR = .60, .45            # 假設：會判斷的人十次對六次，另一位四次半
P_GOOD, P_POOR = .80, .65        # 假設：把決定拆成前提之後，兩人各有幾成前提站得住
N, rng = 200_000, np.random.default_rng(40)


def thousand(p, gain, cost, n=1000):
    win = np.random.default_rng(7).random(n) < p; return (~win).mean(), (np.where(win, gain, 0) - cost).mean()


def duel(k, a, b):
    """兩個人各做 k 件，成功次數比大小：會判斷的贏、平手、輸。"""
    if k < 1: raise ValueError("至少要一件")
    x, y = rng.binomial(k, a, N), rng.binomial(k, b, N); return (x > y).mean(), (x == y).mean(), (x < y).mean()


if __name__ == "__main__":
    print("[同一個好決定，跑一千次] 單位萬元，三個例子的數字是假設"); rows = []
    for n, p, g, c in (("穩的：八成會成", .8, 300, 150), ("像 B2：57.5% 會成", .575, 900, 370), ("敢押的：三成會成", .3, 1500, 250)):
        bad, ev = thousand(p, g, c); rows.append([n, c, g, f"{bad:.0%}", f"{ev:+.0f}"])
    table(rows, ["", "投入", "成了拿回", "結果是壞的", "平均一次賺"])
    print(f"[一年後比成績] 甲每件 {GOOD:.0%} 會成，乙 {POOR:.0%}"); rows = []
    for k in (4, 12, 30, 100):
        w, t, l = duel(k, GOOD, POOR); rows.append([f"{k} 件", pct(w, 0), pct(t, 0), pct(l, 0)])
    w, t, l = duel(36, P_GOOD, P_POOR); rows.append([f"12 件，各拆 3 個前提（{P_GOOD:.0%} 對 {P_POOR:.0%}）", pct(w, 0), pct(t, 0), pct(l, 0)])
    table(rows, ["每人做幾件", "甲成績好", "一樣", "乙成績好"])
    q = (1 - GOOD) / (1 - GOOD + 1 - POOR); print(f"[只檢討失敗的] 兩人做一樣多件，失敗的案子裡有 {q:.0%} 是甲做的；成功的案子裡有 {POOR / (GOOD + POOR):.0%} 是乙做的")

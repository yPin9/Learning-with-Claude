"""證據的重量來自「各個診斷底下，看到它的機會差多少」。機會是示範用的主觀判斷，不是資料。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib.fmt import pct, table

def update(p, like):
    x = np.array(p) * np.array(like)
    if x.sum() == 0: sys.exit("每個診斷都說不可能看到這件事：診斷清單漏了一個")
    return x / x.sum()
start = np.ones(3) / 3; rows = [["開始：三個一樣可信", *[pct(v, 0) for v in start]]]; p = start
for name, like in [("＋單店剩一半（.9／.9／.9）", (.9, .9, .9)), ("＋每月短少 115 萬（.8／.8／.8）", (.8, .8, .8)),
                   ("＋只有三成在頭三個月走（.1／.5／.5）", (.1, .5, .5)), ("＋連鎖已占支出 47%（.5／.1／.5）", (.5, .1, .5))]:
    p = update(p, like); rows.append([name, *[pct(v, 0) for v in p]])
print("[一件一件加進去] 括號是 A／B／C 底下看到它的機會"); table(rows, ["", "A", "B", "C"])
print("[同一件事數三次] 連鎖月費 123%、連鎖加店、連鎖 MRR 成長，其實是同一批客戶")
q = start
for i in range(1, 4): q = update(q, (.3, .8, .3)); print(f"  數 {i} 次：B 變成 {pct(q[1], 0)}")
z = update(start, (0, .5, .5))
for _ in range(20): z = update(z, (.9, .1, .1))
print(f"[把機會寫成 0] A 先被判 0，之後連續 20 件證據都強烈支持 A：A 仍然是 {pct(z[0], 0)}")
y = update(start, (.01, .5, .5))
for _ in range(3): y = update(y, (.9, .1, .1))
print(f"  改寫成 1%，三件同樣的證據之後：A 是 {pct(y[0], 0)}")

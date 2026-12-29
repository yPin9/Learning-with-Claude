"""審稿是一道篩檢：誰來看，漏掉的才會少？數的是每 1,000 份報告。"""
import numpy as np
from common import sim, txt

g = sim.rng(415)
N, BAD, MISS, STOP = 1_000_000, 0.30, 0.30, 0.10   # 三成有致命錯；一位審稿人漏掉三成；冤枉一成好報告（本章設定）
bad = g.random(N) < BAD


def reader(same=None, share=0.0):
    """這位審稿人有沒有喊停。share：漏看的原因有幾成和 same 那位一樣（同樣的背景、同樣相信那句話）。"""
    luck = g.random(N) if same is None else np.where(g.random(N) < share, same, g.random(N))
    return np.where(bad, luck > MISS, g.random(N) < STOP), luck


one, luck = reader()
own = bad & (g.random(N) < 0.30)                   # 作者自己勾：只抓得到三成，不會冤枉自己
rows = []
for name, stop in (("不審", np.zeros(N, bool)), ("作者自己勾清單", own), ("一位審稿人", one), ("兩位，背景一樣（一半的盲點相同）", one | reader(luck, 0.5)[0]), ("兩位，背景不同（盲點各自獨立）", one | reader()[0])):
    slip, kept = (bad & ~stop).sum() / N, (~bad & ~stop).sum() / N
    rows.append([name, f"{1000 * slip:.0f}", f"{1000 * (~bad & stop).sum() / N:.0f}", f"{1000 * (slip + kept):.0f}", f"{100 * slip / (slip + kept):.0f}%"])
print(txt.table(rows, ["每 1,000 份，其中 300 份有致命錯", "漏掉", "冤枉", "放行", "放行的裡面有錯的"]))

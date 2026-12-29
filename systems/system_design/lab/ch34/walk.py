"""把情境走一遍：變更清單「只給多少秒以前的」這個旋鈕，同時影響漏幾筆與多新。
借用 Ch 18 的讀法（ch18.gap.missed）。每秒 150 筆、三個寫入工作者、大交易多久一次，都是假設。"""
import heapq
import random
import sys

sys.path.insert(0, ".")
from ch18.gap import RATE, missed
from sdlab import case
from sdlab.stats import table

WORKERS, LIMIT, N = 3, 300, RATE * 3_600          # ADR-0018 六月後的匯入工作者數；QS1 的五分鐘；一小時的筆數


def writes(big, times, rng, workers=WORKERS):
    """依編號排列的 (拿到編號, 提交)。大多 5 毫秒；一小時平均有 times 次要 big 秒。"""
    free, out = [0.0] * workers, []
    for i in range(N):
        start = max(i / RATE, free[0]); took = big if rng.random() < times / N else rng.expovariate(1 / .005)
        heapq.heapreplace(free, start + took); out.append((start, start + took))
    return out


def main(seeds=5):
    print(f"[取捨點] {WORKERS} 個寫入工作者，一小時 {N:,} 筆，{seeds} 個種子")
    cols = [[writes(big, times, random.Random(case.SEED + s)) for s in range(seeds)] for big, times in ((8, 54), (60, 3))]
    def cell(rows, w): n = [missed(r, w) for r in rows]; return f"{sum(n) / seeds:.1f}（{min(n)}～{max(n)}）"
    table([(f"{w} 秒", *(cell(c, w) for c in cols), f"{w / LIMIT:.0%}") for w in (0, 2, 10, 70)],
          ["只給多久以前的", "漏：54 次 8 秒的交易", "漏：3 次 60 秒的回填", "用掉 QS1 五分鐘的"], right=(0, 1, 2, 3))


if __name__ == "__main__": main()

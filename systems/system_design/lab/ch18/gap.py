"""變更清單用遞增編號當游標。編號在寫入開始時拿到，看得見要等交易提交；兩個順序不一樣就會漏。"""
import heapq
import random
import sys

sys.path.insert(0, ".")
from sdlab import case
from sdlab.stats import table

RATE, HOURS = 150, 1                    # 每秒 150 筆、跑一小時；讀的人每 60 秒來一次


def writes(workers, rng):
    """回傳依編號排列的 (拿到編號的時間, 提交時間)。大多 5 毫秒；萬分之一是 8 秒的大交易。"""
    free, out = [0.0] * workers, []
    for i in range(RATE * 3_600 * HOURS):
        start = max(i / RATE, free[0]); took = 8.0 if rng.random() < 1e-4 else rng.expovariate(1 / .005)
        heapq.heapreplace(free, start + took); out.append((start, start + took))
    return out


def missed(rows, wait):
    """每 60 秒讀一次編號大於游標、已提交、而且至少 wait 秒前拿到編號的。回傳永遠讀不到的筆數。"""
    cursor, lost, i, end = -1, 0, 0, rows[-1][1] + wait + 120
    for now in range(60, int(end) + 60, 60):
        hi = cursor; pend = []
        while i < len(rows) and rows[i][0] <= now - wait:
            if rows[i][1] <= now: hi = i
            else: pend.append(i)
            i += 1
        lost += sum(p < hi for p in pend); i = hi + 1; cursor = hi      # 比游標大的，下次還會看到
    return lost


def main():
    out = []
    for w in (1, 4):
        runs = [writes(w, random.Random(case.SEED + s)) for s in range(5)]
        for wait in (0, 2, 10):
            n = [missed(r, wait) for r in runs]
            out.append((w, f"{wait} 秒", f"{sum(n) / 5:.1f}", f"{min(n)}～{max(n)}"))
    print(f"[一小時 {RATE * 3_600 * HOURS:,} 筆，每 60 秒讀一次；5 個種子]")
    table(out, ["寫入的工作者", "只給多久以前的", "平均漏幾筆", "範圍"], right=(0, 1, 2, 3))


if __name__ == "__main__": main()

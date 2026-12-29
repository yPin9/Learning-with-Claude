"""同一件事，模組間的呼叫改成走網路之後：延遲尾巴與可用率。每次來回的分布是假設。"""
import random
import sys

sys.path.insert(0, ".")
from sdlab import case
from sdlab.stats import pct, table

HOP_MS, SIGMA, HICCUP, SLOW_MS = 1.5, .6, .002, 200   # 中位數 1.5 ms；千分之二碰到 200 ms 的停頓
WORK_MS, OK = 40, .999                                # 事情本身 40 ms；每個服務各自 99.9% 成功，互相獨立


def request(calls, rng):
    hops = sum(HOP_MS * rng.lognormvariate(0, SIGMA) + (SLOW_MS if rng.random() < HICCUP else 0) for _ in range(calls))
    return WORK_MS * rng.lognormvariate(0, .3) + hops


def main(n=40_000):
    rows = []
    for name, calls, services in (("單體：程序內呼叫", 0, 1), ("拆 2 個服務，呼叫 1 次", 1, 2), ("拆 4 個，依序 3 次", 3, 4),
                                  ("拆 8 個，依序 7 次", 7, 8), ("拆 2 個，但在迴圈裡逐筆呼叫 50 次", 50, 2)):
        rng = random.Random(case.SEED); t = [request(calls, rng) for _ in range(n)]; up = OK ** services
        rows.append((name, f"{pct(t, 50):.0f}", f"{pct(t, 95):.0f}", f"{pct(t, 99):.0f}", f"{up:.2%}", f"{(1 - up) * 30 * 1440:.0f} 分"))
    print("[同一件工作 40 ms，改變的只有邊界] 毫秒")
    table(rows, ["切法", "p50", "p95", "p99", "全部都活著", "30 天相當於停"], right=range(1, 6))


if __name__ == "__main__": main()

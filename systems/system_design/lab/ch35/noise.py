"""門檻訂在哪裡，會白叫幾次？又會漏掉多少真的變慢？拿平日 5,000 筆重抽，模擬同一個系統量很多次。"""
import random
import sys

sys.path.insert(0, ".")
from sdlab import costs
from sdlab.stats import pct, table

BASE = [float(r["total_ms"]) for r in costs.read("latency.csv") if r["period"] == "weekday"]
LIMITS, SLOWER, TIMES, MERGES = (406, 425, 450, 500), (1.0, 1.1, 1.2, 1.3), 1_000, 360


def main():
    rng = random.Random(20261229); now = pct(BASE, 95); runs = [pct(rng.choices(BASE, k=len(BASE)), 95) for _ in range(TIMES)]
    print(f"[同一個系統，量 {TIMES:,} 次] 現況 p95 {now:.0f} ms；重量的結果 95% 落在 {pct(runs, 2.5):.0f}～{pct(runs, 97.5):.0f} ms")
    table([(f"{lim} ms", *(f"{sum(x * s > lim for x in runs) / TIMES:.0%}" for s in SLOWER)) for lim in LIMITS],
          ["上限訂在", "沒變慢，也叫", "慢一成，會叫", "慢兩成，會叫", "慢三成，會叫"], right=range(1, 5))
    print(f"[檢查越加越多] 每條規則各自有一點機率白叫，一年合併 {MERGES} 次")
    table([(n, *(f"{MERGES * (1 - (1 - p) ** n):.0f} 次" for p in (.001, .01, .05))) for n in (5, 20, 60)],
          ["規則條數", "每條 0.1%", "每條 1%", "每條 5%"], right=range(4))


if __name__ == "__main__": main()

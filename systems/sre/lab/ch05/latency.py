"""延遲：兩天的平均一樣，體驗差很多。資料是本章自訂的。"""
from statistics import mean

from srelab.sim import pct

LIMIT = 3.0
DAYS = {"週一": [1.2] * 1_000, "週二": [0.8] * 955 + [9.7] * 45}


if __name__ == "__main__":
    print("[送出訂單要等幾秒] 各 1,000 筆")
    for name, xs in DAYS.items():
        ok = sum(x <= LIMIT for x in xs) / len(xs)
        print(f"  {name}　平均 {mean(xs):.1f} 秒　p50 {pct(xs, 50):.1f} 秒　p99 {pct(xs, 99):.1f} 秒　{LIMIT:.0f} 秒內的比例 {ok:.1%}")

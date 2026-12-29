"""事件很少的時候，一個比例能相信到什麼程度。"""
from math import comb, sqrt

from ch02.text import pad
from srelab import slo, traffic as T


def wilson(bad, n, z=1.96):
    """成功率的 95% 信賴區間（Wilson）。n=0 沒有定義。"""
    if n <= 0:
        raise ValueError("沒有事件，區間沒有定義")
    p = 1 - bad / n
    mid, half = (p + z * z / (2 * n)) / (1 + z * z / n), z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, mid - half), min(1.0, mid + half)


def p_more_than(k, n, p):
    """n 次裡失敗超過 k 次的機率。"""
    return 1 - sum(comb(n, i) * p**i * (1 - p)**(n - i) for i in range(k + 1))


if __name__ == "__main__":
    print("[只看一天] 20 次裡失敗 1 次；失敗比例相同，事件變多")
    for n, b in ((20, 1), (200, 10), (2_000, 100), (20_000, 1_000)):
        lo, hi = wilson(b, n)
        print(f"  {n:6,} 次　失敗 {b:5,}　SLI {1 - b / n:.1%}　真實值大概在 {lo:.1%}～{hi:.1%}")
    target = 0.999
    print(f"[目標 {target:.1%}，28 天] 光靠運氣，判定錯誤的機率")
    print("  " + pad("每天幾次", 10) + pad("容許失敗", 10, True) + pad("好系統被判違約", 18, True) + pad("壞系統過關", 14, True))
    for day in (20, 200, 2_000):
        n = day * 28
        allow = int(slo.budget(n, target))
        print("  " + pad(f"{day:,}", 10) + pad(allow, 10, True) + pad(f"{p_more_than(allow, n, 0.0005):.0%}", 18, True)
              + pad(f"{1 - p_more_than(allow, n, 0.002):.0%}", 14, True))
    print("  好系統的真實成功率是 99.95%，壞系統是 99.8%")
    total, bad = T.load("gate")
    day = [sum(total[i:i + 1440]) for i in range(0, T.MINUTES, 1440)]
    print(f"[入場驗票] 二月 28 天裡，{sum(x == 0 for x in day)} 天沒有任何掃描；有演出的日子一天 {min(x for x in day if x):,}～{max(day):,} 次")
    try:
        slo.sli(day[0], 0)
    except ValueError as e:
        print(f"  2/1 週一：{e}")

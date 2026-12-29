"""AI 回答變差了，錯誤率不會動。每天抽幾題、看幾天，才看得出來？

用法：uv run python -m ch44.quality_sli
純算式與模擬，沒有呼叫任何模型。
"""
import random
from math import comb

from ch02.text import pad

DAY = 600                                              # 假設：一天 600 次對話
REFUND = 0.11                                          # 假設：其中 11% 在問退票
BEFORE = {"退票": 0.92, "其他": 0.92}                    # 回答正確的比例，假設
AFTER = {"退票": 0.37, "其他": 0.92}                     # 改了提示詞之後：只有退票變差
FALSE = 1 / 90                                         # 平均一季誤報一次，可以忍受
RUNS = 2000


def overall(q):
    return REFUND * q["退票"] + (1 - REFUND) * q["其他"]


def tail(n, k, p):
    """n 題裡至少 k 題答錯的機率。"""
    return 1 - sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k))


def limit(n, p, false=FALSE):
    """答錯幾題以上才叫人，讓平常的日子每天誤報的機率不超過 false。"""
    return next(k for k in range(n + 2) if tail(n, k, p) <= false)


def days_to_see(per_day, window, before, after, false=FALSE, seed=44):
    """變差之後第幾天第一次超過警戒線。回傳 (警戒線, 中位數, 九成的情況在第幾天之前)。"""
    rng, line, out = random.Random(seed), limit(per_day * window, before, false), []
    for _ in range(RUNS):
        hist = [rng.binomialvariate(per_day, before) for _ in range(window - 1)]
        for day in range(1, 366):
            hist = (hist + [rng.binomialvariate(per_day, after)])[-window:]
            if sum(hist) >= line:
                break
        out.append(day)
    out.sort()
    return line, out[RUNS // 2], out[RUNS * 9 // 10]


def fixed(refund_q, total=40, line=4, own=0.02):
    """固定考題：total 題裡有 refund_q 題問退票。平常每題有 own 的機率自己答錯。回傳跑一次就超過警戒線的機率。"""
    broken = 1 - AFTER["退票"]
    p = 0.0
    for a in range(refund_q + 1):
        for b in range(total - refund_q + 1):
            if a + b >= line:
                p += (comb(refund_q, a) * broken ** a * (1 - broken) ** (refund_q - a)
                      * comb(total - refund_q, b) * own ** b * (1 - own) ** (total - refund_q - b))
    return p


if __name__ == "__main__":
    rng = random.Random(15)
    print("[儀表板看到的]")
    print("               請求數  回 200   兩秒內開始回答  答對")
    for name, q in (("改之前 14 天", BEFORE), ("改之後 14 天", AFTER)):
        n = DAY * 14
        ok, fast = n - rng.binomialvariate(n, 0.003), rng.binomialvariate(n, 0.97)
        print(f"  {name}  {n:5,}  {ok / n:6.1%}  {fast / n:14.1%}  {overall(q):17.0%}")
    bad0, bad1 = 1 - overall(BEFORE), 1 - overall(AFTER)
    print("\n[每天抽 50 題]")
    print(f"  平常平均錯 {50 * bad0:.0f} 題，變差之後平均錯 {50 * bad1:.0f} 題")
    print(f"  平常的日子，剛好也錯 7 題以上的機率 {tail(50, 7, bad0):.0%}")
    print("\n[隨機抽] 平均一季誤報一次的前提下，變差後第幾天看得出來")
    print("  每天抽  一次看幾天  錯幾題就叫人  一半的情況  九成的情況")
    for per_day, window in ((10, 1), (10, 7), (50, 1), (50, 7), (200, 1), (200, 7)):
        line, mid, most = days_to_see(per_day, window, bad0, bad1)
        print(f"  {per_day:6}  {window:10}  {line:12}  {mid:6} 天內  {most:6} 天內")
    print("\n[一樣每天 50 題，換抽法]")
    _, mid, most = days_to_see(50, 7, bad0, bad1)
    print(f"  {pad('隨機抽，看七天', 34)} 一半 {mid} 天、九成 {most} 天")
    line, mid, most = days_to_see(25, 1, 1 - BEFORE["退票"], 1 - AFTER["退票"], FALSE / 2)
    print(f"  {pad('退票抽 25、其他抽 25，分開看當天', 34)} 一半 {mid} 天、九成 {most} 天（退票錯 {line} 題就叫人）")
    print("\n[固定 40 題，每次改設定都跑一次] 錯 4 題以上就擋下來")
    for k in (0, 2, 4, 8):
        print(f"  其中 {k} 題問退票　擋下來的機率 {fixed(k):4.0%}")

"""平均恢復時間（MTTR）能不能當目標？從開演的 26 起事故重抽，看運氣會製造多少「改善」。"""
import random
from statistics import mean, median

from ch02.text import pad
from srelab.data import rows

TRIALS = 20_000


def odds(pool, n, stat, real=1.0, seed=19):
    """兩段期間各 n 起，都從同一堆抽；real 是後一段真的縮短成幾倍。回傳看到 (降10%以上, 降30%以上, 反而變長) 的比例。"""
    rng = random.Random(seed)
    got = []
    for _ in range(TRIALS):
        a, b = stat(rng.choices(pool, k=n)), stat(rng.choices(pool, k=n)) * real
        got.append(b / a - 1)
    return tuple(sum(f(x) for x in got) / TRIALS for f in (lambda x: x <= -.1, lambda x: x <= -.3, lambda x: x > 0))


def main():
    inc = rows("incidents")
    all_ = [int(r["mitigate_min"]) for r in inc]
    trimmed = sorted(all_)[:-2]
    print("[每一季] 止血花了幾分鐘")
    quarters = {}
    for r in inc:
        y, m = r["start"][:4], int(r["start"][5:7])
        quarters.setdefault(f"{y} 第 {(m + 2) // 3} 季", []).append(int(r["mitigate_min"]))
    for q, v in quarters.items():
        print(f"  {q}　{len(v)} 起　平均 {mean(v):6,.0f}　中位數 {median(v):5.0f}")
    print("[什麼都沒有改變] 前後兩季各 6 起，都從同一堆事故抽，抽 2 萬次")
    print("                          「降 10% 以上」 「降 30% 以上」")
    for name, pool, n, stat in (("平均，每季 6 起", all_, 6, mean), ("平均，拿掉最長的兩起", trimmed, 6, mean),
                                ("中位數，每季 6 起", all_, 6, median), ("中位數，每年 26 起", all_, 26, median)):
        a, b, _ = odds(pool, n, stat)
        print("  " + pad(name, 24) + f"{a:9.0%}　　　　{b:9.0%}")
    print("[真的快了三成] 每一起都縮短 30%，報表卻說變慢")
    for name, pool, n, stat in (("平均，每季 6 起", all_, 6, mean), ("平均，拿掉最長的兩起", trimmed, 6, mean),
                                ("中位數，每季 6 起", all_, 6, median), ("中位數，每年 26 起", all_, 26, median)):
        print("  " + pad(name, 24) + f"{odds(pool, n, stat, 0.7)[2]:9.0%}")
    more = all_ + [15] * 26
    print(f"[把小事也登記] 多登記 26 起 15 分鐘的小事：平均 {mean(all_):,.0f} → {mean(more):,.0f}，"
          f"中位數 {median(all_):.0f} → {median(more):.0f}，使用者受的影響一點都沒有變少")


if __name__ == "__main__":
    main()

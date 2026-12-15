"""Ch 1：把一個變更的交付拆成「寫」與「驗」兩站，算兩件事。

1. Amdahl 式上限：只把「寫」加速 k 倍，整體交付時間最多快幾倍。
2. 佇列：每天產出的 PR 多於每天審得完的 PR，待審堆積怎麼長。

所有輸入都是「假設值」，不是量測資料。改參數自己玩。
"""

import random


def speedup(write_share: float, k: float, verify_factor: float = 1.0) -> float:
    """write_share：原本總工時裡「寫」占的比例（0~1），其餘都算「驗」。
    k：寫的速度變成原本幾倍。verify_factor：驗的時間變成原本幾倍（1.0 = 不變）。
    回傳整體加速倍數；小於 1 代表整體變慢。"""
    before = 1.0
    after = write_share / k + (1 - write_share) * verify_factor
    return before / after


print("== 1. 只加速「寫」：整體最多快幾倍 ==")
print("寫占比    k=2     k=10    k=1000   上限(k→∞)")
for share in (0.3, 0.5, 0.7):
    row = [speedup(share, k) for k in (2, 10, 1000)]
    limit = 1 / (1 - share)
    print(f"{share:>4.0%}  " + "  ".join(f"{x:6.2f}x" for x in row) + f"   {limit:6.2f}x")

print()
print("== 2. 寫占 50%、k=10，但驗變慢了 ==")
for vf in (1.0, 1.5, 2.0, 2.5):
    print(f"驗的時間 x{vf:<4}  整體 {speedup(0.5, 10, vf):5.2f}x")

print()
print("== 3. 待審佇列：每天審得完 R=4 個 PR，產出量每天隨機波動 ==")


def backlog(days: int, mean_produced: float, reviewed: int, seed: int = 1) -> list[int]:
    """每天產出量 = 20 次獨立嘗試、每次以 mean_produced/20 的機率產出一個 PR（平均 mean_produced 個）。"""
    rng = random.Random(seed)            # 固定 seed，每次跑結果一樣
    queue, history = 0, []
    for _ in range(days):
        queue += sum(rng.random() < mean_produced / 20 for _ in range(20))
        queue -= min(queue, reviewed)
        history.append(queue)
    return history


print("平均產出/天  利用率   200 天平均待審   最大待審   第 200 天待審")
for mean in (2.0, 3.2, 3.6, 3.8, 4.0, 6.0):
    h = backlog(200, mean, 4)
    print(f"{mean:>9.1f}  {mean / 4:>6.0%}  {sum(h) / len(h):>14.1f}  {max(h):>9}  {h[-1]:>12}")

seeds = {s: backlog(200, 3.8, 4, seed=s) for s in (1, 2, 3, 4)}
print("利用率 95% 換 seed，200 天平均待審：" + "、".join(f"seed {s} = {sum(h) / len(h):.1f}" for s, h in seeds.items()))

"""開賣要幾台？從尖峰、單台容量、要承受幾種壞事，算到台數；再看下一個先滿的是誰。

標「假設」的數字是本章自訂的，請換成你壓測量到的。
"""
from math import ceil

from ch02.text import pad

PEAK = 60                         # 每秒幾筆送出訂單（2 月 19 日的開賣，srelab.traffic）
RETRY = 1.1                       # 重試預算 10% 之後的最大放大（Ch 23）
PER_MACHINE = {"座位服務": 12.5, "訂單服務": 25.0}      # 假設：單台每秒幾筆，要用壓測的結果（Ch 26）
NOW = {"座位服務": 8, "訂單服務": 6}                    # 假設：現在的台數，合計 14 台，每月 21 萬元
FULL = 0.7                        # 平常最多用到幾成，留三成給波動與恢復（Ch 21）


def machines(need, per, zones=2, lose_zone=False, full=1.0):
    """回傳 (每區幾台, 總共幾台)。lose_zone：少一區時剩下的仍要夠；full：最多用到幾成。"""
    if need <= 0 or per <= 0 or zones - lose_zone < 1:
        raise ValueError("需求與單台容量要大於 0，而且至少要剩一區")
    left = zones - 1 if lose_zone else zones
    each = ceil(need / (per * full) / left)
    return each, each * zones


if __name__ == "__main__":
    need = PEAK * RETRY
    print(f"[要幾台] 尖峰每秒 {PEAK} 筆 × 最大放大 {RETRY} ＝ 每秒 {need:.0f} 筆")
    print("  座位  訂單  合計  要承受什麼")
    steps = [("什麼都不留，剛好夠", {}), ("平常只用到七成", dict(full=FULL)),
             ("再加：少一個可用區也夠（共 2 區）", dict(full=FULL, lose_zone=True)),
             ("同上，但少一區的時候允許用到滿", dict(lose_zone=True)),
             ("同上，改成分在 3 區", dict(lose_zone=True, zones=3))]
    for name, kw in steps:
        a, b = (machines(need, p, **kw)[1] for p in PER_MACHINE.values())
        print(f"  {a:4}  {b:4}  {a + b:4}  {name}")
    print(f"  {NOW['座位服務']:4}  {NOW['訂單服務']:4}  {sum(NOW.values()):4}  （現在）")
    print("[現在的機器，少一個可用區的時候] 開賣尖峰")
    for name, n in NOW.items():
        half = n / 2 * PER_MACHINE[name]
        print(f"  {name}剩每秒 {half:.0f} 筆，要 {need:.0f} 筆：{'夠' if half >= need else f'不夠，只接得住 {half / need:.0%}'}")

    print("[下一個先滿的是誰] 資料庫最多 400 條連線（假設），維運與報表用掉 40 條")
    for pool in (25, 10):
        limit = (400 - 40) // pool
        print(f"  每台機器的連線池 {pool:2} 條：最多 {limit} 台")
    print(f"  實際同時用到幾條：每秒 {need:.0f} 筆 × 每筆占用 0.05 秒 ＝ {need * 0.05:.1f} 條")

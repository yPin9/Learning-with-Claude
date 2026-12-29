"""階梯成本：主庫不能多買 5%，只能整台換大。量到哪裡會跳，跳一次每件多多少？
位置數用 Ch 7 的算法（加了索引、匯入器不再是瓶頸、占用上限 75%）；規格每次加倍，價錢也加倍；副本跟著主庫換。"""
import sys

sys.path.insert(0, ".")
from ch07.headroom import LIMIT, db_slots, months
from ch29.elephant import CLOUD, LOG, N, PRICE, even, marginal
from sdlab import case, costs
from sdlab.stats import table

SLOT = costs.price("db.16vcpu") / 16
BASE = case.CLOUD_PER_MONTH * .64 - 2 * 16 * SLOT          # 不隨量變、也不是資料庫主機的部分


def size(ours, theirs=0):
    s = 16
    while db_slots(ours, theirs) > s * LIMIT: s *= 2
    return s


def monthly(ours): return BASE + 2 * size(ours) * SLOT + CLOUD * ours


def saw():
    rows, jumps, last = [], [], 16
    for v in range(1_000_000, 40_000_001, 100_000):
        if size(v) != last: jumps.append((v, last, size(v), (monthly(v) - monthly(v - 100_000) - CLOUD * 100_000))); last = size(v)
    for v in (3e6, 6e6, 9e6, *(x for j in jumps for x in (j[0] - 1e5, j[0])), 3e7): rows.append((v, size(v), monthly(v) / v))
    print("[每件的雲端成本，看量在哪裡] 照我們現在的檔期形狀"); table([(f"{v / 1e4:,.0f} 萬", s, f"{c:.3f}", f"{CLOUD:.3f}") for v, s, c in sorted(set(rows))], ["每月件數", "主庫位置", "平均每件", "多接一件"], right=(0, 1, 2, 3))
    for v, a, b, d in jumps: print(f"  到 {v / 1e4:,.0f} 萬件：{a} → {b} 個位置，那個月起多 {d:,.0f}")


def elephant():
    ours = case.PARCELS_PER_MONTH; up = (size(ours, N) - 16) * SLOT; m = marginal(case.ELEPHANT["sms_share"])
    print(f"[大象的那一階] 要 {db_slots(ours, N):.1f} 個位置，超過 16 個的 75%；主庫換 32 個每月多 {up:,.0f}，副本一起換多 {up * 2:,.0f}")
    rows = [(n, f"{c:.3f}", f"{(PRICE - c) * N / 1e4:+.0f}", f"{even(PRICE - (c - m)):.1%}") for n, c in (("只算變動成本", m), ("＋主庫換大", m + up / N), ("＋主庫與副本都換大", m + 2 * up / N), ("同上，但日誌先改完", m + 2 * up / N - LOG))]
    table(rows, ["算到哪裡", "每件成本", "每月剩 萬", "打平的簡訊占比"], right=(1, 2, 3))
    for g in (1.03, 1.05):
        a, b = (months(db_slots, 16 * LIMIT, g, e) for e in (False, True)); print(f"  自己每月成長 {g - 1:.0%}：這一階本來 {a} 個月後要付，大象讓它提早到第 {b} 個月，提早 {a - b} 個月，主庫與副本共 {(a - b) * up * 2 / 1e4:,.0f} 萬")
    day = lambda n, k: n * k; mine, his = day(ours, case.PEAK_DAY), day(N, case.ELEPHANT["peak_day"])
    print(f"[大象該分多少] 按件數 {N / (N + ours):.0%}，按檔期最高日 {his / (mine + his):.0%}")


if __name__ == "__main__": saw(); elephant()

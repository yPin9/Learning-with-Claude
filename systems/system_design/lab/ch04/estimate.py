"""三點估計：大象加入後的第一個檔期，最忙一小時每秒要寫幾筆事件？
每個輸入給（最低、最可能、最高），隨機抽兩萬次，再看哪個輸入最影響答案。範圍是本課作者的假設。"""
import random
import sys

sys.path.insert(0, ".")
from sdlab import case
from sdlab.stats import pct, table

E = case.ELEPHANT
INPUTS = {   # 名稱: (最低, 最可能, 最高)
    "現有客戶每月件數（萬）": (600, 680, 750),
    "大象每月件數（萬）": (250, 300, 400),
    "大象每件幾筆事件": (6, 8, 12),
    "大象檔期最高日÷平日": (3, E["peak_day"], 7),
    "大象最忙一小時占全天": (.10, case.PEAK_HOUR_SHARE, .25),
    "兩邊尖峰重疊的程度": (.5, .9, 1.0)}


def peak(own, ele, per, day, hour, overlap):
    """兩邊最忙一小時相加的每秒事件數；重疊 0.5 代表現有客戶最忙時，大象只到自己尖峰的一半。"""
    ours = case.per_second(case.EVENTS_PER_PARCEL, own * 1e4)[1]
    return ours + ele * 1e4 / case.DAYS * per * day * hour / 3600 * overlap


def draw(n=20_000, seed=case.SEED, inputs=INPUTS):
    rng = random.Random(seed)
    return [peak(*(rng.triangular(lo, hi, mid) for lo, mid, hi in inputs.values())) for _ in range(n)]


def main():
    mids = [m for _, m, _ in INPUTS.values()]; base = peak(*mids); s = draw()
    print(f"[單一數字] 每格都取最可能：每秒 {base:.0f} 筆")
    print(f"[極端相乘] 每格都取最低 {peak(*(a for a, _, _ in INPUTS.values())):.0f}，都取最高 {peak(*(c for _, _, c in INPUTS.values())):.0f}")
    print(f"[抽兩萬次] 十次有八次落在 {pct(s, 10):.0f} 到 {pct(s, 90):.0f}，中間 {pct(s, 50):.0f}")
    other = [draw(seed=k) for k in range(1, 6)]
    print(f"           換五個種子，上緣在 {min(pct(x, 90) for x in other):.0f} 到 {max(pct(x, 90) for x in other):.0f}")
    print("[一次只動一格] 其他都取最可能"); bars = []
    for i, (name, (lo, mid, hi)) in enumerate(INPUTS.items()):
        a, b = (peak(*mids[:i], v, *mids[i + 1:]) for v in (lo, hi)); bars.append((b - a, name, a, b))
    bars.sort(reverse=True)
    table([(n, f"{a:.0f}", f"{b:.0f}", f"{w:.0f}", "█" * round(w / 8)) for w, n, a, b in bars], ["輸入", "取最低", "取最高", "差距", ""], right=(1, 2, 3))
    slots = case.DB_SLOTS * 1000 / case.IMPORT_DB_MS
    print("[拿來排除選項]")
    for name, limit in (("現在的匯入器", case.importer_rate()), (f"主庫 {case.DB_SLOTS} 個位置全部拿來寫", slots)):
        print(f"  {name}，每秒 {limit:,.0f} 筆：兩萬次裡 {sum(x > limit for x in s) / len(s):.0%} 超過")


if __name__ == "__main__": main()

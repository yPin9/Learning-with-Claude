"""算一次離職的可算成本。範圍全部是假設，請換成你自己的；輸出是區間，不是一個數字。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import rows
from ellab.money import loaded_annual

PAY = {p["name"]: p["monthly_salary"] for p in rows("people")}
WEEK = loaded_annual(PAY["承恩"]) / 52                 # 一人週的成本，同事也先用這個數字
NEW = loaded_annual(PAY["冠廷"]) / 52
# (名稱, 最小, 最大)：單位都是人週
RANGES = {"招募用掉的同事時間": (3, 6),
          "交接用掉的時間（講的人＋記的人）": (4, 10),
          "新人還沒上手的產能": (6, 13),               # 12～26 週從零直線爬升，平均少一半
          "帶新人的同事時間": (2, 6)}


def draw(n=100_000, seed=15):
    r = np.random.default_rng(seed)
    parts = {k: r.uniform(a, b, n) for k, (a, b) in RANGES.items()}
    money = sum(v * (NEW if k.startswith("新人") else WEEK) for k, v in parts.items())
    return parts, money


if __name__ == "__main__":
    year = PAY["承恩"] * 12
    parts, total = draw()
    print(f"[假設] 一人週 {WEEK / 1e4:.1f} 萬（承恩，含雇主負擔）；十二個月月薪 {year / 1e4:.0f} 萬")
    for k, (a, b) in RANGES.items():
        w = NEW if k.startswith("新人") else WEEK
        print(f"  {k}：{a}～{b} 人週 → {a * w / 1e4:.0f}～{b * w / 1e4:.0f} 萬")
    lo, mid, hi = np.percentile(total, (10, 50, 90)) / 1e4
    print(f"[一次離職的可算成本] 中間 {mid:.0f} 萬，八成落在 {lo:.0f}～{hi:.0f} 萬｜十二個月月薪的 {lo * 1e4 / year:.0%}～{hi * 1e4 / year:.0%}")
    ends = [sum(r[i] * (NEW if k.startswith("新人") else WEEK) for k, r in RANGES.items()) / 1e4 for i in (0, 1)]
    print(f"[四項同時最低或最高] {ends[0]:.0f}～{ends[1]:.0f} 萬")
    raise_ = loaded_annual(12_600) / 1e4
    print(f"[補到帶內 0.95] 一年 {raise_:.0f} 萬。一年內離開的機率要少 {raise_ / hi * 100:.0f}～{raise_ / lo * 100:.0f} 個百分點，光看這張表才打平")
    print(f"[競業禁止補償的下限] 每月平均工資的一半：{PAY['承恩'] * .5:,.0f} 元，一年 {PAY['承恩'] * 6 / 1e4:.0f} 萬（用月薪代替平均工資）")

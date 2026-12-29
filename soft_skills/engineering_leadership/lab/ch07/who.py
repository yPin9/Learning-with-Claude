"""規則改了，大家還是找承恩：審查集中在誰身上、每個人找誰、等誰等得久。"""
import sys
from collections import Counter
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import REVIEW_DAY, T1, between, hours, people, rows
from ellab.stats import bootstrap, median

PERIODS = [("接手前半年", D(2025, 7, 1), T1), ("都要承恩看", REVIEW_DAY, D(2026, 5, 8)), ("規則取消後", D(2026, 5, 8), D(2026, 6, 18)),
           ("6/18～9/30", D(2026, 6, 18), D(2026, 10, 1)), ("承恩離職後", D(2026, 10, 1), D(2027, 1, 1))]


def opened(start, end):
    prs = [p for p in between(rows("prs"), "opened", start, end) if p["team"] == "派車隊"]
    if not prs:
        raise ValueError("這段期間沒有變更")
    return prs


def effective(prs):
    """有效審查者人數：1 / 各人占比平方和。全部集中在一人＝1，七人平分＝7。"""
    n = Counter(p["reviewer"] for p in prs)
    return 1 / sum((k / len(prs)) ** 2 for k in n.values())


if __name__ == "__main__":
    names = {p["person_id"]: p["name"] for p in people()}
    print("期間            變更   承恩審   承恩每週   有效審查者人數")
    for name, a, b in PERIODS:
        x = opened(a, b)
        k = sum(p["reviewer"] == "P04" for p in x)
        print(f"{name:<9}{len(x):>6}{k / len(x):>9.0%}{k / ((b - a).days / 7):>8.1f} 個{effective(x):>10.1f}")

    late = opened(D(2026, 8, 10), D(2026, 10, 1))
    print(f"其中 8/10～9/30：承恩審了 {sum(p['reviewer'] == 'P04' for p in late)}/{len(late)} 個")

    old, new = opened(*PERIODS[1][1:]), opened(*PERIODS[2][1:])
    print("\n每位作者的變更，由承恩審的比例（規則還在 → 取消後）")
    for who in ("P05", "P06", "P07", "P08", "P09", "P10"):
        f = lambda xs: (sum(p["reviewer"] == "P04" for p in xs if p["author"] == who), sum(p["author"] == who for p in xs))
        (a, m), (b, n) = f(old), f(new)
        print(f"  {names[who]}  {a:>2}/{m:<2} = {a / m:.0%}  →  {b:>2}/{n:<2} = {b / n:.0%}")

    print("\n規則取消後，等首次審查（中位數，95% 區間）")
    for label, test in (("承恩審的", True), ("其他人審的", False)):
        w = [hours(p["opened"], p["first_review"]) for p in new if (p["reviewer"] == "P04") == test]
        lo, hi = bootstrap(w)
        print(f"  {label:<6}{len(w):>3} 個  {median(w):.0f} 小時（{lo:.0f}～{hi:.0f}）")

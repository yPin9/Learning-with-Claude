"""開演票務 2027 年 2 月的流量（合成）：28 天、每分鐘一筆、三條使用者旅程。

用固定種子當場產生，不存大檔。要 CSV：uv run python -m srelab.traffic checkout > feb.csv
"""
import math
import random
import sys
from datetime import datetime, timedelta
from functools import cache

START = datetime(2027, 2, 1)                 # 週一
MINUTES = 28 * 24 * 60
TARGET = {"browse": 0.999, "checkout": 0.995, "gate": 0.999}
NAMES = {"browse": "查活動", "checkout": "送出訂單", "gate": "入場驗票"}
# (開賣時間, 規模, 人潮每過幾分鐘剩約三分之一)。2/19 沒人買得到票，人潮散得慢
ONSALES = [("2027-02-05 12:00", 0.8, 12), ("2027-02-12 12:00", 0.6, 12), ("2027-02-19 12:00", 1.0, 40)]
# (旅程, 開始, 結束, 失敗比例, 事故編號)
FAULTS = [
    ("checkout", "2027-02-05 15:10", "2027-02-05 16:52", 0.06, "INC-24"),
    ("checkout", "2027-02-19 12:01", "2027-02-19 12:48", 0.97, "INC-25"),
    ("browse", "2027-02-19 12:03", "2027-02-19 12:48", 0.02, "INC-25"),
    ("browse", "2027-02-23 20:15", "2027-02-25 03:15", 0.0095, "INC-26"),
]
BASE_BAD = {"browse": 0.00022, "checkout": 0.0012, "gate": 0.0003}


def minute(stamp):
    return int((datetime.strptime(stamp, "%Y-%m-%d %H:%M") - START).total_seconds() // 60)


def when(m):
    return START + timedelta(minutes=m)


def _day(h):
    """一天之內的起伏：早上九點最低、晚上九點最高，平均約 1。"""
    return 1 + 0.75 * math.cos((h - 21) / 24 * 2 * math.pi)


def _onsale(m):
    """開賣後 90 分鐘內送出訂單的速度（每分鐘），開賣瞬間最高。"""
    return sum(3600 * size * math.exp(-(m - minute(t)) / d) for t, size, d in ONSALES if 0 <= m - minute(t) < 90)


def _rate(journey, m):
    t = when(m)
    h = t.hour + t.minute / 60
    if journey == "browse":
        return 620 * _day(h) + 2.5 * _onsale(m)
    if journey == "checkout":
        return 1.7 * _day(h) + _onsale(m)
    show = {4: 1, 5: 3, 6: 2}.get(t.weekday(), 0)          # 週五 1 場、週六 3 場、週日 2 場
    return 95.0 * show if 18.0 <= h < 19.75 else 0.0


@cache
def load(journey):
    """回傳 (total, bad)，各是 40,320 個整數。"""
    rng = random.Random(f"kaiyan-2027-02-{journey}")
    faults = [(minute(a), minute(b), r) for j, a, b, r, _ in FAULTS if j == journey]
    total, bad = [], []
    for m in range(MINUTES):
        lam = _rate(journey, m)
        n = max(0, round(rng.gauss(lam, math.sqrt(lam)))) if lam > 0 else 0
        p = max([BASE_BAD[journey]] + [r for a, b, r in faults if a <= m < b])
        k = sum(rng.random() < p for _ in range(n)) if n < 60 else max(
            0, min(n, round(rng.gauss(n * p, math.sqrt(n * p * (1 - p))))))
        total.append(n)
        bad.append(k)
    return total, bad


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in TARGET:
        sys.exit("用法：python -m srelab.traffic browse|checkout|gate")
    print("time,total,bad")
    for m, (n, k) in enumerate(zip(*load(sys.argv[1]))):
        print(f"{when(m):%Y-%m-%d %H:%M},{n},{k}")

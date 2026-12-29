"""開缺之後，團隊的產能先掉再升：一位新人的淨產能曲線（全部是假設，拿來換成你自己的數字）。"""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import rows

OPEN = date(2026, 8, 10)
HIRE_WEEK = 12                      # 08-10 開缺，11-02 到職
MENTOR = .4                         # 第一週，帶新人用掉同事 0.4 人；隨新人上手等比例下降


def interview_weeks():
    """招募用掉的同事時間（人週）。每關的小時數是假設，人數來自 candidates.csv。"""
    c = rows("candidates")
    reached = {k: sum(x[k] is not None for x in c) for k in ("phone", "homework", "onsite")}
    turned_in = reached["homework"] - sum(x["outcome"] == "作業題沒有交" for x in c)
    hours = len(c) * .1 + reached["phone"] * .75 + turned_in * 1 + reached["onsite"] * 4 * 2
    return hours / 40, reached


def net(week, ramp):
    """第 week 週這個決定替團隊多出幾個人的產能。"""
    if week < HIRE_WEEK:
        return -HIRING / 6 if week < 6 else 0   # 招募的時間集中在前六週
    out = min(1, (week - HIRE_WEEK) / ramp)
    return out - MENTOR * (1 - out)


def curve(ramp, weeks=78):
    total, positive, paid = 0, None, None
    for w in range(weeks):
        x = net(w, ramp)
        total += x
        if positive is None and w >= HIRE_WEEK and x > 0:
            positive = w
        if paid is None and w >= HIRE_WEEK and total >= 0:
            paid = w
    return positive, paid


HIRING, REACHED = interview_weeks()
if __name__ == "__main__":
    print(f"[招募本身] 84 份履歷、電話 {REACHED['phone']}、作業題 {REACHED['homework']}、面試 {REACHED['onsite']} → 同事花掉約 {HIRING:.1f} 人週")
    day = lambda w: f"{OPEN + timedelta(weeks=w):%Y-%m-%d}"
    print("上手要幾週｜當週開始有正的貢獻｜把投入賺回來｜產能完全補上")
    for r in (8, 16, 26):
        p, q = curve(r)
        print(f"  {r:2d} 週    ｜{day(p)}          ｜{day(q)}    ｜{day(HIRE_WEEK + r)}")
    print("上手 16 週時，每四週的平均淨產能（人）")
    for a in range(0, 32, 4):
        v = sum(net(w, 16) for w in range(a, a + 4)) / 4
        bar = "█" * round(abs(v) * 20)
        print(f"  {day(a)}  {v:+.2f} {'−' if v < 0 else ' '}{bar}")

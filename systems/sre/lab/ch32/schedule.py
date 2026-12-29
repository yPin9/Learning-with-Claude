"""憑證期限一直縮短：手動換一年要幾次，以及自動更新寫死天數會在哪一天失敗。"""
import sys
from datetime import date, timedelta

from srelab.data import rows

# 公開 TLS 憑證的最長期限（CA/B Forum 基準要求 6.3.2）：那一天起簽發的，最長幾天
CAP = [(date.min, 398), (date(2026, 3, 15), 200), (date(2027, 3, 15), 100), (date(2029, 3, 15), 47)]
# Let's Encrypt 預設設定的期限
LE = [(date.min, 90), (date(2027, 2, 10), 64), (date(2028, 2, 16), 45)]
JOB = next(r for r in rows("toil") if r["task"] == "換憑證")
MINUTES, ERROR = int(JOB["minutes_each"]), float(JOB["error_rate"])


def valid(table, day):
    return [n for since, n in table if since <= day][-1]


def renewals(cap, early):
    """每張都提早 early 天換，一年平均要換幾次。"""
    return 365 / (cap - early)


def auto(rule, begin=date(2027, 1, 18), end=date(2028, 12, 31)):
    """從 begin 簽的那一張開始，照 rule(期限) 天後更新。回傳每一次（更新日, 舊憑證還剩幾天）。"""
    out, issued = [], begin
    while True:
        days = valid(LE, issued)
        nxt = issued + timedelta(days=rule(days))
        if nxt > end:
            return out
        out.append((nxt, (issued + timedelta(days=days) - nxt).days))
        issued = nxt


if __name__ == "__main__":
    print(f"[手動換 4 張公開憑證] 每次 {MINUTES} 分鐘、換錯的比例 {ERROR:.0%}（toil.csv）；都提早 14 天換")
    print("  簽發日期         最長  一年幾次  一年幾小時  一次都沒換錯的機率")
    for since, cap in CAP:
        n = 4 * renewals(cap, 14)
        print(f"  {'2026-03-15 前' if since == date.min else str(since) + ' 起'}  {cap:3d}    {n:5.1f}      {n * MINUTES / 60:5.1f}          {(1 - ERROR) ** n:4.0%}")
    print("[閘口那張如果改用公開憑證，晚十天換差多少]")
    for d in (date(2027, 3, 12), date(2027, 3, 22)):
        cap = valid(CAP, d)
        print(f"  {d} 簽的：最長 {cap} 天，最晚用到 {d + timedelta(days=cap)}")
    print("[自動更新 api.kaiyan.example] 2027-01-18 簽的 90 天憑證，之後照 Let's Encrypt 公布的期限")
    worst = {}
    for name, rule in (("每 60 天換一次", lambda n: 60), ("用掉三分之二就換", lambda n: n * 2 // 3)):
        steps = auto(rule)
        worst[name] = min(m for _, m in steps)
        bad = [(d, m) for d, m in steps if m < 0]
        tight = next(((d, m) for d, m in steps if m < 14), None)
        text = f"第一次不到 14 天是 {tight[0]}（剩 {tight[1]} 天）" if tight else f"最少的一次還剩 {worst[name]} 天"
        if bad:
            d, m = bad[0]
            text += f"；第一次過期是 {d + timedelta(days=m)}，要到 {d} 才換，中間 {-m} 天打不開"
        print(f"  {name}：{text}")
    if not worst["每 60 天換一次"] < 0 < worst["用掉三分之二就換"]:
        sys.exit("和預期不同")

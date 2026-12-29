"""INC-10 重算：把 11/12 的逐時事件攤成每分鐘，看隊伍多長、頁面有多舊。
簡化：一小時內平均到達；先到先處理；沒有算排程的 15 分鐘間隔，也沒有算六家物流商輪流拉。"""
import bisect
import sys

sys.path.insert(0, ".")
from sdlab import case, costs, queueing as q
from sdlab.stats import table

PER_MIN = case.importer_rate() * 60


def replay(day, rows=None):
    """回傳 (每分鐘結束時的積壓, 最後一筆還要等幾分鐘, 正在處理的那一筆是幾分鐘前到的)。前一天的積壓一起算進來。"""
    rows = rows or costs.read("hourly.csv")
    keep = [r for r in rows if r["day"] <= day]
    if not any(r["day"] == day for r in keep): raise KeyError(f"沒有 {day} 的資料")
    per_min = [int(r["events"]) / 60 for r in keep for _ in range(60)]
    left = q.backlog(per_min, PER_MIN); arrived = [0.0]
    for x in per_min: arrived.append(arrived[-1] + x)
    n = len(per_min) - 1440; age = []
    for i in range(n, len(per_min)):
        done = arrived[i + 1] - left[i]                       # 到這一分鐘為止處理掉幾筆，第 done 筆就是隊伍最前面
        k = min(bisect.bisect_left(arrived, done - 1e-6), i + 1)
        frac = (done - arrived[k - 1]) / per_min[k - 1]; age.append(max(0.0, i + 1 - (k - 1 + frac)))
    return left[n:], [x / PER_MIN for x in left[n:]], age


def clock(m): return f"{m // 60:02d}:{m % 60:02d}"


def main():
    left, wait, age = replay("2026-11-12")
    hour = {int(r["hour"]): int(r["events"]) for r in costs.read("hourly.csv") if r["day"] == "2026-11-12"}
    print(f"匯入器每秒最多 {case.importer_rate():.0f} 筆。2026-11-12 整天來了 {sum(hour.values()):,} 筆，整天最多能做 {PER_MIN * 1440:,.0f} 筆（{sum(hour.values()) / PER_MIN / 1440:.0%}）")
    rows = []
    for h in range(15, 24):
        m = h * 60 + 59
        rows.append((f"{h}:00–{h}:59", f"{hour[h] / 3600:.0f}", f"{left[m] / 1e4:.1f} 萬", f"{wait[m]:.0f} 分", f"{age[m]:.0f} 分"))
    table(rows, ["時段", "每秒進來", "時段結束時的隊伍", "最後一筆還要等", "頁面內容有多舊"], right=(1, 2, 3, 4))
    late = [m for m, x in enumerate(wait) if x > 60]; a, w = max(range(1440), key=age.__getitem__), max(range(1440), key=wait.__getitem__)
    print(f"第一次超過處理速度 {clock(next(m for m, x in enumerate(left) if x > 0))}；最後一筆要等超過一小時：{clock(late[0])} 到 {clock(late[-1])}，共 {len(late)} 分鐘")
    print(f"隊伍最長在 {clock(w)}（要等 {wait[w]:.0f} 分）；頁面最舊在 {clock(a)}（舊 {age[a]:.0f} 分）")


if __name__ == "__main__": main()

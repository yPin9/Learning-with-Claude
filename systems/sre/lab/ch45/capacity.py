"""可靠性的工作要多少人時？現在有多少？五種組織方案一年後各剩幾件沒做完。

用法：uv run python -m ch45.capacity
資料來自去年的行動項、告警、雜務；標「假設」的請換成你自己的。
"""
from datetime import date

from ch02.text import pad
from srelab.data import rows

WEEK = 40                                              # 一個人一週的工時
ITEM = 3 * 8                                           # 假設：一件行動項平均 3 個工作天
PAGE = 15 / 60                                         # 假設：處理一次呼叫 15 分鐘（Ch 13）
SALARY = 18                                            # 一個人月 18 萬（Ch 3）
TOIL_PLAN = 15 * 8 / 13                                # Ch 42：每季撥 15 天消滅雜務，換算成每週

acts, toil = rows("actions"), rows("toil")
SNAP = date(2027, 3, 1)
WEEKS = (SNAP - date.fromisoformat(min(a["opened"] for a in acts))).days / 7
OPEN = sum(not a["closed"] for a in acts)
NEW = len(acts) / WEEKS                                # 每週新增幾件
DONE = (len(acts) - OPEN) / WEEKS                      # 每週做完幾件
NOW = DONE * ITEM                                      # 現在實際花在行動項上的人時


def hours(kind, word=""):
    return sum(float(t["times_per_week"]) * float(t["minutes_each"]) for t in toil if t["type"] == kind and word in t["task"]) / 60


# 每個方案：第 w 週（從 1 起）有多少人時可以做行動項（now 是現在的量）；一年從別的工作挪走或多花的人月；第二個會的人
PLANS = {
    "維持現狀": (lambda w, now: now, 0, "沒有"),
    "只改名成 SRE 小組": (lambda w, now: now - 5, 0, "沒有"),                             # 假設：別組每週多開 5 小時的單過來
    "一位負責人＋改輪值": (lambda w, now: 0.5 * WEEK + 16 - TOIL_PLAN, 12 * 36 / WEEK, "值班的四人"),   # 負責人半職；當週值班的人留 16 小時
    "招一位 SRE": (lambda w, now: now + (0 if w <= 16 else 16 if w <= 28 else 32) - (TOIL_PLAN if w > 28 else 0), 36 / 52 * 12, "沒有"),   # 假設：16 週找到人、12 週上手
    "抽三人成立小組": (lambda w, now: now if w <= 4 else 3 * 32 - TOIL_PLAN, 48 / 52 * 36, "小組三人"),
}


def run(supply, item=ITEM, weeks=52):
    """回傳 (第幾週清到剩 2 件以下, 一年後剩幾件)。現在的件數與新增速度照資料。"""
    left, clear = float(OPEN), None
    for w in range(1, weeks + 1):
        left = max(0.0, left + NEW - max(0.0, supply(w, DONE * item)) / item)
        if clear is None and left <= 2:
            clear = w
    return clear, left


if __name__ == "__main__":
    pages = [a for a in rows("alerts")]
    per_week = len(pages) / 8
    cpu = hours("toil", "CPU 告警")
    need = [("雜務", hours("toil")), ("值班處理呼叫（扣掉已算在雜務裡的）", per_week * PAGE - cpu),
            ("事故檢討", hours("engineering", "事故檢討")), ("新的行動項", NEW * ITEM)]
    print("[每週需要多少人時]")
    for name, h in need:
        print(f"  {pad(name, 38)} {h:5.1f}")
    total = sum(h for _, h in need)
    print(f"  {pad('合計', 38)} {total:5.1f}　＝ {total / WEEK:.1f} 個人")
    print("\n[行動項的流水帳]")
    print(f"  去年新增 {len(acts)} 件、做完 {len(acts) - OPEN} 件、剩 {OPEN} 件；每週進來 {NEW:.2f}、出去 {DONE:.2f}")
    print(f"  要追平，每週要 {NEW * ITEM:.1f} 人時；現在大約 {NOW:.1f}")
    print("\n[五種方案] 一年後")
    print("  方案                  清到剩 2 件以下  一年後剩幾件  一年用掉人月  第二個會的人")
    for name, (supply, months, second) in PLANS.items():
        clear, left = run(supply)
        print(f"  {pad(name, 22)}{pad(f'第 {clear} 週' if clear else '一年內做不到', 15)}  {left:10.0f}  {months:12.1f}  {second}")
    print("\n[如果一件要的天數猜錯] 一年後剩幾件")
    print("  一件幾天              " + "".join(f"{d:6}" for d in (2, 3, 4, 5)))
    for name in ("一位負責人＋改輪值", "招一位 SRE", "抽三人成立小組"):
        print(f"  {pad(name, 22)}" + "".join(f"{run(PLANS[name][0], d * 8)[1]:6.0f}" for d in (2, 3, 4, 5)))

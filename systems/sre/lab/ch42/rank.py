"""雜務怎麼排：同一份 toil.csv，用四種算法各排一次。標「假設」的請換成自己的。"""
from ch02.text import pad
from ch27.cost import BAD_ONSALE, ONSALES
from srelab.data import rows

HOUR = 180_000 / 160                 # 一人月 18 萬（Ch 3 的假設），以 160 小時計
DAY = 8                              # 開發一天幾小時
UPKEEP = 0.2                         # 假設：每年維護＝開發時間的兩成
SWITCH = 10                          # 假設：每被打斷一次，另外賠掉 10 分鐘找回原本的事
HURT = {"開賣前手動調高機器數": (ONSALES, BAD_ONSALE, "一場開賣事故")}      # 做錯一次的代價，其他項目用「重做一次＋一小時善後」


def load(kind="toil"):
    out = []
    for r in rows("toil"):
        if (r["type"] == "toil") == (kind == "toil"):
            n, m = float(r["times_per_week"]), float(r["minutes_each"])
            out.append({"task": r["task"], "type": r["type"], "who": r["who"], "grows": r["grows_with"], "times": n, "each": m,
                        "hours": n * m / 60, "days": float(r["automation_days"]), "error": float(r["error_rate"])})
    if not out:
        raise SystemExit("toil.csv 沒有這一類的資料")
    return out


def payback(t, switch=0):
    """幾週回本。維護吃掉的時間要先扣；扣完沒剩就永遠不回本。"""
    saved = t["times"] * (t["each"] + switch) / 60 - t["days"] * DAY * UPKEEP / 52
    return t["days"] * DAY / saved if saved > 0 else float("inf")


def mistakes(t):
    """一年做錯幾次、總共賠多少元。"""
    n, each, _ = HURT.get(t["task"], (t["times"] * 52, HOUR * (t["each"] / 60 + 1), ""))
    return n * t["error"], n * t["error"] * each


if __name__ == "__main__":
    T = load()
    total = sum(t["hours"] for t in T)
    print(f"[每週 {total:.1f} 小時，被打斷 {sum(t['times'] for t in T):.0f} 次] 一年約 {total * 52:,.0f} 小時，人力 {total * 52 * HOUR / 10000:,.0f} 萬")
    print("  每週小時  每週次數  回本（週）  算打斷  一年做錯  賠多少    雜務")
    for t in sorted(T, key=lambda t: -t["hours"]):
        n, money = mistakes(t)
        print(f"  {t['hours']:8.1f}  {t['times']:8g}  {payback(t):10.0f}  {payback(t, SWITCH):6.0f}  {n:7.1f} 次  {pad(f'{money / 10000:.1f} 萬', 8, True)}  {t['task']}")
    print("[誰在做]")
    for who, people in (("平台", 4), ("後端", 12), ("值班", 1)):
        mine = [t for t in T if t["who"] == who]
        h = sum(t["hours"] for t in mine)
        print(f"  {who} {people:2} 人：每週 {h:4.1f} 小時、{sum(t['times'] for t in mine):4.1f} 次，平均占每人工時 {h / people / 40:4.1%}")
    print("[不是雜務，不列入排名]")
    for t in load("other"):
        print(f"  {pad(t['type'], 11)}  每週 {t['hours']:.1f} 小時　{t['task']}（{t['who']}）")
    orders = {"照時數": lambda t: -t["hours"], "照回本": payback, "照做錯的代價": lambda t: -mistakes(t)[1]}
    print("[前三名]")
    for name, key in orders.items():
        print(f"  {pad(name, 12)}  " + "、".join(t["task"] for t in sorted(T, key=key)[:3]))

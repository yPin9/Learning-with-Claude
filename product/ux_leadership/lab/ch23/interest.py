"""UX 債的利息：客服帳、使用者帳、沒有紀錄的帳，加上流失的假設情境。資料是合成的，金額是案例設定。"""
import csv
import re
from collections import Counter, defaultdict
from statistics import median

read = lambda f: list(csv.DictReader(open(f, encoding="utf-8")))
BL = {r["id"]: r for r in read("data/backlog.csv")}
T = Counter(r["ux_id"] for r in read("data/support_tickets.csv"))
DEBT = [r["bl"] for r in read("ch23/register.csv")]
DAY, TICKET, MONTHS = 8000, 180, 3
ux = lambda b: BL[b]["ux_ids"].split()
days = lambda b: int(BL[b]["effort_days"])
tickets = lambda b: sum(T[u] for u in ux(b))


def payback(b, m):
    if b == "BL-12": return "不適用（會少收入，見 Ch 20）"
    return f"{days(b) * DAY / m:.0f} 個月" if m else "永遠不會"


if __name__ == "__main__":
    print("[客服帳] 三個月的客服單，換成每月利息")
    print("  項目   本金          單數   每月利息   只靠客服費回本")
    for b in DEBT:
        n = tickets(b)
        m = n * TICKET / MONTHS
        print(f"  {b}  {days(b)} 人日 {days(b) * DAY / 1000:>3.0f}k  {n:>4}   NT${m:>5,.0f}   {payback(b, m)}")
    D, N = sum(map(days, DEBT)), sum(map(tickets, DEBT))
    M = N * TICKET / MONTHS
    print(f"  合計   {D} 人日，NT${D * DAY:,}；{N} 張，每月 NT${M:,.0f}；回本要 {D * DAY / M:.0f} 個月")

    att = defaultdict(list)
    for r in read("data/events.csv"): att[r["attempt"]].append(r)
    print("[使用者帳] 四週的事件：第一次出錯之後，又花了多少時間")
    for code, b in (("E-4012", "BL-02、03"), ("E-4090", "BL-06")):
        g = [a for a in att.values() if next((x["detail"] for x in a if x["event"] == "form_error"), "") == code]
        after = [int(a[-1]["t_seconds"]) - int(next(x["t_seconds"] for x in a if x["event"] == "form_error")) for a in g]
        lost = sum(a[-1]["event"] != "book_success" for a in g)
        print(f"  {code}（{b}）：{len(g)} 次嘗試，重來花掉 {sum(after) / 3600:.1f} 小時，{lost} 次最後沒訂到")
    wipes = sum(x["event"] == "form_error" for a in att.values() for x in a)
    print(f"  每次出錯都清空表單：{wipes} 次")

    silent = [u for b in DEBT + ["BL-10"] for u in ux(b) if not T[u]]
    print(f"[沒有任何客服單的問題] {len(silent)}/18：{'、'.join(sorted(silent))}")

    churn, fee = 6, 12000
    print("[假設情境] 如果流失的租戶裡，有某個比例是 UX 造成、而且修好就會留下（目前沒有證據）")
    for p in (0, .02, .05, .10, .25):
        rev = churn * p * fee * sum(range(1, 13))
        print(f"  {p:>4.0%}：每月留住 {churn * p:.1f} 家，十二個月累計少流失月費 NT${rev:>9,.0f}；加上客服費 NT${rev + 12 * M:>9,.0f}，本金 NT${D * DAY:,}")
    print(f"  要在十二個月內打平本金，這個比例至少要 {(D * DAY - 12 * M) / (churn * fee * 78):.1%}")

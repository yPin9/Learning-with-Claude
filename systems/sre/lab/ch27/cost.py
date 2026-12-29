"""為了可靠性多付多少錢，以及三種準備容量的方法各花多少、各賭什麼。標「假設」的請換成自己的。"""
from ch02.text import pad
from ch03.worth_it import FEE, LOST, PER_CLIENT
from ch27.plan import NOW, PEAK, PER_MACHINE, RETRY, machines
from srelab.data import rows

COST = {r["item"]: int(r["monthly_ntd"]) for r in rows("costs")}
FLEET = COST["訂單與座位服務的機器"]
MACHINE = FLEET / sum(NOW.values())              # 一台一個月
HOUR = MACHINE / 730
IDLE = 1 - 0.18                                  # 平日用量約 18%
ONSALES, HOURS = 60, 4                           # 一年 60 場大型開賣；每場調高 4 小時（假設）
MANUAL = float(next(r["error_rate"] for r in rows("toil") if r["task"] == "開賣前手動調高機器數"))
CHECKED = 0.002                                  # 假設：自動調高，加上前一天與開賣前一小時各檢查一次之後的失誤率
BAD_ONSALE = LOST["INC-25"] * FEE * 0.3 + PER_CLIENT       # Ch 3 的「損失中」：七成的人會回來買、流失一家


def w(x):
    return f"{x / 10000:,.1f} 萬"


def fleet(need, **kw):
    return sum(machines(need, p, **kw)[1] for p in PER_MACHINE.values())


if __name__ == "__main__":
    total = sum(COST.values())
    parts = [("訂單與座位服務平日閒著的部分（82%）", FLEET * IDLE), ("可觀測性：日誌、指標、追蹤", sum(COST[k] for k in ("日誌", "指標", "追蹤"))),
             ("資料庫的複本（假設占那一行的一半）", COST["資料庫（主要＋一份複本）"] / 2), ("離線驗票的平板與網路", COST["離線驗票用的平板與網路"]),
             ("備份與物件儲存", COST["備份與物件儲存"])]
    print(f"[每月 {w(total)}裡，為了可靠性付的]")
    for name, x in parts:
        print(f"  {pad(w(x), 9, True)}  {x / total:4.0%}  {name}")
    s = sum(x for _, x in parts)
    print(f"  {pad(w(s), 9, True)}  {s / total:4.0%}  合計")

    big, small = fleet(PEAK * RETRY, zones=3, lose_zone=True), fleet(18, zones=3, lose_zone=True)
    extra = (big - small) * HOUR * HOURS * ONSALES
    print(f"[訂單與座位服務，一年的錢] 一台每月 {MACHINE:,.0f} 元，一小時約 {HOUR:.0f} 元；分在 3 區")
    plans = [
        (f"照現在：{sum(NOW.values())} 台常駐，2 區", FLEET * 12, None, "開賣時少一區就不夠"),
        (f"{big} 台常駐", big * MACHINE * 12, 0.0, "少一區仍夠"),
        (f"平常 {small} 台，開賣前手動調到 {big} 台", small * MACHINE * 12 + extra, MANUAL, "忘記調的那一場"),
        (f"同上，自動調高＋兩次檢查", small * MACHINE * 12 + extra, CHECKED, "檢查本身壞掉"),
    ]
    print("  機器費用  忘記調高：一年幾場  預期損失  兩者合計  做法／在賭什麼")
    for name, money, miss, bet in plans:
        if miss is None:
            print(f"  {pad(w(money), 8, True)}  {pad('不適用', 18, True)}  {pad('沒有算', 8, True)}  {pad('—', 8, True)}  {name}／{bet}")
            continue
        n = miss * ONSALES
        print(f"  {pad(w(money), 8, True)}  {n:18.2f}  {pad(w(n * BAD_ONSALE), 8, True)}  {pad(w(money + n * BAD_ONSALE), 8, True)}  {name}／{bet}")
    print(f"  忘記調高的那一場，損失用 Ch 3 的「損失中」：{w(BAD_ONSALE)}。調高的機器費一整年只有 {w(extra)}")
    print(f"  打平點：失誤率低於 {(big * MACHINE * 12 - small * MACHINE * 12 - extra) / BAD_ONSALE / ONSALES:.1%}，預先調高才比常駐划算")

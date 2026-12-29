"""四種策略一年多花多少、擋掉多少。機率不知道，就反過來問：多久發生一次以上才划算。標「假設」的請換掉。"""
from ch02.text import pad
from ch03.worth_it import COST, FEE, MAN_MONTH, PER_CLIENT, REGION_ORDERS, SECOND, YEARS, w
from ch34.rto import READY, path

BACK = 0.7                                          # 假設：買不到的人有七成之後回來買
OUTAGE = 6                                          # 假設：區域停六小時後自己回來（沿用 Ch 3）
GONE = 90                                           # 假設：資料全部救不回來，流失一半的主辦單位
STORE, DB, APP = COST["備份與物件儲存"], COST["資料庫（主要＋一份複本）"], COST["訂單與座位服務的機器"]
RESTORE = path(1, READY)[0] / 60                    # 新區域先準備好，還原仍然不順的時間
DECIDE = 70 / 60                                    # 發現 48 分＋決定 22 分，見 rto.py 的「最慢」

# 名稱: (人月, 每月多付, 停幾小時, 弄丟幾小時)。人月與後兩欄是假設，除非另外註明
PLANS = {
    "現在這樣": (0, 0, None, None),
    "備份放到別的帳號與區域": (2, STORE, RESTORE, 24),
    "同上，再加上連續日誌": (3, STORE + 5_000, RESTORE, 0.1),
    "導航燈：資料一直抄過去，機器關著": (8, STORE + 5_000 + DB / 2, DECIDE + 2, 0.1),
    "暖待命：小份的一直開著": (12, STORE + 5_000 + DB / 2 + APP * 0.3, DECIDE + 0.5, 0.1),
    "雙活：兩邊都在賣": (18, STORE + 5_000 + SECOND, 0.1, 0.1),
}


def yearly(k):
    mm, monthly, _, _ = PLANS[k]
    return mm * MAN_MONTH / YEARS + monthly * 12


def loss(k, gone, churn):
    """一次事故的損失。churn＝每停、或每弄丟六小時的資料，流失幾家（假設）。"""
    _, _, down, lost = PLANS[k]
    if gone and down is None:
        return GONE * PER_CLIENT
    if not gone:                                    # 區域會回來：等它回來也是一種選擇，資料都還在
        down, lost = min(OUTAGE, OUTAGE if down is None else down), 0
    return down / OUTAGE * REGION_ORDERS * FEE * (1 - BACK) + (down + lost) / OUTAGE * churn * PER_CLIENT


def every(k, prev, gone, churn):
    """和前一種相比，至少幾年發生一次，多花的錢才划算。"""
    saved = loss(prev, gone, churn) - loss(k, gone, churn)
    return saved / (yearly(k) - yearly(prev)) if saved > 0 else None


if __name__ == "__main__":
    print("[四種策略] 每一種都包含前一種；停多久含發現與決定（雙活假設自動切換）")
    print("  " + pad("", 34) + pad("一年多花", 11) + pad("停多久", 12) + "最多弄丟")
    for k, (_, _, down, lost) in PLANS.items():
        t = "—" if down is None else f"{down:.1f} 小時"
        print("  " + pad(k, 34) + pad(w(yearly(k)), 11) + pad(t, 12) + ("全部" if lost is None else f"{lost} 小時" if lost > 1 else "幾分鐘"))
    names = list(PLANS)
    for gone, title in ((False, f"區域停 {OUTAGE} 小時，之後自己回來"), (True, "區域或帳號裡的東西，永遠回不來")):
        print(f"[{title}] 和上一列相比，至少多久發生一次才划算")
        print("  " + pad("", 34) + "".join(pad(f"每六小時流失 {c} 家", 22) for c in (1, 3)).rstrip())
        for prev, k in zip(names, names[1:]):
            cells = [every(k, prev, gone, c) for c in (1, 3)]
            print("  " + pad(k, 34) + "".join(pad("沒有幫助" if x is None else f"{x:,.0f} 年一次" if x >= 1.5 else f"一年 {1 / x:.1f} 次", 22) for x in cells).rstrip())
    first = names[1]
    print("[流失幾家也不確定] 資料全沒了，只流失這麼多家時，第一步還划算嗎")
    for g in (90, 30, 10):
        saved = g * PER_CLIENT - loss(first, True, 1)
        print(f"  流失 {g} 家：{saved / yearly(first):.0f} 年內會發生一次就划算")

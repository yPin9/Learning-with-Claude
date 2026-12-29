"""再可靠一點，值不值得？三步投資 × 三組假設。標「假設」的數字都是本課自訂的，請換成你自己的。"""
from statistics import median

from ch02.text import pad
from srelab.data import rows

FEE, GMV = 124, 2760                  # 一筆訂單的平台費與票款（元）
REVENUE, CLIENTS = 160_000_000, 180   # 年營收、主辦單位家數
PER_CLIENT = REVENUE / CLIENTS        # 平均一家一年帶來的平台費
MAN_MONTH, YEARS = 180_000, 3         # 假設：一個工程人月的公司成本；一次性投入分三年攤
COST = {r["item"]: int(r["monthly_ntd"]) for r in rows("costs")}
SECOND = COST["訂單與座位服務的機器"] + COST["資料庫（主要＋一份複本）"]

# 名稱: (做什麼, 人月（假設）, 每月多付, 防住哪幾起, 一年幾次會讓主辦單位生氣的大事故)
STEPS = {
    "甲": ("守住開賣：排程避開中午、限制重試與隊伍、開賣前壓測", 4, 5_000, ("INC-07", "INC-13", "INC-25"), 3),
    "乙": ("拆掉單點：第二家金流、設定與開關小量放行、自動退版", 10, 30_000, ("INC-03", "INC-12", "INC-19", "INC-21", "INC-24"), 1),
    "丙": ("第二個區域：訂單的機器與資料庫照抄一份", 18, SECOND, (), 0.2),
}
# 名稱: (買不到的人之後仍在開演買到的比例, 每次大事故流失幾家主辦單位)。都是假設
VIEWS = {"損失小": (0.9, 0), "損失中": (0.7, 1), "損失大": (0.4, 3)}
LOST = {r["id"]: int(r["lost_orders"]) for r in rows("incidents")}
TICKETS, PER_ORDER, ONSALES = 3_100_000, 2.4, 60
# 假設：區域中斷五年一次、一次六小時。少成交＝平常六小時的訂單＋剛好蓋到開賣的機率×一場開賣少掉的訂單
REGION_ORDERS = TICKETS / PER_ORDER / 365 / 4 + ONSALES / 365 / 4 * LOST["INC-25"]


def yearly_cost(k):
    _, mm, monthly, _, _ = STEPS[k]
    return mm * MAN_MONTH / YEARS + monthly * 12


def orders_saved(k):
    return REGION_ORDERS * STEPS[k][4] if k == "丙" else sum(LOST[i] for i in STEPS[k][3])


def benefit(k, back, churn):
    return orders_saved(k) * FEE * (1 - back) + STEPS[k][4] * churn * PER_CLIENT


def even(k, back):
    """要打平，每次大事故得流失幾家。"""
    return (yearly_cost(k) - orders_saved(k) * FEE * (1 - back)) / (STEPS[k][4] * PER_CLIENT)


def reach():
    """把去年的紀錄拿來重算：如果那些事故沒有發生，全年成功率會是多少。"""
    m = [(int(r["total"]), int(r["bad"])) for r in rows("months") if r["journey"] == "checkout"]
    rate = median(b / t for t, b in m)                                    # 平常月份的失敗率
    total = sum(t for t, _ in m)
    now = 1 - sum(b for _, b in m) / total
    no_onsale = 1 - sum(b if b / t < 0.05 else t * rate for t, b in m) / total
    return now, no_onsale, 1 - min(b / t for t, b in m)


def w(x):
    return f"{x / 10000:,.0f} 萬"


if __name__ == "__main__":
    n = LOST["INC-25"]
    print(f"[INC-25 損失多少] 少成交 {n:,} 筆")
    print(f"  用票款算 {w(n * GMV)}；用平台費算 {w(n * FEE)}；如果九成的人後來仍買到，平台費損失 {w(n * FEE * 0.1)}")
    print(f"  流失一家主辦單位，一年少 {w(PER_CLIENT)}")
    print("[SRE 書的簡化算法] 年營收 × 可用率的差")
    for a, b in ((0.995, 0.999), (0.999, 0.9995), (0.9995, 0.9999)):
        print(f"  {a:.2%} → {b:.2%}：一年最多值 {w(REVENUE * (b - a))}")
    now, onsale, best = reach()
    print("[去年的訂單旅程，重算]")
    print(f"  實際 {now:.1%}；三次開賣事故都沒發生 {onsale:.2%}；每個月都像最好的那個月 {best:.2%}")
    print("[三步投資] 一次性投入分三年攤")
    prev = None
    for k, (what, mm, monthly, inc, _) in STEPS.items():
        c = yearly_cost(k)
        print(f"  {k}　{what}")
        print(f"      {mm} 人月＋每月 {monthly:,} → 一年 {w(c)}" + (f"，是上一步的 {c / prev:.1f} 倍" if prev else "")
              + f"；去年會防住 {len(inc)} 起、{sum(LOST[i] for i in inc):,} 筆")
        prev = c
    print("[值不值得] 一年省下的損失減掉一年的成本")
    print("  " + pad("假設", 34) + "".join(pad(k, 10, True) for k in STEPS))
    for name, (back, churn) in VIEWS.items():
        print("  " + pad(f"{name}：{back:.0%} 會回來買、流失 {churn} 家", 34)
              + "".join(pad(f"{(benefit(k, back, churn) - yearly_cost(k)) / 10000:+,.0f} 萬", 10, True) for k in STEPS))
    print("[要打平，每次大事故得流失幾家主辦單位] 七成的人會回來買")
    for k in STEPS:
        e = even(k, 0.7)
        print(f"  {k}　" + ("一家都不流失也划算" if e <= 0 else f"{e:.1f} 家"))
    print(f"  丙的假設：區域中斷五年一次、每次六小時，平均少成交 {REGION_ORDERS:,.0f} 筆")

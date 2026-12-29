"""六月檔期再塞一次要賠多少？不給一個數字，給低、中、高三種，並列出每一格的來歷。
只算每年都會重來的錢；商譽、加班、上新聞沒有算。店家流失沒有人查過，單獨列成一行。"""
import sys

sys.path.insert(0, ".")
from ch13.split import june, minutes, run, stage, SYNC
from ch06 import burst
from sdlab import case, costs
from sdlab.stats import table

DAY, TICKET = case.PERSON_DAY, case.TICKET_COST
INC = {r["id"]: r for r in costs.read("incidents.csv")}
SPLIT_DAYS, KEEP_DAYS = 8, 4                          # 建置；之後每年照顧（Ch 31 的假設）
REWRITE_DAYS = next(int(o["setup_days"]) for o in costs.read("vendors.csv") if "自" in o["option"])
STORE = case.REVENUE_PER_MONTH / case.TENANTS                                    # 一家店平均月費
KEEP = STORE - case.PARCELS_PER_MONTH / case.TENANTS * costs.cost_per_parcel()["marginal"]   # 扣掉會跟著少的通知與雲端

# (情況, 客服單, 離開的店家, 依據)
CASES = [("低", int(INC["INC-05"]["tickets"]), 0, "去年六月那次（INC-05）；離開先算 0，沒有人查過"),
         ("中", int(INC["INC-10"]["tickets"]), 2, "去年十一月那次（INC-10）；2 家是猜的"),
         ("高", int(INC["INC-10"]["tickets"]) * 3, 12, "大象同一天進來，客服單三倍；1% 店家離開。兩個都是猜的")]


def loss(tickets, stores, months=12): return tickets * TICKET, stores * KEEP * months


def three(low, mid, high):
    """三點估計（PERT）：中間那個算四份。回傳單一數字，正文會說它為什麼危險。"""
    return (low + 4 * mid + high) / 6


def delays():
    """不動、拆開（各一個程式）、拆開再各開三個，通知最多晚幾分鐘。重寫通知服務不會改變這三個數字。"""
    out = []
    for name, flow in (("自己的檔期（照去年 11 月）", minutes([int(r["events"]) for r in burst.november()])), ("大象同一天進來", minutes(june()))):
        out.append((name, max(stage(flow, lambda i: SYNC)[1]), run(flow, 1, 1)[2], run(flow, 3, 3)[2]))
    return out


def main():
    print(f"[一家店離開] 月費 {STORE:,.0f}，扣掉跟著少的成本剩 {KEEP:,.0f}；一年 {KEEP * 12:,.0f} 元")
    rows = []
    for n, t, s, why in CASES: a, b = loss(t, s); rows.append((n, f"{t:,}", f"{a / 1e4:.1f}", s, f"{b / 1e4:.1f}", f"{(a + b) / 1e4:.0f}", why))
    print("[塞一次的損失] 萬元"); table(rows, ["情況", "客服單", "客服費", "離開店家", "少收一年", "合計", "依據"], right=range(1, 6))
    cost = [(n, d, d * DAY / 1e4) for n, d in (("只拆開", SPLIT_DAYS), ("每年照顧它", KEEP_DAYS), ("另外自建通知服務", REWRITE_DAYS))]
    print("[要花的] " + "；".join(f"{n} {d} 人日＝{m:.1f} 萬" for n, d, m in cost))
    a, b, c = (sum(loss(t, s)) / 1e4 for _, t, s, _ in CASES); mid = three(a, b, c)
    print(f"[壓成一個數字] 三點估計 {mid:.0f} 萬；其中高的那一端貢獻 {c / 6 / mid:.0%}")
    first = (SPLIT_DAYS + KEEP_DAYS) * DAY; both = CASES[0][1] + CASES[1][1]
    print(f"[不靠猜的部分] 去年兩次檔期 {both:,} 張單，{both * TICKET / 1e4:.1f} 萬；拆開第一年 {first / 1e4:.1f} 萬，少 {first / TICKET:,.0f} 張就回本")
    print(f"[同一把尺量自建] 光建置就要少 {REWRITE_DAYS * DAY / TICKET:,.0f} 張")
    print("[通知最多晚幾分鐘]"); table([(n, f"{x:.0f}", f"{y:.0f}", f"{z:.0f}") for n, x, y, z in delays()], ["", "不動", "第一步：拆開", "第二步：多開幾個程式"], right=(1, 2, 3))
    e = case.ELEPHANT; rev = e["parcels_per_month"] * e["price_per_parcel"]; var = e["parcels_per_month"] * (3 * case.notice_cost(e["sms_share"]) + costs.cost_per_parcel()["cloud_variable"])
    print(f"[拿來嚇人的數字] 「失去大象，每月少 {rev / 1e4:.0f} 萬營收」；照附件原文，只算通知與雲端變動，服務它要 {var / 1e4:.1f} 萬，每月 {(rev - var) / 1e4:+.1f} 萬")


if __name__ == "__main__": main()

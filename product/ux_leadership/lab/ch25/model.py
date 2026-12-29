"""表單組合（BL-02＋BL-03＋BL-07）第一年的帳。標「假設」的範圍都要換成你自己的。單位 NT$。"""
import csv
import numpy as np

DAY, FEE, TICKET, LOST = 8_000, 12_000, 180, 6           # 案例設定：工程人日、租戶月費、客服單成本、每月流失家數
B = {r["id"]: r for r in csv.DictReader(open("data/backlog.csv", encoding="utf-8"))}
UX = [r["ux_id"] for r in csv.DictReader(open("data/support_tickets.csv", encoding="utf-8")) if r["ux_id"] != "NA"]
BUNDLE = ("BL-02", "BL-03", "BL-07")
ENG = sum(float(B[k]["effort_days"]) for k in BUNDLE)
ids = {u for k in BUNDLE for u in B[k]["ux_ids"].split()}
TICKETS = sum(u in ids for u in UX) / 3                  # 每月相關客服單（三個月的資料）


def ab():
    """A/B 測試裡，失敗的嘗試少了幾成：(區間下緣, 中間值)。算法同 ch19/analyze.py 的 delta method。"""
    R = list(csv.DictReader(open("data/ab_booking_form.csv", encoding="utf-8")))
    def one(g):
        a, s = np.array([[int(r["attempts"]), int(r["successes"])] for r in R if r["group"] == g]).T
        p = s.sum() / a.sum()
        return p, np.sum((s - p * a) ** 2) / (len(a) - 1) * len(a) / a.sum() ** 2
    (c, vc), (v, vv) = one("control"), one("variant")
    return (v - c - 1.96 * (vc + vv) ** 0.5) / (1 - c), (v - c) / (1 - c), v - c - 1.96 * (vc + vv) ** 0.5


LOW, MID, LOW_PP = ab()
P = {                                                    # 參數: (低, 高, 說明)
    "overrun": (1.0, 1.8, "開發工期是估計的幾倍（假設）"),
    "other": (6, 14, "設計、測試、重跑實驗的人日（假設）"),
    "tickets": (0.2, 0.7, "相關客服單少掉幾成（假設）"),
    "share": (0.0, 0.2, "流失裡有幾成和訂房難用有關（沒有資料）"),
    "fixed": (LOW, 0.30, "這個組合解掉其中幾成（下緣來自 A/B）"),
    "margin": (0.60, 0.85, "毛利率（假設）"),
    "delay": (1, 4, "幾個月後才全面上線（假設）"),
}


def months_paid(m):
    """上線後 m 個月、每個月留住一家，合計收到幾個月的月費。留下來的人之後照樣每月流失 1.5%。"""
    r = 1 - 0.015
    return (m - r * (1 - r ** m) / (1 - r)) / (1 - r)


def net(x, horizon=12):
    """回傳 (花掉的, 省下的客服成本, 留住租戶的毛利)。"""
    m = horizon - x["delay"]
    cost = (ENG * x["overrun"] + x["other"]) * DAY
    tickets = TICKETS * TICKET * x["tickets"] * m
    churn = LOST * x["share"] * x["fixed"] * FEE * months_paid(m) * x["margin"]
    return cost, tickets, churn


MIDS = {k: (a + b) / 2 for k, (a, b, _) in P.items()}


def draw(n=100_000, seed=25):
    rng = np.random.default_rng(seed)
    return {k: rng.uniform(a, b, n) for k, (a, b, _) in P.items()}

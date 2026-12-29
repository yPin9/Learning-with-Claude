"""方案份額模擬：先拿已經發生的事對答案，再問 AI 加購 200 元；加一個競品；最後示範「一模一樣的方案」會騙過模型。"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch07")]
import numpy as np
from pslib import data, pricing
from pslib.fmt import pct, table
from stores import live


def plan(price, sched="手動", att=False, coach=False):
    if not 690 <= price <= 1890: raise ValueError(f"{price} 元不在問卷問過的 690–1,890 之間，模型沒有看過這種價格")
    return [price / 100, sched == "範本", sched == "AI 草稿", att, coach, 0]


def share(b, *plans, none=True):
    """每個方案被選的比例；最後一個是「都不要」（none=False 就不給這個選項）。"""
    if not plans: raise ValueError("沒有方案")
    return pricing.mnl_prob(np.array([[*plans, *([[0, 0, 0, 0, 0, 1]] if none else [])]], float), b)[0]


if __name__ == "__main__":
    C = pricing.conjoint(); B = {s: pricing.mnl_fit(C[C.segment == s])[0] for s in data.SEGMENTS}; L = live(); base = {"單店": (890, "手動"), "多店": (1490, "範本"), "連鎖": (1200, "範本"), "診所": (1490, "範本")}
    print("[先對答案一] 已經決定要買的人裡，選標準（1,490）而不選入門（890）的"); rows = []
    for s in ("單店", "多店", "診所"): rows.append([s, pct(share(B[s], plan(890), plan(1490, "範本"), none=False)[1], 0), pct((L[L.segment == s].plan == "標準").mean(), 0)])
    table(rows, ["", "模型猜", "實際"])
    print("[先對答案二] 每店多 300 元加購出勤"); rows, k = [], {}
    for s in data.SEGMENTS:
        p, h = base[s]; m = share(B[s], plan(p, h), plan(p + 300, h, True), none=False)[1]; a = L[L.segment == s].att.mean(); k[s] = a / m; rows.append([s, pct(m, 0), pct(a, 0), f"{a / m:.2f}"])
    table(rows, ["", "模型猜會買", "實際有買", "實際÷模型"])
    u = data.load("ai_usage"); u = set(u[u.month == data.LAST].customer_id); print("[免費的時候有多少人在用 AI 草稿] 2026-12：" + "、".join(f"{s} {pct(g.index.isin(u).mean(), 0)}" for s in data.SEGMENTS for g in [L[L.segment == s]]))
    b = B["連鎖"]; print("[連鎖的 AI 加購] 已經有範本，每店多付多少的時候有幾成會買"); rows = []
    for f in (100, 200, 300, 400): m = share(b, plan(1200, "範本", coach=True), plan(1200 + f, "AI 草稿", coach=True), none=False)[1]; wrong = share(b, plan(1200, coach=True), plan(1200 + f, "AI 草稿", coach=True), none=False)[1]; rows.append([f"{f} 元", pct(wrong, 0), pct(m, 0), pct(m * k["連鎖"], 0)])
    table(rows, ["", "拿手動當基準（錯）", "拿範本當基準", "再乘上出勤的落差"])
    us, rival = plan(1200, "範本", coach=True), plan(990, "範本"); print("[連鎖，加進一個競品] 假設競品 990 元、有範本、沒有專人導入"); rows = []
    for n, x in (("我們 1,200", us), ("我們降到 1,000", plan(1000, "範本", coach=True)), ("我們 1,200 加出勤", plan(1200, "範本", True, True))): v = share(b, x, rival); rows.append([n, *[pct(i, 0) for i in v]])
    table(rows, ["", "我們", "競品", "都不要"])
    one, two, three = share(b, us, rival), share(b, us, rival, rival), share(b, us, rival, us); print("[多一個一模一樣的方案] 連鎖")
    table([["原本", pct(one[0], 0), pct(one[1], 0), pct(one[2], 0)], ["競品換個名字再上架一次", pct(two[0], 0), pct(two[1] + two[2], 0), pct(two[3], 0)], ["我們把同一個方案列兩次", pct(three[0] + three[2], 0), pct(three[1], 0), pct(three[3], 0)]], ["", "我們合計", "競品合計", "都不要"])
    try: plan(490)
    except ValueError as e: print(f"[邊界] {e}")

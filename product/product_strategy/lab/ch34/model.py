"""2027 年的現金模型。共用函式；第 35 章也可以用。金額單位是元，參數可以是一個數字或一整排抽樣。"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / "ch32")]
import numpy as np
import ledger as L

DEC, WAN, FLOOR = L.DEC, 1e4, 3_000_000                          # 紅線 300 萬（第 32 章）
F = L.fin.iloc[-1]; CASH = float(F.cash_end)
AI = 78_983.0; VAR = .035 + .022                                 # 十二月模型成本（第 22 章）；主機與手續費隨月費變動的比例
STAFF_UP = 28_100.0                                              # 研發、管理、客服在 2026 年每個月平均增加的錢（調薪與補人）
# 參數：（壞的那一端, 中間, 好的那一端）；依據見 assumptions.py 與正文
P = {
    "每月新增月費": (70_000, 100_000, 130_000),
    "月繳客戶每月流失": (.034, .026, .018),
    "年繳續約率": (.82, .92, .96),
    "加店與加購": (15_000, 29_000, 39_000),
    "新客付年繳的比例": (.30, .42, .50),
    "費用增加的速度": (1.5, 1.0, 0.0),
    "AI 模型成本倍數": (3.0, 1.5, 1.0),
    "投資的額外現金": (3_650_000, 1_800_000, 1_800_000),
}
BASE = {k: v[1] for k, v in P.items()}
SPEND = np.array([.10, .10, .13, .13, .13, .08, .08, .08, .08, .09, 0, 0])      # 額外現金花在哪幾個月（示範）


def state(j=DEC):
    """第 j 個月底的起點：現金、月繳月費、每個日曆月要續約的年繳月費、當月費用。活動客戶只存在於 2026-12。"""
    f = L.fin.iloc[j]; ren = np.zeros(13); lv = L.mrr.iloc[:, j]
    for i in L.ANNUAL:
        if lv[i] > 0: ren[int(L.cust.start_month[i][5:])] += lv[i]
    camp = L.BASE if j == DEC else 0.0; ai = AI if j == DEC else 0.0
    return dict(cash=float(f.cash_end), ren=ren, mon=float(f.mrr) - ren.sum() - camp, camp=camp, ai=ai, jobs=float(f.jobs_revenue), sm=float(f.sales_marketing), fixed=float(f.support + f.rd + f.admin))


NOW = state()


def run(p, months=12, chain_loss=(), extra=None, again=False, s=NOW):
    """回傳每月月底現金（月份 × 抽樣）。chain_loss：[(第幾個月, 走掉的月費, 當月本來要付的年費), ...]；extra：每月另外多出或少掉的現金。"""
    miss = set(P) - set(p)
    if miss: raise ValueError(f"少了參數：{miss}")
    q = {k: np.asarray(v, float) for k, v in p.items()}; mon = np.asarray(s["mon"]) + 0.0; REN = s["ren"]; yearly = REN.sum(); bal = np.asarray(s["cash"]) + 0.0; out = []; camp = 0.0
    for t in range(months):
        cal = t % 12 + 1; mon = mon * (1 - q["月繳客戶每月流失"]) + q["每月新增月費"] * (1 - q["新客付年繳的比例"]) + q["加店與加購"]
        new_y = q["每月新增月費"] * q["新客付年繳的比例"]; keep = q["年繳續約率"]
        if t == 10: camp = s["camp"] * (1 - q["月繳客戶每月流失"]) ** 10                    # 十一月起，活動客戶重新開始付錢
        if t > 10: camp = camp * (1 - q["月繳客戶每月流失"])
        c = mon + camp + REN[cal] * 12 * keep + new_y * 12 + s["jobs"] - 1_500 * (t + 1)
        yearly = yearly - REN[cal] * (1 - keep) + new_y; ai = s["ai"] * (1 + (q["AI 模型成本倍數"] - 1) * (t + 1) / 12)
        for when, lost, due in chain_loss:
            if t == when: c = c - due; yearly = yearly - lost
        mrr = mon + yearly + (camp if t >= 10 else s["camp"])
        cost = s["fixed"] + s["sm"] + STAFF_UP * q["費用增加的速度"] * (t + 1) + 48_000 + VAR * mrr + ai
        bal = bal + c - cost - q["投資的額外現金"] * (SPEND[t] if t < 12 else 0) + (0 if extra is None else extra[t])
        if again and t == 10: bal = bal + L.PREPAY - L.BASE
        if again and t > 10: bal = bal - L.BASE
        out.append(bal)
    return np.array(out)


def end(p): return run(p)[11]


def first(path, level):
    """第一個跌破 level 的月份。"""
    hit = np.where(np.asarray(path) < level)[0]; return f"2027-{hit[0] + 1:02d}" if len(hit) and hit[0] < 12 else f"{2027 + hit[0] // 12}-{hit[0] % 12 + 1:02d}" if len(hit) else "期間內沒有"

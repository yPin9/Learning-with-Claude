"""連鎖的 AI 助理從免費改成加購（每店 200 元含 60 份，超過每份 5 元，2027-05-01 起）：四種遷移方案 12 個月的收支。
反應（買、停用、離開公司）是假設的範圍，不是預測。"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch07")]
from pslib import data, unit
from pslib.fmt import pct, table
from stores import live

START, H, NEW = 5, 12, 32 / 12                                 # 五月開始收；看 2027-05～2028-04；每月新簽連鎖家數照 2026 年
CASES = {"好": (.7, 0.0), "中": (.5, .03), "壞": (.3, .10)}     # (願意買的比例, 因此整家離開的比例)，其餘停用 AI


def users():
    """有用 AI 的連鎖：新增的帳單、模型成本、貢獻毛利、下次續約是五月之後第幾個月。"""
    L = live(); u = data.load("ai_usage"); u = u[u.month == data.LAST].set_index("customer_id"); c = L[(L.segment == "連鎖") & L.index.isin(u.index)].copy()
    if c.empty: raise ValueError("沒有用 AI 的連鎖客戶")
    c["draft"] = u.requests; c["cost"] = data.ai_cost(u); c["bill"] = 200 * c.now + 5 * (c.draft - 60 * c.now).clip(lower=0); c["gm"] = [unit.margin(x, "連鎖") for x in c.mrr]
    c["renew"] = c.start_month.str[5:].astype(int); c["wait"] = [0 if b == "月繳" else (m - START) % 12 for b, m in zip(c.billing, c.renew)]
    return c


def starts(c, plan):
    """每家客戶從第幾個月開始看到新價（0＝五月）；看不到就給 H。"""
    if plan == "全部": return c.wait * 0
    if plan == "永久": return c.wait * 0 + H
    w = c.wait.copy()
    if plan == "寫明": w[(c.billing == "年繳") & (c.renew < START)] = 0    # 一到四月續約時，合約已經寫好五月起收費
    return w


def path(c, w, buy, leave, k=1.0):
    """每月比「什麼都不做」多多少（元）。k：離開的比例乘幾倍。"""
    fee, out = (c.bill * (1 - data.PAY_RATE)), []
    for t in range(H):
        on = w <= t; q = min(1, leave * k); b = buy * (1 - q)
        old = (b * fee + (1 - b) * c.cost - q * c.gm)[on].sum()       # 買的付錢；停用和離開的省下模型成本；離開的連本來的毛利一起沒了
        out.append(old + NEW * (t + 1) * len(c) / 63 * buy * (12 * 200 * (1 - data.PAY_RATE)))    # 新客平均 12 店，沒有舊價可以比
    return out


if __name__ == "__main__":
    c = users(); up = c.bill / c.mrr; print(f"[在客戶眼裡] {len(c)} 家連鎖的帳單會多：中位數 {pct(up.median())}、最多 {pct(up.max(), 0)}（{up.idxmax()} 號）、超過兩成的 {(up > .2).sum()} 家")
    y = c[c.billing == "年繳"]; q1 = y[y.renew < START]; print(f"  年約 {len(y)} 家，其中 {len(q1)} 家在 2027 年 1～4 月續約，月費合計 {q1.mrr.sum():,.0f} 元")
    plans = [("一 五月一日全部改", "全部", 2.0), ("二 新客先改，舊客到續約才改", "續約", 1.0), ("三 同上，一到四月的續約單先寫明", "寫明", 1.0), ("四 新客收費，舊客永久免費", "永久", 1.0)]
    print("[舊客看到新價的家數] 從五月起"); table([[n, *[int((starts(c, p) <= t).sum()) for t in (0, 3, 6, 9, 11)]] for n, p, _ in plans], ["", "5 月", "8 月", "11 月", "2 月", "4 月"])
    print("[12 個月合計，比什麼都不做多多少] 萬元；方案一毀約，假設離開的比例加倍"); rows = []
    for n, p, k in plans: rows.append([n, *[f"{sum(path(c, starts(c, p), *v, k)) / 1e4:+,.0f}" for v in CASES.values()]])
    table(rows, ["", *[f"{k}（買 {b:.0%}、走 {q:.0%}）" for k, (b, q) in CASES.items()]])
    print("[方案三，每月多多少] 萬元"); table([[k, *[f"{path(c, starts(c, '寫明'), *v)[t] / 1e4:+.1f}" for t in (0, 3, 6, 9, 11)]] for k, v in CASES.items()], ["", "5 月", "8 月", "11 月", "2 月", "4 月"])
    lo, hi = 0.0, 1.0
    for _ in range(40):
        m = (lo + hi) / 2; lo, hi = (m, hi) if sum(path(c, starts(c, "寫明"), .5, m)) > 0 else (lo, m)
    print(f"  方案三、一半的人買：離開超過 {pct(lo)}（{len(c)} 家裡的 {lo * len(c):.1f} 家）就白做")

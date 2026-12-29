"""董事會資料的口徑表：每個名字只有一種算法，全部重算。名字後面加 @2026-09 代表截至那個月底。
用法：python ch38/metrics.py            印出全部名字、數值與算法"""
import io, sys
from contextlib import redirect_stdout
from functools import lru_cache
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), *[str(LAB / d) for d in ("ch32", "ch34")]]
import numpy as np
from pslib import cohorts, data, pnl, scenario, unit
from pslib.fmt import table

COST = ["hosting_payment_ai", "support", "sales_marketing", "rd", "admin"]
FIN = data.load("finance_monthly").set_index("month"); MRR = data.mrr_matrix(); CUST = data.customers()
EV = data.load("mrr_events").merge(CUST[["customer_id", "promo", "segment"]]); NEW = EV[(EV.type == "new") & (EV.promo == 0)]
SHOW = ("2025-12", "2026-09", "2026-12")                     # 成績單固定三欄：去年同月、上一季、這一季
span = lambda q, n: data.MONTHS[data.MONTHS.index(q) - n + 1: data.MONTHS.index(q) + 1]
short = lambda q: float(FIN.loc[q, COST].sum() - FIN.mrr[q] - FIN.jobs_revenue[q])
six = lambda q: -float(FIN.net_cash_flow[span(q, 6)].mean())
kept = lambda q: cohorts.revenue_retention(None, data.MONTHS[data.MONTHS.index(q) - 12], q, MRR)

# 名字: (單位, 算法, 函式)。前六個是成績單的固定列，每一季都要在。
SERIES = {
    "月費": ("萬", "月底全部客戶的月費合計，含出勤，不含徵才", lambda q: float(FIN.mrr[q]) / 1e4),
    "短少": ("萬", "當月費用－月費－徵才收入，不看收款", lambda q: short(q) / 1e4),
    "跑道": ("個月", "月底現金÷短少", lambda q: float(FIN.cash_end[q]) / short(q)),
    "淨留存": ("%", "一年前那批客戶現在付的÷一年前付的，離開的算 0", lambda q: kept(q)["nrr"] * 100),
    "總留存": ("%", "同上，每家最多算到一年前的金額", lambda q: kept(q)["grr"] * 100),
    "新增月費": ("萬", "那一季平均每月新客戶的月費，不含開年半價", lambda q: float(NEW[NEW.month.isin(span(q, 3))].mrr_delta.sum()) / 3 / 1e4),
    "現金": ("萬", "月底銀行餘額", lambda q: float(FIN.cash_end[q]) / 1e4),
    "連鎖新客": ("家", "那一季新簽的連鎖家數", lambda q: int((NEW[NEW.month.isin(span(q, 3))].segment == "連鎖").sum())),
    "其他新增": ("萬", "同新增月費，拿掉連鎖", lambda q: float(NEW[NEW.month.isin(span(q, 3)) & (NEW.segment != "連鎖")].mrr_delta.sum()) / 3 / 1e4),
}
FIXED = list(SERIES)[:6]
# 看得懂、但是會說錯話的算法：名字: (單位, 哪裡不對, 函式)
TRAPS = {
    "跑道用現金流算": ("個月", "半年平均現金流把客戶先付的年費當成這半年賺的", lambda q: float(FIN.cash_end[q]) / six(q)),
    "平均現金流出": ("萬", "活動先收的錢讓流出看起來變少", lambda q: six(q) / 1e4),
    "當月現金流": ("萬", "一個月的收款受付款日影響，不能說明生意好壞", lambda q: float(FIN.net_cash_flow[q]) / 1e4),
    "淨留存只算留下的": ("%", "分母少了已經離開的客戶", lambda q: kept(q)["survivors_only"] * 100),
}


@lru_cache
def single():
    """只有一個時間點的數字。"""
    with redirect_stdout(io.StringIO()):                       # 前面章節的腳本一載入就會印表，這裡只借函式
        from scenarios import draw
        from model import BASE, FLOOR, first, run
        import six_million as s, runway as r
    a, b = (run(draw(x))[11] for x in (0, .6)); be = scenario.breakeven(lambda p: float(run(p)[11]), BASE, "每月新增月費", 0, 1e5, target=FLOOR); keep = scenario.breakeven(lambda p: float(run(p)[11]), BASE, "年繳續約率", .3, .92, target=FLOOR)
    P = {k: v["contribution"] / 6e4 for k, v in pnl.product_pnl("不分攤").items()}; shared = sum(v["shared"] for v in pnl.product_pnl("收入").values()) / 6e4
    seg = unit.snapshot(); jobs = pnl.product_pnl("人力")["徵才"]; full = np.median(run({**draw(0), "投資的額外現金": s.new * 1e4})[11])
    y = CUST[CUST.start_month >= "2026-01"]
    return {
        "年底現金": ("萬", "第 34 章的模型抽兩萬次的中位數，已扣分段投入，保留款隨機花掉一部分", np.median(a) / 1e4),
        "破紅線機會": ("%", "同上，年底低於 300 萬的比例", (a < FLOOR).mean() * 100),
        "歸零機會低": ("%", "同上，年底低於 0，壞事各自發生", (a < 0).mean() * 100),
        "歸零機會高": ("%", "同上，壞事一起發生（相關 0.6，假設）", (b < 0).mean() * 100),
        "投資全花的年底現金": ("萬", "同一批抽樣，保留款也花完的中位數", float(full) / 1e4),
        "沒有新客破紅線": ("", "照帳單日期排，收入與費用停在十二月", r.first(r.a, r.FLOOR)),
        "紅線": ("萬", "財務主管訂的最低現金", FLOOR / 1e4),
        "投入額度": ("萬", "含本來就在付的薪水", float(data.BUDGET)),
        "額外現金": ("萬", "額度扣掉現有工程師的薪水", s.new), "分段現金": ("萬", "額外現金扣掉保留款", s.sure), "保留款": ("萬", "還沒有指定用途的錢", float(s.ITEMS[-1][2])), "保留款上限": ("萬", "六月底前最多動用（示範的規則）", 30.0),
        "第一段": ("萬", "薪資檔匯出，含薪水", float(s.ITEMS[0][2])), "第一段現金": ("萬", "同上，另外要付的現金", s.ITEMS[0][2] - s.ITEMS[0][1] * s.WEEK),
        "門檻新增月費": ("萬", "模型裡年底剛好剩 300 萬的那個點", be / 1e4), "門檻續約率": ("%", "同上", keep * 100),
        **{f"貢獻{k}": ("萬", "收入－直接成本－研發，2026 下半年每月平均", v) for k, v in P.items()},
        "共用成本": ("萬", "業務行銷、管理等，2026 下半年每月平均，不分攤", shared), "產品合計缺口": ("萬", "四條貢獻合計－共用成本", sum(P.values()) - shared),
        "徵才報表虧損": ("萬", "按人力分攤之後，2026 下半年每月平均", -jobs["profit"] / 6e4), "關徵才人都留下": ("萬", "只關產品、三人都還在領薪水，公司每月多賠多少，2026 下半年平均", (jobs["revenue"] - jobs["direct"]) / 6e4),
        "十五號一年": ("萬", "2026-12 的月費乘 12，一月一次付清", float(MRR.loc[15, data.LAST]) * 12 / 1e4), "活動收款": ("萬", "十一月年繳活動一次收到的錢", float(FIN.of_which_prepay_campaign.sum()) / 1e4),
        "比值": ("", "月毛利÷月流失率÷完整獲客成本，2026 年", _ratio()),
        "連鎖占月費": ("%", "2026-12", seg["連鎖"]["mrr"] / FIN.mrr[data.LAST] * 100), "連鎖家數": ("家", "2026-12 還在的", int(seg["連鎖"]["n"])),
        "診所新客": ("家", "2026 全年", int((y.segment == "診所").sum())), "診所滿一年": ("%", "存活曲線", cohorts.survival(CUST[CUST.segment == "診所"], 12)[12] * 100),
        "AI 每月支出": ("萬", "模型、客服與研發，收入是 0", -P["AI 助理"]),
    }


def _ratio():
    x = cohorts.monthly_churn(); x = x[x.month >= "2026-01"]; now = MRR[data.LAST]
    return unit.ltv_formula(now[now > 0].mean(), .85, x.lost.sum() / x.start.sum()) / unit.cac("2026-01", data.LAST)


def lookup(tag):
    """標籤 → (單位, 值, 算法, 是不是會說錯話的算法)。沒有這個名字就丟 KeyError。"""
    name, _, q = tag.partition("@")
    if q:
        u, how, f = {**SERIES, **TRAPS}[name]
        if q not in data.MONTHS[12:]: raise KeyError(tag)
        return u, f(q), how, name in TRAPS
    u, how, v = single()[name]; return u, v, how, False


if __name__ == "__main__":
    show = lambda v, u: v if isinstance(v, str) else f"{v:,.1f} {u}".strip()
    table([[k, *(show(f(q), u) for q in SHOW)] for k, (u, _, f) in SERIES.items()], ["名字@月份", *SHOW]); print()
    for k, (u, how, v) in single().items(): print(f"  {k}｜{show(v, u)}｜{how}")

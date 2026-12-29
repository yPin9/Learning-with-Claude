"""關掉一個產品，公司到底少賠多少；照報表一個一個關會走到哪裡；沒有收入的產品怎麼看。"""
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data, pnl, unit
from pslib.fmt import table

M = 6 * 1e4; w = lambda x: f"{x:+,.1f}"; base = {k: {c: v / M for c, v in d.items()} for k, d in pnl.product_pnl("不分攤").items()}
rep = {a: {k: d["profit"] / M for k, d in pnl.product_pnl(a).items()} for a in ("收入", "人力")}; SHARED = sum(d["shared"] for d in pnl.product_pnl("收入").values()) / M


def close(k, staff):
    """關掉 k，公司每月損益變多少。staff：研發人力有多少比例真的不再付薪水。"""
    if not 0 <= staff <= 1: raise ValueError("比例要在 0 到 1 之間")
    return base[k]["direct"] - base[k]["revenue"] + staff * base[k]["rd"]


j = "徵才"; print(f"[關掉徵才] 每月，萬元；報表上：按收入分攤 {w(rep['收入'][j])}、按人力分攤 {w(rep['人力'][j])}")
table([["少掉的收入", *[w(-base[j]["revenue"])] * 3], ["省下的直接成本", *[w(base[j]["direct"])] * 3], ["省下的研發薪資", w(base[j]["rd"]), w(0), w(base[j]["rd"] / 3)], ["省下的共用成本", w(0), w(0), w(0)], ["公司每月變好", w(close(j, 1)), w(close(j, 0)), w(close(j, 1 / 3))]],
      ["", "三人離開", "三人轉去別的產品", "一人離開、兩人轉"])
print(f"  報表虧 {-rep['人力'][j]:.1f} 萬，其中 {pnl.product_pnl('人力')[j]['shared'] / M:.1f} 萬是分攤來的，關了以後會改由其他產品扛")


def spiral(how):
    """每一輪關掉報表上最差、而且是負的那個產品，把共用成本重新分給剩下的。"""
    left, rows = list(base), []
    while True:
        wt = {k: (base[k]["revenue"] if how == "收入" else pnl.PEOPLE[k]) for k in left}; t = sum(wt.values())
        p = {k: base[k]["contribution"] - (SHARED * wt[k] / t if t else 0) for k in left}; co = sum(base[k]["contribution"] for k in left) - SHARED
        if not left: rows.append(["全部關掉", "", w(co), ""]); return rows
        bad = min(p, key=p.get); stop = p[bad] >= 0
        rows.append(["、".join(left), "　".join(f"{k} {p[k]:.0f}" for k in left), w(co), "停" if stop else f"關 {bad}"])
        if stop: return rows
        left.remove(bad)


print("[照報表關] 按收入分攤，每輪關掉最差的，假設人都離開"); table(spiral("收入"), ["還在的產品", "報表上的損益", "公司每月", "下一步"])
ai = base["AI 助理"]; g = unit.snapshot()["連鎖"]; need = -ai["contribution"] * 1e4 / g["margin"]
print(f"[沒有收入的 AI] 每月支出 {-ai['contribution']:.1f} 萬。連鎖全部買單一個月 19.9 萬（第 22 章）→ 還差 {-ai['contribution'] - 19.876:.1f} 萬")
print(f"  改用留客來看：要有 {math.ceil(need)} 家連鎖是因為 AI 才留下來（每家月貢獻 {g['margin']:,.0f} 元）；現在 48 家連鎖用過，等於其中 {math.ceil(need) / 48:.0%}")
print(f"  當成排班的功能：排班 {base['排班']['contribution']:.1f} ＋ AI {ai['contribution']:.1f} ＝ {base['排班']['contribution'] + ai['contribution']:.1f}")
f = data.load("finance_monthly").iloc[-1]; d = data.load("direct_costs"); jd = d[(d.month == data.LAST) & (d["product"] == j)].amount.sum()
print(f"[趨勢] 徵才 2026-12：收入 {f.jobs_revenue:,.0f}、直接成本 {jd:,.0f}，還剩 {f.jobs_revenue - jd:,.0f} 元；2025-12 收入 {data.load('finance_monthly').set_index('month').jobs_revenue['2025-12']:,.0f}")

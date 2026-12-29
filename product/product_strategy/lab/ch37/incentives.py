"""同一池業務獎金、同一批合約，換四種算法，錢會流到哪些合約去。資料沒有獎金辦法，只有每月總額；比較的是分法。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import data
from pslib.fmt import pct, table

LIST = {"入門": 890, "標準": 1490, "連鎖": 1200}


def deals():
    """業務談成、而且已經看得到第 12 個月的合約。sign＝簽約月費，m12＝第 12 個月的月費（走了是 0），list＝照牌價。"""
    c = data.customers().set_index("customer_id"); m = data.mrr_matrix(); d = c[c.channel == "業務"].copy()
    if d.empty: raise ValueError("沒有業務談成的合約")
    d["sign"] = [m.loc[i, s] for i, s in d.start_month.items()]; d["list"] = d.plan.map(LIST) * d.stores
    old = d[d.start_i <= len(data.MONTHS) - 13].copy(); old["m12"] = [m.loc[i, data.MONTHS[k + 12]] for i, k in old.start_i.items()]
    old["kept"] = np.minimum(old.sign, old.m12); return d, old


PLANS = {"甲 照簽約額": lambda d: d.sign, "乙 照 12 個月後的月費": lambda d: d.m12, "丙 照留下來的（不算加店）": lambda d: d.kept,
         "丁 六成簽約、四成留下來": lambda d: .6 * d.sign / d.sign.sum() + .4 * d.kept / d.kept.sum()}


def share(d, plan): x = PLANS[plan](d); return x / x.sum() * 100


def main():
    allb, d = deals(); s = data.load("acquisition_spend"); b = s[s["item"] == "業務獎金"].groupby("month").amount.sum()
    y = allb[allb.start_month >= "2026-01"]; got = y.groupby("start_month").sign.sum().reindex(b.index[-12:], fill_value=0)
    print(f"[2026 年] 獎金 {b[-12:].sum():,.0f} 元 ÷ 簽約額（一年）{y.sign.sum() * 12:,.0f} ＝ {pct(b[-12:].sum() / (y.sign.sum() * 12))}；每月獎金和當月簽約額的相關係數 {np.corrcoef(b[-12:], got)[0, 1]:.2f}")
    print(f"[看得到第 12 個月的] {len(d)} 份合約；簽約月費 {d.sign.sum():,.0f} → 12 個月後 {d.m12.sum():,.0f}；留下來的 {d.kept.sum():,.0f}；走了 {(d.m12 == 0).sum()} 家，占簽約額 {pct(d.sign[d.m12 == 0].sum() / d.sign.sum(), 0)}")
    S = {p: share(d, p) for p in PLANS}; rank = {p: v.rank(ascending=False, method="min").astype(int) for p, v in S.items()}
    pick = [721, 207, 390, 769, 427, 38, 589]; print("[名次] 39 份裡排第幾；括號是占獎金池幾 %")
    table([[f"{i}（{d.stores[i]} 店，折 {d.discount[i] * 100:.0f}%）", f"{d.sign[i]:,.0f} → {d.m12[i]:,.0f}", *[f"{rank[p][i]}（{S[p][i]:.1f}）" if S[p][i] else "沒有" for p in PLANS]] for i in pick], ["客戶", "月費", *[p.split()[0] for p in PLANS]])
    print("  " + "；".join(PLANS)); gone = d.m12 == 0
    print("[付給已經離開的合約] " + "；".join(f"{p.split()[0]} {S[p][gone].sum():.0f}%" for p in PLANS))
    print(f"[乙多付的那一塊] 12 個月後的月費裡，{pct((d.m12 - d.kept).sum() / d.m12.sum(), 0)} 是簽約之後才長出來的")
    c = data.load("commitments"); r = data.load("roadmap").set_index("item_id").weeks_mid; week = data.load("finance_monthly").rd.iloc[-1] * 3 / data.CAPACITY; rows = []
    for x in c[c.commit_id.isin(["C-01", "C-02", "C-03", "C-04"])].itertuples():
        i = int(x.customer_id); rows.append([f"{i}（{x.commit_id}）", f"{allb.sign[i] * 12 / 1e4:.0f} 萬", f"{allb['list'][i] * allb.discount[i] * 12 / 1e4:.0f} 萬", f"{r[x.item_id] * week / 1e4:.0f} 萬"])
    print("[獎金表上看不到的] 簽約那一年"); table(rows, ["客戶", "簽約額", "打折讓掉", "答應的功能折合"])


if __name__ == "__main__": main()

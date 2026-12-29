"""產品損益的三層與三種分攤。2026 下半年平均每月，萬元。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data, pnl
from pslib.fmt import table

A, B = "2026-07", "2026-12"; w = lambda x: f"{round(x / 6 / 1e4, 1) + 0:,.1f}"; P = {k: pnl.product_pnl(k, A, B) for k in ("不分攤", "收入", "人力")}; base = P["不分攤"]; names = list(base)
tot = lambda d, c: sum(v[c] for v in d.values())
print("[第一層與第二層] 產品自己的收入和成本；研發照人力分，人力是案例假設")
table([[n, f"{pnl.PEOPLE[n]}", w(v["revenue"]), w(-v["direct"]), w(-v["rd"]), w(v["contribution"])] for n, v in base.items()] + [["合計", f"{sum(pnl.PEOPLE.values())}", w(tot(base, "revenue")), w(-tot(base, "direct")), w(-tot(base, "rd")), w(tot(base, "contribution"))]],
      ["", "人", "收入", "直接成本", "研發", "貢獻"])
f = data.load("finance_monthly"); f = f[(f.month >= A) & (f.month <= B)]; shared = tot(P["收入"], "shared"); mk, ga = f.sales_marketing.sum(), f.admin.sum()
out = base["徵才"]["direct"]; print(f"[第三層] 共用成本每月 {w(shared)}：業務行銷 {w(mk)}、管理 {w(ga - out)}（假設徵才的外包費原本記在管理費，已經拆到徵才）、沒有分到產品的客服 {w(shared - mk - ga + out)}")
print("[三種分攤] 分攤後的損益")
table([[n] + [w(P[k][n]["profit"]) for k in P] + ["、".join(f"{P[k][n]['shared'] / shared:.0%}" for k in ("收入", "人力"))] for n in names] + [["產品合計"] + [w(tot(P[k], "profit")) for k in P] + [""], ["沒有分出去的"] + [w(-(shared - tot(P[k], "shared"))) for k in P] + [""], ["公司"] + [w(tot(P[k], "profit") - (shared - tot(P[k], "shared"))) for k in P] + [""]],
      ["", "不分攤", "按收入", "按人力", "分到的比例（收入、人力）"])
true = f.mrr.sum() + f.jobs_revenue.sum() - f[["hosting_payment_ai", "support", "sales_marketing", "rd", "admin"]].to_numpy().sum()
if any(abs(tot(P[k], "profit") - (shared - tot(P[k], "shared")) - true) > 1 for k in P): sys.exit("有一種分攤的合計不等於公司的損益")
print(f"[對帳] 三種的公司合計都等於財務表算出來的 {w(true)}")
print(f"[把業務行銷還給排班] 如果業務和廣告賣的都是排班：排班 {w(base['排班']['contribution'])} − {w(mk)} ＝ {w(base['排班']['contribution'] - mk)}")
per = shared / sum(pnl.PEOPLE.values()); print(f"[分攤像一種稅] 按人力分時，每多一個研發要扛 {w(per)} 的共用成本；徵才調一個人去排班，徵才帳面好看 {w(base['徵才']['rd'] / pnl.PEOPLE['徵才'] + per)}，公司少花 0")

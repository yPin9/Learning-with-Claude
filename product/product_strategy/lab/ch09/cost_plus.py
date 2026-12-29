"""同一家店，用成本定價可以得到四個價錢；把全部費用攤進去再漲價，會自己追著自己跑。"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch07")]
from pslib import cohorts, data, unit
from pslib.fmt import table
from stores import live

L = live(); f = data.load("finance_monthly").set_index("month").loc[data.LAST]; stores = L.now.sum(); keep = 1 - data.PAY_RATE; c = data.customers(); A, B = "2026-01", data.LAST
full = f[["hosting_payment_ai", "support", "sales_marketing", "rd", "admin"]].sum(); pay = L.mrr.sum() * data.PAY_RATE; run = f.hosting_payment_ai + f.support - pay
print(f"[現在] {len(L)} 家、{stores:,} 店，每店平均付 {L.mrr.sum() / stores:,.0f} 元；全部費用 {full / 1e4:,.0f} 萬")
rows = [["多開一家單店多花的（服務成本假設）", data.SERVICE["單店"]], ["帳上的主機與客服，平均每店", run / stores], ["再加研發", (run + f.rd) / stores], ["全部費用", (full - pay) / stores]]
print("[以單店為例，每店每月成本加兩成] 元"); table([[k, f"{v:,.0f}", f"{v / keep * 1.2:,.0f}"] for k, v in rows], ["成本算到哪裡", "每店成本", "加兩成的定價"])

print("[照全部費用定價，再看它自己怎麼動] 假設每漲 1% 就少 e% 的店，費用裡只有主機與客服會跟著店數變")
fixed = full - pay - run
for e in (.3, .8, 1.2):
    p, q, path = L.mrr.sum() / stores, float(stores), []
    for _ in range(12):
        new = (fixed + run / stores * q) / q / keep; q *= (new / p) ** (-e); p = new; path.append((p, q))
        if q < 100: break
    end = path[-1]; print(f"  e＝{e}：第 1 輪 {path[0][0]:,.0f} 元、第 3 輪 {path[2][0]:,.0f} 元 → " + (f"第 {len(path)} 輪停在 {end[0]:,.0f} 元、剩 {end[1]:,.0f} 店" if abs(path[-1][0] / path[-2][0] - 1) < .01 else f"第 {len(path)} 輪已經 {end[0]:,.0f} 元、剩 {end[1]:,.0f} 店，還在往上"))

e = data.load("mrr_events"); first = e[e.type == "new"].set_index("customer_id").mrr_delta; new = c[(c.start_month >= A) & (c.promo == 0)]
sp = lambda a, b: unit.spend(a, b, ["自助"], ["廣告"]); extra = sp("2026-03", "2026-05") - 1.5 * (sp("2026-02", "2026-02") + sp("2026-06", "2026-06"))     # 和 Ch 19 同一個算法
real = (unit.spend(A, B, ["自助"]) - extra) / len(new[new.channel == "自助"]); cac = {**unit.allocate_cac(A, B), "單店": real}; rows = []
for s in data.SEGMENTS:
    g = new[new.segment == s]; S = cohorts.survival(c[(c.segment == s) & (c.promo == 0)], 12)[:12].sum(); n = g.stores.mean()
    need = (cac[s] / S + data.SERVICE[s]) / keep / n; rows.append([s, f"{cac[s]:,.0f}", f"{n:.1f}", f"{need:,.0f}", f"{first.loc[g.customer_id].sum() / g.stores.sum():,.0f}"])
print("[成本真正派得上用場的地方] 要在 12 個月內賺回獲客成本，每店每月至少要收多少"); table(rows, ["", "獲客成本", "簽約店數", "至少要收", "新客現在付"])

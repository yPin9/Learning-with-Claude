"""付費迴圈：把客戶每個月留下的毛利全部再拿去買客戶，24 個月後滾成什麼樣子。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import cohorts, data, unit
from pslib.fmt import table, wan

A, B, H, SEED = "2026-01", data.LAST, 24, 1_000_000
c = data.customers(); m = data.mrr_matrix(); g = c[c.segment == "單店"]; new = g[(g.start_month >= A) & (g.channel == "自助") & (g.promo == 0)]
if len(new) < 100: sys.exit("新客太少，起始月費不可靠")
fee = sum(m.loc[i, s] for i, s in zip(new.customer_id, new.start_month)) / len(new)
v, cac = unit.margin(fee, "單店"), unit.cac(A, B, ["自助"]); S = cohorts.survival(g[g.promo == 0], H)
ad = lambda a, b: unit.spend(a, b, ["自助"], ["廣告"]); extra = ad("2026-03", "2026-05") - 1.5 * (ad("2026-02", "2026-02") + ad("2026-06", "2026-06"))
real = (unit.spend(A, B, ["自助"]) - extra) / len(c[(c.start_month >= A) & (c.channel == "自助") & (c.promo == 0)])   # 活動廣告＝三到五月比前後兩個月多花的
def run(cac, S=S, rise=0.0, ref=0.0):
    """rise：每月花費每多 10 萬，獲客成本多幾成。ref：每家客戶每月免費帶來幾家。"""
    born, back, spent = [], 0.0, 0.0
    for t in range(H):
        cash = SEED if t == 0 else sum(n * S[t - 1 - j] * v for j, n in enumerate(born))     # 上個月收到的毛利
        live = sum(n * S[t - 1 - j] for j, n in enumerate(born)) if t else 0
        price = cac * (1 + rise * (cash / 100_000 if t else 0)); born.append(cash / price + ref * live); spent += cash
        back = sum(n * S[H - 1 - j] for j, n in enumerate(born))
    return sum(born), back, spent
print(f"[單店的付費迴圈] 起始月費 {fee:,.0f}、每月毛利 {v:,.0f}、自助獲客成本 {cac:,.0f}；第一個月投入 {wan(SEED)}，之後只用賺回來的錢；三到五月多花的廣告 {wan(extra)}")
flat = [(1 - .02) ** t for t in range(H + 1)]; rows = []
for name, x in [("帳面的獲客成本", run(cac)), (f"拿掉半價活動的錢與人（{real:,.0f} 元）", run(real)), ("花越多越貴（每月每多 10 萬，貴一成）", run(cac, rise=.1)), ("現有的轉介（每 100 家每月 0.9 家）", run(cac, ref=.009)), ("月流失降到 2%", run(cac, flat))]:
    rows.append([name, f"{x[0]:.0f}", f"{x[1]:.0f}", f"{x[1] * v / 1e4:.1f} 萬", wan(x[2])])
table(rows, ["", "累計新客", "第 24 個月還在", "那時每月毛利", "前後投入"])
print("[一圈要多久] 100 萬花出去，累計收回幾成：" + "、".join(f"{n} 月 {sum(S[:n]) * v / cac:.0%}" for n in (3, 6, 12, 18, 24)))
print("  回本：" + "、".join(f"{x:,.0f} 元時 {unit.payback(x, v, S) or '24 個月內回不來'} 個月" for x in (cac, real)))

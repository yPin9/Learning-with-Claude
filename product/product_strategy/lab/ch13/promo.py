"""開年半價的帳：每家累計留下多少、花了多少；有多少比例的人本來就會來，這場活動就白辦。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import cohorts, data, scenario, unit
from pslib.fmt import pct, table, wan

c = data.customers(); m = data.mrr_matrix(); P = c[c.promo == 1]; N = c[(c.promo == 0) & (c.segment == "單店") & (c.channel == "自助") & (c.start_month >= "2025-01")]
if len(P) < 30 or len(N) < 100: sys.exit("其中一群太小")
def path(g, H):
    """每家（含已離開的）第 0～H-1 個月平均貢獻毛利；只用觀察得到那個月的客戶。"""
    out = []
    for t in range(H):
        s = g[g.start_i + t < len(data.MONTHS)]; v = np.array([m.iat[m.index.get_loc(i), k + t] for i, k in zip(s.customer_id, s.start_i)])
        if len(v) == 0: raise ValueError(f"沒有客戶看得到第 {t + 1} 個月")
        out.append((v * (1 - data.PAY_RATE) - data.SERVICE["單店"] * (v > 0)).mean())
    return np.array(out)
ad = lambda a, b: unit.spend(a, b, ["自助"], ["廣告"]); extra = ad("2026-03", "2026-05") - 1.5 * (ad("2026-02", "2026-02") + ad("2026-06", "2026-06")); per = extra / len(P)
H = 8; p, n = path(P, H), path(N, H)
print(f"[222 家的帳] 活動多花的廣告 {wan(extra)}，每家 {per:,.0f} 元；還在的 {int((~P.churned).sum())} 家")
table([[f"第 {t} 個月", f"{p[:t].sum():,.0f}", f"{n[:t].sum():,.0f}", f"{p[:t].sum() - per:+,.0f}"] for t in (1, 3, 4, 6, 8)], ["累計到", "半價客戶每家", "原價自助單店每家", "半價扣掉廣告"])
gone = P[P.churned]; last = float((m[data.LAST].loc[P[~P.churned].customer_id]).mean()); first = sum(m.at[i, s] for i, s in zip(P.customer_id, P.start_month))
print(f"  現在還在的平均月費 {last:,.0f} 元；只看頭三個月讓掉的一半，合計約 {wan(sum(cohorts.survival(P, 3)[:3]) * first)}")

q = c[(c.promo == 0) & (c.segment == "單店") & (c.channel == "自助")].groupby("start_month").size(); print("[同一段時間，付原價進來的自助單店] " + "、".join(f"{int(k[5:])} 月 {q[k]}" for k in data.MONTHS[25:33]) + "；活動是三到五月")

tail = cohorts.survival(N, 24); fut = lambda q, base, T: np.concatenate([base, [base[-1] * tail[t] / tail[H - 1] for t in range(H, T)]])   # 第 8 個月之後看不全，假設往後和原價客戶一樣慢慢走
def net(T, w): return len(P) * (fut(p, p, T).sum() - w * fut(n, n, T).sum()) - extra
print("[有多少人本來就會來] 那些人不辦活動也會付原價；整場活動淨賺多少"); rows = []
for w in (0, .1, .2, .3, .5): rows.append([pct(w, 0), *[wan(net(T, w)) for T in (8, 12, 24)]])
table(rows, ["本來就會來的比例", "算 8 個月", "算 12 個月（推估）", "算 24 個月（推估）"])
print("  打平點：" + "、".join(f"{T} 個月 {pct(x, 0) if (x := scenario.breakeven(lambda q, T=T: net(T, q['w']), {}, 'w', 0, 1)) is not None else '不管多少都賠'}" for T in (8, 12, 24)))

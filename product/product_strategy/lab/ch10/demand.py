"""把四問接上購買意願（Newton–Miller–Smith）：換三套機率假設，最佳價和購買比例各動多少；再拿現在真的有人在付的錢對一次。"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch07")]
import numpy as np
from pslib import data, pricing
from pslib.fmt import pct, table
from stores import live

P = np.arange(300, 3001, 10)
SETS = {"本課的假設": pricing.P_BUY, "Sawtooth 2022": {1: 0, 2: 0, 3: .10, 4: .25, 5: .70}, "R 套件預設": {1: 0, 2: .10, 3: .30, 4: .50, 5: .70}}


def peak(d, w=pricing.P_BUY):
    """每 100 位受訪者收得到最多錢的價格，以及那時候有多少人買。"""
    y = pricing.nms_demand(d, P, w); k = int((y * P).argmax()); return P[k], y[k], (y * P)[k] * 100


if __name__ == "__main__":
    d, _ = pricing.psm_clean(pricing.survey()); print("[換三套「會買」的機率] 收最多錢的價格（那時有多少人買）"); rows = []
    for s in ["合在一起", *data.SEGMENTS]:
        g = d if s == "合在一起" else d[d.segment == s]; rows.append([s, *[f"{a:,}（{pct(b, 0)}）" for a, b, _ in (peak(g, w) for w in SETS.values())]])
    table(rows, ["", *SETS])
    r = d.iloc[0]; print(f"[一個人怎麼變成曲線] {r.rid}：太便宜 {r.too_cheap}、便宜 {r.cheap}（意願 {r.buy_at_cheap}）、貴 {r.expensive}（意願 {r.buy_at_expensive}）、太貴 {r.too_expensive}")
    ps = [r.too_cheap, 600, r.cheap, 900, r.expensive, r.too_expensive]; print("  " + "、".join(f"{p} 元 {pct(y, 1)}" for p, y in zip(ps, pricing.nms_demand(d.iloc[:1], ps))))
    g = d[d.segment == "單店"]; top = peak(g)[2]; print("[單店的收入曲線有多平] 每 100 人每月收到的錢"); y = pricing.nms_demand(g, P)
    near = P[y * P * 100 >= .9 * top]; print(f"  最高 {top:,.0f} 元，在 {peak(g)[0]} 元；{near[0]}～{near[-1]} 元之間都有最高的九成以上")
    L = live(); L["per"] = L.mrr / L.now; rows = []
    for s in data.SEGMENTS:
        a, q = L[L.segment == s].per, d[(d.segment == s) & (d.is_customer == 1)]
        rows.append([s, f"{a.median():,.0f}", *[f"{pct((q[c] <= a.median()).mean(), 0)}" for c in ("expensive", "too_expensive")], pct((a >= 1490).mean(), 0), pct((q.too_expensive > 1490).mean(), 0)])
    print("[說的和付的] 只看現有客戶"); table(rows, ["", "現在每店付（中位數）", "說這個價貴", "說太貴、不考慮", "真的付 1,490 以上", "說 1,490 還會考慮"])

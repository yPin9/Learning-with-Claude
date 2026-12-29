"""同一個結果的八種寫法。每一種都沒有說謊。"""
from common import EVEN, PER_POINT, TRIES, est, net, result, txt

old, new, d = result()
a, b = old.orders.sum() / old.sessions.sum(), new.orders.sum() / new.sessions.sum()
odds = lambda p: p / (1 - p)
pct = lambda v: f"{100 * v:.1f}%"
print(f"[資料] 舊版 {len(old):,} 人、{old.sessions.sum():,} 次結帳；新版 {len(new):,} 人、{new.sessions.sum():,} 次；差距 {100 * d.est:+.2f}（{100 * d.lo:.2f}～{100 * d.hi:.2f}）個百分點")
print(txt.table([["成功率", f"{pct(a)} → {pct(b)}", ""],
                 ["絕對差距", f"+{100 * d.est:.2f} 個百分點", f"{100 * d.lo:.2f}～{100 * d.hi:.2f}"],
                 ["相對提升", f"+{100 * d.est / a:.1f}%", f"{100 * d.lo / a:.1f}～{100 * d.hi / a:.1f}%"],
                 ["失敗減少", f"−{100 * d.est / (1 - a):.1f}%", f"{100 * d.lo / (1 - a):.1f}～{100 * d.hi / (1 - a):.1f}%"],
                 ["勝算比", f"{odds(b) / odds(a):.2f}", f"{odds(a + d.lo) / odds(a):.2f}～{odds(a + d.hi) / odds(a):.2f}"],
                 ["每 1,000 次結帳", f"{1000 * a:.0f} → {1000 * b:.0f} 次成功", f"多 {1000 * d.lo:.0f}～{1000 * d.hi:.0f} 次"],
                 ["多成功 1 次要幾次結帳", f"{1 / d.est:.0f}", f"{1 / d.hi:.0f}～{1 / d.lo:.0f}"],
                 ["一年多幾單", f"{TRIES * d.est / 1e4:.0f} 萬", f"{TRIES * d.lo / 1e4:.0f}～{TRIES * d.hi / 1e4:.0f} 萬"]],
                ["寫法", "數字", "95% 區間"]))
print(f"[換成決定] 一年約 {TRIES / 1e4:,.0f} 萬次結帳，每 1 個百分點值 {PER_POINT:,.0f} 萬元；整合費 {EVEN * PER_POINT:,.0f} 萬元，打平點 {EVEN}")
print(txt.table([[n, f"{100 * v:.2f}", f"{float(net(100 * v)):+,.0f}"] for n, v in (("下緣", d.lo), ("中間", d.est), ("上緣", d.hi))], ["真正的效果如果是", "百分點", "一年淨利（萬元）"]))
print("[同樣是「相對 +50%」]")
print(txt.table([[f"{100 * p:g}% → {150 * p:g}%", f"+{50 * p:g}", f"{1 / (p / 2):,.0f}"] for p in (0.0002, 0.004, 0.02, 0.4)], ["從哪裡到哪裡", "百分點", "多 1 次要幾次"]))
x, y = old[old.new_user == 1], new[new.new_user == 1]
f = est.diff_ratio(x.orders, x.sessions, y.orders, y.sessions)
part = (x.sessions.sum() + y.sessions.sum()) / (old.sessions.sum() + new.sessions.sum())
print(f"[只看新用戶] 每 1,000 次新用戶的結帳多 {1000 * f.est:.0f} 次（{1000 * f.lo:.0f}～{1000 * f.hi:.0f}）；占全部結帳 {100 * part:.1f}% → 攤到全部，每 1,000 次多 {1000 * f.est * part:.1f} 次")

"""成長團隊的簡報，以及它背後的帳。"""
from common import FEE, MARGIN, SHIP, est, profit, txt, world

df, truth = world.card_observational()
no, yes = df[df.card == 0], df[df.card == 1]
gap = est.diff(no.orders, yes.orders)
print(f"[簡報] 60,000 位使用者，{len(yes):,} 位持卡（{100 * len(yes) / len(df):.1f}%）")
print(f"  每四週單數：持卡 {yes.orders.mean():.2f}、未持卡 {no.orders.mean():.2f}")
print(f"  差 {gap.est:.2f} 單，95% 區間 {gap.lo:.2f}～{gap.hi:.2f}")
print("[帳] 每位持卡人、每四週")
print(f"  月費 +{FEE}，免掉的外送費 −{SHIP}×{yes.orders.mean():.2f} = −{SHIP * yes.orders.mean():.0f}，多出來的每一單 +{MARGIN}")
print(f"  打平要多 {(SHIP * yes.orders.mean() - FEE) / MARGIN:.2f} 單")
rows = [[f"{k:.2f}", f"{profit(k, yes.orders.mean()):+.0f}"] for k in (gap.est, 2.0, 1.27, 1.0, 0.5, 0.0)]
print(txt.table(rows, ["因為有卡而多出來的單數", "NT$"]))

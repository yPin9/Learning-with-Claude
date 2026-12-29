"""四種算法各給一個數字，最後打開答案。"""
from common import MARGIN, SEEN, SHIP, FEE, adjusted, est, profit, txt, world

df, truth = world.card_observational()
no, yes = df[df.card == 0], df[df.card == 1]
even = (SHIP * yes.orders.mean() - FEE) / MARGIN
raw, reg = est.diff(no.orders, yes.orders), adjusted(df)
inv, truth2 = world.card_invite()
late, F = est.iv(inv.orders, inv.card, inv.invited)
print("[估計] ●＝估計，│＝現在這群持卡人的打平點")
print(txt.forest([("直接相減", *raw[:1], *raw[2:4]), ("扣掉看得到的差異", *reg[:1], *reg[2:4]), ("隨機邀請信實驗", *late[:1], *late[2:4])], lo=0, hi=3, ref=even))
print(txt.table([[k, f"{e.est:.2f}", f"{profit(e.est, yes.orders.mean()):+.0f}"] for k, e in (("直接相減", raw), ("扣掉看得到的差異", reg))],
                ["算法", "多幾單", "每人每四週 NT$"]))
t = truth.open()
print(f"[打開答案] 對持卡人真正的效果 {t['ATT']:.2f} 單 → 每人每四週 {profit(t['ATT'], yes.orders.mean()):+.0f}")
print(f"  沒有卡的話，持卡人本來就會比未持卡的人多 {t['selection_bias']:.2f} 單")
print(f"  {t['ATT']:.2f} + {t['selection_bias']:.2f} = {t['ATT'] + t['selection_bias']:.2f}，就是簡報上的差距")
who = truth2.hidden.y1[truth2.hidden.complier].mean()
print(f"  邀請信實驗估的是另一群人：收到信才辦的 {100 * truth2['complier_share']:.0f}%，真值 {truth2['LATE']:.2f} 單")
print(f"  這群人有卡時平均點 {who:.2f} 單，自己的打平點是 {(SHIP * who - FEE) / MARGIN:.2f}，不是 {even:.2f}")

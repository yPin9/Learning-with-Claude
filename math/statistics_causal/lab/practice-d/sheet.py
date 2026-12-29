"""你手上的東西：兩張表、兩份草稿。"""
from claims import filled
from factory import ACTIONS, LINE, MISS, est, mine, txt

subs, shops = mine()
t, e = subs.months_seen, subs.cancelled
print(f"[訂閱] {len(subs):,} 份，資料看得到 18 個月。前五列：")
print(txt.table([[r.user, f"{r.joined:.2f}", r.invite, r.orders_pre, f"{r.months_seen:.2f}", r.cancelled] for r in subs.head().itertuples()],
                ["user", "joined", "invite", "orders_pre", "months_seen", "cancelled"]))
b = est.cox(t, e, subs.invite).at(0)
print(f"  營運草稿：已退訂 {e.sum():,} 位，平均訂了 {t[e == 1].mean():.1f} 個月；首月 1 元的風險是 {est.np.exp(b.est):.2f} 倍（{est.np.exp(b.lo):.2f}～{est.np.exp(b.hi):.2f}）")
print(f"[店家] {len(shops)} 家，單數中位數 {shops.orders.median():.0f}，平均遲到率 {shops.late.sum() / shops.orders.sum():.1%}，合約上限 {LINE:.0%}。報表最差五家：")
bad = shops.assign(rate=shops.late / shops.orders).sort_values("rate", ascending=False, kind="stable")
print(txt.table([[f"#{r.shop}", r.orders, r.late, f"{r.rate:.0%}"] for r in bad.head().itertuples()], ["店", "單數", "遲到", "報表遲到率"]))
print(f"  營運草稿：遲到率超過 {LINE:.0%} 的有 {(bad.rate > LINE).sum()} 家，全部打電話")
print("[代價] 錯怪一家：" + "、".join(f"{k} NT${v:,}" for k, v in ACTIONS.items()) + f"｜漏掉一家：NT${MISS:,}")
print("[十五句草稿]")
for k, v in filled(shops).items():
    print(f"  {k}  {v}")

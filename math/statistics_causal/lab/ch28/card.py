"""免運卡的兩張圖：列出每一條路徑，找最小的調整集合，再拿工廠的資料對答案。"""
from common import BASE, GRAPH_A, GRAPH_B, SEEN, dag, est, txt, with_const, world

for name, g in [("甲：辦卡只看有記錄的欄位", GRAPH_A), ("乙：依賴程度也會讓人辦卡", GRAPH_B)]:
    print(f"[圖{name}]")
    ps = dag.paths(g, "card", "orders")
    back = [p for p in ps if p.split()[1] == "<-"]
    print(f"  從 card 到 orders 共 {len(ps)} 條路徑，其中後門 {len(back)} 條；什麼都不控制時開著 {sum(not dag.blocked(g, p) for p in back)} 條")
    for s in [("orders_pre",), ("orders_pre", "dist", "tenure"), tuple(SEEN)]:
        left = [p for p in back if not dag.blocked(g, p, s)]
        print(f"  控制 {'、'.join(s)}：還開著 {len(left)} 條" + "".join(f"\n      {p}" for p in left[:2]))
    print(f"  最小的調整集合（need 沒有欄位）：{dag.adjustment_sets(g, 'card', 'orders', unseen=['need']) or '沒有'}")
print("[對答案] 免運卡的係數；工廠真值 ATE 0.56")
rows = []
for label, conf in [("資料照圖甲產生", "observed"), ("資料照圖乙產生", "hidden")]:
    df, truth = world.card_observational(confounding=conf)
    f = lambda cols: est.ols(df.orders, with_const(df.card, *[df[c] for c in cols])).at(1)
    rows.append([label] + [f"{f(c).est:+.2f}（{f(c).lo:.2f}～{f(c).hi:.2f}）" for c in ([], ["orders_pre"], ["orders_pre", "dist", "tenure"], SEEN)])
print(txt.table(rows, ["", "不控制", "前期單數", "三欄", "四欄"]))

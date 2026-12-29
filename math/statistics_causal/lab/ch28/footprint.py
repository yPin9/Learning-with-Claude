"""圖甲留下一個可以檢查的預言：控制前期單數、距離、年資之後，辦公室和辦卡無關。"""
from common import GRAPH_A, GRAPH_B, dag, est, np, txt, with_const, world

S = ["orders_pre", "dist", "tenure"]
for name, g in [("甲", GRAPH_A), ("乙", GRAPH_B)]:
    ok = dag.separated(g, "office", "card", S)
    left = [p for p in dag.paths(g, "office", "card") if not dag.blocked(g, p, S)]
    print(f"  圖{name}：office 和 card 應該{'無關' if ok else '有關'}" + "".join(f"，因為 {p}" for p in left))


def office(conf, seed, n=60_000):
    df, _ = world.card_observational(n, confounding=conf, seed=seed)
    return est.logit(df.card, with_const(np.log1p(df.orders_pre), df.dist, df.tenure, df.office)).at(4)


rows = []
for label, conf in [("照圖甲產生", "observed"), ("照圖乙產生", "hidden")]:
    one, many = office(conf, 1), [office(conf, 2800 + s) for s in range(60)]
    rows.append([label, f"{one.est:+.3f}（{one.lo:+.3f}～{one.hi:+.3f}）", f"{np.mean([m.est for m in many]):+.3f}", f"{sum(m.p < 0.05 for m in many)}／60"])
print(txt.table(rows, ["辦公室的係數（對數勝算）", "Ch 1 那六萬人", "換 60 份資料的平均", "p < 0.05 的份數"]))

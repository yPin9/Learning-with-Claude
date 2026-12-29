"""Callaway–Sant'Anna 手寫版：先算每一批每一週，再決定怎麼加總。--wrong 把已經上線的也當對照，應該變紅。"""
from common import KEYS, N, NAMES, ON, SHARE, START, WEEK, att, by_cohort, cs, est, estimate, np, panel, sys, txt, weights

Y, who, effect, df, truth = panel()
M, real = by_cohort(Y, who), by_cohort(effect, who)


def by_hand(g, t, compare):
    """第 g 批（開始週）在第 t 週的效果。十行以內，只用 pandas。"""
    now, base = (df[df.week == w].set_index("region") for w in (t, g - 1))
    rise = now.y - base.y                                          # 每一區和自己的第 g−1 週比
    clean = (now.start == 0) if compare == "never" else (now.start == 0) | (now.start > t)
    if "--wrong" in sys.argv:
        clean = now.start != g                                     # 其他批全部拿來比，不管上線了沒
    return rise[now.start == g].mean() - rise[clean].mean()


for compare in ("never", "notyet"):
    lib = {(g, t): v for g, t, v in est.att_gt(df.y, df.region, df.week, df.start, compare) if t >= g}
    mine = {k: by_hand(*k, compare) for k in lib}
    gap = max(abs(mine[k] - lib[k]) for k in lib)
    ok = gap < 1e-9 and all(abs(att(M, list(START).index(g), compare)[t - 1] - v) < 1e-9 for (g, t), v in lib.items())
    print(f"[{compare}] {len(lib)} 個「批×週」的效果，手寫和 est.att_gt 最大差 {gap:.1e}  {'ok' if ok else '不符'}")
    if not ok:
        sys.exit(1)
print("  例：第一批第 28 週，never " + f"{by_hand(16, 28, 'never'):+.1f}、notyet {by_hand(16, 28, 'notyet'):+.1f}，真值 {real[0, 27]:+.1f}")


def share(cells):
    """選哪些格子、每格多少票。"""
    return cells / cells.sum()


since = WEEK - START[:, None]
plans = [("每個上線中的區週一票（ATT）", SHARE), ("每一批先平均，再照區數", ON / ON.sum(1, keepdims=True).clip(1) * N[:, None] / N[:3].sum()),
         *((f"  只看{NAMES[g]}", share(ON * (np.arange(4) == g)[:, None])) for g in range(3)),
         ("只看上線後前 12 週", share(ON * (since < 12) * N[:, None])), ("只看最後四週（第 57–60 週）", share(ON * (WEEK >= 57) * N[:, None]))]
rows = []
for name, s in plans:
    s = s * ON
    line = [name, f"{(s * real).sum():+.1f}"]
    for compare in ("never", "notyet"):
        v, se = estimate(Y, who, weights(lambda A: cs(A, compare, s)))
        line.append(f"{v:+.1f}（{v - 2.03 * se:+.1f}～{v + 2.03 * se:+.1f}）")
    rows.append(line)
print(txt.table(rows, ["怎麼加總", "真值", "對照＝從沒上線", "對照＝還沒上線"]))
print("[同樣上線滿 20 週時（第 0–19 週）] " + "、".join(
    f"{NAMES[g]} {estimate(Y, who, weights(lambda A: cs(A, 'notyet', share(ON * (np.arange(4) == g)[:, None] * (since < 20)))))[0]:+.1f}" for g in range(3)))

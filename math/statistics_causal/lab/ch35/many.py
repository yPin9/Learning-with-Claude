"""另造很多座城市：三種替身的成績單、上線前貼不貼、資料長短、權重要不要守規矩。"""
from common import GROW, START as S, city, did, gap, np, rms, sim, txt

TRUE = GROW.mean()
free = lambda y, A: np.linalg.lstsq(A, y, rcond=None)[0]     # 沒有任何限制的迴歸權重


def three(g):
    Y = city(g, kind)
    d, (c, _) = did(Y), gap(Y)
    return Y[S:, 0].mean() - Y[:S, 0].mean(), d[S:].mean(), c[S:].mean(), rms(c[:S])


def algebra(g):
    """減平均的偏誤，照式子算一次、照資料算一次。"""
    Y, load, f = city(g, "alike", full=True)
    moved = f[:, S:].mean(1) - f[:, :S].mean(1)              # 三股共同起伏，上線前後各移動多少
    return (load[0] - load[1:].mean(0)) @ moved, did(Y)[S:].mean() - TRUE


r = sim.repeat(algebra, 2000, seed=34)
print(f"[式子對不對] 2,000 座城市：敏感度之差 × 起伏的移動，和減平均實際偏掉的量，相關 {np.corrcoef(r.T)[0, 1]:.3f}，相差的標準差 {np.std(r[:, 0] - r[:, 1]) * 100:.0f} 單")
keep = {}
for kind, title in (("mix", "試辦區真的是三區的混合"), ("alike", "試辦區和其他區同一種來歷")):
    r = keep[kind] = sim.repeat(three, 2000, seed=35)
    print(f"[{title}] 2,000 座城市，真值平均每週 {TRUE * 100:.0f} 單")
    rows = []
    for j, k in enumerate(("上線後減上線前", "減 24 區平均", "合成控制")):
        s = sim.score(r[:, j] * 100, TRUE * 100)
        rows.append([k, f"{s['bias']:+.0f}", f"{s['sd']:.0f}", f"{s['rmse']:.0f}"])
    print(txt.table(rows, ["替身", "平均偏掉", "每次晃動", "典型誤差"]))
    print(f"  合成控制比「減平均」更接近真值：{np.mean(np.abs(r[:, 2] - TRUE) < np.abs(r[:, 1] - TRUE)):.0%} 的城市")
r = keep["alike"]
print("[上線前貼得多近，決定能信多少] 用上面第二組的合成控制")
rows = []
for a, b in ((0, .35), (.35, .45), (.45, .6), (.6, 1), (1, 99)):
    m = (r[:, 3] >= a) & (r[:, 3] < b)
    rows.append([f"{a:.2f} 以上" if b > 9 else f"{a:.2f}～{b:.2f}", f"{m.mean():.0%}", f"{rms(r[m, 2] - TRUE) * 100:.0f}"])
print(txt.table(rows, ["上線前每週誤差（百單）", "占幾成", "典型誤差（單）"]))


def fits(g):
    Y, out = city(g), []
    for since in (S - 6, S - 12, S - 26, S - 40, 0):
        for f in (None, free):
            c, _ = gap(Y, since=since, **({} if f is None else dict(fit=f)))
            out += [rms(c[since:S]), c[S:].mean() - TRUE]
    return out


r = sim.repeat(fits, 600, seed=36)
print("[貼得越緊不等於越準] 只用上線前最後幾週決定權重，600 座城市（第一種）")
rows = [[f"{n} 週"] + [f"{r[:, 4 * i].mean():.2f}", f"{rms(r[:, 4 * i + 1]) * 100:.0f}", f"{r[:, 4 * i + 2].mean():.2f}", f"{rms(r[:, 4 * i + 3]) * 100:.0f}"]
        for i, n in enumerate((6, 12, 26, 40, 56))]
print(txt.table(rows, ["資料", "守規矩：上線前", "典型誤差", "不守規矩：上線前", "典型誤差"]))


def lottery(g):
    """抽 k 區試辦，其餘當對照，用最普通的「各扣自己上線前的平均，再相減」。"""
    Y = city(g, "alike", effect=0)
    c = Y[S:].mean(0) - Y[:S].mean(0)
    pick = g.permutation(25)
    return [c[pick[:k]].mean() - c[pick[k:]].mean() for k in (1, 2, 4, 8, 12)]


r = sim.repeat(lottery, 2000, seed=40)
print("[如果當初多抽幾區] 25 區裡抽 k 區，2,000 座城市，減平均的典型誤差（單）")
print("  " + "、".join(f"{k} 區 {rms(r[:, i]) * 100:.0f}" for i, k in enumerate((1, 2, 4, 8, 12))))

"""以「上線第幾週」對齊的事件研究圖：迴歸版會互相汙染；乾淨版要小心每一段是由誰組成的。"""
from common import N, NAMES, ON, START, T, WEEK, att, by_cohort, np, panel, txt

Y, who, effect, *_ = panel()
M, real = by_cohort(Y, who), by_cohort(effect, who)
since = np.where(START[:, None] > 0, WEEK - START[:, None], -1)       # 沒上線的批放進基準
BLOCK = [(-39, -28), (-27, -16), (-15, -9), (-8, -2), (0, 3), (4, 11), (12, 20), (21, 32), (33, 44)]


def dynamic(A):
    """傳統寫法：每批一欄、每週一欄、上線第 k 週各一欄（k＝−1 當基準）。回傳 {k: 係數}。"""
    ks = [k for k in range(since.min(), since.max() + 1) if k != -1]
    c, t = np.repeat(np.arange(4), T), np.tile(np.arange(T), 4)
    X = np.column_stack([np.eye(4)[c], np.eye(T)[t], *((since.ravel() == k) * 1.0 for k in ks)])
    w = np.sqrt(N[c])
    b = np.linalg.lstsq(X * w[:, None], A.ravel() * w, rcond=None)[0]
    return dict(zip(ks, b[4 + T:]))


def clean(A):
    """先算每批每週（對照用還沒上線的），再把同一個 k 的各批照區數平均。"""
    each = {g: dict(zip(since[g], att(A, g))) for g in range(3)}
    out = {}
    for k in range(since.min(), since.max() + 1):
        have = [g for g in range(3) if k in each[g]]
        out[k] = sum(N[g] * each[g][k] for g in have) / sum(N[g] for g in have)
    return out


def truth():
    each = {g: dict(zip(since[g], real[g])) for g in range(3)}
    return {k: sum(N[g] * each[g][k] for g in range(3) if k in each[g]) / sum(N[g] for g in range(3) if k in each[g]) for k in range(since.min(), since.max() + 1)}


mean = lambda d, a, b: np.mean([d[k] for k in range(a, b + 1)])
pure, noisy, cs, answer = dynamic(real), dynamic(M), clean(M), truth()
rows = []
for a, b in BLOCK:
    have = "、".join(NAMES[g][1] for g in range(3) if a in since[g] and b in since[g])
    rows.append([f"{a}～{b}", have, f"{mean(answer, a, b):+.1f}", f"{mean(pure, a, b):+.1f}", f"{mean(noisy, a, b):+.1f}", f"{mean(cs, a, b):+.1f}"])
print(txt.table(rows, ["上線第幾週", "哪幾批", "真值", "迴歸，拿掉全部雜訊", "迴歸，真實資料", "先分批再平均"]))
late = {g: dict(zip(since[g], att(M, g))) for g in range(3)}
print("[第 12–20 週到第 21–32 週] 混在一起 " + f"{mean(cs, 12, 20):+.1f} → {mean(cs, 21, 32):+.1f}；只看都在的一、二批 "
      + " → ".join(f"{(N[0] * mean(late[0], a, b) + N[1] * mean(late[1], a, b)) / N[:2].sum():+.1f}" for a, b in ((12, 20), (21, 32))))

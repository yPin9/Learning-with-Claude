"""把 TWFE 拆成一堆 2×2：誰對誰、量到多少、占多少權重。--wrong 忘記乘上處理的變異，應該變紅。"""
from common import N, NAMES, ON, START, T, WEEK, by_cohort, np, panel, sys, twfe, txt

Y, who, effect, *_ = panel()
M, real = by_cohort(Y, who), by_cohort(effect, who)
share_on = ON.mean(1)                                             # 每一批有多少比例的週是「上線中」
rows = []


def add(treated, control, cells, pre):
    """cells 這段期間，treated 從沒上線變成上線，control 的狀態不變。"""
    post = cells & ~pre
    gap = lambda A: (A[treated, post].mean() - A[treated, cells & pre].mean()) - (A[control, post].mean() - A[control, cells & pre].mean())
    n, p = N[treated] + N[control], post.sum() / cells.sum()
    q = N[treated] / n
    size = (n * cells.mean()) ** 2 * q * (1 - q)
    weight = size if "--wrong" in sys.argv else size * p * (1 - p)
    kind = "從沒上線" if START[control] == 0 else "還沒上線" if START[control] > START[treated] else "已經上線"
    rows.append([kind, NAMES[treated], NAMES[control], WEEK[cells][0], WEEK[cells][-1], gap(M), gap(real), weight])


for k in range(3):
    add(k, 3, np.ones(T, bool), WEEK < START[k])
    for late in range(k + 1, 3):
        add(k, late, WEEK < START[late], WEEK < START[k])          # 晚的那批還沒上線：乾淨的比較
        add(late, k, WEEK >= START[k], WEEK < START[late])         # 早的那批已經上線：被當成對照組
w = np.array([r[-1] for r in rows])
w = w / w.sum()
order = ["從沒上線", "還沒上線", "已經上線"]
out = sorted(zip(rows, w), key=lambda r: order.index(r[0][0]))
print(txt.table([[f"{r[1]}對{r[2]}", r[0], f"{r[3]}–{r[4]}", f"{r[5]:+.1f}", f"{r[6]:+.1f}", f"{v:.1%}"] for r, v in out],
                ["誰對誰", "對照組當時", "用哪幾週", "量到", "只有真效果時", "權重"]))
got, want = w @ [r[5] for r in rows], twfe(M)
for kind in order:
    m = np.array([r[0] == kind for r in rows])
    print(f"  對照組{kind}：權重 {w[m].sum():.0%}，平均量到 {w[m] @ np.array([r[5] for r in rows])[m] / w[m].sum():+.1f}")
ok = np.isclose(got, want)
print(f"[核對] 九個比較加權起來 {got:+.3f}，迴歸係數 {want:+.3f}  {'ok' if ok else '不符'}")
sys.exit(not ok)

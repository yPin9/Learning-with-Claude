"""參考解答。數字都從成本表、歷史資料與流量表算出來，沒有一個是抄的。"""
from factory import ARRIVE, COSTS, MARGIN, MAX_SHARE, PEOPLE, TOL, est, history, np, stats

LEVEL, POWER, WORTH, EXTEND = 0.95, 0.80, 0.035, 50_000
COLS = ("orders", "ticket", "spend")
Z = stats.norm.ppf(0.5 + LEVEL / 2)

past = history()[list(COLS)].fillna(0)                      # 沒打開結帳頁的人是 0 單，不是「沒有資料」
SD = past.std()
cost = sum(total * 2 / weeks for _, total, weeks in COSTS)  # 每 14 天要付多少
BREAKEVEN = cost / MARGIN / PEOPLE
GAP = dict(orders=WORTH - BREAKEVEN, ticket=TOL["ticket"], spend=-TOL["spend"])  # 各自要看清楚的距離
NEED = {c: est.n_per_arm(GAP[c], SD[c], 1 - LEVEL, POWER) for c in COLS}
N = int(PEOPLE * MAX_SHARE * ARRIVE[14] / 2)


def analyse(df):
    a, b = (df[df.arm == i].fillna(0) for i in (0, 1))
    e = {c: est.diff(a[c], b[c], LEVEL) for c in COLS}
    return dict(srm=est.srm([len(a), len(b)]), **{c: (e[c].est, e[c].lo, e[c].hi) for c in COLS})


def place(lo, hi, line):
    """整段在線的上面 1、下面 −1、跨過去 0。"""
    return 1 if lo > line else -1 if hi < line else 0


def decide(r, stage):
    if r["srm"] < 0.001:
        return "查資料"
    win = place(r["orders"][1], r["orders"][2], BREAKEVEN)
    guard = min(-place(r["ticket"][1], r["ticket"][2], TOL["ticket"]), place(r["spend"][1], r["spend"][2], TOL["spend"]))
    if win < 0 or guard < 0:
        return "不上線"
    if win > 0 and guard > 0:
        return "上線"
    return "延長" if stage == 1 else "不上線"


def forecast(effect, more_tickets=0.0, reps=20_000, seed=1):
    """開跑前先演一遍：估計值從鐘形抽，套用同一個 decide。回傳（最後上線、第一次就得延長）的比例。"""
    g, rho = np.random.default_rng(seed), past.corr().loc["orders", "spend"]
    sd, true = SD[list(COLS)].to_numpy(), np.array([effect, more_tickets, effect * past.spend.sum() / past.orders.sum()])

    def batch(n):                                           # reps 次實驗，每列是三個指標的估計值
        z = g.normal(size=(reps, 3))
        z[:, 2] = rho * z[:, 0] + np.sqrt(1 - rho ** 2) * z[:, 2]  # 單數多的那一次，金額多半也多
        return true + z * sd * np.sqrt(2 / n)

    def judge(x, n, stage):
        h = Z * sd * np.sqrt(2 / n)
        return np.array([decide(dict(srm=0.5, **{c: (v, v - w, v + w) for c, v, w in zip(COLS, row, h)}), stage) for row in x.tolist()])

    first = batch(N)
    one = judge(first, N, 1)
    both = (N * first + EXTEND * batch(EXTEND)) / (N + EXTEND)  # 延長＝新的一批人，和第一批合起來看
    two = judge(both, N + EXTEND, 2)
    wait = one == "延長"
    return np.mean(np.where(wait, two, one) == "上線"), wait.mean()


worth, tie, broken = forecast(WORTH), forecast(BREAKEVEN), forecast(WORTH, TOL["ticket"])
DESIGN = dict(
    對誰="沒有免運卡、14 天內打開過 App 的使用者", 改動="店家列表就顯示外送費，相對於到結帳頁才顯示", 結果="完成單數，沒打開結帳頁的算 0 單",
    多久="每個人從分派起算 14 天", 摘要="平均差（新版 − 舊版），分母是分派人數",
    unit="user", primary="orders", breakeven=BREAKEVEN, worth=WORTH, level=LEVEL, power=POWER,
    need=NEED, n=N, enroll_days=14, total_days=28, extend=EXTEND,
    explore=["結帳成功率", "打開結帳頁的次數", "新用戶與老用戶", "離商圈三公里以上的人"],
    promise=dict(值得時上線=worth[0], 打平時上線=tie[0], 護欄破時上線=broken[0], 第一次就得延長=worth[1]),
)
VERDICTS = dict(甲="上線", 乙="延長", 丙="不上線")

if __name__ == "__main__":
    print(f"[打平點] 每 14 天成本 NT${cost:,.0f} ÷ 每單 {MARGIN} ÷ {PEOPLE:,} 人 ＝ {BREAKEVEN:.4f} 單／人")
    for c, name in zip(COLS, ("每人單數", "進線率", "每人金額")):
        print(f"[{name}] 標準差 {SD[c]:.4g}，要看清楚 {GAP[c]:.4g} → 每組 {NEED[c]:,} 人")
    print(f"[排程] 開放 14 天、每組 {N:,} 人，最後一人再等 14 天，第 28 天看結果")
    print("[開跑前的承諾]")
    for k, v in DESIGN["promise"].items():
        print(f"  {k} {100 * v:.1f}%")

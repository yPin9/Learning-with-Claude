"""打開答案：這份資料的真值、換 200 組種子的成績單、四種決定在三個世界裡的一年損益。"""
import sys

from case import ACTIVE, COUPON, CUT, FIXED, MARGIN, NEW_USERS, SEED, START, est, load, np, txt

import factory

sys.path.insert(0, str(factory.Path(__file__).resolve().parent / "solution"))
from analysis import analyze, panel, people  # noqa: E402

truth = factory.make(SEED)[1]
h, num = truth.hidden, analyze(load())
f = lambda v, d=2: f"{v:+.{d}f}"  # noqa: E731
print("[這份資料]")
print(txt.table([["每位因為通知才啟用的人多幾單（四週）", f(num["main"][0]), f(truth["complier"])], ["　其中在有保證的店多幾單", f(num["badge"][0]), f(h["gain_badge"])],
                 ["自己會啟用的人多幾單", "量不到", f(h["always"])], ["有標章比沒標章的店多幾 %", f(num["shop"][0], 1), f(truth["shop_gap"], 1)],
                 ["　有標章的店自己多幾 %", "量不到", f(h["shop_gain"], 1)], ["　沒標章的店被搬走幾 %", "量不到", f(h["shop_loss"], 1)], ["　整個平台多幾 %（頭四週）", "量不到", f(100 * h["region_first4"] / (250 * h["base"]), 1)],
                 ["12 區每千人每週多幾單（12 週平均）", f(num["did"][0], 1), f(truth["region"], 1)], ["遲到率的變化（百分點）", f(num["late_drop"], 1), f(h["late_effect"], 1)]], ["", "估計", "真值"]))


def cross(u):
    """從名單重建之後，範圍在打平點的哪一邊：（跨過, 整段高於, 整段低於）。"""
    on, off = u[u.sent == 1], u[u.sent == 0]
    push, e = on.activated.mean() - off.activated.mean(), est.iv(u.orders, u.activated, u.sent, u[["orders_pre"]])[0]
    line = (COUPON * (on.coupons.mean() - off.coupons.mean()) + FIXED / ACTIVE) / push / MARGIN
    return e.lo <= line <= e.hi, e.lo > line, e.hi < line


def one(seed):
    """同一組種子下，每一種做法的（估計, 下緣, 上緣）。"""
    d, t = load(seed), factory.make(seed)[1]
    u, L = people(d), d["letters"]
    iv = lambda x: est.iv(x.orders, x.activated, x.sent, x[["orders_pre"]])[0]  # noqa: E731
    y, late, on = panel(d)
    w = lambda a, b: y[:, a:b].mean(1)  # noqa: E731
    rise, s = w(START, 40) - w(16, START), d["shops"]
    past = np.arange(20)                                              # 用前 20 週畫各區自己的直線，避開挑選前的那一段
    B = np.linalg.lstsq(np.column_stack([np.ones(20), past]), y[:, :20].T, rcond=None)[0]
    line = B[0] + B[1] * (START + 39) / 2
    picked = np.column_stack([on, np.ones(40), late[:, START - 4:START].mean(1), w(12, 24) - w(0, 12)])
    a = s[s.live == 1]
    fake, flat = w(12, 24) - w(0, 12), w(24, 28) - w(20, 24)
    rows = [est.iv(L.orders, L.activated, L.sent)[0], iv(L.drop_duplicates("user")), iv(u), est.diff(u.orders[u.activated == 0], u.orders[u.activated == 1]), est.diff(rise[~on], rise[on]),
            est.diff((w(START, 40) - line)[~on], (w(START, 40) - line)[on]), est.ols(rise, picked).at(0), est.rdd(-100 * (a.orders / a.orders_pre - 1), a.late_pre, CUT, 4)]
    drop = late[:, START:].mean(1) - late[:, START - 4:START].mean(1)
    flags = [est.srm(L.groupby("sent").size()) < .0005, est.srm(L.drop_duplicates("user").groupby("sent").size()) < .0005, est.diff(flat[~on], flat[on]).p < .05,
             est.diff(fake[~on], fake[on]).p < .05, est.diff(drop[~on], drop[on]).est, *cross(u)]
    return [(e.est, e.lo, e.hi) for e in rows], [t[k] for k in ("complier",) * 4 + ("region",) * 3 + ("shop_gap",)], flags


REPS = 200
got = [one(s) for s in range(1000, 1000 + REPS)]
E, T, F = np.array([g[0] for g in got]), np.array([g[1] for g in got]), np.array([g[2] for g in got], float)
names = ["通知信：成長團隊的算法", "通知信：那張表只去重複列", "通知信：從名單重建", "啟用的減沒啟用的", "區：營運的算法", "區：扣掉各區前 20 週直線", "區：控制挑選依據與走勢", "店：門檻斷點"]
print(f"\n[換 {REPS} 組種子] 每一種做法對準自己的估計目標了嗎")
print(txt.table([[n, f(E[:, j, 0].mean()), f(T[:, j].mean()), f((E[:, j, 0] - T[:, j]).mean()), f"{E[:, j, 0].std():.2f}", f"{100 * ((E[:, j, 1] <= T[:, j]) & (T[:, j] <= E[:, j, 2])).mean():.0f}%"] for j, n in enumerate(names)],
                ["", "平均估計", "真值", "偏誤", "晃動", "套中"]))
r = 100 * F.mean(0)
print(f"  SRM 警報：數列數響 {r[0]:.0f}%，數人頭響 {r[1]:.0f}%。上線前八週的平行檢查響 {r[2]:.0f}%，假日期提前 16 週響 {r[3]:.0f}%")
print(f"  遲到率：第一批比其他區平均多降 {-F[:, 4].mean():.1f} 個百分點，保證的真正作用是 0")
print(f"  從名單重建的範圍：{r[5]:.0f}% 跨過打平點、{r[6]:.0f}% 整段高於、{r[7]:.0f}% 整段低於")


def variable(k, fade):
    """每位使用者每四週的淨賺（還沒扣固定費用）。k：效果是真值的幾倍；fade：剩幾成。"""
    out = 0
    for share, more in ((h["comp_share"], h["complier"]), (h["always_share"], h["always"])):
        lam = more / factory.NEW
        badge = factory.BADGE * lam + k * fade * ((1 - factory.BADGE) * factory.MOVE + factory.NEW) * lam
        out += share * (MARGIN * more * k * fade - COUPON * factory.LATE * badge)
    return out


def year(k, fades, run):
    """run(週) 回傳開放給幾個人、固定費用付幾成。回傳一年淨賺幾萬。"""
    return sum(run(w)[0] * variable(k, fades[w]) - run(w)[1] * FIXED for w in range(52)) / 4 / 1e4


print("\n[一年損益，萬元] 照真實機制算，並假設重看的那一次讀得對、固定費用跟著開放的人數走")
worlds = [("會退燒（工廠的設定）", 1, factory.FADE), ("不退燒", 1, np.ones(52)), ("完全沒用", 0, np.ones(52))]
rows = []
for name, k, fades in worlds:
    go = variable(k, fades[12]) * ACTIVE > FIXED
    plans = [lambda w: (ACTIVE, 1), lambda w: (ACTIVE, 1) if w < 12 or go else (0, 0), lambda w: (NEW_USERS / 2, NEW_USERS / 2 / ACTIVE) if w < 12 else (ACTIVE, 1) if go else (0, 0), lambda w: (0, 0)]
    rows.append([name] + [f"{year(k, fades, p):+,.0f}" for p in plans])
print(txt.table(rows, ["", "全台，一年後才看", "全台，第 12 週看", "抽籤試辦 12 週", "停辦"]))

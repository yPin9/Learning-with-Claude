"""把參考解答用在你手上的兩張表，再打開真值對答案。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "solution"))
from factory import ACTIONS, LINE, MISS, VISIBLE, est, np, shops, subscriptions, truth, txt  # noqa: E402
from reports import chance_over, churn_report, next3, warn  # noqa: E402

df, life = subscriptions(*VISIBLE["subscriptions"])
t, e, k = df.months_seen.to_numpy(), df.cancelled.to_numpy(), df.invite.to_numpy()
r, T = churn_report(df), truth(VISIBLE["subscriptions"][0])
print("[退訂報告]")
print(txt.table([[name, f"{(k == i).sum():,}", f"{r['still12'][i][0]:.0%}（{r['still12'][i][1]:.0%}～{r['still12'][i][2]:.0%}）", f"{T[i][0]:.0%}"] for i, name in ((0, "自己來的"), (1, "首月 1 元"))],
                ["", "幾份", "一年後還在訂", "真值"]))
print("  頭 12 個月平均少訂 {:.1f} 個月（{:.1f}～{:.1f}），真值 {:.1f}".format(-r["gap12"][0], -r["gap12"][2], -r["gap12"][1], T[0][1] - T[1][1]))
rows = []
for lo, hi in ((0, 1), (1, 3), (3, 6), (6, 18)):
    m = t > lo
    c = est.cox(np.minimum(t, hi)[m], (e * (t <= hi))[m], k[m]).at(0)
    rows.append([f"{lo}～{hi} 個月", f"{m.sum():,}", f"{np.exp(c.est):.2f}（{np.exp(c.lo):.2f}～{np.exp(c.hi):.2f}）"])
print(txt.table(rows, ["分段看", "人數", "風險比"]))

on = e == 0
p, now = next3(df, df[on]), t[on]
print(f"[接下來三個月] 還在訂的 {on.sum():,} 位，其中 {np.isnan(p).sum()} 位訂了超過 15 個月，資料看不到那麼遠，不預測")
left = life[on] - now <= 3
rows = []
for lo, hi in ((0, .10), (.10, .15), (.15, .20), (.20, .25), (.25, .30), (.30, 1)):
    m = (p >= lo) & (p < hi)
    rows.append([f"{lo:.0%}～{hi:.0%}" if hi < 1 else f"{lo:.0%} 以上", f"{m.sum():,}", f"{p[m].mean():.0%}", f"{left[m].mean():.0%}"])
print(txt.table(rows, ["預測退訂機率", "幾位", "平均說", "後來真的退"]))

d, q = shops(VISIBLE["shops"])
P, bad = chance_over(d), q > LINE
rank = np.argsort(-P, kind="stable")
show = [*rank[:3], *rank[40:43], *np.flatnonzero((d.late / d.orders).to_numpy() > .56)]
print(f"[店家] 真正超過 {LINE:.0%} 的有 {bad.sum()} 家")
print(txt.table([[f"#{i}", f"{d.orders[i]} 中 {d.late[i]}", f"{d.late[i] / d.orders[i]:.0%}", f"{P[i]:.0%}", f"第 {np.flatnonzero(rank == i)[0] + 1} 家", f"{q[i]:.0%}"] for i in show],
                ["店", "資料", "報表", "超標的機率", "排在", "真正遲到率"]))
rows = []
for name, w in ACTIONS.items():
    o = warn(d, w, MISS)
    up = np.isin(d.shop, o["shops"])
    rows.append([name, len(o["shops"]), f"{o['wrong']:.1f}", (up & ~bad).sum(), f"{o['missed']:.1f}", (~up & bad).sum()])
print(txt.table(rows, ["", "放幾家", "說會錯怪", "實際", "說會漏掉", "實際"]))

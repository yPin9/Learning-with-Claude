"""董事會只看得到兩張快照的差。同一家公司，尺換了會看到什麼；尺沒換，一季的正常晃動有多大。"""
import numpy as np
from metrics import NEW, lookup, span
from pslib.fmt import table

Q = ["2025-12", "2026-03", "2026-06", "2026-09", "2026-12"]; f = lambda k, q: lookup(f"{k}@{q}")[1]
row = lambda k, u="": [k, *(f"{f(k, q):.1f}{u}" for q in Q)]
print("[兩把尺，五次季底]"); table([row("跑道"), row("跑道用現金流算"), row("淨留存", "%"), row("淨留存只算留下的", "%")], ["", *Q])
a, b, c = f("跑道", "2026-09"), f("跑道", "2026-12"), f("跑道用現金流算", "2026-12"); print(f"  同一把尺：九月 {a:.1f} → 十二月 {b:.1f} 個月；中途換尺：九月 {a:.1f} → 十二月 {c:.1f} 個月")
x, y = f("淨留存只算留下的", "2026-09"), f("淨留存", "2026-12"); print(f"  留存反過來：上一季報 {x:.0f}%、這一季改正成 {y:.0f}%，看起來掉了 {x - y:.0f} 點；同一把尺其實是 {f('淨留存', '2026-09'):.1f}% → {y:.1f}%")

print("[新增月費少了三成，少在哪裡] 每月平均，萬元；括號是那一季的家數")
seg = NEW.assign(g=np.where(NEW.segment == "連鎖", "連鎖", "其他三群")); cell = lambda g, q: (lambda z: f"{z.mrr_delta.sum() / 3e4:.1f}（{len(z)}）")(seg[(seg.g == g) & seg.month.isin(span(q, 3))])
table([[g, *(cell(g, q) for q in Q[1:])] for g in ("連鎖", "其他三群")] + [["合計", *(f"{f('新增月費', q):.1f}" for q in Q[1:])]], ["", "第一季", "第二季", "第三季", "第四季"])


def ordinary(n=20_000, seed=38):
    """假設 2026 年四季的速度其實一樣：每群的家數照平均隨機來，月費從那一群去年的客戶裡抽。回傳 n 個「一季的每月新增月費」。"""
    r = np.random.default_rng(seed); tot = np.zeros(n); y = NEW[NEW.month >= "2026-01"]
    if y.empty: raise ValueError("沒有 2026 年的新客")
    for _, g in y.groupby("segment"):
        v = g.mrr_delta.to_numpy(float); k = r.poisson(len(v) / 4, n); pick = r.choice(v, k.sum()); tot += np.bincount(np.repeat(np.arange(n), k), pick, n)
    return tot / 3e4


z = ordinary(); now, line = f("新增月費", "2026-12"), lookup("門檻新增月費")[1]
print(f"[速度完全沒變時，一季會晃多大] 八成落在 {np.percentile(z, 10):.1f}～{np.percentile(z, 90):.1f} 萬；低到第四季的 {now:.1f} 萬以下：{(z <= now).mean():.0%}；低於門檻 {line:.1f} 萬：{(z < line).mean():.0%}")
w = (z[::2] + z[1::2]) / 2; print(f"  連兩季平均都這麼低：{(w <= now).mean():.1%}")

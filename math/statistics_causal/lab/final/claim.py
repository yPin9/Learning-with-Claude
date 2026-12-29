"""三份已經送到執行長桌上的說法，照各隊自己的算法重算一次。"""
from case import COUPON, START, est, load, np

d = load()
R, S, L = d["regions"], d["shops"], d["letters"]
Y, Z = (R.pivot(index="region", columns="week", values=c).to_numpy() for c in ("y", "late"))
on = R.groupby("region")["first"].first().to_numpy() == 1
gap = lambda M, a, b: M[:, a:b].mean(1)  # noqa: E731
after = gap(Y, START, 40) - gap(Y, 16, 28)
e, flat = est.diff(after[~on], after[on]), (gap(Y, 24, 28) - gap(Y, 20, 24))
p = est.diff(flat[~on], flat[on])
print("[營運] 第一批 12 區，是最近四週遲到最嚴重的")
print(f"  遲到率 {gap(Z, 24, 28)[on].mean():.1f}% → {gap(Z, START, 40)[on].mean():.1f}%；單數上線前後 {after[on].mean():+.1f}")
print(f"  扣掉同期沒上線的 28 區：{e.est:+.1f}（{e.lo:.1f}～{e.hi:.1f}）單，每千人每週。上線前八週走勢一樣：p={p.p:.2f}")
near = S[(S.live == 1) & ((S.late_pre - 10).abs() < 4)]
j = est.rdd(-100 * (near.orders / near.orders_pre - 1), near.late_pre, 10, 4)
print(f"[業務] 遲到率剛好低於 10% 的店，比剛好沒過的多成長 {j.est:.1f}%（{j.lo:.1f}～{j.hi:.1f}）")
s = L.sent == 1
itt, act = est.diff(L.orders[~s], L.orders[s]), L.activated[s].mean() - L.activated[~s].mean()
print(f"[成長] 通知信兩組人數 {(~s).sum():,} 與 {s.sum():,}，SRM p={est.srm([(~s).sum(), s.sum()]):.2f}，沒有異常")
print(f"  收到通知的人多 {itt.est:.3f} 單，啟用率多 {100 * act:.1f} 個百分點 → 每位啟用的人多 {itt.est / act:.2f} 單")

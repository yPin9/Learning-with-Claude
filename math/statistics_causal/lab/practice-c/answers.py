"""打開十份報告的答案：簡報的區間、照參考解答重算的區間、工廠裡真正的效果。最後驗算承諾的誤擋。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "solution"))
from analyzer import BLOCK_GOOD, STRICT, analyze  # noqa: E402
from factory import BARS, EVEN, GUARD, KINDS, N, WORLDS, WORTH, est, np, report, txt  # noqa: E402
from reports import raw  # noqa: E402

TRUE = dict(甲=0, 乙=.01, 丙=.01, 丁=.030, 戊=.06, 己=.09, 庚=.07, 辛=.005, 壬=0, 癸=.03)  # 和 factory.report 裡寫的相同
rows = []
for k in WORLDS:
    df, P = report(k)
    r, e, u = analyze(df, P), raw(df, P)[2], 100 if P["metric"] == "結帳成功率" else 1
    ci = "不給數字" if r["lo"] is None else f"{u * r['lo']:+.3f}～{u * r['hi']:+.3f}"
    rows.append([k, f"{u * e.lo:+.3f}～{u * e.hi:+.3f}", ci, r["verdict"], "、".join(r["why"]) or "—", f"{u * TRUE[k]:+.3f}", f"{u * P['breakeven']:.2f}"])
print(txt.table(rows, ["", "簡報的區間", "重算的區間", "判定", "理由", "真正的效果", "打平點"]))

one = lambda k: report(k)[0].drop_duplicates("user")
two = lambda d: (d[d.arm == 0], d[d.arm == 1])
print("\n[線索]")
a, b = two(one("丙"))
print(f"  丙　{len(a):,} 比 {len(b):,}，新版少 {1 - len(b) / len(a):.1%}，人數檢定 p = {est.srm([len(a), len(b)]):.0e}；舊手機 {np.sum(a.old_phone)} 比 {np.sum(b.old_phone)}，一單都沒有的人 {np.sum(a.orders == 0):,} 比 {np.sum(b.orders == 0):,}")
a, b = two(one("壬"))
x = est.diff(a.orders_pre, b.orders_pre)
print(f"  壬　實驗開始之前，新版那組就多點 {x.est:+.3f} 單（{x.lo:+.3f}～{x.hi:+.3f}），p = {x.p:.0e}；人數檢定 p = {est.srm([len(a), len(b)]):.2f}")
c = est.cuped(one("壬").orders, one("壬").orders_pre, one("壬").arm)[0]
print(f"  　　用 CUPED 調整：{raw(*report('壬'))[2].est:+.3f} → {c.est:+.3f}（{c.lo:+.3f}～{c.hi:+.3f}），真正的效果是 0")
d = report("癸")[0]
print(f"  癸　{len(d):,} 列，不重複的使用者 {d.user.nunique():,} 人")
a, b = two(one("丁"))
print(f"  丁　標準誤：當成 {a.sessions.sum() + b.sessions.sum():,} 次獨立的結帳 {100 * raw(*report('丁'))[2].se:.2f} 點，以人為單位 {100 * est.diff_ratio(a.orders, a.sessions, b.orders, b.sessions).se:.2f} 點")
a, b = two(one("己"))
t = est.diff_prop(a.ticket.sum(), len(a), b.ticket.sum(), len(b))
print(f"  己　進線率 {a.ticket.mean():.1%} → {b.ticket.mean():.1%}，差 {100 * t.est:+.2f} 點（{100 * t.lo:+.2f}～{100 * t.hi:+.2f}），容忍幅度 {100 * report('己')[1]['guard']:.1f} 點")
a, b = two(one("乙"))
e = est.diff(a.orders, b.orders)
print(f"  乙　(估計 − 打平點) ÷ 標準誤 ＝ {(e.est - 0.02) / e.se:.2f}；第 4 天就停，照 alpha 花費要 {BARS[0]:.2f}")

df, P = KINDS["乾淨，而且值得"](np.random.default_rng(3))
se = est.cuped(df.orders, df.orders_pre, df.arm)[0].se
sg = np.sqrt(2 * 0.03 * 0.97 / (N / 2))
a, b = (est.stats.norm.cdf(gap / s - 1.96) for gap, s in ((WORTH - EVEN, se), (GUARD, sg)))
print(f"\n[承諾] 主指標過關 {a:.1%} × 護欄過關 {b:.1%} × 兩道警報都沒誤響 {(1 - STRICT) ** 2:.1%} → 誤擋 {1 - a * b * (1 - STRICT) ** 2:.1%}（我填 {BLOCK_GOOD:.0%}）")
sys.exit(int(abs(1 - a * b - BLOCK_GOOD) > 0.03))

"""三份實驗結果，同一個改動在三個平行世界。上半是簡報會放的，下半是你的設計書要看的。"""
from factory import N_REPORT, WORLDS, est, report, txt

for k in WORLDS:
    df = report(k)
    a, b = (df[df.arm == i] for i in (0, 1))
    s = est.diff_ratio(a.orders.fillna(0), a.checkouts.fillna(0), b.orders.fillna(0), b.checkouts.fillna(0))
    m = est.diff(a.orders.dropna(), b.orders.dropna())
    print(f"== {k}　舊版 {len(a):,} 人、新版 {len(b):,} 人")
    print(f"  [簡報] 結帳成功率 {100 * s.est:+.1f} 個百分點（{100 * s.lo:+.1f}～{100 * s.hi:+.1f}）；打開過結帳頁的人，平均單數 {m.est:+.3f}（p={m.p:.1g}）")
    rows = []
    for name, c, q, line in (("每人單數", "orders", 1, "打平點 ＝ ？"), ("進線率（百分點）", "ticket", 100, "最多 +0.4"), ("每人金額（NT$）", "spend", 1, "最少 -8")):
        e = est.diff(a[c].fillna(0), b[c].fillna(0))
        f = "{:+.3f}" if c == "orders" else "{:+.2f}" if c == "ticket" else "{:+.1f}"
        rows.append([name, *(f.format(q * v) for v in (e.est, e.lo, e.hi)), line])
    print(txt.table(rows, ["全部分派到的人", "新版 − 舊版", "下緣", "上緣", "界線"]))

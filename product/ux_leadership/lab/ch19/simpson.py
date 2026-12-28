"""放量比例中途改變，合併起來方向就反了。數字是為了示範而設的。"""
#        (期間, control 人數, control 成功率, variant 人數, variant 成功率)
WEEKS = [("第 1 週（旺季，會議室常滿）", 5000, 0.50, 5000, 0.53),
         ("第 2 週（連假前，會議室很空）", 9000, 0.75, 1000, 0.78)]
for name, nc, pc, nv, pv in WEEKS:
    print(f"  {name}  control {pc:.0%}（{nc} 人）  variant {pv:.0%}（{nv} 人）  差 {100 * (pv - pc):+.0f}")
c = sum(w[1] * w[2] for w in WEEKS) / sum(w[1] for w in WEEKS)
v = sum(w[3] * w[4] for w in WEEKS) / sum(w[3] for w in WEEKS)
print(f"  兩週合併  control {c:.1%}  variant {v:.1%}  差 {100 * (v - c):+.1f}")
tot = [w[1] + w[3] for w in WEEKS]
adj = sum(t * (w[4] - w[2]) for t, w in zip(tot, WEEKS)) / sum(tot)
print(f"  先算每週的差，再依人數加權：{100 * adj:+.1f}")

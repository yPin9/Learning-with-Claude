"""前置時間拆成四段：每一隊塞在不同的地方。中位小時，2026 年下半年；司機隊多看一段上半年。"""
import sys
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import T2, TEAMS, between, rows
from ellab.delivery import dora, flow, stages

A, B, H1 = T2, D(2027, 1, 1), D(2026, 1, 1)
prs = rows("prs")
print("           寫  等審查  來回  等部署  全程")
for label, t, a, b in [(t, t, A, B) for t in TEAMS] + [("司機隊上半年", "司機隊", H1, A)]:
    s = stages([p for p in between(prs, "deployed", a, b) if p["team"] == t])
    big = max(list(s)[:-1], key=s.get)
    print(f"  {label:<7}" + "".join(f"{s[k]:6.0f}" for k in s) + f"   最長：{big}")
print("[司機隊] 上半年 → 下半年")
x, y, fx, fy = dora("司機隊", H1, A), dora("司機隊", A, B), flow("司機隊", H1, A), flow("司機隊", A, B)
for name, k, f in (("前置時間（小時）", "lead_time_h", "{:.0f}"), ("每週部署", "deploys_per_week", "{:.1f}"), ("恢復時間（分鐘）", "recovery_min", "{:.0f}"), ("變更失敗率", "fail_rate", "{:.0%}"), ("部署返工率", "rework_rate", "{:.0%}")):
    print(f"  {name:<9} {f.format(x[k])} → {f.format(y[k])}")
print(f"  每週完成的工作項目 {fx['done_per_week']:.1f} → {fy['done_per_week']:.1f}")

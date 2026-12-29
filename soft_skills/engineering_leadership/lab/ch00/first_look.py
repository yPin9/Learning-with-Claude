"""第一眼：只看部署次數排名，再看同一段期間完成了多少事。"""
import sys
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import TEAMS
from ellab.delivery import dora, flow

A, B, C = D(2026, 1, 1), D(2026, 7, 1), D(2027, 1, 1)
print("團隊      每週部署（上半年→下半年）   每週完成的工作項目（上半年→下半年）")
for t in sorted(TEAMS, key=lambda t: -dora(t, B, C)["deploys_per_week"]):
    a, b, fa, fb = dora(t, A, B), dora(t, B, C), flow(t, A, B), flow(t, B, C)
    print(f"{t}    {a['deploys_per_week']:4.1f} → {b['deploys_per_week']:4.1f}                 {fa['done_per_week']:.1f} → {fb['done_per_week']:.1f}")
d = dora("司機隊", B, C)
print(f"司機隊下半年 {d['n_deploys']} 次部署，其中 {d['empty_deploys']} 次沒有帶任何變更")

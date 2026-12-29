"""28 件事故：指揮的人自己修，和分開做，從發現到緩解各花多久。相關，不是因果。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import rows
from ellab.stats import bootstrap, median

I = [dict(i, fix=i["mitigated_min"] - i["detected_min"]) for i in rows("incidents")]
A, B = [i for i in I if i["commander_is_fixer"]], [i for i in I if not i["commander_is_fixer"]]
print("[從發現到緩解，分鐘]")
for name, x in (("指揮兼修復", A), ("分開做　　", B)):
    v = [i["fix"] for i in x]; lo, hi = bootstrap(v)
    print(f"  {name} {len(x):>2} 件　中位數 {median(v):>3.0f}（{lo:.0f}～{hi:.0f}）")
r = np.random.default_rng(39); v = np.array([i["fix"] for i in I], float); f = np.array([i["commander_is_fixer"] for i in I]) == 1
gap = np.median(v[f]) - np.median(v[~f])
sh = [(lambda g: np.median(v[g]) - np.median(v[~g]))(r.permutation(f)) for _ in range(10000)]
print(f"  差 {gap:.0f} 分鐘；標籤隨便貼，也差這麼多的機會 {np.mean(np.array(sh) >= gap):.1%}")
print("[照嚴重度分開看]　件數與中位數")
for s in (1, 2, 3):
    x, y = [i["fix"] for i in A if i["severity"] == s], [i["fix"] for i in B if i["severity"] == s]
    print(f"  {s} 級　兼修復 {len(x):>2} 件 {median(x):>4.0f}　　分開 {len(y)} 件 {median(y):>4.0f}")
E = [i for i in I if i["exec_in_channel"]]
print(f"[高階主管進頻道] {len(E)} 件，其中 {sum(i['commander_is_fixer'] for i in E)} 件是指揮兼修復；中位數 {median(i['fix'] for i in E):.0f}，其他 {len(I) - len(E)} 件 {median(i['fix'] for i in I if not i['exec_in_channel']):.0f}")
print(f"  這 {len(E)} 件裡，一級事故 {sum(i['severity'] == 1 for i in E)} 件；全部一級事故共 {sum(i['severity'] == 1 for i in I)} 件")

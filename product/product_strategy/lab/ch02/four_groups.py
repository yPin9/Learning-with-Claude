"""四個區隔各占多少家數、多少收入，以及過去一年的成長來自誰。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data, unit
from pslib.fmt import bar, pad, pct

s = unit.snapshot(); old = unit.snapshot("2025-12"); n = sum(v["n"] for v in s.values()); r = sum(v["mrr"] for v in s.values())
grow = r - sum(v["mrr"] for v in old.values())
for k in data.SEGMENTS:
    v = s[k]
    print(f"{k}  {v['n']} 家，平均月費 {v['arpa']:,.0f} 元；一年來增加的 MRR 占全公司 {pct((v['mrr'] - old[k]['mrr']) / grow, 0)}")
    print(f"  家數 {pad(pct(v['n'] / n), 6)} {bar(v['n'] / n, 1, 40)}\n  收入 {pad(pct(v['mrr'] / r), 6)} {bar(v['mrr'] / r, 1, 40)}")

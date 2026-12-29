"""預算換一個數字，期望值最高的組合就換一組。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import portfolio as p

b = p.bets()
for budget in (300, 600, 900, 1200):
    v, cost, ids = p.best(b, budget)[0]
    print(f"{budget:>5} 萬：{'＋'.join(ids)}（投入 {cost:.0f}，期望淨值 {v:.0f}）")

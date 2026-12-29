"""兩個選項靠同一個前提成立時，會一起輸。平均成功率不變，只改「有沒有共同原因」。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import portfolio as P
from pslib.fmt import table

b = P.bets(); p, gm, cost = P.mid(b, "p"), P.mid(b, "annual_gm"), P.mid(b, "cost"); RIGHT, LOW = .6, .4      # 假設：連鎖的診斷有六成機會是對的；不對時成功率只剩原本的四成
hi = {i: (p[i] - (1 - RIGHT) * p[i] * LOW) / RIGHT for i in ("B2", "B3")}; lo = {i: p[i] * LOW for i in hi}
if max(hi.values()) > 1: sys.exit("這組假設讓成功率超過 100%，換一組")
print("[同一個前提] " + "、".join(f"{i} 平均 {p[i]:.1%}：診斷對 {hi[i]:.0%}、診斷錯 {lo[i]:.0%}" for i in hi)); fail = lambda q: (1 - q["B2"]) * (1 - q["B3"])
ev = lambda t: sum(p[i] * gm[i] * 3 - cost[i] for i in t)
table([["B2＋B3，當成互不相干", f"{cost[['B2', 'B3']].sum():.0f}", f"{ev(('B2', 'B3')):.0f}", f"{fail(p):.0%}"], ["B2＋B3，靠同一個診斷", f"{cost[['B2', 'B3']].sum():.0f}", f"{ev(('B2', 'B3')):.0f}", f"{RIGHT * fail(hi) + (1 - RIGHT) * fail(lo):.0%}"],
       ["B2＋B4，前提不同", f"{cost[['B2', 'B4']].sum():.0f}", f"{ev(('B2', 'B4')):.0f}", f"{(1 - p['B2']) * (1 - p['B4']):.0%}"]], ["", "投入", "期望淨值", "兩個都失敗"])

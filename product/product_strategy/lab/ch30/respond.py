"""乙降價之後 12 個月，三種回應的毛利差多少。基準是「乙沒有降價」。流失反應是假設的範圍。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data, unit
from pslib.fmt import table

CUT, DEAL = .20, .15                                     # 全面跟降兩成；個別報價讓一成五
SEG = data.SEGMENTS; c = data.customers(); m = data.mrr_matrix()[data.LAST]; e = data.load("mrr_events"); first = e[e.type == "new"].set_index("customer_id").mrr_delta
live = c[~c.churned]; mrr = {s: float(m[live[live.segment == s].customer_id].sum()) for s in SEG}; n = live.segment.value_counts()
new = c[(c.start_month >= "2026-01") & (c.promo == 0)]; per = {s: (new.segment == s).sum() / 12 for s in SEG}; start = {s: float(first[new[new.segment == s].customer_id].mean()) for s in SEG}
GM = {s: unit.margin(mrr[s] / n[s], s) * n[s] for s in SEG}; NM = {s: unit.margin(start[s], s) for s in SEG}; HALF, RAMP = 6, 78      # 一年內平均離開＝損失半年；每月新客累計 78 個月份
#            現有客戶多走（單、多、連、診）、新客少來、跟降擋得回來、拿乙來談的比例
CASES = {"反應小": ((.01, .01, .00, .00), .05, .8, .05), "反應中": ((.04, .03, .02, .01), .15, .5, .10), "反應大": ((.10, .08, .06, .03), .30, .3, .25)}


def loss(extra, fewer):
    """不跟的話，12 個月少賺多少毛利。"""
    return sum(GM[s] * x * HALF + NM[s] * per[s] * fewer * RAMP for s, x in zip(SEG, extra))
def give(rate, share=1.0):
    """降價讓掉的錢：現有客戶立刻全年少收，新客從來的那個月起少收。"""
    return sum((mrr[s] * 12 + start[s] * per[s] * RAMP) * rate * share * (1 - data.PAY_RATE) for s in SEG)


print(f"[基準] 每月毛利 {sum(GM.values()) / 1e4:.0f} 萬；全面降 {CUT:.0%}，12 個月少收 {give(CUT) / 1e4:.0f} 萬")
rows = []
for k, (extra, fewer, back, ask) in CASES.items():
    a = loss(extra, fewer); full = a * (1 - back) + give(CUT); part = a * (1 - back) + give(DEAL, ask); gone = sum(n[s] * x for s, x in zip(SEG, extra))
    rows.append([k, f"{gone:.0f} 家", f"{fewer:.0%}", f"{ask:.0%}", *[f"−{v / 1e4:,.0f}" for v in (a, full, part)]])
table(rows, ["", "現有多走", "新客少來", "拿乙來談", "不跟", f"全面跟降 {CUT:.0%}", f"只給拿乙來談的 {DEAL:.0%}"])
extra, fewer, back, ask = CASES["反應大"]; need = give(CUT) / back / loss(extra, fewer)
print(f"[打平] 就算是「反應大」，也要再嚴重 {need:.1f} 倍，全面跟降才和不跟一樣")
back = CASES["反應中"][2]; s = [x / 100 for x in range(5, 101, 5) if loss(*CASES["反應中"][:2]) * back < give(DEAL, x / 100)]
print(f"[個別報價的邊界] 反應中的情況下，來要折扣的客戶超過 {s[0]:.0%}，個別報價就不如不跟" if s else "[個別報價的邊界] 沒有")

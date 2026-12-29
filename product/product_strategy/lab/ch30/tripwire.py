"""警戒線：過去平常的月份就會有幾家換到別家？多到幾家才值得改變主意（假設彼此獨立，卜瓦松）。"""
import sys
from math import exp, factorial
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data
from pslib.fmt import table

def tail(k, lam): return 1 - sum(exp(-lam) * lam ** i / factorial(i) for i in range(k))
def line(lam): return next(k for k in range(1, 100) if tail(k, lam) < .02)
c = data.customers(); sw = c[c.churn_reason == "換別家"].churn_month.value_counts().reindex(data.MONTHS[-12:], fill_value=0); d = data.load("deals"); lost = d[d.competitor == "排班工具乙"].close_month
if sw.sum() == 0 or lost.empty: sys.exit("沒有歷史可以算")
print("[2026 每月換別家] " + "、".join(f"{int(k[5:])} 月 {v}" for k, v in sw.items()))
multi = c[(c.churn_reason == "換別家") & (c.segment == "多店")].churn_month; count = lambda m, start: int((m >= start).sum()); rows = []
for n, m, k in (("全部客戶，離開且填「換別家」", c[c.churn_reason == "換別家"].churn_month, "家"), ("其中多店", multi, "家"), ("連鎖商機輸給乙", lost, "筆")):
    y, h = count(m, "2026-01") / 4, count(m, "2026-07") / 2; rows.append([n, f"{y:.1f}", f"{line(y)} {k}", f"{h:.1f}", f"{line(h)} {k}", f"{tail(line(y), h):.0%}"])
print("[警戒線] 看滿三個月；線訂在「平常碰到的機會低於 2%」的地方"); table(rows, ["", "照全年，平常", "警戒線", "照下半年，平常", "警戒線", "用全年的線會誤響"])
h = count(c[c.churn_reason == "換別家"].churn_month, "2026-07") / 6; x = int(sw.iloc[-1]); print(f"[十二月的 {x} 家] 下半年平均每月 {h:.1f} 家，單月 {x} 家以上平常就有 {tail(x, h):.0%} 的機會")

"""用自己的舊帳校正九成日期，站在當時只看得到已經做完的件，一件一件往前走。"""
from datetime import datetime, timedelta

from record import C, pct, rate, ratio

FIRST = 6  # 至少有幾件舊帳才開始用
hit_eng = hit_own = n = 0
width = []
for r in C:
    old = [x for x in C if x["made"] + timedelta(days=x["actual_days"]) <= r["made"]]
    if len(old) < FIRST:
        continue
    own = pct(map(ratio, old), 90) * r["eng_p50_days"]
    n += 1
    hit_eng += r["actual_days"] <= r["eng_p90_days"]
    hit_own += r["actual_days"] <= own
    width.append((r["eng_p90_days"] / r["eng_p50_days"], own / r["eng_p50_days"]))
print(f"[往前走的檢查] 有至少 {FIRST} 件舊帳可用的承諾，{n} 件")
print("  工程憑感覺的九成日期，做到的", rate(hit_eng, n), f"｜平均是五成估計的 {sum(a for a, _ in width) / n:.2f} 倍")
print("  用舊帳換算的九成日期，做到的", rate(hit_own, n), f"｜平均是五成估計的 {sum(b for _, b in width) / n:.2f} 倍")
then = [x for x in C if x["made"] + timedelta(days=x["actual_days"]) <= datetime(2026, 3, 19)]
print("[3/19 當天查得到的舊帳] 九成日期做到的", rate(sum(x["actual_days"] <= x["eng_p90_days"] for x in then), len(then)))

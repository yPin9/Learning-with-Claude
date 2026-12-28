"""要多少人才量得出來？用 control 組的資料估變異，再算每組人數（雙尾 5%、檢定力 80%）。"""
import csv
import numpy as np
from scipy import stats

X = np.array([[int(r["attempts"]), int(r["successes"]), int(r["cancelled_24h"])]
              for r in csv.DictReader(open("data/ab_booking_form.csv", encoding="utf-8")) if r["group"] == "control"])
K = (stats.norm.ppf(0.975) + stats.norm.ppf(0.8)) ** 2 * 2  # 約 15.7，就是「16 倍變異 ÷ 差距平方」的 16


def var1(num, den):  # 單一使用者對比值的變異
    r = num.sum() / den.sum()
    return np.var(num - r * den, ddof=1) / den.mean() ** 2


vc, vg = var1(X[:, 1], X[:, 0]), var1(X[:, 2], X[:, 1])
print(f"係數 {K:.1f}")
print("想偵測的差距    完成率：每組人數    24 小時內取消率：每組人數")
for d in (0.05, 0.03, 0.02, 0.01, 0.005):
    print(f"  {100 * d:>4} 個百分點  {K * vc / d ** 2:>10,.0f}{'':16}{K * vg / d ** 2:>10,.0f}")
n = 2000
print(f"反過來：每組 {n} 人，看得出的最小差距 完成率 {100 * (K * vc / n) ** 0.5:.1f}、取消率 {100 * (K * vg / n) ** 0.5:.1f} 個百分點")

print("[改以租戶分組] 400 家、每家 80 人，每組最多 200 家、16,000 人")
for icc in (0, 0.02, 0.05, 0.10):
    de = 1 + 79 * icc
    eff = 16000 / de
    print(f"  同公司相關 ICC={icc:.2f}：設計效應 {de:4.1f}，每組等於 {eff:>6,.0f} 個獨立的人，看得出 {100 * (K * vc / eff) ** 0.5:.1f} 個百分點")

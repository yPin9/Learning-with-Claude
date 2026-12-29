"""一頁結帳：三條下界，與兩種樣本大小。"""
import numpy as np
from scipy import stats

from common import checkout, est, txt

df, truth = checkout()
c = df.groupby("arm")[["orders", "sessions"]].sum()
a, b = df[df.arm == 0], df[df.arm == 1]
e = est.diff_ratio(a.orders, a.sessions, b.orders, b.sessions)
print(f"[一頁結帳] 成功率 {100 * e.est:+.2f} 個百分點，標準誤 {100 * e.se:.3f}")
rows = []
for lv in (0.80, 0.90, 0.95, 0.99):
    q = stats.norm.ppf(0.5 + lv / 2)
    rows.append([f"{100 * lv:.0f}%", f"±{q:.2f}", f"{100 * (e.est - q * e.se):+.2f}～{100 * (e.est + q * e.se):+.2f}", f"{q / 1.96:.2f}"])
print(txt.table(rows, ["信心水準", "倍數", "雙側區間", "寬度（95%＝1）"]))
q = stats.norm.ppf(0.95)
print(f"  95% 單側下界：{100 * (e.est - q * e.se):+.2f}（倍數 {q:.3f}）")
print(f"  打開答案：真值 {100 * truth.open()['conversion_lift']:+.2f}")

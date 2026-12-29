"""同一份消費資料的三個數字，以及大戶占多少。"""
import numpy as np

from common import skew, spend, txt

y = spend()
big = np.sort(y)[::-1]
print(f"[對照組] {len(y):,} 人，每人兩週消費（NT$）")
print(txt.hist(y, bins=12, lo=0, hi=2400, mark={"中位數": np.median(y), "平均": y.mean()}, fmt="{:>7,.0f}"))
print(f"  平均 {y.mean():.0f}、中位數 {np.median(y):.0f}、P90 {np.quantile(y, 0.9):.0f}、P99 {np.quantile(y, 0.99):,.0f}、最大 {y.max():,.0f}；偏態 {skew(y):.2f}")
print(f"  低於平均的人占 {100 * (y < y.mean()).mean():.0f}%，一毛都沒花的占 {100 * (y == 0).mean():.0f}%")
print("[誰花的錢] 從最大戶往下數")
print(txt.table([[f"前 {100 * q:g}%", f"{round(q * len(y)):,}", f"{100 * big[:round(q * len(y))].sum() / big.sum():.0f}%"] for q in (0.01, 0.1, 0.2, 0.5)],
                ["", "幾人", "占總額"]))
print("[推總額] 用一個數字乘上人數")
total = y.sum()
print(txt.table([[k, f"{v:.0f}", f"{v * len(y) / 1e4:,.0f} 萬", f"{100 * (v * len(y) / total - 1):+.0f}%"]
                 for k, v in (("平均", y.mean()), ("中位數", np.median(y)))], ["用哪個", "每人", "× 人數", "和實際總額差"]))

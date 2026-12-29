"""十萬張訂單的計數表：不用公式，只用數的。"""
from common import BASE, FALSE, HIT, txt

N = 100_000
fraud = round(N * BASE)
ok = N - fraud
a, b = round(fraud * HIT), round(ok * FALSE)
print(txt.table([["真的詐欺", f"{a:,}", f"{fraud - a:,}", f"{fraud:,}"],
                 ["正常訂單", f"{b:,}", f"{ok - b:,}", f"{ok:,}"],
                 ["合計", f"{a + b:,}", f"{N - a - b:,}", f"{N:,}"]], ["", "響了", "沒響", "合計"]))
print(f"[聯合] 是詐欺而且響了      {a:,} ÷ {N:,} = {100 * a / N:.3f}%")
print(f"[邊際] 響了，不管是不是詐欺 {a + b:,} ÷ {N:,} = {100 * (a + b) / N:.3f}%")
print(f"[條件] 詐欺單裡響了的      {a:,} ÷ {fraud:,} = {100 * a / fraud:.1f}%")
print(f"[條件] 響了的單裡是詐欺的  {a:,} ÷ {a + b:,} = {100 * a / (a + b):.1f}%")
print(f"[條件] 沒響的單裡是詐欺的  {fraud - a:,} ÷ {N - a - b:,} = {100 * (fraud - a) / (N - a - b):.3f}%")

"""勝算形式：每來一個證據，乘一次。"""
from common import BASE, FALSE, HIT, ppv, txt

yes, no = HIT / FALSE, (1 - HIT) / (1 - FALSE)
print(f"響一次的概似比 {HIT:g} ÷ {FALSE:g} = {yes:.1f}；沒響的概似比 {1 - HIT:.2f} ÷ {1 - FALSE:.2f} = {no:.4f}")
o, rows = BASE / (1 - BASE), []
for name, lr in (("還沒看警報", 1), ("第一個響了", yes), ("第二個（獨立）也響了", yes), ("第三個（獨立）沒響", no)):
    o *= lr
    rows.append([name, f"×{lr:.4g}", f"{o:.4f}", f"{100 * o / (1 + o):.2f}%"])
print(txt.table(rows, ["證據", "概似比", "勝算", "機率"]))
first = BASE / (1 - BASE) * yes
print(f"對答案：第一個響了，勝算算法 {100 * first / (1 + first):.4f}%，計數表算法 {100 * ppv():.4f}%")

"""哪個假設最要緊：一次動一個，其他不動，看「可服務的據點」變成多少。範圍是示範用的判斷。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data
from pslib.fmt import bar, pad

F = data.load("market_firms"); SMALL, BIG = "1–4 人", "30 人以上"
def sites(mine=("餐飲", "零售", "診所"), small=False, noemp=1.0, sh_small=1.0, sh_mid=1.0, big_sites=1.0):
    t = 0
    for r in F.itertuples():
        if r.industry not in mine or (r.size_class == SMALL and not small): continue
        k = sh_small if r.size_class == SMALL else sh_mid if r.size_class != BIG else 1
        t += r.registrations * (1 - min(1, r.no_employee_share * noemp)) * min(1, r.shift_work_share * k) * (1 + (r.avg_sites - 1) * (big_sites if r.size_class == BIG else 1))
    return t
base = sites(); ALL = ("餐飲", "零售", "診所", "其他")
rows = [("定義：5 人以上 → 連 1–4 人也算", base, sites(small=True)), ("定義：三個行業 → 加上「其他」", base, sites(mine=ALL)), ("定義：三個行業 → 只做餐飲", sites(mine=("餐飲",)), base),
        ("比例：5–29 人需要輪班的比例 ±20%", sites(sh_mid=.8), sites(sh_mid=1.2)), ("比例：大公司平均據點數 ±20%", sites(big_sites=.8), sites(big_sites=1.2)),
        ("比例：1–4 人沒有員工的比例 ±20%", sites(noemp=1.2), sites(noemp=.8))]
top = max(b - a for _, a, b in rows); print(f"[一次動一個] 基準 {base:,.0f} 個據點")
for n, a, b in sorted(rows, key=lambda r: r[1] - r[2]): print(f"  {pad(n, 38, False)}{a:>8,.0f} ～ {b:>8,.0f}  差 {b - a:>6,.0f} {bar(b - a, top, 20)}")

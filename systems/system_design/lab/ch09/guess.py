"""文彬的猜測怎麼驗：整頁剩幾成，取決於事件查詢占多少、它自己剩多少。先畫出要量什麼。"""
import sys

sys.path.insert(0, ".")
from sdlab.stats import table


def left(share, ratio): return 1 - share + share * ratio
def verdict(x): return "做" if x <= .4 + 1e-9 else "做，備下一步" if x <= .6 + 1e-9 else "重選"


ratios = (.5, .3, .1)
print("整頁剩下的時間 ＝ 沒碰到的部分 ＋ 事件查詢的占比 × 它剩下的比例")
table([(f"占 {s:.0%}", *(f"{left(s, r):.0%} {verdict(left(s, r))}" for r in ratios)) for s in (1 / 3, 2 / 3, .9)],
      ["事件查詢占整頁", *(f"它自己剩 {r:.0%}" for r in ratios)])
for s in (1 / 3, 2 / 3, .9):
    need = (.4 - (1 - s)) / s; print(f"占 {s:.0%} 時要讓整頁剩四成：" + (f"它自己要剩 {need:.0%} 以下" if need > 0 else f"做不到，就算它變成 0 也還剩 {1 - s:.0%}"))

# 換一個估法：假設時間都花在碰資料頁。單號 → 包裹 2 頁（索引、表），店家設定 1 頁，歷程由 plans.py 的 1＋7.8 變成 1.08
other, old, new = 3, 1 + 7.8, 1.08
print(f"改用頁數估：事件查詢占 {old / (other + old):.0%}，它自己剩 {new / old:.0%}，整頁剩 {(other + new) / (other + old):.0%}")

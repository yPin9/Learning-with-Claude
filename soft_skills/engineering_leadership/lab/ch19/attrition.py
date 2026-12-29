"""六小時作業題這一關，刷掉了誰、花了誰的時間。"""
import sys
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import rows
from ellab.stats import median, wilson

HOURS = 6


def fisher(a, n1, b, n2):
    """單尾 Fisher 精確機率：邊際固定時，第一組出現 a 次以上的機率。"""
    k, n = a + b, n1 + n2
    return sum(comb(n1, i) * comb(n2, k - i) for i in range(a, min(k, n1) + 1)) / comb(n, k)


def main():
    got = [c for c in rows("candidates") if c["homework"]]
    quit_ = [c for c in got if c["outcome"] == "作業題沒有交"]
    failed = [c for c in got if c["outcome"] == "作業題未通過"]
    turned = len(got) - len(quit_)
    if turned != len(failed) + sum(c["onsite"] is not None for c in got):
        raise ValueError("人數對不起來，先查資料")
    print(f"[作業題] 寄給 {len(got)} 人 → 沒交 {len(quit_)}、交了 {turned} → 沒通過 {len(failed)}、進面試 {turned - len(failed)}")
    grp = {}
    for name, flag in (("在職", 1), ("待業", 0)):
        g = [c for c in got if c["employed"] == flag]
        k = sum(c in quit_ for c in g)
        lo, hi = wilson(k, len(g))
        grp[flag] = (k, len(g))
        print(f"  {name} {len(g):2d} 人，沒交 {k:2d}＝{k / len(g):.0%}（95% 區間 {lo:.0%}～{hi:.0%}）")
    print(f"  如果沒交和在不在職無關，差距這麼大的機率 {fisher(*grp[1], *grp[0]):.4f}")
    print(f"[誰的時間] 候選人合計 {turned * HOURS} 小時（只算交出來的）｜公司批改假設每份 1 小時，{turned} 小時")
    print(f"[每刷掉一位的代價] 公司判斷不合適而刷掉的 {len(failed)} 位，換來 {len(quit_)} 位自己離開")
    src = [sum(c["source"] == "推薦" for c in x) for x in (got, quit_)]
    print(f"[同事推薦的人] 收到作業 {src[0]} 位，沒交 {src[1]} 位")
    wait = [(c["onsite"] - c["homework"]).days for c in got if c["onsite"]]
    print(f"[日曆] 從寄出作業到面試，中位數 {median(wait):.0f} 天（{min(wait)}～{max(wait)}）")


if __name__ == "__main__":
    main()

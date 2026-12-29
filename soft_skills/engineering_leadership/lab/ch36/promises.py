"""24 個承諾：先問過工程的有沒有比較準？換一個日期去說，會差多少？
渡口的資料是合成的，只能說渡口，不能推到別家公司。"""
import sys
from math import comb
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ch24"))
from ellab.stats import median
from record import C, rate

asked = lambda r: r["asked_engineers_first"] == 1
kept = lambda r: r["actual_days"] <= r["promised_days"]
hit = lambda q, f=kept: rate(sum(map(f, q)), len(q)) if q else "沒有這種"


def shuffle(rows, by_dept, n=20_000, seed=36):
    """把「有沒有先問」的標籤洗牌，看差距這麼大的機會。by_dept：只在同一個部門裡洗。"""
    rng = np.random.default_rng(seed)
    a, k = np.array([asked(r) for r in rows]), np.array([kept(r) for r in rows], float)
    d = np.array([r["dept"] for r in rows])
    groups = [np.flatnonzero(d == x) for x in sorted(set(d))] if by_dept else [np.arange(len(rows))]
    gap = lambda a: k[a].mean() - k[~a].mean()
    seen, big = gap(a), 0
    for _ in range(n):
        b = a.copy()
        for g in groups:
            b[g] = rng.permutation(a[g])
        big += gap(b) >= seen - 1e-9
    return seen, big / n


if __name__ == "__main__":
    print("[先問過工程，準時的有幾件]")
    for name, q in [("全部", C)] + [(d, [r for r in C if r["dept"] == d]) for d in ("業務", "產品", "工程")]:
        print(f"  {name}　先問 {hit([r for r in q if asked(r)])}　沒問 {hit([r for r in q if not asked(r)])}")
    for by, name in ((False, "不分部門"), (True, "同一個部門裡面比")):
        seen, p = shuffle(C, by)
        print(f"  {name}：先問的多準時 {seen:.0%}；標籤亂洗也差這麼多的機會 {p:.0%}")
    print("[問了之後，說出去的日期有照答案嗎]  答應的天數 ÷ 工程五成估計（中位數）")
    for name, q in (("沒問", [r for r in C if not asked(r)]), ("先問，工程自己答應", [r for r in C if asked(r) and r["dept"] == "工程"]), ("先問，業務與產品答應", [r for r in C if asked(r) and r["dept"] != "工程"])):
        print(f"  {name}　{len(q)} 件　{median(r['promised_days'] / r['eng_p50_days'] for r in q):.2f}")
    short = [r for r in C if r["promised_days"] < r["eng_p50_days"]]
    rest = [r for r in C if r not in short]
    print(f"  說得比五成還早：{hit(short)}　不比五成早：{hit(rest)}")
    print("[同一批工作，換一個日期去說]            準時                    客戶聽到的日期往後（中位數）")
    for name, f in (("當時說的", lambda r: r["promised_days"]), ("工程的五成", lambda r: r["eng_p50_days"]), ("工程的九成", lambda r: r["eng_p90_days"]), ("五成 × 1.88", lambda r: r["eng_p50_days"] * 1.88)):
        print(f"  {name:　<8}　{hit(C, lambda r: r['actual_days'] <= f(r))}　　{median(f(r) - r['promised_days'] for r in C):+.0f} 天")
    late = [r for r in C if r["dept"] == "業務" and str(r["made"]) > "2026-03-19"]
    print("[3/19 口頭約好「下次我先問你」之後，業務的承諾]")
    print(f"  {len(late)} 件，先問過的 {sum(map(asked, late))} 件｜第一件 {late[0]['commit_id']}（{str(late[0]['made'])[:10]}）{'先問了' if asked(late[0]) else '沒有先問'}，答應 {late[0]['promised_days']} 天，{late[0]['actual_days']} 天做完")
    at_least = lambda k, n, p: sum(comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k, n + 1))
    print("[一季大約 6 件，季末看得出約定有沒有用嗎]")
    old = sum(map(kept, C)) / len(C)
    for p in (old, .4, .7):
        print(f"  真的準時率 {p:.0%}：六件裡準時 3 件以上的機會 {at_least(3, 6, p):.0%}")

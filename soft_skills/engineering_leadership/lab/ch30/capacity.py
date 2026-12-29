"""十一個重點要多少人日，工程部一年拿得出多少。v0_items.csv 的估計是虛構的，其餘從資料算。"""
import csv
import sys
from collections import defaultdict
from datetime import datetime as D
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ellab.data import T3, between, people, rows

H2 = D(2026, 7, 1), D(2027, 1, 1)
LEADS = {"P05"}  # 人事表看不出宗翰 7/1 起是主管


def half():
    """2026 下半年做完的工作，依類別加總估計人日。"""
    out = defaultdict(float)
    for x in between(rows("work_items"), "finished", *H2):
        out[x["type"]] += x["est_days"]
    return dict(out)


def items():
    with open(HERE / "v0_items.csv", encoding="utf-8", newline="") as f:
        return [(r["item"], int(r["low"] or 0), int(r["high"] or 0)) for r in csv.DictReader(f)]


if __name__ == "__main__":
    done = half()
    total = sum(done.values())
    print(f"[2026 下半年做完的工作] 估計共 {total:,.0f} 人日，{len([p for p in people(on=T3, ic=True) if p['person_id'] not in LEADS])} 位工程師（2027-01-04 在職，不含主管）")
    for k in ("功能", "修錯", "插單", "技術債"):
        print(f"  {k:　<3}{done[k]:6,.0f} 人日  {done[k] / total:4.0%}")
    year = done["技術債"] * 2
    lo, hi = sum(x[1] for x in items()), sum(x[2] for x in items())
    known = [x for x in items() if x[1]]
    print(f"[v0 的十一個重點] 估得出來的 {len(known)} 項合計 {lo:,}～{hi:,} 人日；另外 {11 - len(known)} 項寫得太空，沒有人估得出來")
    print(f"  照下半年的速度，一年的技術投資約 {year:,.0f} 人日 → 要 {lo / year:.0f}～{hi / year:.0f} 年")
    print(f"  就算明年一個新功能都不做，把 {done['功能'] * 2:,.0f} 人日全部拿來，也只夠低估的 {(year + done['功能'] * 2) / lo:.0%}")
    each, n = 265, 4
    print(f"[同樣四件、每件 {each} 人日，一年 {year:,.0f} 人日]")
    print(f"  四件同時做：四件都在第 {each * n / year * 12:.0f} 個月做完")
    print("  一件接一件：第 " + "、".join(f"{each * (i + 1) / year * 12:.0f}" for i in range(n)) + " 個月各做完一件")
    print(f"[99.99%] 一年只能停 {365 * 24 * 60 * 1e-4:.0f} 分鐘；4 月 16 日那一次 252 分鐘，用掉 {252 / (365 * 24 * 60 * 1e-4):.1f} 年份")
    inc = [i for i in rows("incidents") if i["start"].year == 2026]
    chg = [i for i in inc if i["trigger"] in ("部署", "設定變更")]
    print(f"[2026 年的事故] {len(inc)} 件，{len(chg)} 件由部署或設定變更引起；派車隊 {sum(i['team'] == '派車隊' for i in inc)} 件，其中 {sum(i['team'] == '派車隊' for i in chg)} 件")

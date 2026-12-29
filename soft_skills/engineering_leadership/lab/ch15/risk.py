"""為什麼不做「誰會走」的模型，以及可以改看什麼。"""
import sys
from collections import Counter
from datetime import datetime as D
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import T2, TEAMS, between, people, rows


def flagged(n, leavers, sens, spec):
    """模型標出幾個人、其中幾個真的會走。sens＝會走的人被標到的比例；spec＝不會走的人沒被標到的比例。"""
    hit, false = leavers * sens, (n - leavers) * (1 - spec)
    return hit + false, hit, hit / (hit + false)


if __name__ == "__main__":
    staff = people(on=T2, ic=True)
    gone = [p for p in staff if p["left"] and p["left"] < D(2027, 1, 1)]
    print(f"[基率] 7 月 1 日 {len(staff)} 位工程師，下半年自願離職 {len(gone)} 位")
    print("[假設有一個模型] 會走的人標得到｜不會走的人放得過 → 名單長度、猜對、名單裡真的會走的占比")
    for se, sp in ((.7, .8), (.8, .9), (.9, .95)):
        n, h, prec = flagged(len(staff), len(gone), se, sp)
        print(f"  {se:.0%}｜{sp:.0%} → {n:.1f} 人，猜對 {h:.1f} 人，{prec:.0%}")
    print(f"[帶內位置最低三位都走了] 隨機猜中的機率 1/{comb(len(staff), 3):,}；可是整份資料的離職工程師也只有 {sum(bool(p['left']) for p in rows('people') if p['level'][0] == 'E')} 位，沒有另一批人可以拿來驗證")
    print("[離開的影響] 2026 上半年，每隊審查最集中的那一位")
    for t in TEAMS:
        s = [p for p in between(rows("prs"), "opened", D(2026, 1, 1), T2) if p["team"] == t]
        c = Counter(p["reviewer"] for p in s)
        who, k = c.most_common(1)[0]
        eff = 1 / sum((v / len(s)) ** 2 for v in c.values())
        name = next(p["name"] for p in rows("people") if p["person_id"] == who)
        print(f"  {t}  {name if not name.startswith('同事') else '（不列名）'} {k / len(s):.0%}｜有效審查者 {eff:.1f} 人")

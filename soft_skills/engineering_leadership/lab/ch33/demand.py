"""平台隊的時間去了哪裡、誰在等它、一年多少錢。"""
import sys
from collections import Counter, defaultdict
from datetime import datetime as D
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ellab.data import T3, TEAMS, between, people, rows
from ellab.money import loaded_annual

Y = (D(2026, 1, 1), D(2027, 1, 1))
WAITS = [w for w in between(rows("work_items"), "created", *Y) if w["waiting_on"] == "平台隊"]

if __name__ == "__main__":
    print("[平台隊完成的工作]      功能   修錯   插單   技術債   合計    插單占比（人日）  插單占比（件數）")
    for name, a, b in (("2026 上半年", D(2026, 1, 1), D(2026, 7, 1)), ("2026 下半年", D(2026, 7, 1), D(2027, 1, 1))):
        x = [w for w in between(rows("work_items"), "finished", a, b) if w["team"] == "平台隊"]
        d, c = defaultdict(float), Counter()
        for w in x:
            d[w["type"]] += w["est_days"]; c[w["type"]] += 1
        t = sum(d.values())
        print(f"  {name}　　   " + "".join(f"{d[k]:7.0f}" for k in ("功能", "修錯", "插單", "技術債")) + f"{t:9.0f}        {d['插單'] / t:4.0%}              {c['插單'] / len(x):4.0%}")
    n = Counter(w["team"] for w in WAITS); days = defaultdict(float)
    for w in WAITS:
        days[w["team"]] += w["blocked_days"]
    print(f"[2026 年開始的工作，因為等平台隊而卡住的] 共 {len(WAITS)} 件、{sum(days.values()):.0f} 個工作天")
    for t in TEAMS[:4]:
        print(f"  {t}  {n[t]:2d} 件＝{n[t] / len(WAITS):3.0%}   等了 {days[t]:3.0f} 天")
    e = [p for p in people(on=T3, team="平台隊")]
    print(f"[一年的人力成本] {len(e)} 個人（含主管）{sum(loaded_annual(p['monthly_salary']) for p in e) / 1e4:,.0f} 萬元")

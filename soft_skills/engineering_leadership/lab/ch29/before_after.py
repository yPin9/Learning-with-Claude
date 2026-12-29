"""派車隊開通 AI 工具前後，變更的一生各段花多久。日曆小時的中位數；中位數不能相加。"""
import sys
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import AI_DAY, TEAMS, between, hours, rows
from ellab.delivery import stages
from ellab.stats import median

SPAN = {"之前 3/2～5/17": (D(2026, 3, 2), AI_DAY), "之後 5/18～9/30": (AI_DAY, D(2026, 10, 1))}


def pick(team, a, b): return [p for p in between(rows("prs"), "opened", a, b) if p["team"] == team]


if __name__ == "__main__":
    for team in ("派車隊", "司機隊"):
        print(f"[{team}] 每週送出｜寫｜等審查｜審查到合併｜等部署｜全程")
        for name, (a, b) in SPAN.items():
            x = pick(team, a, b); s = stages(x)
            print(f"  {name}：{len(x) / ((b - a).days / 7):.1f} 個｜" + "｜".join(f"{s[k]:.0f}" for k in ("寫", "等審查", "審查到合併", "等部署", "全程")) + " 小時")
    print("[寫的時間 之前→之後] " + "、".join(f"{t} {median(hours(p['first_commit'], p['opened']) for p in pick(t, *SPAN['之前 3/2～5/17'])):.0f}→{median(hours(p['first_commit'], p['opened']) for p in pick(t, *SPAN['之後 5/18～9/30'])):.0f}" for t in TEAMS))

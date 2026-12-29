"""定環之前，tech.csv 已經告訴我們什麼。"""
import sys

sys.path.insert(0, ".")
from ch36.radar import flags
from sdlab import costs

T = costs.read("tech.csv")
print("照事故數排")
for t in sorted(T, key=lambda t: -int(t["incidents_12m"]))[:5]:
    print(f"  {t['name']}：{t['incidents_12m']} 件，{t['maintainers_inside']} 人會，用在{t['used_by']}")
print(f"  （加起來 {sum(int(t['incidents_12m']) for t in T)}，去年只有 {len(costs.read('incidents.csv'))} 件：一件會算在好幾項頭上）")
print("照警訊看")
for t in T:
    f = [x for x in flags(t) if not x.startswith("事故")]
    if f: print(f"  {t['name']}：{'、'.join(f)}")

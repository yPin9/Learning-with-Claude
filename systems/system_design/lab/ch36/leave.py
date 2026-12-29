"""只有一個人會的技術，一年內至少一項變成沒有人會的機率。假設每人每年有固定機率離開，彼此無關。"""
import sys

sys.path.insert(0, ".")
from sdlab import costs

ONE = [t["name"] for t in costs.read("tech.csv") if t["maintainers_inside"] == "1"]


def lose(p, items, people=1):
    """每項各由 people 個不同的人會；至少一項的人全走了。"""
    return 1 - (1 - p ** people) ** items


print(f"只有一個人會：{'、'.join(ONE)}")
print("  每人一年離開的機率  三項是同一個人  三項是不同人  每項都有第二個人")
for p in (0.10, 0.15, 0.25):
    print(f"  {p:>17.0%}  {p:>14.0%}  {lose(p, len(ONE)):>12.0%}  {lose(p, len(ONE), 2):>16.0%}")

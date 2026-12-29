"""從告警紀錄產生交接單的草稿。機器填得出來的先填好，值班的人補「所以呢」。

uv run python -m ch14.handoff 2027-02-22
"""
import sys
from collections import Counter
from datetime import datetime

from ch14.load import WEEK0, by_night, pages, wakes


def draft(monday):
    w = (monday - WEEK0).days / 7
    mine = [p for p in pages() if p["week"] == w]
    if not mine:
        raise SystemExit(f"{monday:%Y-%m-%d} 那週沒有告警資料（要給週一；沒有資料不等於很平靜）")
    n = by_night(mine)
    print(f"[交接草稿] {monday:%m/%d} 那一週，值班：{mine[0]['oncall']}")
    print(f"  呼叫 {len(mine)} 次；半夜 {sum(map(len, n.values()))} 次，叫醒 {sum(map(wakes, n.values()))} 次")
    print("  真的做了事的：")
    for p in mine:
        if p["acted"]:
            print(f"    {p['t']:%m/%d %H:%M} {p['rule']}（{p['service']}）→ 做了什麼：____")
    print("  響最多、這週都沒有人做事的規則：")
    acted = {p["rule"] for p in mine if p["acted"]}
    for rule, k in Counter(p["rule"] for p in mine if p["rule"] not in acted).most_common(3):
        print(f"    {rule}　{k} 次 → 改掉、刪掉，還是留著：____")
    print("  下一位要知道的三件事：____")


if __name__ == "__main__":
    draft(datetime.strptime(sys.argv[1] if len(sys.argv) > 1 else "2027-02-22", "%Y-%m-%d"))

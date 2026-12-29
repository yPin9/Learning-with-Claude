"""84 份履歷的漏斗：每一關是誰決定的、花幾天、不同來源差多少。"""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import rows
from ellab.stats import median, wilson

STEPS = [("履歷", "applied", "phone"), ("電話", "phone", "homework"), ("作業題", "homework", "onsite"), ("面談", "onsite", "offer")]


def stage(c, a, b):
    """進到這一關的人、過關的人、公司刷掉的、自己離開的。"""
    into = [x for x in c if x[a]]
    ok = [x for x in into if x[b]]
    out = [x for x in into if not x[b]]
    return len(into), len(ok), sum(x["left_by"] == "公司" for x in out), sum(x["left_by"] == "候選人" for x in out)


def main():
    c = rows("candidates")
    print("[每一關] 進來 → 過關（95% 區間）｜公司刷掉｜自己離開")
    for name, a, b in STEPS:
        n, k, us, them = stage(c, a, b)
        assert n == k + us + them, name
        lo, hi = wilson(k, n)
        print(f"  {name:4s} {n:2d} → {k:2d}＝{k / n:.0%}（{lo:.0%}～{hi:.0%}）｜{us:2d}｜{them:2d}")
    got = [x for x in c if x["offer"]]
    yes = [x for x in got if x["outcome"] == "錄取到職"]
    lo, hi = wilson(len(yes), len(got))
    print(f"  通知   {len(got)} → {len(yes)}＝{len(yes) / len(got):.0%}（{lo:.0%}～{hi:.0%}）")
    print("[等待] 日曆天，中位數（最短～最長）")
    for name, a, b in STEPS + [("應徵到通知", "applied", "offer")]:
        d = [(x[b] - x[a]).days for x in c if x[b]]
        print(f"  {name} {median(d):.0f}（{min(d)}～{max(d)}）")
    print("[四張通知] 面談日 → 通知日")
    for x in sorted(got, key=lambda x: x["offer"]):
        print(f"  {x['cand_id']} {'在職' if x['employed'] else '待業'} {x['onsite']:%m-%d} → {x['offer']:%m-%d}（等了 {(x['offer'] - x['onsite']).days} 天）{x['outcome']}")
    print("[來源] 應徵 → 面談 → 通知；應徵到面談的比例")
    for s in ("投遞", "推薦", "獵頭", "社群"):
        g = [x for x in c if x["source"] == s]
        k = sum(x["onsite"] is not None for x in g)
        lo, hi = wilson(k, len(g))
        print(f"  {s} {len(g):2d} → {k:2d} → {sum(x['offer'] is not None for x in g)}｜{k / len(g):.0%}（{lo:.0%}～{hi:.0%}）")
    last = max(x["offer"] for x in got)
    print(f"[日曆] 開缺 08-10 到最後一張通知 {last:%m-%d}，共 {(last - datetime(2026, 8, 10)).days} 天；職缺文寫的是四週")


if __name__ == "__main__":
    main()

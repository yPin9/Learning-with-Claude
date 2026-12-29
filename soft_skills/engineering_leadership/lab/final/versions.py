"""把 4-plan.csv 換成現金、月數、人數與人日：uv run python final/versions.py 資料夾 [--last 2027-07-30]

照董事會四月訂的算法（L1）：6/30 的現金，先扣掉已經決定、七月以後才付的錢；支出不管哪個月開始都算進每月流出，
收入與節省只算七月一日以前開始的。--last 換掉裁減的最後工作日，看晚一點做會怎樣。
"""
import sys
from datetime import date, timedelta
from pathlib import Path

from figures import BURN, F, HERE, TEAMS, W, cash_if_nothing, loaded
sys.path.insert(0, str(HERE.parent / "ch38"))                      # ch34 也有 cost.py，這裡要的是 ch38 那一支
from cost import ENG_PAY, OTHER_PAY, leaving                       # noqa: E402  ch38
from ellab.docs import fields                                      # noqa: E402
from plan import read                                              # noqa: E402  practice-e：欄位、列數不對就丟錯

ITEM = ["id", "item", "group", "kind", "start", "people", "annual", "once", "days", "sure", "undo", "note"]
ROW, CUT = ["plan", "id", "serves", "who_bears"], "H90"
JULY, DEC = "2027-07", "2027-12"


def days(s):
    out = {}
    for part in filter(None, (s or "").split("；")):
        team, n = part.rsplit(" ", 1)
        if team not in TEAMS: raise ValueError(f"看不懂哪一隊：{part}")
        out[team] = float(n)
    return out


def cut(text, last=None):
    """4-reduction.md → 一個項目。金額用工程師與其他部門的平均薪資，沒有名單。"""
    f = fields(text)
    try: eng, other, last = int(f["工程人數"]), int(f["其他部門人數"]), last or date.fromisoformat(f["最後工作日"])
    except (KeyError, ValueError): raise ValueError("4-reduction.md 的工程人數、其他部門人數或最後工作日看不懂") from None
    if min(eng, other) < 0 or eng + other == 0: raise ValueError("裁減人數不對")
    after = last + timedelta(1)
    start = after.strftime("%Y-%m") if after.day == 1 else (after.replace(day=1) + timedelta(32)).strftime("%Y-%m")      # 下個月才開始省，保守算
    return dict(id=CUT, item=f"裁減 {eng + other} 位", group="", kind="裁減", start=start, people=-eng, annual=-(eng * loaded(ENG_PAY) + other * loaded(OTHER_PAY)) / W,
                once=leaving(eng, other, last)[1] / W, days={}, sure="確定", undo="不行", note="", gone=last)


def load(folder, last=None):
    """回傳 ({版本: [列]}, {編號: 項目})。"""
    folder, items = Path(folder), {}
    own = folder / "own.csv"
    for r in read(HERE / "scenario/menu.csv", ITEM) + (read(own, ITEM) if own.exists() else []):
        if r["id"] in items: raise ValueError(f"{r['id']} 出現兩次")
        try: items[r["id"]] = dict(r, people=int(r["people"]), annual=float(r["annual"]), once=float(r["once"]), days=days(r["days"]))
        except ValueError as e: raise ValueError(f"{r['id']} 有一格看不懂：{e}") from None
    plans = {}
    for r in read(folder / "4-plan.csv", ROW): plans.setdefault(r["plan"], []).append(r)
    if any(r["id"] == CUT for rs in plans.values() for r in rs): items[CUT] = cut((folder / "4-reduction.md").read_text(encoding="utf-8"), last)
    if bad := sorted({r["id"] for rs in plans.values() for r in rs} - set(items)): raise ValueError(f"價目表沒有 {'、'.join(bad)}")
    return plans, items


def cash(items, until):
    """到 until 那個月底的現金：每個月照流出，項目從開始的那個月算。"""
    left = cash_if_nothing(2027, 3) / W
    for m in (f"2027-{i:02d}" for i in range(4, 13)):
        if m > until: break
        left -= BURN / W + sum(x["annual"] / 12 for x in items if x["start"] <= m) + sum(x["once"] for x in items if x["start"] == m)
    return left


def total(items, sure=False):
    xs = [x for x in items if not sure or x["sure"] == "確定"]
    june = cash(xs, "2027-06") - sum(x["once"] for x in xs if x["start"] >= JULY and x["once"] > 0)
    burn = BURN / W + sum(x["annual"] for x in xs if x["annual"] > 0 or x["start"] <= JULY) / 12
    use = {t: sum(x["days"].get(t, 0) for x in xs) for t in TEAMS}
    gone = lambda x: x["gone"] <= date(2027, 6, 30) if "gone" in x else x["start"] <= "2027-06"
    return {"現金": june, "流出": burn, "月數": june / burn if burn > 0 else 999, "還差": max(0, burn - june / 24) * 12, "年底": cash(xs, DEC),
            "人數": F["headcount"]["engineering"] + sum(x["people"] for x in xs if gone(x)), "人日": sum(use.values()), "各隊": use}


def show(folder, last=None):
    plans, items = load(folder, last)
    print("      6/30 現金  七月起每月流出  撐幾個月  離 24 個月一年還差  不確定的都沒發生  12/31 現金  六月底工程  人日")
    for p, rs in plans.items():
        xs = [items[r["id"]] for r in rs]; t, s = total(xs), total(xs, True)
        print(f"  {p}  {t['現金']:6,.0f} 萬  {t['流出']:8,.0f} 萬  {t['月數']:9.1f}  {t['還差']:12,.0f} 萬  {s['月數']:11.1f} 個月  {t['年底']:7,.0f} 萬  {t['人數']:6d} 人  {t['人日']:4.0f}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) not in (1, 3) or (len(a) == 3 and a[1] != "--last"): print("用法：versions.py 資料夾 [--last 2027-07-30]"); sys.exit(2)
    try: show(a[0], date.fromisoformat(a[2]) if len(a) == 3 else None)
    except (OSError, ValueError) as e: print(f"{a[0]}：算不出來。{e}"); sys.exit(2)
